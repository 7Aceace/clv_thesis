"""The Stage 1 report: aggregate-only JSON and Markdown per dataset, and the cross-dataset check.

`build_report` reads the main file with aggregate SQL only (COUNT, MIN, MAX and the stored
ledger and split rows) and returns one plain dictionary: the dataset row, the run, the raw rows,
the cleaning ledger, the counts of line items, orders, occasions and customers, and the splits.
No query returns a customer key, so no customer-level row can reach a report. Hashes appear as
12-character prefixes, so no report holds a 64-hex string. `write_report` writes the JSON and
Markdown files to the dataset's reports folder and records both as artifacts of the run. Every
text passes through `core.logs.redact` before it is written. `crosscheck` opens each dataset's
main file read-only and checks that it holds exactly one dataset row.
"""

from __future__ import annotations

import json
import logging
import re
import sqlite3
from collections.abc import Iterable, Mapping
from pathlib import Path

from clvpipe.core import db, guard, hashing, paths, registry
from clvpipe.core.config import NAME_PATTERN, DatasetConfig
from clvpipe.core.errors import IntegrityFailure
from clvpipe.core.logs import redact

__all__ = [
    "HASH_PREFIX",
    "REPORT_JSON",
    "REPORT_MD",
    "build_report",
    "crosscheck",
    "to_json",
    "to_markdown",
    "write_report",
]

log = logging.getLogger(__name__)

REPORT_JSON = "stage1_run.json"
REPORT_MD = "stage1_run.md"
HASH_PREFIX = 12
SHARE_DECIMALS = 4
LABEL_MAX = 200
SPLIT_ORDER = ("selection", "reporting", "adversarial", "gate")
# Stage 1 data tables whose rows carry the run that built them; one file holds one build.
# The cleaning ledger is not one of them: a rerun keeps the ledger rows of earlier runs, and
# `_ledger` reads only the rows of the report's build (SD-8, SD-95).
BUILD_TABLES = (
    "order_header",
    "line_item",
    "orders",
    "split",
    "customer_calib",
    "customer_full",
    "holdout_actual",
)
_SPLIT_COLUMNS = (
    "split_id",
    "tier",
    "calib_start",
    "calib_end",
    "holdout_start",
    "holdout_end",
    "calib_months",
    "holdout_months",
    "peak_window",
    "peak_window_basis",
    "skipped",
    "skipped_reason",
    "n_customers_calib",
    "n_new_in_holdout",
    "share_x0",
    "sealed_sha256",
)


def _prefix(digest: str | None) -> str | None:
    """Return the first 12 characters of a hash, so no report holds a 64-hex string.

    Basis: T1.26; SD-15; SD-89.
    """
    return None if digest is None else digest[:HASH_PREFIX]


def _share(value: float | None) -> str | None:
    """Return a share as a decimal string with four places, so the JSON stays readable.

    `canonical_json` writes floats in hexadecimal form for exact bytes; a fixed decimal string
    keeps the bytes deterministic and the value readable.

    Basis: Section 4.9 (share_x0); 3.2.11; SD-91.
    """
    return None if value is None else f"{value:.{SHARE_DECIMALS}f}"


def _check_extras(extras: Mapping[str, object] | None) -> dict[str, object]:
    """Return the loader's extra values, or refuse anything but counts and labels.

    A key is a lower-case name. A value is a count (an integer of 0 or more, not a boolean), a
    label of at most 200 characters, or a mapping of labels to counts, such as the status counts
    of a field report. Floats, lists and deeper mappings are refused, so no customer-level
    value can pass through.

    Basis: Section 3.3.5; Table 3.13; SD-80; SD-90.
    """
    checked: dict[str, object] = {}
    for key, value in (extras or {}).items():
        if not isinstance(key, str) or not re.fullmatch(NAME_PATTERN, key):
            raise ValueError(f"extras.{key}: a key must match {NAME_PATTERN}")
        if _is_count(value) or _is_label(value):
            checked[key] = value
        elif isinstance(value, Mapping) and all(
            _is_label(label) and _is_count(count) for label, count in value.items()
        ):
            checked[key] = {label: value[label] for label in sorted(value)}
        else:
            raise ValueError(
                f"extras.{key}: must be a count, a label of at most {LABEL_MAX} characters,"
                " or a mapping of labels to counts"
            )
    return checked


def _is_count(value: object) -> bool:
    """A count is an integer of 0 or more; a boolean is not a count.

    Basis: SD-90.
    """
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_label(value: object) -> bool:
    """A label is text of at most 200 characters.

    Basis: SD-90.
    """
    return isinstance(value, str) and len(value) <= LABEL_MAX


def _build_run(conn: sqlite3.Connection, cfg: DatasetConfig) -> str | None:
    """Return the one run that built the file's Stage 1 data tables, or None when they are empty.

    Rows of two runs in one file would make every count mix two builds, so they are refused.
    The cleaning ledger is left out: it keeps the rows of earlier runs (SD-8).

    Basis: Table 3.12; 3.2.11; SD-8; SD-95.
    """
    # The table names are the fixed BUILD_TABLES, never input.
    union = " UNION ".join(f"SELECT run_id FROM {table}" for table in BUILD_TABLES)  # noqa: S608
    runs = [row[0] for row in conn.execute(union)]
    if len(runs) > 1:
        raise IntegrityFailure(
            "report_one_build",
            f"the main file of {cfg.dataset_id} holds rows of {len(runs)} Stage 1 runs",
        )
    return runs[0] if runs else None


def _dataset(conn: sqlite3.Connection, cfg: DatasetConfig) -> dict[str, object]:
    """Return the dataset row; a local dataset's source is withheld.

    A seller's name may appear in the source text, and Section 3.3.4 leaves naming a seller to
    the seller's preference, so a report on a local dataset names it by its ID only.

    Basis: Table 3.12 (dataset); Section 3.2.5; Section 3.3.4; SD-37; SD-92.
    """
    row = conn.execute(
        "SELECT dataset_id, role, loader, source, currency, timezone, coverage_basis,"
        " coverage_start, coverage_end, first_complete_month, last_complete_month,"
        " n_complete_months, tier, features_disabled FROM dataset"
    ).fetchall()
    if len(row) != 1 or row[0][0] != cfg.dataset_id:
        found = ", ".join(str(r[0]) for r in row) or "no dataset row"
        raise IntegrityFailure("dataset_identity", f"file holds {found}, expected {cfg.dataset_id}")
    (dataset_id, role, loader, source, currency, timezone, basis, start, end, first, last, n,
     tier, disabled) = row[0]  # fmt: skip
    return {
        "dataset_id": dataset_id,
        "role": role,
        "loader": loader,
        "source": None if role == "local" else source,
        "currency": currency,
        "timezone": timezone,
        "coverage_basis": basis,
        "coverage_start": start,
        "coverage_end": end,
        "first_complete_month": first,
        "last_complete_month": last,
        "L": n,
        "tier": tier,
        "features_disabled": json.loads(disabled),
    }


def _run(conn: sqlite3.Connection, run_id: str) -> dict[str, object]:
    """Return the run the report belongs to, its configuration hash as a prefix.

    Basis: 3.2.11; Table 3.12 (run); SD-89.
    """
    row = conn.execute(
        "SELECT run_id, stage, step, increment, git_commit, git_dirty, config_sha256, seed"
        " FROM run WHERE run_id = ?",
        (run_id,),
    ).fetchone()
    if row is None:
        raise IntegrityFailure("report_run", f"the main file has no run {run_id}")
    rid, stage, step, increment, commit, dirty, config_sha, seed = row
    return {
        "run_id": rid,
        "stage": stage,
        "step": step,
        "increment": increment,
        "git_commit": commit,
        "git_dirty": bool(dirty),
        "config_sha256_prefix": _prefix(config_sha),
        "seed": seed,
    }


def _ledger(conn: sqlite3.Connection, build: str | None) -> list[dict[str, object]]:
    """Return the cleaning ledger of the build, in rule order.

    Basis: Section 3.2.3; Table 3.1; T1.15; SD-70.
    """
    rows = conn.execute(
        "SELECT rule, seq, rows_in, rows_removed, rows_out FROM cleaning_ledger"
        " WHERE run_id = ? ORDER BY seq",
        (build,),
    )
    keys = ("rule", "seq", "rows_in", "rows_removed", "rows_out")
    return [dict(zip(keys, row, strict=True)) for row in rows]


def _counts(conn: sqlite3.Connection) -> dict[str, object]:
    """Return the counts of line items, orders, occasions and customers, and the occasion range.

    Customers are counted over the occasions of the main file, which Rule S keeps on or before
    the reporting cutoff.

    Basis: Table 3.1; Section 3.2.5; Table 3.12; D1.5.
    """
    line_items = conn.execute("SELECT COUNT(*) FROM line_item").fetchone()[0]
    orders = conn.execute("SELECT COUNT(*) FROM order_header").fetchone()[0]
    occasions, customers, first, last = conn.execute(
        "SELECT COUNT(*), COUNT(DISTINCT customer_key), MIN(occasion_date), MAX(occasion_date)"
        " FROM orders"
    ).fetchone()
    return {
        "line_items": line_items,
        "orders": orders,
        "occasions": occasions,
        "customers": customers,
        "first_occasion": first,
        "last_occasion": last,
    }


def _splits(conn: sqlite3.Connection) -> list[dict[str, object]]:
    """Return every split row in the order selection, reporting, adversarial, gate.

    `share_x0` is a four-place decimal string and the sealed file's hash a 12-character prefix.

    Basis: Section 3.2.5; Table 3.7; Table 3.12 (split); T1.21; T1.22; SD-89; SD-91.
    """
    order = " ".join(f"WHEN '{name}' THEN {i}" for i, name in enumerate(SPLIT_ORDER))
    rows = conn.execute(
        f"SELECT {', '.join(_SPLIT_COLUMNS)} FROM split ORDER BY CASE split_id {order} END"  # noqa: S608
    )
    out = []
    for row in rows:
        split = dict(zip(_SPLIT_COLUMNS, row, strict=True))
        split["skipped"] = bool(split["skipped"])
        split["share_x0"] = _share(split["share_x0"])
        split["sealed_sha256_prefix"] = _prefix(split.pop("sealed_sha256"))
        out.append(split)
    return out


def build_report(
    conn: sqlite3.Connection,
    cfg: DatasetConfig,
    *,
    run_id: str,
    extras: Mapping[str, object] | None = None,
) -> dict[str, object]:
    """Return the Stage 1 report of the main file as one plain dictionary.

    The ledger is the build's, or `run_id`'s when R1 to R4 left no data rows; ledger rows of
    earlier runs are not shown. The raw rows are the rows R1 receives, the first `rows_in` of
    that ledger. `extras` carries
    the counts and labels that only the loader knows, such as the non-product lines of Online
    Retail II or the status counts of the field report; anything else is refused.

    Basis: Section 3.2.3; Section 3.2.5; Section 3.3.5; Tables 3.1, 3.7, 3.12 and 3.13; T1.26;
    SD-8; SD-80; SD-88 to SD-95.
    """
    checked = _check_extras(extras)
    dataset = _dataset(conn, cfg)
    run = _run(conn, run_id)
    build = _build_run(conn, cfg)
    # A build whose rows R1 to R4 all removed has no data rows; its ledger is the run's own.
    ledger = _ledger(conn, build or run_id)
    return {
        "dataset": dataset,
        "run": run,
        "raw_rows": ledger[0]["rows_in"] if ledger else None,
        "cleaning_ledger": ledger,
        "counts": _counts(conn),
        "splits": _splits(conn),
        "extras": checked,
    }


def to_json(data: Mapping[str, object]) -> bytes:
    """Return the report as canonical JSON text, passed through the redactor, with a newline.

    Basis: 3.2.11; 3.3.1; SD-63; SD-88; H-15.
    """
    text = hashing.canonical_json(data).decode("utf-8")
    return (redact(text) + "\n").encode("utf-8")


def _cell(value: object) -> str:
    """Return a Markdown table cell: `n/a` for no value, yes or no for a flag, `|` replaced.

    Basis: SD-88.
    """
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value).replace("|", "/")


def _table(header: tuple[str, ...], rows: Iterable[Iterable[object]]) -> list[str]:
    """Return the lines of one Markdown table.

    Basis: SD-88.
    """
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(_cell(v) for v in row) + " |" for row in rows]
    return lines


_SPLIT_HEADER = (
    "Split",
    "Tier",
    "Calibration",
    "Holdout",
    "Months",
    "Peak window",
    "Customers in calibration",
    "New in holdout",
    "share_x0",
    "Sealed SHA-256",
)


def _split_row(split: Mapping[str, object]) -> list[object]:
    """One Markdown row per split; a skipped split gives its reason and empty cells.

    Basis: Section 3.2.5; Table 3.7.
    """
    if split["skipped"]:
        reason = f"skipped: {split['skipped_reason']}"
        return [split["split_id"], split["tier"], reason] + [""] * (len(_SPLIT_HEADER) - 3)
    return [
        split["split_id"],
        split["tier"],
        f"{split['calib_start']} to {split['calib_end']}",
        f"{_cell(split['holdout_start'])} to {_cell(split['holdout_end'])}",
        f"{_cell(split['calib_months'])} + {_cell(split['holdout_months'])}",
        split["peak_window"],
        split["n_customers_calib"],
        split["n_new_in_holdout"],
        split["share_x0"],
        split["sealed_sha256_prefix"],
    ]


def to_markdown(data: Mapping[str, object]) -> str:
    """Return the report as Markdown, passed through the redactor.

    Basis: Section 3.3.5; Table 3.7; SD-63; SD-88; H-15.
    """
    ds, run, counts = data["dataset"], data["run"], data["counts"]
    source = ds["source"] if ds["source"] is not None else "withheld (local dataset)"
    lines = [f"# Stage 1 report: {ds['dataset_id']}", ""]
    lines += [
        f"Run {run['run_id']}, step {run['step']}, increment {run['increment']},"
        f" commit {run['git_commit']}{' (dirty)' if run['git_dirty'] else ''},"
        f" seed {run['seed']}, configuration {run['config_sha256_prefix']}",
        "",
        "## Dataset",
        "",
    ]
    lines += _table(
        ("Field", "Value"),
        [
            ("Role", ds["role"]),
            ("Source", source),
            ("Currency", ds["currency"]),
            ("Time zone", ds["timezone"]),
            ("Coverage", f"{_cell(ds['coverage_start'])} to {_cell(ds['coverage_end'])}"),
            ("Coverage basis", ds["coverage_basis"]),
            (
                "Complete months",
                f"{_cell(ds['first_complete_month'])} to {_cell(ds['last_complete_month'])}",
            ),
            ("L (complete months)", ds["L"]),
            ("Tier", ds["tier"]),
            ("Features disabled", ", ".join(ds["features_disabled"]) or "none"),
        ],
    )
    lines += ["", "## Cleaning ledger", "", f"Raw rows: {_cell(data['raw_rows'])}", ""]
    lines += _table(
        ("Rule", "Seq", "Rows in", "Removed", "Rows out"),
        [
            (r["rule"], r["seq"], r["rows_in"], r["rows_removed"], r["rows_out"])
            for r in data["cleaning_ledger"]
        ],
    )
    lines += ["", "## Counts", ""]
    lines += _table(
        ("Count", "Value"),
        [
            ("Line items", counts["line_items"]),
            ("Orders", counts["orders"]),
            ("Occasions", counts["occasions"]),
            ("Customers", counts["customers"]),
            ("First occasion", counts["first_occasion"]),
            ("Last occasion", counts["last_occasion"]),
        ],
    )
    lines += ["", "## Splits", ""]
    lines += _table(_SPLIT_HEADER, [_split_row(split) for split in data["splits"]])
    extras = data["extras"]
    lines += ["", "## Loader counts", ""]
    rows: list[tuple[str, object]] = []
    for key, value in extras.items():
        if isinstance(value, Mapping):
            rows += [(f"{key}: {label}", count) for label, count in value.items()]
        else:
            rows.append((key, value))
    lines += _table(("Item", "Value"), rows) if rows else ["None."]
    return redact("\n".join(lines) + "\n")


def write_report(
    conn: sqlite3.Connection,
    cfg: DatasetConfig,
    *,
    run_id: str,
    extras: Mapping[str, object] | None = None,
) -> tuple[Path, Path]:
    """Write `reports/stage1_run.json` and `reports/stage1_run.md` and record both as artifacts.

    The report is built before any file is written, so a refusal leaves no report behind. Both
    files are recorded under `run_id` with paths relative to the dataset folder. The run that
    writes the report is the run it names.

    Basis: 3.2.11; Section 3.3.5; Table 3.12 (artifact); T1.26; SD-88.
    """
    guard.ensure_custodian(cfg)
    data = build_report(conn, cfg, run_id=run_id, extras=extras)
    folder = paths.reports_dir(cfg)
    folder.mkdir(parents=True, exist_ok=True)
    json_path, md_path = folder / REPORT_JSON, folder / REPORT_MD
    json_path.write_bytes(to_json(data))
    md_path.write_bytes(to_markdown(data).encode("utf-8"))
    base = paths.dataset_dir(cfg)
    registry.record_artifact(conn, run_id, json_path, "report_json", base)
    registry.record_artifact(conn, run_id, md_path, "report_md", base)
    log.info("%s: Stage 1 report written, %d splits", cfg.dataset_id, len(data["splits"]))
    return json_path, md_path


def crosscheck(cfgs: Iterable[DatasetConfig]) -> dict[str, str]:
    """Open each dataset's main file read-only and return the one dataset ID each file holds.

    `db.open_main` checks the file's schema and that its first dataset row is this dataset; this
    check adds that the file holds no second row, so no file pools two datasets.

    Basis: Table 3.13 (datasets never mix); 3.2.12; D1.15; T1.28; SD-94.
    """
    found: dict[str, str] = {}
    for cfg in cfgs:
        conn = db.open_main(cfg, readonly=True)
        try:
            ids = [row[0] for row in conn.execute("SELECT dataset_id FROM dataset")]
        finally:
            conn.close()
        if len(ids) != 1:
            raise IntegrityFailure(
                "one_dataset_per_file",
                f"the main file of {cfg.dataset_id} holds {len(ids)} dataset rows",
            )
        found[cfg.dataset_id] = ids[0]
    return found
