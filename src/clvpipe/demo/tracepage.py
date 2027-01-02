"""The Data trace page, the traces under the steps of the Pipeline run page, and the card's rules.

A trace file is drawn from the file alone (`render_trace`): what it shows is read with
`clvpipe.trace.model.Trace.from_json`, and no code here knows a step. A new trace step therefore
appears on both pages as soon as its file exists. Only a file of the newest succeeded Stage 1 run
of the dataset shown is drawn; any other file is refused with its reason (UI-19). The Data trace
page also draws the Stage 2 steps of `STAGE2_RUNS`, `validate` and `deploy`: each file of the
Stage 2 run that the trace itself shows, found by the same function the trace calls
(`stage2_run_id`), in that run's folder (RD-6c).

The viewer writes trace files in one case only: after a `synthetic` run that it has just made
and that succeeded, once the run's log lines are no longer listened to, it calls
`clvpipe.trace.commands.run_step` for each Stage 1 step, with the source loaded once
(`write_run_traces`; SD-126 point 7). For any other dataset it reads what the terminal wrote.

A seller dataset (role `local`) gets no Excel button and no other download (SD-127 point 8). The
Pipeline run page shows its counts only. The Data trace page also shows the tables that
`LOCAL_TABLES` lists, by step and table name (UI-19), and counts only for every other step.
Every table is drawn with `st.table`, which offers no download, so the Excel button is the only
one.

Every table is drawn by `_table`, with the filter and sort control of `tablecontrol` above it
(UI-24; PC-10). The control works on every row the file holds before they are cut into pages,
and every table opens in the order of its file. The Excel file holds the whole table, not the
rows the control shows.

The before-and-after card names the rules that removed an order from the removed tables of the
run's R1 to R5 trace files, only when all five are whole and match the ledger (`removed_by`).
Nothing here computes a count.

The path row of the Data trace page keeps the links and counts of each file in memory, never its
tables, and reads a file again only when it changed (`links_and_counts`). A button sets what it
opens before the page is drawn again, so one click draws the page once (issue 93). The row lists
only the steps that apply to the dataset, by `commands.applicable_stage1_steps`, then
`commands.applicable_stage2_steps` for the Stage 2 steps the page draws, and the policy of the
dataset's main file (`dataset_policy`; issue 94).

Basis: UI-18; UI-19; UI-21 (3) to (6); UI-24; SD-126; SD-127 point 8; docs/redefense/PLAN.md
Section 3.6.
"""

from __future__ import annotations

import functools
import html
import re
import sqlite3
from collections.abc import Callable, Iterable, Mapping, Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import streamlit as st

from clvpipe.core import config, db, guard, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import ClvError
from clvpipe.demo import public, tablecontrol
from clvpipe.demo import source as demo_source
from clvpipe.demo.progress import RULES
from clvpipe.demo.source import DemoRefused
from clvpipe.stage1 import canonical
from clvpipe.trace import commands, models, policy, results
from clvpipe.trace import source as trace_source
from clvpipe.trace.model import Count, Table, Trace, TraceFormatError
from clvpipe.trace.policy import REMOVED, Policy
from clvpipe.trace.raw import NAME, RAW
from clvpipe.trace.writers import HEX64

TRACE_PAGE_ROWS = 20
LOCAL_ROLE = "local"
NO_FILE = "No trace file of this run"
FOLDER_UNREADABLE = "The trace folder of this run cannot be read."
STEP_NAME = re.compile(r"[a-z][a-z0-9_]*")  # how `trace/commands.py` names a step
OPEN_LABEL = "Trace of {step}"
EXCEL_LABEL = "Download the Excel file"
NO_EXCEL = "No Excel file beside this trace file."
OPEN_KEY = "trace_open"
OPEN_RUN_KEY = "trace_open_run"  # the run the file in OPEN_KEY was chosen for
FILE_ORDER = "the order of the trace file"  # the order every trace table opens in (UI-24)
ID_FIELDS = ("order_id", "username", "sku_id")  # the identifier fields of Table 3.4
HASH_NAME_COLUMNS = ("raw_name", NAME, "normalized")  # the username in `trace hash`
COUNT_COLUMNS = ("count", "change", "before", "removed", "after", "recorded", "match")
MATCH_WORDS = {True: "match", False: "differs", None: "not recorded"}
MARK_FILL = "#ffe699"  # the fill of a removed row in the Excel file (`trace/writers.py`)
REMOVED_BY = "order not in the main file: removed by {rules}"
WRITE_SYNTHETIC_ONLY = (
    "The viewer writes trace files after a synthetic run only (SD-126 point 7). Write the trace"
    " files of this dataset in the terminal."
)
NOT_WRITTEN = "The trace of {step} was not written: {reason} Run it in the terminal:"
NO_RUN = "No succeeded Stage 1 run of {dataset} in this data folder yet. No trace file is shown."
NO_FILES = (
    "No trace file of run {run_id} yet. Write them in the terminal, with the same data folder:"
)
RUN_LINE = (
    "Run {run_id} of {dataset}, the newest succeeded Stage 1 run. Its trace files are in"
    " reports/trace/{run_id}/ of the dataset's folder."
)
# The rows of the Pipeline run page and the trace steps each opens, as UI-21 (3) names them:
# the build or upload row, the reading row, the "Hash usernames" sub-step and each rule row.
# UI-21 (3) says only that the later Stage 1 steps of RD-3 open "under the step they belong to",
# so they get a row here once the group has said which; until then they are not written after
# a run and show on the Data trace page only, when the terminal wrote them.
RUN_STEPS: dict[str, tuple[str, ...]] = {
    "build": ("export",),
    "read": ("read", "canonical"),
    "hash": ("hash",),
    **{rule: (f"r{n}",) for n, rule in enumerate(RULES, start=1)},
}
CARD_STEPS = tuple(RUN_STEPS[rule][0] for rule in RULES)  # r1 to r5, in the order of the rules
# The path view (RD-6b). The calls file of `trace calls-stage1` (RD-9) is a trace file of the
# newest run with one table, `calls`; it is not a step, so the file list leaves it out.
CALLS_STEPS = ("calls_stage1",)
CALLS_TABLE = "calls"
CALLS_COLUMNS = ("depth", "function", "input", "from", "output", "time")
CALLS_SHAPE = (
    "does not hold one table calls with the columns depth, function, input, from, output and"
    " time, each depth a whole number from 0 and each function a name"
)
CALLS_TITLE = "Function calls of this step, recorded by trace calls-stage1"
NO_CALLS = "No function calls recorded for this run."
NO_STEP_CALLS = "No call of this step's functions is recorded."
CALL_INDENT = "\u2003"  # one em space for each level of depth
NOT_RUN = "not run yet"
REFUSED = "refused"
PATH_TITLE = "The steps of this run, linked by the step before and after that each file names"
PATH_APART = "Off the main path"
PATH_NOT_RUN = "Not run yet, and named by no file"
NO_COUNTS = "This file holds no counts: the step removes no rows."
TERMINAL_LINE = "The same trace in the terminal: {command}"
# The tables that the Data trace page shows of a seller dataset (role `local`), by step and
# table name (UI-19; SD-127). Every other step of a seller dataset shows its counts only,
# `peak` included. `validate` writes its forecast only after the freeze (`models.validate`).
LOCAL_TABLES: dict[str, frozenset[str]] = {
    "rfmt": frozenset({"customers"}),
    "validate": frozenset({"metrics", "classification", "forecast"}),
    "deploy": frozenset({results.FORECAST, results.TOTALS}),
}
# The Stage 2 steps the page draws, each with the function that finds the run its trace shows,
# the same one the trace uses. `gate`, `fit`, `freeze`, `report` and `seasonality` come in a
# later pull request (docs/redefense/PLAN.md Section 3.6, RD-6c).
STAGE2_RUNS: dict[str, Callable[[sqlite3.Connection, DatasetConfig], models.Run]] = {
    "validate": models.validate_run,
    "deploy": results.deploy_run,
}
# The words that stay beside the name of each table of a step while it is open (SD-126 point 6).
TABLE_LABELS = {"deploy": results.LABEL}


class TraceFileRefused(Exception):
    """A trace file that is not drawn; `reason` is the text the page shows."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class LinksAndCounts:
    """What the path row keeps of one trace file: its step, the steps it names before and after
    it, and its counts. Its tables are left out, so a large file takes little memory.

    Basis: docs/redefense/PLAN.md Section 3.6 (RD-6b); issue 93.
    """

    step: str
    previous_step: str | None
    next_step: str | None
    counts: tuple[Count, ...]


@dataclass(frozen=True)
class _FileStamp:
    """One read of a trace file: the file as it was on disk, and the run, dataset and role it
    was read for. A file written again with another size or time, or replaced by a new file
    as the trace writer does, gets another stamp, and so does a read for another run. A
    rewrite in place of the same size within one tick of the clock may keep the same stamp.
    On Linux a change of permissions gives another stamp through the inode change time; on
    Windows `st_ctime_ns` is the creation time, so such a change is not seen there.
    """

    modified_ns: int
    size: int
    inode: int
    inode_changed_ns: int
    run_id: str
    dataset_id: str
    role: str


@dataclass(frozen=True)
class PathStep:
    """One step of the path view: its links and counts, or None with no file or a refused one.

    Basis: docs/redefense/PLAN.md Section 3.6 (RD-6b); UI-19.
    """

    step: str
    trace: Trace | LinksAndCounts | None
    refused: str | None = None


@dataclass(frozen=True)
class TracePath:
    """The steps of a run in the order their files link them.

    `main` holds the main path, one segment for each unbroken run of links: a gap that no file
    bridges starts a new segment, and no arrow joins two segments. `beyond` is a step that the
    last step of a segment names after it and that is not a step shown here, such as `fit`
    after `rfmt`. `apart` holds the files whose links leave the main path or that have none,
    and `not_run` the steps with no file that no file places.

    Basis: docs/redefense/PLAN.md Sections 3.5 and 3.6 (RD-6b).
    """

    main: tuple[tuple[PathStep, ...], ...]
    beyond: str | None
    apart: tuple[PathStep, ...]
    not_run: tuple[str, ...]


# The links and counts of each trace file that the path row has read, by path, with the stamp
# of that read, or the reason the file was refused. They stay in the memory of this process
# and are never written to disk (issue 93).
_PATH_MEMORY: dict[Path, tuple[_FileStamp, LinksAndCounts | str]] = {}


# ---------------------------------------------------------------------------------------------
# Finding and reading the files of a run


def session_config(dataset_id: str) -> DatasetConfig:
    """The config of a dataset the viewer may show: synthetic, a public upload or a seller one.

    A seller dataset (role `local`) meets the custodian guard first, as its other pages do.

    Basis: UI-3; UI-11; UI-15; SD-117; SD-118.
    """
    if dataset_id == demo_source.DATASET_ID:
        return demo_source.dataset_config(dataset_id)
    if dataset_id in public.PUBLIC_DATASETS:
        return public.dataset_config(dataset_id)
    cfg = config.load_dataset_config(dataset_id)
    if cfg.role != LOCAL_ROLE:
        raise DemoRefused(f"The viewer shows no trace of {dataset_id}.")
    guard.ensure_custodian(cfg)
    return cfg


def newest_run_id(cfg: DatasetConfig) -> str | None:
    """The ID of the newest Stage 1 run of `cfg`, or None when there is no run yet.

    The newest run decides, with no fallback to an older one: when it did not succeed, no trace
    file is shown, as no report of it is (UI-5; `local.newest_run`). The main file is opened
    read-only and only its `run` rows are read.

    Basis: UI-5; UI-19; SD-113; 3.3.5.
    """
    main = paths.main_path(cfg)
    if not main.is_file():
        return None
    with closing(db.connect(main, readonly=True)) as conn:
        try:
            row = conn.execute(
                "SELECT run_id, status FROM run WHERE stage = 1 AND step = 'run'"
                " ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
        except sqlite3.OperationalError:  # a main file with no tables yet
            return None
    if row is None:
        return None
    if row[1] != "succeeded":
        raise DemoRefused(
            f"The newest Stage 1 run of {cfg.dataset_id} is {row[1]}. No trace file is shown."
        )
    return str(row[0])


def dataset_policy(cfg: DatasetConfig) -> Policy | None:
    """What the trace may show of `cfg`, from `policy.decide` on the dataset's main file.

    The main file is opened read-only, as `newest_run_id` opens it, and `policy.decide` reads
    its freeze row and reporting split, as `trace/source.py` does when a trace is made. None
    when there is no main file, and so no run to decide a policy for.

    Basis: UI-19; SD-126; SD-127; issue 94.
    """
    main = paths.main_path(cfg)
    if not main.is_file():
        return None
    with closing(db.connect(main, readonly=True)) as conn:
        return policy.decide(cfg, conn)


def trace_folder(cfg: DatasetConfig, run_id: str) -> Path:
    """`reports/trace/<run_id>/` of the dataset's folder, where `run_step` writes.

    Basis: UI-19; SD-126; `trace/commands.py` (`run_step`).
    """
    return paths.reports_dir(cfg) / "trace" / run_id


def trace_files(cfg: DatasetConfig, run_id: str) -> list[Path]:
    """The trace files of a run: the steps of `commands.STEPS` in its order, then any other.

    The calls file of `CALLS_STEPS` is left out: it is not a step, and it shows under the step
    opened (RD-6b). A folder that cannot be read is refused with `FOLDER_UNREADABLE`, which
    names no path.

    Basis: UI-19; docs/redefense/PLAN.md Section 3.6 (RD-6b).
    """
    folder = trace_folder(cfg, run_id)
    if not folder.is_dir():
        return []
    order = list(commands.STEPS)
    try:
        found = [
            p
            for p in folder.iterdir()
            if p.suffix == ".json"
            and not p.name.startswith(".")
            and p.stem not in CALLS_STEPS
            and p.is_file()
        ]
    except OSError as exc:  # a folder that cannot be read: its path is never shown
        raise TraceFileRefused(FOLDER_UNREADABLE) from exc
    return sorted(
        found, key=lambda p: (order.index(p.stem) if p.stem in order else len(order), p.stem)
    )


def stage2_steps(cfg: DatasetConfig, decided: Policy) -> tuple[str, ...]:
    """The Stage 2 steps the page draws for `cfg`, in the order of the pipeline.

    They are the steps of `commands.applicable_stage2_steps` that have a run in `STAGE2_RUNS`.
    `decided` is the policy of the dataset's main file (`dataset_policy`).

    Basis: UI-19; issue 94; docs/redefense/PLAN.md Section 3.6 (RD-6c).
    """
    return tuple(s for s in commands.applicable_stage2_steps(cfg, decided) if s in STAGE2_RUNS)


def stage2_run_id(cfg: DatasetConfig, step: str) -> str:
    """The ID of the Stage 2 run that the trace of `step` shows, found as the trace finds it.

    The main file is opened read-only and the run is found by the function of `STAGE2_RUNS`,
    which `trace validate` and `trace deploy` call too, so the page and the terminal never name
    different runs. When the trace would refuse, for example because the step has not run, the
    refusal is raised as `TraceFileRefused` with the trace's own message, which names the
    commands to run.

    Basis: UI-18; UI-19; 3.2.11; docs/redefense/PLAN.md Section 3.6 (RD-6c).
    """
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        try:
            return STAGE2_RUNS[step](conn, cfg).run_id
        except ClvError as exc:
            raise TraceFileRefused(exc.message) from exc


def step_file(cfg: DatasetConfig, run_id: str, step: str) -> tuple[Path, str]:
    """Where the page reads the trace file of `step`, and the run that the file must show.

    `run_id` is the newest succeeded Stage 1 run. A step that is not in `STAGE2_RUNS` is read
    from that run's folder. A step of `STAGE2_RUNS` is read from the folder of its own Stage 2
    run (`stage2_run_id`), where `run_step` writes it, unless the Stage 1 run's folder holds a
    file of that step. Raises `TraceFileRefused` when there is no Stage 2 run to show, and
    `OSError` when a folder cannot be read.

    Basis: UI-19; SD-126; `trace/commands.py` (`run_step`); docs/redefense/RUNBOOK.md
    Section 7.
    """
    stage1_file = trace_folder(cfg, run_id) / f"{step}.json"
    if step not in STAGE2_RUNS:
        return stage1_file, run_id
    # The Stage 1 folder comes first. The note that stands for `validate` on a short-tier
    # dataset shows the Stage 1 run that made the reporting split, so `run_step` writes it in
    # that run's folder (RUNBOOK Section 7). A file put there, as the RD-10 tests put a deploy
    # file, is drawn as it was before RD-6c.
    if stage1_file.is_file():
        return stage1_file, run_id
    shown_run = stage2_run_id(cfg, step)
    return trace_folder(cfg, shown_run) / f"{step}.json", shown_run


def load_trace(path: Path, cfg: DatasetConfig, run_id: str) -> Trace:
    """Read one trace file, or refuse it with the reason the page shows.

    Refused: a file that cannot be read, or is nested too deeply to be read; one that holds a
    64-character hash, which no trace writes; one that does not follow the format
    (`Trace.from_json`, which also refuses counts that do not add up and a match that does not
    follow from them); one whose step is not its file name, or whose step before or after is not
    a step name; one of another dataset or role; and one of another run than `run_id`, the newest
    succeeded run. A file holds no hash of itself, so a cell changed by hand in a file that
    still follows the format is not found.

    Basis: UI-19; SD-89; plan Section 3.4.
    """
    try:
        raw = path.read_bytes()
    except FileNotFoundError as exc:
        raise TraceFileRefused(NO_FILE) from exc
    except OSError as exc:
        raise TraceFileRefused(f"{path.name} cannot be read.") from exc
    if HEX64.search(raw.decode("utf-8", errors="replace")):
        raise TraceFileRefused(f"{path.name} holds a 64-character hash, so it is not shown.")
    try:
        trace = Trace.from_json(raw)
    except TraceFormatError as exc:
        raise TraceFileRefused(f"{path.name}: {exc.message}") from exc
    except RecursionError as exc:
        raise TraceFileRefused(f"{path.name} is nested too deeply to be read.") from exc
    if trace.step != path.stem:
        raise TraceFileRefused(f"{path.name} holds the step {trace.step}, not {path.stem}.")
    for neighbour in (trace.previous_step, trace.next_step):
        if neighbour is not None and not STEP_NAME.fullmatch(neighbour):
            raise TraceFileRefused(f"{path.name} names a step that is not a step name.")
    if (trace.dataset, trace.role) != (cfg.dataset_id, cfg.role):
        raise TraceFileRefused(
            f"{path.name} is a trace of {trace.dataset} ({trace.role}), not of"
            f" {cfg.dataset_id} ({cfg.role})."
        )
    if trace.source_run_id != run_id:
        raise TraceFileRefused(
            f"{path.name} shows run {trace.source_run_id}, not the newest succeeded run {run_id}."
            f" Write it again: {_command(cfg, trace.step)}"
        )
    return trace


def excel_file(path: Path) -> Path | None:
    """The Excel file that `run_step` writes beside a trace file, when it is there."""
    xlsx = path.with_suffix(".xlsx")
    try:
        return xlsx if xlsx.is_file() else None
    except OSError:
        return None


# ---------------------------------------------------------------------------------------------
# Drawing one file


def counts_frame(trace: Trace) -> pd.DataFrame:
    """The counts of a trace as the page shows them, one row each, every value as text.

    Basis: UI-19; Table 3.12 (`cleaning_ledger`).
    """
    return pd.DataFrame([_count_row(c) for c in trace.counts], columns=list(COUNT_COLUMNS))


def _count_row(c: Count) -> list[str]:
    recorded = "not recorded" if c.recorded is None else ", ".join(map(str, c.recorded))
    return [
        c.name, c.change, str(c.before), str(c.removed), str(c.after), recorded,
        MATCH_WORDS[c.match],
    ]  # fmt: skip


def page_rows(table: Table, page: int, size: int = TRACE_PAGE_ROWS) -> pd.DataFrame:
    """One page of a table's rows, each cell as text and a missing one empty.

    A page past the last one gives the last one.

    Basis: UI-19.
    """
    last = max(0, -(-len(table.rows) // size) - 1)
    page = min(max(page, 0), last)
    rows = table.rows[page * size : (page + 1) * size]
    shown = [["" if cell is None else str(cell) for cell in row] for row in rows]
    return pd.DataFrame(shown, columns=list(table.columns))


def removed_marks(frame: pd.DataFrame) -> pd.DataFrame:
    """The colour of each cell: the rows that say "yes" in the `removed` column are filled.

    Basis: UI-19; plan Section 3.6.
    """
    css = pd.DataFrame("", index=frame.index, columns=frame.columns)
    if REMOVED in frame.columns:
        css.loc[frame[REMOVED] == "yes", :] = f"background-color: {MARK_FILL};"
    return css


def id_columns(map_name: str | None) -> frozenset[str]:
    """The columns of a dataset's trace tables that hold IDs, which the control keeps as text.

    They are read from the dataset's own column map, so no header is guessed from its name:
    each export header that Stage 1 reads an identifier field of Table 3.4 from (`ID_FIELDS`:
    the order, the username and the SKU), as `canonical.field_inputs` gives it. `trace read`
    shows such a header as the export names it, `Customer ID`, and `trace canonical` after
    `raw ` (`trace/raw.py`), `raw Customer ID`. The columns of `trace hash` that hold the
    username (`HASH_NAME_COLUMNS`) hold IDs for every dataset. A dataset with no column map has
    those only.

    Basis: Table 3.4; SD-12; UI-24 point 1; Andre's comment on `92669dd` of pull request 102.
    """
    named = set(HASH_NAME_COLUMNS)
    if map_name is None:
        return frozenset(named)
    column_map = config.load_column_map(map_name)
    inputs = canonical.field_inputs(column_map, map_name)
    for field in ID_FIELDS:
        # A recommended field such as `sku_id` may be missing from a map.
        for header in inputs.get(field, ()):
            named.add(header)
            named.add(RAW + header)
    return frozenset(named)


def render_trace(
    path: Path,
    cfg: DatasetConfig,
    run_id: str,
    *,
    key: str,
    links: bool = False,
    seller_tables: bool = False,
) -> Trace | None:
    """Draw one trace file from the file alone, or say why it is refused.

    The title, the basis, the pipeline functions, the run shown, the exact command, the step
    before and after (buttons that open their files when `links` is set and the file is
    there), the counts with the match against the recorded run, or a line that the file holds
    none, then the tables a page at a time with the removed rows coloured, the note on withheld
    rows, the notes and the Excel button. A table of a step in `TABLE_LABELS` carries its label
    in its heading. Every text from the file is escaped before it reaches the page. Returns the
    file drawn, or None when it is refused, so the caller does not read it a second time.

    A seller dataset (role `local`) gets no Excel button and no other download. It shows only
    the counts and the note on withheld rows, unless `seller_tables` is set: the Data trace
    page sets it, and then the tables that `LOCAL_TABLES` lists for the step are drawn too,
    with the notes. The Pipeline run page leaves it unset, so it shows counts only.

    Basis: UI-19; UI-21 (3); SD-126 points 3 to 6; SD-127 point 8.
    """
    try:
        trace = load_trace(path, cfg, run_id)
    except TraceFileRefused as exc:
        st.error(exc.reason)
        return None
    if cfg.role != LOCAL_ROLE:
        tables, notes = trace.tables, trace.notes
    elif seller_tables and trace.step in LOCAL_TABLES:
        # Only the listed tables are drawn; any other table the file holds stays unseen.
        listed = LOCAL_TABLES[trace.step]
        tables = tuple(t for t in trace.tables if t.name in listed)
        notes = trace.notes
    else:
        tables, notes = (), ()
    _line(trace.title, "cid-trace-title")
    _line(f"Basis: {trace.basis}")
    _line(f"Functions: {', '.join(trace.functions)}")
    dirty = ", with changes not committed" if trace.trace_dirty else ""
    _line(
        f"Run shown: {trace.source_run_id}, made by commit {trace.source_commit[:7]}. Shown by"
        f" commit {trace.trace_commit[:7]}{dirty}."
    )
    _line("The same trace in the terminal:")
    st.code(trace.command, language="bash")
    _neighbours(trace, path, key, links=links)
    # A Stage 2 step removes no rows, so its file holds no counts (`models.make_trace`).
    if trace.counts:
        st.table(counts_frame(trace), hide_index=True, border="horizontal")
    else:
        _line(NO_COUNTS)
    if tables:
        withheld = trace.withheld.rows if trace.withheld is not None else {}
        # The IDs of the dataset's column map stay text in every table of the file.
        names = id_columns(cfg.column_map)
        for table in tables:
            _table(
                table,
                f"{key}_{table.name}",
                run_id,
                role=cfg.role,
                withheld_rows=withheld.get(table.name, 0),
                id_columns=names,
                label=TABLE_LABELS.get(trace.step),
            )
    if trace.withheld is not None:
        cutoff = f" ({trace.withheld.cutoff})" if trace.withheld.cutoff else ""
        rows = ", ".join(f"{name} {n:,}" for name, n in trace.withheld.rows.items())
        _line(f"{trace.withheld.reason}{cutoff}. Rows not shown: {rows or 'none'}.")
    for note in notes:
        _line(note)
    if cfg.role == LOCAL_ROLE:  # no Excel button and no other download (SD-127 point 8)
        return trace
    xlsx = excel_file(path)
    if xlsx is None:
        _line(NO_EXCEL)
        return trace
    try:
        data = xlsx.read_bytes()
    except OSError:  # its path is never shown
        _line(f"{xlsx.name} cannot be read.")
        return trace
    st.download_button(
        EXCEL_LABEL,
        data=data,
        file_name=f"{trace.dataset}_{trace.step}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"t_{key}_excel",
    )
    return trace


def _open_file(step: str, run_id: str) -> None:
    """Open the trace file of `step` of run `run_id`. A button runs it before the page is drawn
    again, so one click draws the page once."""
    st.session_state[OPEN_KEY] = step
    st.session_state[OPEN_RUN_KEY] = run_id


def _turn_page(state: str, page: int) -> None:
    """Show page `page` of a table. A button runs it before the page is drawn again, so one
    click draws the page once."""
    st.session_state[state] = page


def _neighbours(trace: Trace, path: Path, key: str, *, links: bool) -> None:
    """ "Input from" and "Output to": the step before and after, as the file names them."""
    before, after = st.columns(2)
    for column, words, step, end in (
        (before, "Input from", trace.previous_step, "the start"),
        (after, "Output to", trace.next_step, "the end"),
    ):
        with column:
            if step is None or not links or not path.with_name(f"{step}.json").is_file():
                _line(f"{words}: {step or end}")
                continue
            _line(f"{words}:")
            st.button(
                step,
                key=f"t_{key}_go_{step}",
                type="tertiary",
                on_click=_open_file,
                args=(step, trace.source_run_id),
            )


def _table(
    table: Table,
    key: str,
    run_id: str,
    *,
    role: str,
    withheld_rows: int = 0,
    id_columns: frozenset[str] = frozenset(),
    label: str | None = None,
) -> None:
    """One table a page at a time, with "Previous" and "Next"; removed rows coloured.

    `label`, when given, stands in brackets after the table's name in its heading, so a deploy
    table reads "unvalidated deployment forecast" for as long as it is open, also after a sort
    or a filter (SD-126 point 6).

    Above the table is the filter and sort control (`tablecontrol.filter_sort_control`), which
    every trace table gets, and a seller table (role `local`) only when `tablecontrol` says so.
    The rows are filtered and sorted over every row the file holds, and only then cut into
    pages, so paging keeps the order. Under the control the page says how many of how many
    rows are shown and how they are sorted, and, for a table the trace cut at `ROW_LIMIT`, that
    the control worked on the first rows only. `withheld_rows` is the number of this table's
    rows that the reporting cutoff hides, which the withheld note names. `id_columns` are the
    columns that hold IDs (`id_columns`), which filter by "contains" and sort by their text.

    A change of the control, like "Previous" and "Next", sets the page before the page is drawn
    again, so it draws the page once, reads no file but the one opened, and shows the first
    page of the new rows. The page shown and the control are kept per run, so the trace of a
    new run opens at its first page and in the order of its file. A table shown again after it
    left the screen also opens at its first page in the order of its file (pull request 102).

    Basis: UI-19; UI-24; PC-10; SD-126 point 6; SD-127 point 8.
    """
    state = f"t_{key}_{run_id}_page"
    # The heading names the rows shown, which are known only once the control is read, so its
    # place is kept above the control and it is written last.
    heading = st.empty()
    view = tablecontrol.filter_sort_control(
        table.columns,
        table.rows,
        key=f"t_{key}_{run_id}_view",
        role=role,
        first_order=FILE_ORDER,
        first_page=functools.partial(_turn_page, state, 0),
        id_columns=id_columns,
    )
    shown_table = table
    if view is not None:
        # With nothing set the rows are the file's own, so they are not filtered or sorted again
        # (Ayes's review of pull request 102, point 4).
        if view.is_set:
            kept = tablecontrol.viewed_rows(table.columns, table.rows, view, id_columns=id_columns)
            shown_table = Table(table.name, table.columns, table.rows_total, tuple(kept))
        cut = tablecontrol.cut_line(len(table.rows), table.rows_total, withheld_rows)
        if cut is not None:
            _line(cut)
        _line(
            tablecontrol.view_line(
                view, len(shown_table.rows), len(table.rows), first_order=FILE_ORDER
            )
        )
    pages = max(1, -(-len(shown_table.rows) // TRACE_PAGE_ROWS))
    page = min(int(st.session_state.get(state, 0)), pages - 1)
    frame = page_rows(shown_table, page)
    first = page * TRACE_PAGE_ROWS + 1
    shown = (
        f"rows {first:,} to {first + len(frame) - 1:,} of the {len(shown_table.rows):,} shown"
        if len(frame)
        else "no row shown"
    )
    name = table.name if label is None else f"{table.name} ({label})"
    with heading:
        _line(f"{name}: {shown}, {table.rows_total:,} rows in all", "cid-trace-table")
    if REMOVED in frame.columns:
        st.table(
            frame.style.apply(removed_marks, axis=None).hide(axis="index"), border="horizontal"
        )
    else:
        st.table(frame, hide_index=True, border="horizontal")
    if pages == 1:
        return
    back, _gap, ahead = st.columns([1, 3, 1])
    with back:
        st.button(
            "Previous",
            key=f"t_{key}_previous",
            type="tertiary",
            disabled=page == 0,
            on_click=_turn_page,
            args=(state, page - 1),
        )
    with ahead:
        st.button(
            "Next",
            key=f"t_{key}_next",
            type="tertiary",
            disabled=page == pages - 1,
            on_click=_turn_page,
            args=(state, page + 1),
        )


def _line(text: str, css: str = "cid-trace-line") -> None:
    """One line of text from a trace file, escaped, so no value is read as markup."""
    st.markdown(
        f'<div class="{css}">{html.escape(text, quote=False)}</div>', unsafe_allow_html=True
    )


def _command(cfg: DatasetConfig, step: str) -> str:
    """The terminal command of a step, as `trace/commands.py` registers it.

    A calls file's step name has an underscore, since a step names a file, and its command a
    hyphen: `calls_stage1` is written by `trace calls-stage1` (RD-9).
    """
    name = step.replace("_", "-") if step in CALLS_STEPS else step
    return f"python -m clvpipe trace {name} --dataset {cfg.dataset_id}"


# ---------------------------------------------------------------------------------------------
# The Pipeline run page


def stage1_steps() -> tuple[str, ...]:
    """The trace steps the run page opens: the steps of `commands.STAGE1_STEPS` that have a row
    in `RUN_STEPS`, in the order of the pipeline.

    These are the steps the viewer writes after a synthetic run. A step of `RUN_STEPS` that is
    not in `commands.STAGE1_STEPS` has no Stage 1 command, so it is neither written nor shown;
    a Stage 2 step of `commands.STEPS` never runs on a Stage 1 run. A Stage 1 step with no row
    is not written either; its file, written in the terminal, shows on the Data trace page.

    Basis: UI-21 (3); SD-126 point 7.
    """
    named = {step for steps in RUN_STEPS.values() for step in steps}
    return tuple(step for step in commands.STAGE1_STEPS if step in named)


def write_run_traces(
    cfg: DatasetConfig, steps: Sequence[str], *, config_dir: Path | None = None
) -> dict[str, str | None]:
    """Write the trace of each step of the newest run of `synthetic`, from one loaded source.

    Each step is written by `commands.run_step`, the function behind the command, with the
    source `clvpipe.trace.source.load` returned once. Returns, per step, None when its two files
    were written, or the reason it was not; a step that fails stops no other step, and never
    the run, which has already succeeded.

    Basis: UI-19; UI-21 (3); SD-126 point 7; plan Section 3.6.
    """
    if cfg.role != "synthetic":
        raise DemoRefused(WRITE_SYNTHETIC_ONLY)
    try:
        loaded = trace_source.load(cfg, config_dir)
    except Exception as exc:  # noqa: BLE001  # every step fails for the same reason
        return dict.fromkeys(steps, _reason(exc))
    written: dict[str, str | None] = {}
    for step in steps:
        try:
            commands.run_step(cfg, step, config_dir=config_dir, loaded=loaded)
        except Exception as exc:  # noqa: BLE001  # shown under its row; the run stays succeeded
            written[step] = _reason(exc)
        else:
            written[step] = None
    return written


def step_openings(
    cfg: DatasetConfig, run_id: str, row: str, failed: Mapping[str, str | None]
) -> None:
    """Under one row of the run page, each trace file of the run that belongs to it.

    A step with no Stage 1 trace command (`commands.STAGE1_STEPS`) shows nothing. A step with a
    file of the run opens to the file, drawn by `render_trace`, even when the viewer failed to
    write it and the terminal wrote it since. A step with no file shows the reason the viewer
    did not write it and its terminal command, or else reads `NO_FILE`. Whether each expander
    is open is kept in the session under a key of the run and step, so it stays open when the
    page is drawn again in another place. A file is read and drawn only while its expander is
    open.

    Basis: UI-21 (3) and (4); UI-19.
    """
    for step in RUN_STEPS.get(row, ()):
        if step not in commands.STAGE1_STEPS:
            continue
        path = trace_folder(cfg, run_id) / f"{step}.json"
        try:
            there = path.is_file()
        except OSError:  # a folder that cannot be read: its path is never shown
            _line(FOLDER_UNREADABLE, "cid-trace-failed")
            continue
        reason = failed.get(step)
        if not there:
            if reason is None:
                _line(NO_FILE, "cid-trace-none")
            else:
                _line(NOT_WRITTEN.format(step=step, reason=reason), "cid-trace-failed")
                st.code(_command(cfg, step), language="bash")
            continue
        opening = st.expander(
            OPEN_LABEL.format(step=step), key=f"trace_open_{run_id}_{step}", on_change="rerun"
        )
        # A closed one is not read or drawn: every redraw of the page would read and draw
        # each file, which took seconds and left the page before greyed on the screen.
        if opening.open:
            with opening:
                render_trace(path, cfg, run_id, key=f"run_{step}")


def removed_by(
    cfg: DatasetConfig,
    run_id: str,
    ledger: list[dict[str, object]],
    order_ids: Iterable[str],
) -> dict[str, tuple[str, ...]] | None:
    """The rules, R1 to R5 in order, whose removed table holds a line of each order.

    None unless, for run `run_id`, all five trace files R1 to R5 are drawn by `load_trace`, the
    `rows` count of each matches the run (`match`) and equals its row of the report's
    `cleaning_ledger`, and each removed table shows all of its `rows_total` rows, none cut at
    `ROW_LIMIT` and none withheld. An order found in no removed table is left out. The order IDs
    are matched trimmed, as Stage 1 stores them (SD-12). No count is made here.

    Basis: UI-21 (5) and (6); UI-13; SD-12; SD-71.
    """
    wanted = list(dict.fromkeys(str(o).strip() for o in order_ids))
    recorded = {
        str(e.get("rule")): (e.get("rows_in"), e.get("rows_removed"), e.get("rows_out"))
        for e in ledger
        if isinstance(e, dict)
    }
    held: dict[str, list[str]] = {order: [] for order in wanted}
    folder = trace_folder(cfg, run_id)
    for step, rule in zip(CARD_STEPS, RULES, strict=True):
        try:
            trace = load_trace(folder / f"{step}.json", cfg, run_id)
        except TraceFileRefused:
            return None
        rows = next((c for c in trace.counts if c.name == "rows"), None)
        if rows is None or rows.match is not True:
            return None
        if (rows.before, rows.removed, rows.after) != recorded.get(rule):
            return None
        table = next((t for t in trace.tables if t.name == REMOVED), None)
        if table is None or len(table.rows) != table.rows_total or "order_id" not in table.columns:
            return None
        if trace.withheld is not None and trace.withheld.rows.get(REMOVED, 0):
            return None
        i = table.columns.index("order_id")
        found = {str(row[i]).strip() for row in table.rows if row[i] is not None}
        for order in wanted:
            if order in found:
                held[order].append(rule.split("_")[0])
    return {order: tuple(rules) for order, rules in held.items() if rules}


def removed_words(rules: Sequence[str]) -> str:
    """The card's words for an order removed by `rules`: "... removed by R3 and R5".

    Basis: UI-21 (5); UI-13.
    """
    names = list(rules)
    listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return REMOVED_BY.format(rules=listed)


# ---------------------------------------------------------------------------------------------
# The path view: the steps in the order their files link them, and the calls under a step


def path_order(
    traces: Mapping[str, Trace | LinksAndCounts | None],
    steps: Sequence[str] = commands.STAGE1_STEPS,
    *,
    refused: Mapping[str, str] | None = None,
) -> TracePath:
    """Order `steps` by the `previous_step` and `next_step` of their files, and nothing else.

    `traces` holds the file of each step, or its links and counts, or None when there is no
    file; `refused` the reason for a file that `load_trace` refuses. The order of `steps`
    decides only which steps are shown and the order of what no link orders. A file stands on
    the main path only when the file of a step it names names it back, and no file of a step
    it names names another step in its place: `hash` names `r1` after it, but `r1` names
    `canonical` before it. Any other file is off the main path, `journey` with no links among
    them. So a branch whose neighbour's file is missing stays apart, and so does a step of the
    main path when the files of both its neighbours are missing, such as `r2` without `r1` and
    `r3`: the files alone cannot tell it from a branch. A step with no file, or a refused one,
    is placed only where a file of the main path names it, and reads "not run yet" or
    "refused"; when no file names what follows it, the segment ends there. No link is filled
    in.

    Basis: docs/redefense/PLAN.md Sections 3.4 to 3.6 (RD-6b); UI-19; Andre's review of
    pull request 91, points 1 and 2.
    """
    steps = tuple(steps)
    refused = dict(refused or {})
    shown = {s: t for s, t in traces.items() if s in steps and t is not None}

    def contradicted(step: str, trace: Trace) -> bool:
        before = shown.get(trace.previous_step or "")
        after = shown.get(trace.next_step or "")
        return (before is not None and before.next_step != step) or (
            after is not None and after.previous_step != step
        )

    def confirmed(step: str, trace: Trace) -> bool:
        before = shown.get(trace.previous_step or "")
        after = shown.get(trace.next_step or "")
        return (before is not None and before.next_step == step) or (
            after is not None and after.previous_step == step
        )

    linked = {s for s, t in shown.items() if confirmed(s, t) and not contradicted(s, t)}

    def allowed(step: str) -> bool:
        return step in steps and (step in linked or step not in shown)

    def after(step: str) -> str | None:
        if step in shown:
            return shown[step].next_step
        named = [s for s in linked if shown[s].previous_step == step]
        return named[0] if len(named) == 1 else None

    def before(step: str) -> str | None:
        if step in shown:
            return shown[step].previous_step
        named = [s for s in linked if shown[s].next_step == step]
        return named[0] if len(named) == 1 else None

    placed: set[str] = set()
    main: list[tuple[PathStep, ...]] = []
    beyond: str | None = None
    for start in steps:
        if start not in linked or start in placed:
            continue
        head, seen = start, {start}
        earlier = before(head)
        # a step placed already ends the walk back: the new segment starts after it, so it is
        # never empty, and no arrow joins it to the segment that holds that step
        while earlier is not None and allowed(earlier) and earlier not in seen | placed:
            head = earlier
            seen.add(head)
            earlier = before(head)
        segment: list[PathStep] = []
        current: str | None = head
        while current is not None and allowed(current) and current not in placed:
            placed.add(current)
            segment.append(PathStep(current, shown.get(current), refused.get(current)))
            current = after(current)
        last = segment[-1].trace
        if beyond is None and last is not None and last.next_step not in (None, *steps):
            beyond = last.next_step
        main.append(tuple(segment))
    apart = tuple(
        PathStep(s, shown.get(s), refused.get(s))
        for s in steps
        if s not in placed and (s in shown or s in refused)
    )
    not_run = tuple(s for s in steps if s not in placed and s not in shown and s not in refused)
    return TracePath(tuple(main), beyond, apart, not_run)


def links_and_counts(path: Path, cfg: DatasetConfig, run_id: str) -> LinksAndCounts:
    """The links and counts of one trace file for the path row. The file must be there.

    The file is read by `load_trace`, with every refusal of it, the first time and again
    whenever its stamp changes: its modified time, size, inode or inode change time, or the
    run, dataset or role it is read for. Otherwise the links and counts kept from the last read
    are returned, or the refusal kept from it is raised again. A file that could not be read
    is not kept, so the next draw tries it again.

    Basis: docs/redefense/PLAN.md Section 3.6 (RD-6b); UI-19; issue 93.
    """
    try:
        status = path.stat()
    except OSError as exc:  # its path is never shown
        raise TraceFileRefused(f"{path.name} cannot be read.") from exc
    stamp = _FileStamp(
        status.st_mtime_ns, status.st_size, status.st_ino, status.st_ctime_ns,
        run_id, cfg.dataset_id, cfg.role,
    )  # fmt: skip
    kept = _PATH_MEMORY.get(path)
    if kept is None or kept[0] != stamp:
        # The stamp is taken before the read, so a file written during the read has a newer
        # stamp on the next draw and is read again then.
        try:
            trace = load_trace(path, cfg, run_id)
        except TraceFileRefused as exc:
            if isinstance(exc.__cause__, OSError):  # not kept: tried again on the next draw
                raise
            kept = (stamp, exc.reason)
        else:
            links = LinksAndCounts(trace.step, trace.previous_step, trace.next_step, trace.counts)
            kept = (stamp, links)
        _PATH_MEMORY[path] = kept
    if isinstance(kept[1], str):
        raise TraceFileRefused(kept[1])
    return kept[1]


def trace_path(cfg: DatasetConfig, run_id: str, steps: Sequence[str] | None = None) -> TracePath:
    """The path view of run `run_id`: the links and counts of each file of `steps`, ordered.

    Without `steps`, the steps are the Stage 1 steps that apply to the dataset
    (`commands.applicable_stage1_steps`), then the Stage 2 steps the page draws
    (`stage2_steps`), by the policy of its main file (`dataset_policy`), so a step the trace
    refuses for the dataset is not listed. With no main file every Stage 1 step is listed, and
    no Stage 2 step. Each file is found by `step_file`: a Stage 2 file in the folder of the
    Stage 2 run it shows. A Stage 2 step with no run to show reads "not run yet". Each file is
    read through `links_and_counts`, so a file that has not changed since the last draw is not
    read again. A file that `load_trace` refuses gives no links, only its reason. A folder that
    cannot be read is refused with `FOLDER_UNREADABLE`.

    Basis: docs/redefense/PLAN.md Section 3.6 (RD-6b, RD-6c); UI-19; issues 93 and 94.
    """
    if steps is None:
        decided = dataset_policy(cfg)
        # with no main file there is no policy to go by, so every Stage 1 step is listed
        if decided is None:
            steps = commands.STAGE1_STEPS
        else:
            steps = (
                *commands.applicable_stage1_steps(cfg, decided),
                *stage2_steps(cfg, decided),
            )
    traces: dict[str, LinksAndCounts | None] = {}
    refused: dict[str, str] = {}
    for step in steps:
        traces[step] = None
        try:
            path, shown_run = step_file(cfg, run_id, step)
            there = path.is_file()
        except OSError as exc:  # its path is never shown
            raise TraceFileRefused(FOLDER_UNREADABLE) from exc
        except TraceFileRefused:  # no Stage 2 run to show yet: the index gives the reason
            continue
        if not there:
            continue
        try:
            traces[step] = links_and_counts(path, cfg, shown_run)
        except TraceFileRefused as exc:
            refused[step] = exc.reason
    return path_order(traces, steps, refused=refused)


def load_calls(cfg: DatasetConfig, run_id: str, name: str = CALLS_STEPS[0]) -> Trace | None:
    """The calls file of run `run_id`, or None when there is none.

    It is read by `load_trace`, with its refusals: it must belong to the newest succeeded run,
    as `trace calls-stage1` writes it (RD-9). It must also hold one table, `calls`, with the
    columns of `CALLS_COLUMNS`, a whole number from 0 as each depth and a name as each function;
    otherwise it is refused with `CALLS_SHAPE`.

    Basis: docs/redefense/PLAN.md Sections 3.4 and 3.5; UI-19.
    """
    path = trace_folder(cfg, run_id) / f"{name}.json"
    try:
        if not path.is_file():
            return None
    except OSError as exc:  # its path is never shown
        raise TraceFileRefused(FOLDER_UNREADABLE) from exc
    calls = load_trace(path, cfg, run_id)
    tables = calls.tables
    if len(tables) != 1 or tables[0].name != CALLS_TABLE or tables[0].columns != CALLS_COLUMNS:
        raise TraceFileRefused(f"{path.name} {CALLS_SHAPE}.")
    depth, function = CALLS_COLUMNS.index("depth"), CALLS_COLUMNS.index("function")
    for row in tables[0].rows:
        whole = isinstance(row[depth], int) and not isinstance(row[depth], bool)
        if not whole or row[depth] < 0 or not isinstance(row[function], str):
            raise TraceFileRefused(f"{path.name} {CALLS_SHAPE}.")
    return calls


def step_calls(calls: Table, functions: Sequence[str]) -> Table:
    """The calls of one step: each call of one of its `functions`, and the calls nested in it.

    A call is nested in the one before it of a smaller depth; the rows keep the file's order.
    The step's own file names its functions, so no step is known here.

    Basis: docs/redefense/PLAN.md Section 3.5 (RD-6b).
    """
    depth, function = calls.columns.index("depth"), calls.columns.index("function")
    kept: list[tuple] = []
    inside: int | None = None  # the depth of the step's call that the rows below are nested in
    for row in calls.rows:
        if inside is not None and row[depth] > inside:
            kept.append(row)
            continue
        inside = None
        if row[function] in functions:
            kept.append(row)
            inside = row[depth]
    return Table(calls.name, calls.columns, len(kept), tuple(kept))


def calls_frame(calls: Table) -> pd.DataFrame:
    """The calls as the page shows them: each cell as text, a missing one empty, and each
    function set in by one `CALL_INDENT` for each level of its depth. `from` is shown as the
    file writes it, "filtered in the pipeline" included.

    Basis: docs/redefense/PLAN.md Section 3.5 (RD-6b).
    """
    depth, function = calls.columns.index("depth"), calls.columns.index("function")
    shown = []
    for row in calls.rows:
        cells = ["" if cell is None else str(cell) for cell in row]
        cells[function] = CALL_INDENT * int(row[depth]) + cells[function]
        shown.append(cells)
    return pd.DataFrame(shown, columns=list(calls.columns))


def _path_row(path: TracePath) -> None:
    """The path view, display only: the main path with arrows, then the steps apart."""
    esc = html.escape
    parts = [f'<div class="cid-path-title">{esc(PATH_TITLE)}</div>']
    for segment in path.main:
        boxes = [_path_box(p) for p in segment]
        last = segment[-1].trace
        if path.beyond is not None and last is not None and last.next_step == path.beyond:
            boxes.append(f'<span class="cid-path-beyond">{esc(path.beyond)}</span>')
        arrow = '<span class="cid-path-arrow">→</span>'
        parts.append(f'<div class="cid-path-row">{arrow.join(boxes)}</div>')
    if path.apart:
        parts.append(f'<div class="cid-path-title">{esc(PATH_APART)}</div>')
        boxes = [_path_box(p, links=True) for p in path.apart]
        parts.append(f'<div class="cid-path-row">{"".join(boxes)}</div>')
    if path.not_run:
        parts.append(f'<div class="cid-path-title">{esc(PATH_NOT_RUN)}</div>')
        boxes = [_path_box(PathStep(s, None)) for s in path.not_run]
        parts.append(f'<div class="cid-path-row">{"".join(boxes)}</div>')
    st.markdown(f'<div class="cid-path">{"".join(parts)}</div>', unsafe_allow_html=True)


def _path_box(p: PathStep, *, links: bool = False) -> str:
    """One step of the path: its name and its first count as the file writes it."""
    esc = html.escape
    if p.trace is None:
        words = REFUSED if p.refused is not None else NOT_RUN
        return (
            f'<span class="cid-path-step cid-path-empty"><b>{esc(p.step)}</b> {esc(words)}</span>'
        )
    first = p.trace.counts[0] if p.trace.counts else None
    count = (
        f"{first.name} {first.before:,} in, {first.after:,} out"
        if first is not None
        else "no count"
    )
    text = f"<b>{esc(p.step)}</b> {esc(count)}"
    if links:
        before, after = p.trace.previous_step, p.trace.next_step
        named = [f"from {before}"] if before else []
        named += [f"to {after}"] if after else []
        linked = ", ".join(named) or "no links"
        text += f'<br><span class="cid-path-links">{esc(p.step)}: {esc(linked)}</span>'
    return f'<span class="cid-path-step">{text}</span>'


def _calls_section(cfg: DatasetConfig, run_id: str, opened: Trace | None) -> None:
    """Under the step opened: its calls from the calls file, with the file's notes.

    `opened` is the file `render_trace` drew, or None when it was refused. Nothing is shown for
    a seller dataset, whose page shows counts only (SD-127 point 8).
    """
    if cfg.role == LOCAL_ROLE:
        return
    _line(CALLS_TITLE, "cid-trace-table")
    try:
        calls = load_calls(cfg, run_id)
    except TraceFileRefused as exc:
        st.error(exc.reason)
        return
    if calls is None:
        _line(NO_CALLS)
        if cfg.role == "synthetic":  # `trace calls-stage1` records a synthetic run only
            st.code(_command(cfg, CALLS_STEPS[0]), language="bash")
        return
    for note in calls.notes:
        _line(note)
    if opened is None:
        return  # the step's own reason is shown above it
    mine = step_calls(calls.tables[0], opened.functions)
    if not mine.rows:
        _line(NO_STEP_CALLS)
        return
    st.table(calls_frame(mine), hide_index=True, border="horizontal")


# ---------------------------------------------------------------------------------------------
# The Data trace page


def data_trace_page(cfg: DatasetConfig) -> None:
    """The path of the newest succeeded run's steps, the index of its trace files, the one
    opened and, under it, its function calls.

    The path row is display only; a file opens from the index, set by the button before the
    page is drawn again, so a click draws the page once. The file opened is read once, and its
    calls are found from that same read. A file chosen for this run that is gone by the click
    reads "No trace file of this run", never the trace of another step. There is no button
    that writes a trace (UI-19): the files are those the viewer wrote after the run, or the
    terminal.

    After the Stage 1 files the index lists the Stage 2 steps of `stage2_steps`, each read
    from the folder of the Stage 2 run it shows (`step_file`). A Stage 2 step with no run to
    show, or no file, gets no button: the index shows why, and the trace command to run in the
    terminal, as text (UI-18). A Stage 2 step has no calls section. A seller dataset shows the
    tables of `LOCAL_TABLES` here, and counts only for every other step.

    Basis: UI-18; UI-19; SD-126 point 7; SD-127 point 8; docs/redefense/PLAN.md Section 3.6
    (RD-6b, RD-6c); issue 93; Andre's review of pull request 98, point 4.
    """
    try:
        run_id = newest_run_id(cfg)
    except DemoRefused as exc:
        st.error(exc.message)
        return
    if run_id is None:
        st.info(NO_RUN.format(dataset=cfg.dataset_id))
        return
    _line(RUN_LINE.format(run_id=run_id, dataset=cfg.dataset_id))
    try:
        files = trace_files(cfg, run_id)
    except TraceFileRefused as exc:
        st.error(exc.reason)
        return
    if not files:
        st.info(NO_FILES.format(run_id=run_id))
        st.code(_command(cfg, "<step>"), language="bash")
        return
    try:
        _path_row(trace_path(cfg, run_id))
    except TraceFileRefused as exc:
        st.error(exc.reason)
    names = [p.stem for p in files]
    # The Stage 2 steps the page draws, each from the folder of its own Stage 2 run. A step with
    # no run or no file gets no button: its reason and its command are shown as text instead.
    decided = dataset_policy(cfg)
    stage2 = () if decided is None else stage2_steps(cfg, decided)
    not_shown: dict[str, str] = {}
    for step in stage2:
        if step in names:  # a file in the Stage 1 run's folder, which `step_file` reads first
            continue
        try:
            there = step_file(cfg, run_id, step)[0].is_file()
        except OSError:  # its path is never shown
            not_shown[step] = FOLDER_UNREADABLE
            continue
        except TraceFileRefused as exc:
            not_shown[step] = exc.reason
            continue
        if there:
            names.append(step)
        else:
            not_shown[step] = NO_FILE
    current = st.session_state.get(OPEN_KEY)
    chosen_for_this_run = st.session_state.get(OPEN_RUN_KEY) == run_id
    # A file chosen for this run that is gone by the click stays chosen, so `render_trace`
    # refuses it with NO_FILE; a name kept from another run, or none, opens the first file.
    if current is None or (current not in names and not chosen_for_this_run):
        current = names[0]
    index, shown = st.columns([1, 5], gap="medium")
    with index:
        for name in names:
            kind = "primary" if name == current else "tertiary"
            st.button(
                name,
                key=f"trace_file_{name}",
                type=kind,
                on_click=_open_file,
                args=(name, run_id),
            )
        # Stage 2 runs in the terminal, so the page gives the command and no run button (UI-18).
        for step, reason in not_shown.items():
            _line(f"{step}: {reason}")
            _line(TERMINAL_LINE.format(command=_command(cfg, step)))
    with shown:
        try:
            path, shown_run = step_file(cfg, run_id, current)
        except OSError:  # its path is never shown
            st.error(FOLDER_UNREADABLE)
            return
        except TraceFileRefused as exc:
            st.error(exc.reason)
            return
        opened = render_trace(
            path, cfg, shown_run, key=f"page_{current}", links=True, seller_tables=True
        )
        # `trace calls-stage2` is cut for the redefense (RD-9), so a Stage 2 step has no calls.
        if current not in commands.STAGE2_STEPS:
            _calls_section(cfg, run_id, opened)


def _reason(exc: Exception) -> str:
    """The text shown when a trace is not written: a refusal's own message, else its type only.

    Basis: UI-5; 3.3.3.
    """
    if isinstance(exc, DemoRefused | ClvError):
        return exc.message
    return f"The trace stopped with {type(exc).__name__}; only the type of the error is shown."
