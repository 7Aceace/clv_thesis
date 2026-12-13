"""The Stage 1 report: aggregate-only JSON and Markdown per dataset, and the cross-dataset check.

`build_report` reads the main file with aggregate SQL only (COUNT, MIN, MAX and the stored
ledger and split rows) and returns one plain dictionary: the dataset row, the run, the raw rows,
the cleaning ledger, the counts of line items, orders, occasions and customers, and the splits.
No query returns a customer key, so no customer-level row can reach a report. Hashes appear as
12-character prefixes, so no report holds a 64-hex string. The loader's own counts come in
through `extras`, which accepts a fixed list of names only, so no free text from a source file
reaches a report. `write_report` builds both texts, then writes the JSON and Markdown files to
the dataset's reports folder and records both as artifacts of the run. Every text value passes
through `core.logs.redact` before it is serialised. `crosscheck` opens each dataset's main file
read-only and checks that it holds exactly one dataset row.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Iterable, Mapping
from pathlib import Path

from clvpipe.core import db, guard, hashing, paths, registry
from clvpipe.core.config import DatasetConfig, load_status_map
from clvpipe.core.errors import IntegrityFailure
from clvpipe.core.logs import redact
from clvpipe.stage1.canonical import status_label

__all__ = [
    "EXTRA_NAMES",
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
# The names `extras` accepts (SD-90). Counts are integers of 0 or more; `status_counts` maps
# status values of the dataset's own status map to counts; `status_map` names that map.
COUNT_EXTRAS = (
    "case_fold_collisions",
    "money_cells_rounded",
    "non_product_lines",
    "non_product_lines_kept",
    "r4_orders_removed",
    "rows_outside_cut",
)
STATUS_COUNTS = "status_counts"
STATUS_MAP = "status_map"
EXTRA_NAMES = (*COUNT_EXTRAS, STATUS_COUNTS, STATUS_MAP)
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
    "calib_ref",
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


def _check_extras(
    extras: Mapping[str, object] | None, cfg: DatasetConfig, config_dir: Path | None = None
) -> dict[str, object]:
    """Return the loader's extra values, or refuse any name or value outside the fixed list.

    The names are those of `EXTRA_NAMES`. A count is an integer of 0 or more. `status_counts`
    maps status values to counts, and every value must be listed in the dataset's own status map
    (`config/status_maps/<name>.yaml`), which is committed and reviewed. `status_map` must be the
    name of that map. So no free text from a source file, such as a name, an address, a phone
    number or a path, can reach a report, whatever the redactor would catch. A refusal names the
    rule, never the value it refused. The status map is read from `config_dir`, the folder the
    run loaded it from.

    Basis: Section 3.3.1; Section 3.3.5; Table 3.13; SD-80; SD-90; H-15.
    """
    checked: dict[str, object] = {}
    statuses: frozenset[str] | None = None
    for key, value in (extras or {}).items():
        if key in COUNT_EXTRAS:
            if not _is_count(value):
                raise ValueError(f"extras.{key}: must be a count, an integer of 0 or more")
            checked[key] = value
        elif key == STATUS_COUNTS:
            if statuses is None:
                statuses = _status_values(cfg, config_dir)
            if not isinstance(value, Mapping) or not all(
                label in statuses and _is_count(count) for label, count in value.items()
            ):
                raise ValueError(
                    f"extras.{STATUS_COUNTS}: every label must be a status value listed in the"
                    " dataset's status map, and every value a count"
                )
            checked[key] = {label: value[label] for label in sorted(value)}
        elif key == STATUS_MAP:
            if cfg.status_map is None or value != cfg.status_map:
                raise ValueError(f"extras.{STATUS_MAP}: must be the dataset's status map name")
            checked[key] = value
        else:
            raise ValueError(
                "extras: a name outside the fixed list was refused; the names are "
                + ", ".join(EXTRA_NAMES)
            )
    return checked


def _status_values(cfg: DatasetConfig, config_dir: Path | None = None) -> frozenset[str]:
    """Return every status value the dataset's status map lists; none without a map.

    The map comes from the same configuration folder as the run's own (`config_dir`).

    Basis: D1.2; SD-19; SD-90.
    """
    if cfg.status_map is None:
        return frozenset()
    status_map = load_status_map(cfg.status_map, config_dir)
    return frozenset((*status_map.completed, *status_map.removed))


def _is_count(value: object) -> bool:
    """A count is an integer of 0 or more; a boolean is not a count.

    Basis: SD-90.
    """
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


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


def _counts(conn: sqlite3.Connection, role: str) -> dict[str, object]:
    """Return the counts of line items, orders, occasions and customers, and the occasion range.

    Customers are counted over the occasions of the main file, which Rule S keeps on or before
    the reporting cutoff. The gate dataset has occasions only (H-13), so it has no line-item or
    order count rather than a count of 0.

    Basis: Table 3.1; Section 3.2.5; Table 3.12; D1.5; H-13.
    """
    line_items = orders = None
    if role != "gate":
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
    `n_x0_calib` counts the customers with x = 0 in the split's calibration, from the
    `customer_calib` rows of the main file; a calibration kept in the sealed file has none.
    `calib_ref` names the split whose calibration an adversarial split reuses.

    Basis: Section 3.2.5; Table 3.7; Table 3.12 (split, customer_calib); T1.21; T1.22; SD-89;
    SD-91; SD-100.
    """
    order = " ".join(f"WHEN '{name}' THEN {i}" for i, name in enumerate(SPLIT_ORDER))
    rows = conn.execute(
        f"SELECT {', '.join(_SPLIT_COLUMNS)} FROM split ORDER BY CASE split_id {order} END"  # noqa: S608
    )
    zero = dict(conn.execute("SELECT split_id, SUM(x = 0) FROM customer_calib GROUP BY split_id"))
    out = []
    for row in rows:
        split = dict(zip(_SPLIT_COLUMNS, row, strict=True))
        split["n_x0_calib"] = zero.get(split["split_id"])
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
    config_dir: Path | None = None,
) -> dict[str, object]:
    """Return the Stage 1 report of the main file as one plain dictionary.

    `run_id` must be the run that built the data tables, or any recorded run when R1 to R4 left
    no data rows, so the run section and the counts describe one run. The ledger is that run's;
    ledger rows of earlier runs are not shown. The raw rows are the rows R1 receives, the first
    `rows_in` of that ledger. `counts_through` is the reporting (or gate) cutoff: the counts
    cover the main file, and the rows after the cutoff are sealed. `extras` carries the counts
    that only the loader knows, by the fixed names of SD-90; anything else is refused.
    `config_dir` is the run's configuration folder, which holds the status map.

    Basis: Section 3.2.3; Section 3.2.5; Section 3.3.5; Tables 3.1, 3.7, 3.12 and 3.13; T1.26;
    SD-8; SD-80; SD-88 to SD-95.
    """
    checked = _check_extras(extras, cfg, config_dir)
    dataset = _dataset(conn, cfg)
    run = _run(conn, run_id)
    build = _build_run(conn, cfg)
    if build is not None and build != run_id:
        raise IntegrityFailure(
            "report_run",
            f"the report run is not the run that built the main file of {cfg.dataset_id}",
        )
    # The ledger is the run's own; with no data rows left, R1 to R4 removed every row.
    ledger = _ledger(conn, run_id)
    splits = _splits(conn)
    cutoff = [s["calib_end"] for s in splits if s["split_id"] in ("reporting", "gate")]
    return {
        "dataset": dataset,
        "run": run,
        "raw_rows": ledger[0]["rows_in"] if ledger else None,
        "cleaning_ledger": ledger,
        "counts": _counts(conn, dataset["role"]),
        "counts_through": cutoff[0] if cutoff else None,
        "splits": splits,
        "extras": checked,
    }


def _redacted(value: object) -> object:
    """Return the value with every text, keys included, passed through the redactor.

    JSON escapes each backslash, so a Windows path no longer matches the redactor's pattern
    once it is serialised; each text is therefore redacted before `canonical_json`.

    Basis: 3.3.1; SD-63; SD-68; H-15.
    """
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, Mapping):
        return {redact(str(key)): _redacted(item) for key, item in value.items()}
    if isinstance(value, list | tuple):
        return [_redacted(item) for item in value]
    return value


def to_json(data: Mapping[str, object]) -> bytes:
    """Return the report as canonical JSON text, redacted, with a newline.

    Every text value is redacted before serialisation; the serialised text passes the
    redactor once more as a second line of defence.

    Basis: 3.2.11; 3.3.1; SD-63; SD-88; H-15.
    """
    text = hashing.canonical_json(_redacted(data)).decode("utf-8")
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
    "x = 0 in calibration",
    "New in holdout",
    "share_x0",
    "Sealed SHA-256",
)


def _split_row(split: Mapping[str, object]) -> list[object]:
    """One Markdown row per split; a skipped split gives its reason and empty cells.

    Basis: Section 3.2.5; Table 3.7; SD-100.
    """
    if split["skipped"]:
        reason = f"skipped: {split['skipped_reason']}"
        return [split["split_id"], split["tier"], reason] + [""] * (len(_SPLIT_HEADER) - 3)
    calibration = f"{split['calib_start']} to {split['calib_end']}"
    if split["calib_ref"] is not None:
        calibration += f", reused from {split['calib_ref']}"
    return [
        split["split_id"],
        split["tier"],
        calibration,
        f"{_cell(split['holdout_start'])} to {_cell(split['holdout_end'])}",
        f"{_cell(split['calib_months'])} + {_cell(split['holdout_months'])}",
        split["peak_window"],
        split["n_customers_calib"],
        split["n_x0_calib"],
        split["n_new_in_holdout"],
        split["share_x0"],
        split["sealed_sha256_prefix"],
    ]


def to_markdown(data: Mapping[str, object]) -> str:
    """Return the report as Markdown, passed through the redactor.

    Basis: Section 3.3.5; Table 3.7; Rule S (Table 3.13); H-13; SD-63; SD-88; H-15.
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
    through = data["counts_through"]
    if through is not None:
        lines += [
            f"The counts cover the main file: rows dated on or before {through}, the reporting"
            " cutoff. Rows after it are in the sealed file and are not counted here.",
            "",
        ]
    else:
        lines += [
            "The counts cover the main file. This dataset has no split, so none is sealed.",
            "",
        ]
    if ds["role"] == "gate":
        lines += ["The gate dataset has occasions only, so it has no line items or orders.", ""]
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
            rows += [(f"{key}: {status_label(label)}", count) for label, count in value.items()]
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
    config_dir: Path | None = None,
) -> tuple[Path, Path]:
    """Write `reports/stage1_run.json` and `reports/stage1_run.md` and record both as artifacts.

    The report and both of its texts are built before any file is written, so a refusal or a
    failure leaves no report behind. Both files are recorded under `run_id` with paths relative
    to the dataset folder. The run that writes the report is the run it names and the run that
    built the main file (SD-95); only the Stage 1 runner calls it, once per run.

    Basis: 3.2.11; Section 3.3.5; Table 3.12 (artifact); T1.26; SD-88.
    """
    guard.ensure_custodian(cfg)
    data = build_report(conn, cfg, run_id=run_id, extras=extras, config_dir=config_dir)
    folder = paths.reports_dir(cfg)
    json_text, md_text = to_json(data), to_markdown(data).encode("utf-8")
    folder.mkdir(parents=True, exist_ok=True)
    json_path, md_path = folder / REPORT_JSON, folder / REPORT_MD
    json_path.write_bytes(json_text)
    md_path.write_bytes(md_text)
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
