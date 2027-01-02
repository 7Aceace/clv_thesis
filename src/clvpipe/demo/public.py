"""Public datasets in the demo viewer: an upload of the published file of a public dataset.

Upload (UI-15). The "Upload a dataset" page takes the published file of Online Retail II
(`online_retail_ii`, role benchmark) or of Pakistan's Largest E-Commerce Dataset (`pakistan`,
role comparison) on any member's laptop. Neither is seller data, so no custodian guard applies:
`core.guard.ensure_custodian` guards role local only, and both loaders call it all the same.

Each config pins one file and its SHA-256 (`config/datasets/<id>.yaml`), and Stage 1 refuses any
other bytes. So `ingest_public` takes exactly one file, under the config's file name and with
the pinned hash, and refuses anything else before writing. Only then does it write the file to
`public/<id>/raw/` of the demo folder, replacing an earlier upload, and run Stage 1 there
(`stage1.pipeline.run`). The copy in `~/thesis-data` and its recorded runs are never opened.

View (`public_view`). The page shows what an upload of a seller dataset shows (UI-11): the run's
report and one row per calibration customer by the first 12 characters of the keyed hash, read
from the demo folder's main file through a read-only connection. The sealed file is never opened
(UI-7), so nothing from the holdout reaches the screen. These runs are demo runs, never cited
(UI-8); the recorded runs of both datasets are made on `backend-lock` in the real data folder.

Sample (`sample_rows`, UI-16). After a run, five consecutive rows of the uploaded file and the
`line_item` rows of the same invoices and stock codes, as the synthetic card of UI-13 shows them.
The file is streamed up to the chosen rows only (`streamed_window`), since reading the whole
Online Retail II workbook takes about 46 seconds; the Pakistan CSV is streamed the same way.

Basis: UI-15; UI-16; UI-7; UI-8; UI-11 (the view); SD-117 (12-character prefixes); 3.2.1.3; 3.3.3;
T1.26; Rule S.
"""

from __future__ import annotations

import csv
import hashlib
import os
import random
from collections.abc import Callable, Iterator
from contextlib import closing
from pathlib import Path

import openpyxl

from clvpipe.core import config, db, paths
from clvpipe.core.config import DatasetConfig, FileSpec
from clvpipe.demo import local, source
from clvpipe.demo.source import DemoRefused
from clvpipe.stage1 import pipeline

PUBLIC_DATASETS = ("online_retail_ii", "pakistan")
PUBLIC_ROLES = frozenset({"benchmark", "comparison"})
HASH_SHOWN = 12
# Public datasets the page does not offer yet, with the reason it shows. Empty since
# 14 December 2026: Pakistan waited here for SD-86 (15 rows with an empty status cell), which
# pull request 55 implemented, so Stage 1 now runs the published file. A dataset that Stage 1
# cannot run goes back in here with its reason, so an upload never ends in a known refusal.
WAITING: dict[str, str] = {}


# The before-and-after rows of an upload (UI-16): which columns of the published file are shown,
# as the file holds them, and which hold the order ID and its date. Customer ID is a number the
# UCI file publishes, not a name; so is Pakistan's, a running number. Pakistan's file is a CSV
# with month/day/year dates (its column map reads them with the same format), and `status` is
# shown so a cancelled line explains its "removed".
PUBLIC_SAMPLES = {
    "pakistan": source.SampleColumns(
        raw=("increment_id", "Customer ID", "created_at", "status", "sku", "qty_ordered", "price"),
        order="increment_id",
        day="created_at",
        sku="sku",
        before_cutoff=True,
        day_format="%m/%d/%Y",
    ),
    "online_retail_ii": source.SampleColumns(
        raw=("Invoice", "Customer ID", "InvoiceDate", "StockCode", "Quantity", "Price"),
        order="Invoice",
        day="InvoiceDate",
        sku="StockCode",
        # The main file holds 1 December 2009 to 30 November 2010 (the reporting split), all in
        # this sheet; every row of "Year 2010-2011" is dated after the cutoff.
        sheets=("Year 2009-2010",),
        before_cutoff=True,
    ),
}
# The most `line_item` rows the after side shows. The lines are those of the invoice and stock
# code of a shown row, so there are at most a few; the limit is a guard.
SAMPLE_LIMIT = 20


def offered() -> tuple[str, ...]:
    """The public datasets the upload page offers: those Stage 1 can run now (UI-15)."""
    return tuple(d for d in PUBLIC_DATASETS if d not in WAITING)


def dataset_config(dataset_id: str, config_dir: Path | None = None) -> DatasetConfig:
    """Return the config of a public dataset the page takes; refuse every other ID first.

    Basis: UI-15; UI-3.
    """
    if dataset_id not in PUBLIC_DATASETS:
        raise DemoRefused(
            f"Public uploads are for {', '.join(PUBLIC_DATASETS)} only, not {dataset_id}."
        )
    cfg = config.load_dataset_config(dataset_id, config_dir)
    if cfg.role not in PUBLIC_ROLES:
        raise DemoRefused(f"The config of {dataset_id} has role {cfg.role}, not a public role.")
    return cfg


def pinned_file(cfg: DatasetConfig) -> FileSpec:
    """The one file the config names, with its pinned SHA-256, under `public/<id>/`.

    Basis: UI-15; Section 4.1 (FileSpec); 3.2.11.
    """
    if len(cfg.files) != 1:
        raise DemoRefused(f"The config of {cfg.dataset_id} does not name one file.")
    spec = cfg.files[0]
    if spec.path.endswith("/") or spec.sha256 is None:
        raise DemoRefused(f"The config of {cfg.dataset_id} does not pin one file by its hash.")
    if not spec.path.startswith(f"public/{cfg.dataset_id}/"):
        raise DemoRefused(f"The file of {cfg.dataset_id} is not under public/{cfg.dataset_id}/.")
    return spec


def expected_name(dataset_id: str) -> str:
    """The file name the config gives the published file, for the page's text."""
    return Path(pinned_file(dataset_config(dataset_id)).path).name


def ingest_public(
    dataset_id: str,
    files: list[tuple[str, bytes]],
    *,
    config_dir: Path | None = None,
    on_written: Callable[[], None] | None = None,
) -> pipeline.RunOutcome:
    """Write the uploaded published file of a public dataset into the demo folder; run Stage 1.

    `on_written`, when given, is called once the file is written and before the run starts.

    In order, before anything is written: the demo folders (UI-4); the dataset must be one of
    `PUBLIC_DATASETS` with a public role; exactly one file; its name must be the config's; its
    bytes must have the pinned SHA-256; the folder must not be frozen (UI-23 (11)). A refusal of
    the file names the expected one and the first 12 characters of both hashes. Then the file is
    written whole and renamed into place, and `stage1.pipeline.run` loads it and writes the main
    file, the sealed file and the report in the demo folder. Only `stage1.splits` writes the
    sealed file, and the viewer never opens it.

    Basis: UI-15; UI-4; UI-7; UI-8; 3.2.11; 3.3.3.
    """
    source.demo_folders()
    cfg = dataset_config(dataset_id, config_dir)
    spec = pinned_file(cfg)
    expected = Path(spec.path).name
    if len(files) != 1:
        raise DemoRefused(f"Upload exactly one file: {expected}, as published.")
    given, data = files[0]
    name = Path(given.replace("\\", "/")).name
    if name != expected:
        raise DemoRefused(f"The file must be {expected}, as published, not {name}.")
    digest = hashlib.sha256(data).hexdigest()
    if digest != spec.sha256:
        raise DemoRefused(
            f"This is not the published {expected}: its SHA-256 starts {digest[:HASH_SHOWN]},"
            f" the config pins {spec.sha256[:HASH_SHOWN]}."
        )
    source.refuse_frozen(cfg)
    target = paths.data_dir() / spec.path
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(f".{target.name}.partial")
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)
    with os.fdopen(descriptor, "wb") as handle:
        handle.write(data)
    partial.replace(target)
    if on_written is not None:
        on_written()
    allow_dirty = os.environ.get(source.ALLOW_DIRTY_ENV) == "1"
    return pipeline.run(cfg, seed=cfg.seed, allow_dirty=allow_dirty, config_dir=config_dir)


def public_view(dataset_id: str, *, config_dir: Path | None = None) -> dict[str, object]:
    """Return the report and the prefixed customers of the newest upload run, in extract shape.

    The newest Stage 1 run must have succeeded and its report must be the one it recorded
    (SD-113). The main file of the demo folder is opened read-only and the sealed file never.

    Basis: UI-15; UI-11; SD-117; SD-113; T1.26; Rule S.
    """
    source.demo_folders()
    cfg = dataset_config(dataset_id, config_dir)
    main = paths.main_path(cfg)
    if not main.is_file():
        raise DemoRefused(f"No upload of {dataset_id} in this demo folder yet.")
    with closing(db.connect(main, readonly=True)) as conn:
        run_id = local.newest_run(conn)
        report = local.recorded_report(conn, cfg, run_id)
        customers, _keys = local.calib_customers(conn)
    view = {
        "format": local.FORMAT,
        "dataset_id": cfg.dataset_id,
        "role": cfg.role,
        "currency": cfg.currency,
        "run_id": run_id,
        "created_at": db.utc_now(),
        "report": report,
        "customers": customers,
    }
    return local.check_view(view, f"{cfg.dataset_id}.json", roles=PUBLIC_ROLES)


def sample_rows(
    dataset_id: str,
    pick: int,
    *,
    size: int = source.SAMPLE_SIZE,
    config_dir: Path | None = None,
) -> source.Sample | None:
    """The before-and-after rows of the newest upload run of a public dataset (UI-16).

    None for a public dataset with no sample columns. Otherwise the newest Stage 1 run in the
    demo folder must have succeeded and its report must be the one it recorded, as for
    `public_view`. Then `source.sample_of_run` checks the uploaded file against the run's hash,
    reads `size` consecutive rows of it at a place chosen by `pick` (`streamed_window`) and the
    `line_item` rows of the same invoices and stock codes in the main file, read-only, since one
    invoice can have hundreds of lines; at most `SAMPLE_LIMIT`. The sealed file is not opened.

    Basis: UI-16; UI-13; UI-15; UI-7; SD-113.
    """
    columns = PUBLIC_SAMPLES.get(dataset_id)
    if columns is None:
        return None
    source.demo_folders()
    cfg = dataset_config(dataset_id, config_dir)
    main = paths.main_path(cfg)
    if not main.is_file():
        raise DemoRefused(f"No upload of {dataset_id} in this demo folder yet.")
    with closing(db.connect(main, readonly=True)) as conn:
        run_id = local.newest_run(conn)
        local.recorded_report(conn, cfg, run_id)
    return source.sample_of_run(
        cfg, run_id, pick, columns, read=streamed_window, size=size, limit=SAMPLE_LIMIT
    )


def streamed_window(
    path: Path,
    rel_path: str,
    cfg: DatasetConfig,
    columns: source.SampleColumns,
    rng: random.Random,
    size: int,
) -> tuple[str | None, int, list[tuple[object, ...]]]:
    """`size` consecutive rows of a large published file, read up to those rows only.

    A CSV file goes to `_csv_window`. Reading the whole Online Retail II workbook takes about
    46 seconds and 500 MB, so the sheet is streamed (`openpyxl`, read-only) from its header to
    the chosen rows, and only the shown columns of those rows are kept. The sheet is one of
    `columns.sheets` when given, which must be listed in the config, or else one of those the
    config lists; row 1 is its header, as in the published file.

    Basis: UI-16; Table 3.3 (Accepted Formats).
    """
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _csv_window(path, rel_path, columns, rng, size)
    if suffix != ".xlsx":
        raise DemoRefused(f"Rows of {rel_path} are shown for a workbook or a CSV file only.")
    spec = pinned_file(cfg)
    book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    try:
        names = list(columns.sheets or spec.sheets or book.sheetnames[:1])
        name = names[rng.randrange(len(names))]
        if spec.sheets and name not in spec.sheets:
            raise DemoRefused(f"The config of {cfg.dataset_id} does not list sheet {name}.")
        if name not in book.sheetnames:
            raise DemoRefused(f"{rel_path} has no sheet {name}.")
        sheet = book[name]
        header = next(sheet.iter_rows(min_row=1, max_row=1, values_only=True), ())
        found = ["" if cell is None else str(cell).strip() for cell in header]
        missing = [column for column in columns.raw if column not in found]
        if missing:
            raise DemoRefused(f"{rel_path}, sheet {name}, has no column {missing[0]}.")
        index = [found.index(column) for column in columns.raw]
        last = sheet.max_row or 0
        if last < 2:
            raise DemoRefused(f"{rel_path}, sheet {name}, holds no order rows.")
        start = 2 + rng.randrange(max(1, last - size))
        rows = [
            tuple(row[i] if i < len(row) else None for i in index)
            for row in sheet.iter_rows(min_row=start, max_row=start + size - 1, values_only=True)
        ]
    finally:
        book.close()
    return name, start, rows


def _csv_window(
    path: Path,
    rel_path: str,
    columns: source.SampleColumns,
    rng: random.Random,
    size: int,
) -> tuple[str | None, int, list[tuple[object, ...]]]:
    """`size` consecutive records of a published CSV file, the header being record 1.

    The file is read twice as a stream, never whole: first to find the records that hold a
    value, then to keep the shown columns of the chosen ones. The published Pakistan file
    ends in about 464,000 records of commas only, which Stage 1 skips as blank rows; a window
    is chosen among the records with a value, so it never lands there. Its bytes are those the
    config pins (the caller checks the run's hash), so the delimiter is a comma and the text is
    UTF-8, as Stage 1 found them. Cells are shown as the file writes them.

    Basis: UI-16; Table 3.3 (Accepted Formats).
    """

    def records() -> Iterator[list[str]]:
        with path.open(encoding="utf-8-sig", newline="") as handle:
            yield from csv.reader(handle)

    stream = records()
    header = [cell.strip() for cell in next(stream, [])]
    missing = [column for column in columns.raw if column not in header]
    if missing:
        raise DemoRefused(f"{rel_path} has no column {missing[0]}.")
    index = [header.index(column) for column in columns.raw]
    filled = [n for n, row in enumerate(stream, start=2) if any(cell.strip() for cell in row)]
    if not filled:
        raise DemoRefused(f"{rel_path} holds no order rows.")
    first = rng.randrange(max(1, len(filled) - size + 1))
    wanted = set(filled[first : first + size])
    rows = []
    for n, row in enumerate(records(), start=1):
        if n in wanted:
            rows.append(tuple(row[i] if i < len(row) else None for i in index))
            if len(rows) == len(wanted):
                break
    return None, filled[first], rows
