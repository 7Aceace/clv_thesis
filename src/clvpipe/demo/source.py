"""What the synthetic pages of the demo viewer read, and the one thing they write.

This module serves the synthetic pages and the CDNOW gate panel, and checks the demo's own
folders for every page. Reads, always through read-only connections: the `run` and `artifact`
rows of the synthetic main file, to find the newest Stage 1 run and the report it recorded; that
report's JSON file; and, in the CDNOW main file, the `gate_check` rows of the pass that
`stage2.gate.require_gate` accepts. The one customer-level read is the before-and-after sample
of UI-13 (`sample_rows`): five consecutive rows of the synthetic export that the newest run
read, through the Stage 1 reader and the column map's allowlist, and the `line_item` rows of
the same orders in the synthetic main file, each customer key cut to 12 characters. Every value
there is made up by the builder; no other dataset reaches it, and it never opens the sealed file.

Writes, only when the build button is pressed: the synthetic export of S1.2 into
`<CLV_DATA_DIR>/public/synthetic/raw/`, and one Stage 1 run of `synthetic`, which writes the
main file, the sealed file (through `stage1.splits`), the dataset key and the reports. The build
box takes no file.

The seller pages are in `local.py`, not here: "Seller results" reads a hashed extract of
customer rows (UI-10), and "Seller upload" takes a raw export of a local dataset on a custodian
laptop and runs Stage 1 on it (UI-11, UI-12). `demo_folders` and `claim_demo_folder` below keep
both kinds of page inside the marked demo folder.

Basis: FX-1 option b, conditions 5 and 8 as amended; UI-3 to UI-8; UI-10 to UI-13; 3.2.12;
3.3.3; T1.26; SD-88.
"""

from __future__ import annotations

import contextlib
import importlib.util
import json
import os
import random
import sqlite3
import sys
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from types import ModuleType

from clvpipe.core import config, db, hashing, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import GateRefused, StageFrozenError
from clvpipe.stage1 import formats, pipeline
from clvpipe.stage2 import gate

DATASET_ID = "synthetic"
GATE_ID = "cdnow"
ALLOWED = (DATASET_ID, GATE_ID)
ALLOWED_ROLES = {DATASET_ID: "synthetic", GATE_ID: "gate"}
DEFAULT_BUILD_SEED = 7
ALLOW_DIRTY_ENV = "CLV_DEMO_ALLOW_DIRTY"
DEMO_MARKER = ".clvpipe-demo"
BUILDER_PATH = ("tests", "synthetic", "shopee_like.py")
BUILDER_MODULE = "clvpipe_demo_shopee_like"
GATE_REFUSED_PREFIX = "CDNOW gate refused: "
GATE_COLUMNS = (
    "param",
    "published",
    "estimate",
    "difference",
    "tolerance",
    "tolerance_kind",
    "passed",
)
# The before-and-after sample of UI-13: how many export rows, which export columns, which
# `line_item` columns, and how much of the 64-character customer key is shown.
SAMPLE_SIZE = 5
HASH_PREFIX = 12
SAMPLE_RAW = (
    "Order ID",
    "Username (Buyer)",
    "Order Creation Date",
    "Order Status",
    "Quantity",
    "Deal Price",
)
SAMPLE_CLEAN = (
    "order_id",
    "line_no",
    "customer_key",
    "order_timestamp",
    "order_status",
    "quantity",
    "line_net_value",
)
AFTER_COLUMN = "After Stage 1"
IN_MAIN = "order kept: in the main file"
REMOVED = "order not in the main file: removed by R1 to R5"
# Stage 1 applies R1 to R5 to every row before it splits by date, so a row dated after the
# cutoff that is not in the main file is in the sealed file only if no rule removed it; the
# viewer never opens the sealed file to check (UI-7).
SEALED = "dated after the cutoff: in the sealed file unless removed by R1 to R5; not opened here"
# How many windows a sample tries before it keeps one dated after the cutoff (`before_cutoff`).
SAMPLE_TRIES = 4
# The name of each currency's minor unit, for the heading of `line_net_value` (3.2.1.3).
MINOR_UNITS = {"PHP": "centavos", "GBP": "pence", "PKR": "paisa"}


@dataclass(frozen=True)
class SampleColumns:
    """The export columns a sample shows, and which of them hold the order ID and its date."""

    raw: tuple[str, ...]
    order: str
    day: str
    sku: str | None = None  # when set, the after side shows the lines of the shown stock codes
    sheets: tuple[str, ...] | None = None  # when set, the sheets a window may come from
    before_cutoff: bool = False  # when set, a window with a row after the cutoff is picked again
    day_format: str | None = None  # the `strptime` format of a text date not written YYYY-MM-DD


SYNTHETIC_SAMPLE = SampleColumns(SAMPLE_RAW, "Order ID", "Order Creation Date")
# Reads `size` consecutive rows of one export file: (path, rel_path, cfg, columns, rng, size)
# gives (sheet name or None, the file row of the first one, the rows in `columns.raw` order).
Window = Callable[
    [Path, str, DatasetConfig, SampleColumns, random.Random, int],
    tuple[str | None, int, list[tuple[object, ...]]],
]


@dataclass(frozen=True)
class Sample:
    """Consecutive rows of the export the newest run read, and the same orders after Stage 1.

    `raw` holds the shown export columns as the file has them, plus `AFTER_COLUMN`, which says
    where each row's order is now. `clean` holds the `line_item` rows of those orders in the
    main file, the customer key cut to its first `HASH_PREFIX` characters: all of them, or the
    first ones when a limit is set; `clean_total` counts them all. `sheet` names the sheet of a
    workbook with more than one.
    """

    file: str
    first_row: int
    raw: list[dict[str, str]]
    clean: list[dict[str, str]]
    cutoff: str | None
    run_id: str
    clean_total: int = 0
    currency: str = ""
    sheet: str | None = None


class DemoRefused(Exception):
    """A refusal of the demo viewer; `message` is the text the screen shows."""

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


def dataset_config(dataset_id: str) -> DatasetConfig:
    """Return the config of `synthetic` or `cdnow`; refuse every other ID before loading it.

    `ato`, `joenel` and every other dataset are refused by name, so their configs are never
    read and the custodian guard is never reached.

    Basis: UI-3; CONTRIBUTING Section 1, rule 2; 3.3.3.
    """
    if dataset_id not in ALLOWED:
        raise DemoRefused(
            f"The demo viewer reads the synthetic and cdnow datasets only, not {dataset_id}."
        )
    cfg = config.load_dataset_config(dataset_id)
    if cfg.role != ALLOWED_ROLES[dataset_id]:
        raise DemoRefused(
            f"The config of {dataset_id} has role {cfg.role}, not {ALLOWED_ROLES[dataset_id]}."
        )
    return cfg


def _own_folder(variable: str, default_name: str) -> Path:
    raw = os.environ.get(variable)
    if not raw:
        raise DemoRefused(
            f"Set {variable} to the demo's own folder. The default ~/{default_name} is not used."
        )
    folder = Path(raw).expanduser().resolve()
    if folder == (Path.home() / default_name).resolve():
        raise DemoRefused(f"{variable} points at ~/{default_name}. Use the demo's own folder.")
    return folder


def demo_folders() -> tuple[Path, Path]:
    """Return the demo's data and secrets folders, or refuse.

    Both must be set, and neither may be the default `~/thesis-data` or `~/thesis-secrets`. The
    data folder must carry the `.clvpipe-demo` marker, or hold no `local/` folder, in which case
    it gets the marker. So the viewer never writes into a real data folder, under any name,
    where the recorded runs live; a seller upload (UI-11) writes into `local/` of the marked
    demo folder only.

    Basis: UI-4; UI-11; SD-118; REAL_DATA_PROTOCOL Section 1; 3.3.3.
    """
    data = _own_folder("CLV_DATA_DIR", "thesis-data")
    secrets = _own_folder("CLV_SECRETS_DIR", "thesis-secrets")
    paths.data_dir()  # exists and lies outside the repository
    paths.secrets_dir()
    claim_demo_folder(data)
    return data, secrets


def claim_demo_folder(folder: Path) -> None:
    """Accept a folder that carries the demo marker; refuse an unmarked one that holds `local/`.

    An unmarked folder without `local/` gets the marker. An unmarked folder with `local/` looks
    like a real data folder, whatever its name, so the viewer refuses it before an upload could
    write next to the recorded runs.

    Basis: UI-4; UI-11; SD-118.
    """
    marker = folder / DEMO_MARKER
    if marker.is_file():
        return
    if (folder / "local").exists():
        raise DemoRefused(
            f"This data folder holds local/ and has no {DEMO_MARKER} marker, like a real data"
            " folder. Use the demo's own folder."
        )
    marker.write_text("clvpipe demo data folder; never a real data folder\n")


def newest_report() -> dict[str, object] | None:
    """Return the Stage 1 report of the newest synthetic run, or None when there is no run.

    The newest Stage 1 run must have succeeded, and the JSON file on disk must be the one that
    run recorded, as `stage1 report` requires; otherwise the viewer refuses, so a failed run's
    numbers never show.

    Basis: 3.3.5; T1.26; SD-88; SD-113.
    """
    demo_folders()
    cfg = dataset_config(DATASET_ID)
    main = paths.main_path(cfg)
    if not main.is_file():
        return None
    with closing(db.connect(main, readonly=True)) as conn:
        newest = conn.execute(
            "SELECT run_id, status FROM run WHERE stage = 1 AND step = 'run'"
            " ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        if newest is None:
            return None
        run_id, status = newest
        if status != "succeeded":
            raise DemoRefused(
                f"The newest Stage 1 run of synthetic is {status}. Its report is not shown."
            )
        recorded = conn.execute(
            "SELECT rel_path, sha256 FROM artifact WHERE run_id = ? AND kind = 'report_json'",
            (run_id,),
        ).fetchone()
    path = None if recorded is None else paths.dataset_dir(cfg) / recorded[0]
    if path is None or not path.is_file() or hashing.sha256_file(path) != recorded[1]:
        raise DemoRefused("reports/stage1_run.json is not the report the newest run wrote.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("run", {}).get("run_id") != run_id:
        raise DemoRefused("The report names another run than the newest Stage 1 run.")
    return data


def gate_rows() -> tuple[str, list[dict[str, object]]] | None:
    """Return the run ID and `gate_check` rows of the gate pass `require_gate` accepts.

    None when the CDNOW main file does not exist. Otherwise `stage2.gate.require_gate` decides,
    read-only: the newest gate run must have passed, with no fallback to an older pass, and the
    fingerprint of the current code and data must match. When it refuses, the viewer refuses
    with its reason, so a stale pass never shows as current.

    Basis: UI-6; S2.1c decisions 1, 3, 11, 14 and 22; H-19; Table 3.12 (gate_check).
    """
    demo_folders()
    cfg = dataset_config(GATE_ID)
    main = paths.main_path(cfg)
    if not main.is_file():
        return None
    try:
        accepted = gate.require_gate()
    except GateRefused as exc:
        reason = exc.message.removeprefix(GATE_REFUSED_PREFIX)
        raise DemoRefused(f"No valid gate pass in this data folder: {reason}. No results.") from exc
    with closing(db.connect(main, readonly=True)) as conn:
        rows = conn.execute(
            f"SELECT {', '.join(GATE_COLUMNS)} FROM gate_check WHERE run_id = ? ORDER BY param",  # noqa: S608
            (accepted.run_id,),
        ).fetchall()
    return accepted.run_id, [dict(zip(GATE_COLUMNS, row, strict=True)) for row in rows]


def export_state() -> tuple[tuple[str, int, int], ...]:
    """The name, change time and size of each file of the synthetic export folder.

    Cheap to read, so the page can tell that a sample it kept is of the export as it is.

    Basis: UI-13; SD-113.
    """
    raw = paths.data_dir() / "public" / DATASET_ID / "raw"
    files = sorted(p for p in raw.glob("*") if p.is_file())
    return tuple((p.name, p.stat().st_mtime_ns, p.stat().st_size) for p in files)


def sample_rows(pick: int, size: int = SAMPLE_SIZE) -> Sample | None:
    """Return `size` consecutive export rows from a place chosen by `pick`, before and after.

    None when there is no Stage 1 run yet. Only after `newest_report` accepts the newest run
    (it succeeded and its report is the one it recorded, SD-113). `pick` seeds the choice of
    one export file the run recorded as a `source_file` artifact and of the first row, so the
    same `pick` shows the same rows; the file's bytes must still match the run's hash, or the
    viewer refuses, so the rows shown are the rows that run read. The file is read through
    `stage1.formats.read_export` with the column map, so only mapped columns are read and the
    planted personal columns of the builder never are (stage SPEC 4.3). Of those, the
    `SAMPLE_RAW` columns are shown as the file holds them.

    The after side is read from the main file, read-only: the `line_item` rows of the same
    order IDs, each customer key cut to its first `HASH_PREFIX` characters (SD-89, UI-10). An
    order that is not there was removed by R1 to R5, or, when it is dated after the reporting
    cutoff, went to the sealed file, which the viewer never opens (UI-7), so it says which.
    Nothing is computed from the rows (UI-5); the cleaning ledger keeps the counts.

    Basis: UI-5; UI-7; UI-13; 3.2.1.2; 3.3.5; SD-89; SD-113; stage SPEC 4.3.
    """
    report = newest_report()
    if report is None:
        return None
    run_id = str(report["run"]["run_id"])  # type: ignore[index]
    cfg = dataset_config(DATASET_ID)
    return sample_of_run(cfg, run_id, pick, SYNTHETIC_SAMPLE, read=mapped_window, size=size)


def sample_of_run(
    cfg: DatasetConfig,
    run_id: str,
    pick: int,
    columns: SampleColumns,
    *,
    read: Window,
    size: int = SAMPLE_SIZE,
    limit: int | None = None,
) -> Sample:
    """The before-and-after sample of `run_id`, a run the caller has already accepted.

    `pick` seeds the choice of one `source_file` the run recorded and, through `read`, of the
    rows; the file's bytes must still have the hash the run recorded. With
    `columns.before_cutoff`, a window holding a row dated after the reporting cutoff is replaced
    by another, up to `SAMPLE_TRIES` windows in all, so the rows shown are those the main file
    can hold. The after side is the `line_item` rows of the same order IDs in the main file,
    read-only, the first `limit` of them when a limit is given (`_clean_lines`).

    Basis: UI-5; UI-7; UI-13; UI-16; SD-89; SD-113; SD-12 (identifiers matched trimmed).
    """
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        sources = conn.execute(
            "SELECT rel_path, sha256 FROM artifact WHERE run_id = ? AND kind = 'source_file'"
            " ORDER BY rel_path",
            (run_id,),
        ).fetchall()
    if not sources:
        raise DemoRefused(f"The newest Stage 1 run of {cfg.dataset_id} recorded no export file.")
    rng = random.Random(pick)  # noqa: S311  # chooses rows to show, not a secret
    rel_path, sha256 = sources[rng.randrange(len(sources))]
    path = paths.data_dir() / rel_path
    if not path.is_file() or hashing.sha256_file(path) != sha256:
        raise DemoRefused(f"{rel_path} is not the export the newest Stage 1 run read.")
    cutoff = _cutoff(cfg)
    sheet, first_row, rows, days = pick_window(
        read, path, rel_path, cfg, columns, rng, size, cutoff
    )
    raw = [
        {name: _shown_cell(value) for name, value in zip(columns.raw, row, strict=True)}
        for row in rows
    ]
    # Stage 1 trims identifiers (SD-12), so a cell is matched trimmed and shown as written.
    order_ids = list(dict.fromkeys(line[columns.order].strip() for line in raw))
    skus = None
    if columns.sku is not None:
        skus = {(line[columns.order].strip(), line[columns.sku].strip()) for line in raw}
    clean, total, kept = _clean_lines(cfg, order_ids, limit, skus)
    for line, day in zip(raw, days, strict=True):
        if line[columns.order].strip() in kept:
            line[AFTER_COLUMN] = IN_MAIN
        elif cutoff is not None and day is not None and day > cutoff:
            line[AFTER_COLUMN] = SEALED
        else:
            line[AFTER_COLUMN] = REMOVED
    return Sample(
        file=rel_path,
        first_row=first_row,
        raw=raw,
        clean=clean,
        cutoff=cutoff,
        run_id=run_id,
        clean_total=total,
        currency=cfg.currency,
        sheet=sheet,
    )


def pick_window(
    read: Window,
    path: Path,
    rel_path: str,
    cfg: DatasetConfig,
    columns: SampleColumns,
    rng: random.Random,
    size: int,
    cutoff: str | None,
) -> tuple[str | None, int, list[tuple[object, ...]], list[str | None]]:
    """One window of rows through `read`, and the day of each row.

    With `columns.before_cutoff` and a cutoff, a window holding a row dated after the cutoff is
    replaced by the next one `rng` gives, up to `SAMPLE_TRIES` windows; the last is kept even
    when it holds such a row, and its labels then say so.

    Basis: UI-16; 3.2.5.
    """
    day_at = columns.raw.index(columns.day)
    tries = SAMPLE_TRIES if columns.before_cutoff and cutoff is not None else 1
    for _try in range(tries):
        sheet, first_row, rows = read(path, rel_path, cfg, columns, rng, size)
        days = [_day(row[day_at], columns.day_format) for row in rows]
        if cutoff is None or not any(day is not None and day > cutoff for day in days):
            break
    return sheet, first_row, rows, days


def mapped_window(
    path: Path,
    rel_path: str,
    cfg: DatasetConfig,
    columns: SampleColumns,
    rng: random.Random,
    size: int,
) -> tuple[str | None, int, list[tuple[object, ...]]]:
    """`size` consecutive rows of a small export, read whole through `stage1.formats`.

    Only the mapped columns are read, so the planted personal columns of the builder never are
    (stage SPEC 4.3). For the synthetic export, which is small.

    Basis: UI-13; stage SPEC 4.3.
    """
    column_map = config.load_column_map(str(cfg.column_map))
    tables = [t for t in formats.read_export(path, 0, cfg, column_map) if t.rows]
    if not tables:
        raise DemoRefused(f"{rel_path} holds no order rows.")
    table = tables[rng.randrange(len(tables))]
    missing = [name for name in columns.raw if name not in table.columns]
    if missing:
        raise DemoRefused(f"{rel_path} has no column {missing[0]}.")
    index = [table.columns.index(name) for name in columns.raw]
    start = rng.randrange(max(1, len(table.rows) - size + 1))
    rows = [tuple(row[i] for i in index) for row in table.rows[start : start + size]]
    return None, table.first_row + start, rows


def _clean_lines(
    cfg: DatasetConfig,
    order_ids: list[str],
    limit: int | None = None,
    skus: set[tuple[str, str]] | None = None,
) -> tuple[list[dict[str, str]], int, set[str]]:
    """The `line_item` rows of `order_ids` in the main file, the customer key cut.

    Returns the rows, how many lines these orders have in all and the order IDs found. With
    `skus`, only the lines of those (order ID, stock code) pairs are returned, with their
    `sku_id`, so a large order shows the lines of the rows shown; with `limit`, the first
    `limit` of them. Read-only; the sealed file is not opened (UI-7).

    Basis: UI-7; UI-13; UI-16; SD-89.
    """
    marks = ", ".join("?" for _ in order_ids)
    names = (*SAMPLE_CLEAN, "sku_id") if skus is not None else SAMPLE_CLEAN
    columns = ", ".join(names)
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        found = conn.execute(
            f"SELECT {columns} FROM line_item WHERE order_id IN ({marks})",  # noqa: S608
            order_ids,
        ).fetchall()
    position = {order_id: i for i, order_id in enumerate(order_ids)}
    found = sorted(found, key=lambda row: (position[row[0]], row[1]))
    kept = {str(row[0]) for row in found}
    shown = found
    if skus is not None:
        shown = [row for row in found if (str(row[0]), _shown_cell(row[-1])) in skus]
    clean = []
    for row in shown if limit is None else shown[:limit]:
        line = {name: _shown_cell(value) for name, value in zip(names, row, strict=True)}
        line["customer_key"] = line["customer_key"][:HASH_PREFIX]
        clean.append(line)
    return clean, len(found), kept


def _cutoff(cfg: DatasetConfig) -> str | None:
    """The last calibration day of the reporting split, or None when it is skipped.

    The main file keeps the rows up to it and the sealed file the rows after it (3.2.5).
    Read-only.

    Basis: UI-13; UI-16; 3.2.5.
    """
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        split = conn.execute(
            "SELECT calib_end FROM split WHERE split_id = 'reporting' AND skipped = 0"
        ).fetchone()
    return None if split is None else str(split[0])


def _shown_cell(value: object) -> str:
    """A cell as text, as the file or the main file holds it; an empty cell says so."""
    if value is None or value == "":
        return "(empty)"
    if isinstance(value, str) and not value.strip():
        return "(blank)"
    return str(value)


def _day(value: object, day_format: str | None = None) -> str | None:
    """The ISO day of an order-creation cell, or None when it has no readable day.

    A text cell is read with `day_format` when one is given, as a CSV export writes its dates
    (Pakistan: `%m/%d/%Y`, as its column map reads them); otherwise it must start YYYY-MM-DD.

    Basis: UI-16; 3.2.5.
    """
    if isinstance(value, datetime | date):
        return value.isoformat()[:10]
    text = str(value or "").strip()
    if day_format is not None:
        try:
            return datetime.strptime(text, day_format).date().isoformat()  # noqa: DTZ007
        except ValueError:
            return None
    return text[:10] if len(text) >= 10 and text[4] == "-" and text[7] == "-" else None


def _builder() -> ModuleType:
    """Load the S1.2 synthetic builder by its path under the repository root.

    `tests/` is not part of the installed package, and `streamlit run` does not put the
    repository root on `sys.path`, so the file is loaded by path, never as `import tests...`.

    Basis: UI-3; S1.2 (T1.08).
    """
    path = paths.repo_root().joinpath(*BUILDER_PATH)
    spec = importlib.util.spec_from_file_location(BUILDER_MODULE, path)
    if spec is None or spec.loader is None or not path.is_file():
        raise DemoRefused("The synthetic builder tests/synthetic/shopee_like.py is missing.")
    module = importlib.util.module_from_spec(spec)
    sys.modules[BUILDER_MODULE] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        del sys.modules[BUILDER_MODULE]
        raise
    return module


def refuse_frozen(cfg: DatasetConfig) -> None:
    """Refuse a build or an upload into a frozen folder, before the export is replaced.

    Stage 1 refuses a frozen dataset too, but only after the caller has written the export, so
    the export the recorded run read would be gone. A main file that exists is first opened
    once for writing, so that a leftover journal is rolled back, as Stage 1 does. It refuses
    when the file is then frozen, or still cannot be opened and read. A missing main file is
    not opened; an empty one, or one with no schema, does not refuse, because Stage 1 repairs
    or replaces it. A local dataset's caller has passed the custodian guard.

    Basis: UI-23 (11); UI-3; UI-11; UI-15; SD-128; 3.2.5.
    """
    main = paths.main_path(cfg)
    if not main.exists():
        return
    try:
        with contextlib.suppress(sqlite3.DatabaseError):  # the read below decides
            db.connect(main, readonly=False).close()
        with closing(db.connect(main, readonly=True)) as conn:
            frozen = db.has_freeze(conn)
    except sqlite3.DatabaseError as exc:
        raise DemoRefused(
            f"The main file of {cfg.dataset_id} cannot be opened and read, so its export is not"
            " replaced."
        ) from exc
    if frozen:
        raise StageFrozenError(cfg.dataset_id)


def frozen_with_run() -> bool:
    """Whether the synthetic folder is frozen and holds a run the viewer can show.

    Such a folder refuses a build, so its newest run can be opened only without one. Every
    error reads as no: the page then stays as it is, and the run page or the build says why.

    Basis: UI-5; UI-23 (11); 3.2.5.
    """
    try:
        main = paths.main_path(dataset_config(DATASET_ID))
        if not main.is_file():
            return False
        with closing(db.connect(main, readonly=True)) as conn:
            if not db.has_freeze(conn):
                return False
        return newest_report() is not None
    except Exception:  # noqa: BLE001
        return False


def build_and_run(
    seed: int = DEFAULT_BUILD_SEED, on_built: Callable[[], None] | None = None
) -> pipeline.RunOutcome:
    """Build the synthetic export from `seed`, then run Stage 1 of `synthetic` on it.

    `on_built`, when given, is called once the builder has written the export and before the
    run starts, so the Pipeline run page marks the build step done when it is.

    Before anything is written, the export folder may hold only the builder's own `FILES` (two
    workbooks and `fixtures/`); any other file, such as a seller export copied there by hand,
    refuses the build, because the synthetic role skips the custodian guard; and a frozen
    folder refuses (`refuse_frozen`). Two seeds are at
    work. `seed`, the "Builder seed" of step 1 (`DEFAULT_BUILD_SEED` unless changed there),
    decides only what the builder writes; no `run` row records it, because the run row is
    written by `core.registry`, which the demo does not change. The run itself uses the
    config's seed, as `stage1 run` does, and its row records that one. A dirty working tree
    refuses unless `CLV_DEMO_ALLOW_DIRTY=1`, and the run row then records the tree as dirty.

    Basis: UI-3; UI-8; S1.2 (T1.08); 3.2.11; 3.3.3; SD-109.
    """
    demo_folders()
    cfg = dataset_config(DATASET_ID)
    builder = _builder()
    own = set(builder.FILES)
    raw = paths.data_dir() / "public" / DATASET_ID / "raw"
    if raw.is_dir():
        foreign = sorted(
            p.relative_to(raw).as_posix()
            for p in raw.rglob("*")
            if not p.is_dir() and p.relative_to(raw).as_posix() not in own
        )
        if foreign:
            raise DemoRefused(
                f"The synthetic export folder holds {len(foreign)} file(s) the builder did not"
                " write. Empty public/synthetic/raw/ and build again."
            )
    refuse_frozen(cfg)
    builder.build(seed, raw)
    if on_built is not None:
        on_built()
    allow_dirty = os.environ.get(ALLOW_DIRTY_ENV) == "1"
    return pipeline.run(cfg, seed=cfg.seed, allow_dirty=allow_dirty)
