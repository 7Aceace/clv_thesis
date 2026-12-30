"""The function calls of Stage 1: `python -m clvpipe trace calls-stage1 --dataset synthetic`.

The newest finished Stage 1 run is made again in a temporary folder while Python's own
`sys.setprofile` records the calls, so no pipeline file changes. The calls are written into the
trace folder of the finished run only when the replay gives the same tables. The list holds names
and counts, never a cell.
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
import time
from collections.abc import Iterator
from contextlib import closing, contextmanager, redirect_stdout
from dataclasses import dataclass, fields, is_dataclass, replace
from importlib import import_module
from inspect import getargvalues
from io import StringIO
from pathlib import Path
from types import FrameType

import pandas as pd

from clvpipe.core import cli, db, hashing, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import IntegrityFailure
from clvpipe.core.logs import redact
from clvpipe.stage1 import commands as stage1_commands
from clvpipe.stage1 import integrity, report
from clvpipe.trace import source, writers
from clvpipe.trace.model import Cell, Table, Trace, TraceRefused

STEP = "calls_stage1"
DATASET = "synthetic"  # both the only dataset and the only role that may be replayed
COLUMNS = ("depth", "function", "input", "from", "output", "time")
FILTERED = "filtered in the pipeline"
STAGE1 = "clvpipe.stage1."
# What differs between two runs of the same data: the run, its times and the bytes of a SQLite file.
IGNORED = frozenset({"run_id", "created_at", "applied_at", "sealed_sha256"})
_FOLDERS = ("CLV_DATA_DIR", "CLV_SECRETS_DIR")


@dataclass
class _Call:
    """One call of a public Stage 1 function; `parents` are the ones it runs inside."""

    function: str
    inputs: list[tuple[str, int, str]]  # the name, the rows and the function each table is from
    parents: tuple[int, ...]
    started: float
    seconds: float = 0.0
    output: str = ""
    returns_table: bool = False


class Recorder:
    """What `sys.setprofile` reports while Stage 1 runs.

    A call is kept when it is of a public function of `clvpipe.stage1` that takes or returns a
    table, also inside a tuple, a list or a dataclass. `total` counts the calls of every named
    function of clvpipe, so generator expressions and lambdas are left out.

    Basis: 3.2.11; docs/redefense/PLAN.md, Section 3.5.
    """

    def __init__(self) -> None:
        self.total = 0
        self._calls: list[_Call] = []
        self._open: list[tuple[FrameType, int]] = []
        self._first: dict[int, str] = {}  # the id of a table to the function that made it
        self._held: list[pd.DataFrame] = []  # a table that is alive keeps its id to itself

    def profile(self, frame: FrameType, event: str, arg: object) -> None:
        """Take one event of `sys.setprofile`.

        The inputs are read at the call, because a function may give its argument another value
        before it returns.

        Basis: docs/redefense/PLAN.md, Section 3.5.
        """
        if event not in ("call", "return"):
            return
        module = frame.f_globals.get("__name__") or ""
        name = frame.f_code.co_name
        if not module.startswith("clvpipe.") or name.startswith("<"):
            return
        if event == "call":
            self.total += 1
        if not module.startswith(STAGE1) or name.startswith("_") or "." in frame.f_code.co_qualname:
            return
        if event == "call":
            self._enter(frame, f"{module}.{name}")
        elif self._open and self._open[-1][0] is frame:
            self._leave(arg)

    def _enter(self, frame: FrameType, function: str) -> None:
        names, more, _, values = getargvalues(frame)
        names = [*names, more] if more else names
        inputs = []
        for name, table in (t for n in names for t in _tables(n, values[n])):
            inputs.append((name, len(table), self._first.get(id(table), FILTERED)))
            self._held.append(table)
        parents = tuple(i for _, i in self._open)
        self._open.append((frame, len(self._calls)))
        self._calls.append(_Call(function, inputs, parents, time.perf_counter()))

    def _leave(self, value: object) -> None:
        call = self._calls[self._open.pop()[1]]
        call.seconds = time.perf_counter() - call.started
        made = [table for _, table in _tables("", value)]
        for table in made:
            self._first.setdefault(id(table), call.function)
            self._held.append(table)
        call.returns_table = bool(made)
        call.output = "; ".join(f"{len(t)} rows" for t in made) if made else _described(value)

    def table(self) -> Table:
        """Return the kept calls in the order they started, each with its depth among them.

        Basis: docs/notes/2026-12-28-rd-6b-path-view.md, "The calls file".
        """
        kept = {i for i, call in enumerate(self._calls) if call.inputs or call.returns_table}
        rows: list[tuple[Cell, ...]] = []
        for i in sorted(kept):
            call = self._calls[i]
            several = len(call.inputs) > 1
            inputs = [f"{name} {n} rows" if several else f"{n} rows" for name, n, _ in call.inputs]
            rows.append(
                (
                    sum(parent in kept for parent in call.parents),
                    call.function,
                    "; ".join(inputs) or None,
                    "; ".join(origin for _, _, origin in call.inputs) or None,
                    call.output,
                    round(call.seconds, 3),
                )
            )
        return Table("calls", COLUMNS, len(rows), tuple(rows))


def _tables(name: str, value: object) -> list[tuple[str, pd.DataFrame]]:
    """Return every table in a value with its name: the argument's, or the dataclass field's."""
    if isinstance(value, pd.DataFrame):
        return [(name, value)]
    if isinstance(value, tuple | list):
        return [t for i, v in enumerate(value) for t in _tables(f"{name}{i + 1}", v)]
    if is_dataclass(value) and not isinstance(value, type):
        return [t for f in fields(value) for t in _tables(f.name, getattr(value, f.name))]
    return []


def _described(value: object) -> str:
    """Return what a call gave back when it is no table, without any of its content.

    A rule returns one mark for each row, so its output is the number of rows it marks.

    Basis: docs/redefense/PLAN.md, Section 3.5.
    """
    if isinstance(value, pd.Series) and pd.api.types.is_bool_dtype(value.dtype):
        return f"{int(value.sum())} marked"
    size = f" of {len(value)}" if isinstance(value, tuple | list | pd.Series) else ""
    return f"{type(value).__name__}{size}"


def stage1_calls(cfg: DatasetConfig, config_dir: Path | None = None) -> Trace:
    """Replay the newest finished Stage 1 run and return its calls, or refuse.

    `source.load` proves first that the export, the key and the configuration are those of the
    run. The replay must then give the ledger, the dataset row and the Stage 1 tables of the run.
    A replay that fails or differs stops with exit code 4.

    Basis: 3.2.11; Table 3.13; SD-126.
    """
    if cfg.dataset_id != DATASET or cfg.role != DATASET:
        raise TraceRefused(
            f"The calls are recorded on the {DATASET} dataset only, not on {cfg.dataset_id}."
        )
    loaded = source.load(cfg, config_dir)
    with closing(db.open_main(cfg, readonly=True)) as conn:
        seed = conn.execute("SELECT seed FROM run WHERE run_id = ?", (loaded.run_id,)).fetchone()[0]
    recorded = _content(cfg)
    recorder, replayed = _replay(cfg, seed, config_dir)
    different = [name for name, found in recorded.items() if replayed[name] != found]
    if different:
        raise IntegrityFailure(
            "trace_replay",
            f"the replay differs from the run in {', '.join(different)}; nothing is written",
        )
    table = recorder.table()
    return Trace(
        step=STEP,
        title="The function calls of Stage 1, in the order they ran",
        dataset=cfg.dataset_id,
        role=cfg.role,
        functions=("clvpipe.stage1.pipeline.run",),
        basis="Section 3.2.11; SD-126",
        command=f"python -m clvpipe trace calls-stage1 --dataset {cfg.dataset_id}",
        previous_step=None,
        next_step=None,
        source_run_id=loaded.run_id,
        source_commit=loaded.run_commit,
        trace_commit=loaded.trace_git.commit,
        trace_dirty=loaded.trace_git.dirty,
        input_digest="",
        output_digest="",
        counts=(),
        tables=(table,),
        notes=(
            "These calls are of a replay checked against the run: Stage 1 ran again in a temporary"
            " folder, and its ledger, its dataset row and its seven tables equal those of the run.",
            "The times include the recording, so they are longer than in a normal run. The library"
            " that features.rfm_t uses was loaded before the recording started.",
            f'"{FILTERED}" means that no function in this list returned the table. It also covers'
            " a copy made between two functions, as for the input of R1.",
            f"The replay made {recorder.total:,} calls of named clvpipe functions."
            f" The {len(table.rows)} calls in this file take or return a table.",
        ),
    )


def run_calls(cfg: DatasetConfig, *, config_dir: Path | None = None) -> tuple[Trace, writers.Files]:
    """Record the calls and write them into the trace folder of the run they were checked against.

    Basis: 3.2.11; SD-126.
    """
    trace = stage1_calls(cfg, config_dir)
    folder = paths.reports_dir(cfg) / "trace" / trace.source_run_id
    return trace, writers.write_files(trace, folder)


def _content(cfg: DatasetConfig) -> dict[str, object]:
    """Return what the newest build of the main file holds, one entry for each table compared.

    The ledger keeps the rows of earlier runs, so only those of the build are read.

    Basis: 3.2.11; Table 3.12; Table 3.13.
    """
    with closing(db.open_main(cfg, readonly=True)) as conn:
        cursor = conn.execute(
            "SELECT * FROM cleaning_ledger WHERE run_id = ? ORDER BY seq",
            (integrity.build_run_id(conn),),
        )
        names = [column[0] for column in cursor.description]
        ledger = [
            {name: value for name, value in zip(names, row, strict=True) if name not in IGNORED}
            for row in cursor
        ]
        hashes = {
            table: hashing.table_content_sha256(conn, table, exclude=IGNORED)
            for table in ("dataset", *report.BUILD_TABLES)
        }
    return {"cleaning_ledger": ledger, **hashes}


def _replay(
    cfg: DatasetConfig, seed: int, config_dir: Path | None
) -> tuple[Recorder, dict[str, object]]:
    """Run `stage1 run` on copies of the export and the key; return its calls and its content.

    `--allow-dirty` is always given: the comparison, and not the state of the tree, shows that the
    replay is the run. `trace_dirty` records that state.

    Basis: 3.2.11; SD-126.
    """
    argv = ["stage1", "run", "--dataset", cfg.dataset_id, "--seed", str(seed), "--allow-dirty"]
    if config_dir is not None:
        argv += ["--config-dir", str(config_dir)]
    base = paths.data_dir()
    copied = {p: p.relative_to(base) for p in (*paths.raw_paths(cfg), paths.key_path(cfg))}
    # `features.rfm_t` imports this at its first call, which would then show the time of the import.
    import_module("pymc_marketing.clv.utils")
    recorder = Recorder()
    with tempfile.TemporaryDirectory(prefix="clv-calls-") as temporary:
        data, secrets = Path(temporary) / "data", Path(temporary) / "secrets"
        secrets.mkdir()
        for file, place in copied.items():
            (data / place).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(file, data / place)
        with _folders(data, secrets):
            with redirect_stdout(StringIO()), _recorded_by(recorder):
                code = cli.main(argv, stage1_commands.COMMANDS)
            if code != 0:
                raise IntegrityFailure(
                    "trace_replay",
                    f"the replay of Stage 1 ended with exit code {code}; nothing is written."
                    " Run the command again",
                )
            return recorder, _content(cfg)


@contextmanager
def _recorded_by(recorder: Recorder) -> Iterator[None]:
    """Record the calls made inside, then put back the profiler there was."""
    before = sys.getprofile()
    sys.setprofile(recorder.profile)
    try:
        yield
    finally:
        sys.setprofile(before)


@contextmanager
def _folders(data: Path, secrets: Path) -> Iterator[None]:
    """Point the pipeline at other folders, then put the environment back as it was.

    Basis: 3.3.3; SD-24.
    """
    before = {name: os.environ.get(name) for name in _FOLDERS}
    os.environ.update(zip(_FOLDERS, (str(data), str(secrets)), strict=True))
    try:
        yield
    finally:
        for name, value in before.items():
            if value is None:
                os.environ.pop(name, None)
            else:
                os.environ[name] = value


def terminal_text(trace: Trace, width: int = 120) -> str:
    """Return the trace as text, with every call and each table of a call on a line of its own.

    `writers.terminal_text` shows the first rows of a table and cuts its cells, so the list is
    laid out here. A column that does not fit in `width` is in the Excel file.

    Basis: 3.3.1; SD-63.
    """
    (table,) = trace.tables
    lines = [("depth", "function", "input", "from", "output", "seconds")]
    for depth, function, taken, origin, output, seconds in table.rows:
        cells = [
            [str(depth)],
            ["  " * int(depth or 0) + _short(function)],
            str(taken or "").split("; "),
            [_short(name) for name in str(origin or "").split("; ")],
            str(output).split("; "),
            [f"{seconds:.3f}"],
        ]
        for i in range(max(map(len, cells))):
            lines.append(tuple(cell[i] if i < len(cell) else "" for cell in cells))
    sizes = [max(map(len, column)) + 2 for column in zip(*lines, strict=True)]
    fits = [i for i in range(len(sizes)) if sum(sizes[: i + 1]) - 2 <= width]
    text = [
        f"calls: {len(table.rows)} of {table.rows_total}, names without {STAGE1[:-1]}",
        *("".join(f"{line[i]:<{sizes[i]}}" for i in fits).rstrip() for line in lines),
    ]
    if len(fits) < len(sizes):
        text.append(f"({len(sizes) - len(fits)} more columns are in the Excel file)")
    head = writers.terminal_text(replace(trace, tables=(), notes=()))
    return head + redact("\n".join(["", *text, "", *trace.notes]) + "\n")


def _short(function: object) -> str:
    return str(function).removeprefix(STAGE1)
