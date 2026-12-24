"""Recorded Stage 2 reports in the demo viewer (UI-18, proposed).

The viewer never runs Stage 2: fits take far longer than a demo, and the backend is locked.
`python -m clvpipe.demo stage2-extract --dataset <id> --to <demo data folder>` runs in the
custodian's plain terminal, with the real data folder, and copies the report of the newest
Stage 2 reporting run into `stage2/<id>.json` of the demo folder. The "Stage 2 results" page
reads that copy only.

The copy is taken only when the report on disk is the one the run recorded, the rule of the
Stage 1 extract (UI-5, SD-113): the newest Stage 2 `report` run must have succeeded, its
`report_json` artifact must match the file's SHA-256, and the report must name that run. The
report is aggregate-only by construction (`stage2/report.py`, `build_report`: H-23, T2.21): fit
parameters, error and classification scores, counts and flags, no customer row. The copy keeps
it unchanged, with its SHA-256, and refuses if any full customer key of the main file appears
in it. A local dataset passes the custodian guard first. The main file is opened read-only and
the sealed file is never opened.

Basis: UI-18 (proposed); UI-10; UI-5; SD-113; Stage 2 SPEC 4.6; T2.21; H-23; 3.3.3; 3.3.5.
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
from contextlib import closing
from pathlib import Path

from clvpipe.core import config, db, guard, hashing, paths
from clvpipe.demo import local, public
from clvpipe.demo.source import DemoRefused

STAGE2_DIR = "stage2"
FORMAT = 1
# The seller datasets, the synthetic one and the public ones of UI-15 (benchmark,
# comparison). Not the CDNOW gate, and not `benchmark_cut`, which has no split.
STAGE2_ROLES = frozenset({"local", "synthetic"}) | public.PUBLIC_ROLES
TOP_KEYS = frozenset(
    {"format", "dataset_id", "role", "currency", "run_id", "report_sha256", "created_at", "report"}
)
# The keys `stage2/report.py` `build_report` returns; a report of another shape is refused.
REPORT_KEYS = frozenset(
    {
        "dataset",
        "run",
        "gate",
        "trigger",
        "parameters",
        "independence_check",
        "selection_origin_metrics",
        "freeze",
        "headline_model",
        "reporting_origin_metrics",
        "classification_metrics",
        "baseline_comparison",
        "new_customers_excluded",
        "skipped_models",
        "selected_and_scored_on_same_twelve_months",
    }
)
_SHA = re.compile(r"[0-9a-f]{64}")


def newest_report_run(conn) -> str:
    """Return the newest Stage 2 reporting run, or refuse unless it succeeded.

    Basis: UI-18; SD-113 (no fallback to an older run).
    """
    newest = conn.execute(
        "SELECT run_id, status FROM run WHERE stage = 2 AND step = 'report'"
        " ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if newest is None:
        raise DemoRefused("The dataset has no Stage 2 report run yet.")
    if newest[1] != "succeeded":
        raise DemoRefused(f"The newest Stage 2 report run is {newest[1]}. Nothing is copied.")
    return newest[0]


def recorded_report(conn, cfg, run_id: str) -> tuple[dict[str, object], str]:
    """Return the report the run recorded and its SHA-256, or refuse.

    Basis: UI-18; SD-113; 3.3.5.
    """
    recorded = conn.execute(
        "SELECT rel_path, sha256 FROM artifact WHERE run_id = ? AND kind = 'report_json'",
        (run_id,),
    ).fetchone()
    path = None if recorded is None else paths.dataset_dir(cfg) / recorded[0]
    if path is None or not path.is_file() or hashing.sha256_file(path) != recorded[1]:
        raise DemoRefused("The Stage 2 report on disk is not the one the newest run wrote.")
    report = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(report, dict) or set(report) != REPORT_KEYS:
        raise DemoRefused("The Stage 2 report has another shape than this viewer reads.")
    if report["run"].get("run_id") != run_id:
        raise DemoRefused("The Stage 2 report names another run than the newest report run.")
    return report, recorded[1]


def _quoted(name: str) -> str:
    """An SQL identifier in double quotes, a double quote inside it doubled."""
    return '"' + name.replace('"', '""') + '"'


def _customer_keys(conn: sqlite3.Connection) -> set[str]:
    """The full customer keys of the main file, only to check the copy holds none.

    The keys come from every table of the main file that has a `customer_key` column, so a
    customer who first buys in the holdout, who has no `customer_calib` row, is checked too
    (Andre, pull request 67, second review, 24 December 2026). The sealed file is not opened.
    A main file with no such table has no key to leak, so the set is empty. A `customer_calib`
    table without the column is refused, and any database error is raised, so the copy is not
    written: an empty set would let the check pass without checking (Andre, pull request 67,
    22 December 2026).

    Basis: UI-18; UI-10; 3.3.3.
    """
    tables = [
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name"
        ).fetchall()
    ]
    keys: set[str] = set()
    for table in tables:
        columns = {row[1] for row in conn.execute(f"PRAGMA table_info({_quoted(table)})")}
        if "customer_key" not in columns:
            if table == "customer_calib":
                raise DemoRefused("customer_calib has no customer_key column. Nothing is copied.")
            continue
        query = f"SELECT DISTINCT customer_key FROM {_quoted(table)}"  # noqa: S608 (a table name)
        keys.update(row[0] for row in conn.execute(query) if row[0] is not None)
    return keys


def write_stage2_extract(dataset_id: str, out_dir: Path, *, config_dir: Path | None = None) -> Path:
    """Copy the newest recorded Stage 2 report of `dataset_id` into the demo data folder.

    In order: the dataset's role (`STAGE2_ROLES`; the CDNOW gate is not a Stage 2 dataset);
    the custodian guard of a local dataset; the target folder (UI-4, as for the seller
    extract); the newest report run must have succeeded and its report must be the one it
    recorded. The file is written whole, then renamed, owner-only.

    Basis: UI-18; UI-10; UI-4; SD-14; SD-113; 3.3.3.
    """
    cfg = config.load_dataset_config(dataset_id, config_dir)
    if cfg.role not in STAGE2_ROLES:
        raise DemoRefused(
            f"Only a seller, public or synthetic dataset is copied, not role {cfg.role}."
        )
    guard.ensure_custodian(cfg)
    target = local._target_folder(out_dir)
    main = paths.main_path(cfg)
    if not main.is_file():
        raise DemoRefused(f"{dataset_id} has no main file yet. Run Stages 1 and 2 first.")
    with closing(db.connect(main, readonly=True)) as conn:
        run_id = newest_report_run(conn)
        report, digest = recorded_report(conn, cfg, run_id)
        keys = _customer_keys(conn)
    payload = {
        "format": FORMAT,
        "dataset_id": cfg.dataset_id,
        "role": cfg.role,
        "currency": cfg.currency,
        "run_id": run_id,
        "report_sha256": digest,
        "created_at": db.utc_now(),
        "report": report,
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
    if any(key in text for key in keys):
        raise DemoRefused("The copy would hold a full customer key. Nothing is written.")
    folder = target / STAGE2_DIR
    folder.mkdir(mode=0o700, exist_ok=True)
    final = folder / f"{cfg.dataset_id}.json"
    partial = folder / f".{cfg.dataset_id}.json.partial"
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)
    partial.replace(final)
    return final


def check_copy(data: object, name: str) -> dict[str, object]:
    """Return the copy if it has exactly the fixed shape; otherwise refuse.

    Basis: UI-18.
    """
    if not isinstance(data, dict) or set(data) != TOP_KEYS or data.get("format") != FORMAT:
        raise DemoRefused(f"{name} is not a Stage 2 copy this viewer reads.")
    if data["dataset_id"] != Path(name).stem or data["role"] not in STAGE2_ROLES:
        raise DemoRefused(f"{name} names another dataset or role.")
    report = data["report"]
    if not isinstance(report, dict) or set(report) != REPORT_KEYS:
        raise DemoRefused(f"{name} holds a report of another shape.")
    if not isinstance(report["run"], dict) or report["run"].get("run_id") != data["run_id"]:
        raise DemoRefused(f"{name} holds the report of another run.")
    if not isinstance(data["report_sha256"], str) or not _SHA.fullmatch(data["report_sha256"]):
        raise DemoRefused(f"{name} has no valid report SHA-256.")
    dataset = report["dataset"]
    if not isinstance(dataset, dict) or dataset.get("dataset_id") != data["dataset_id"]:
        raise DemoRefused(f"{name} holds the report of another dataset.")
    return data


def copy_names() -> list[str]:
    """Return the dataset IDs with a Stage 2 copy in the demo data folder, in name order.

    Basis: UI-18.
    """
    folder = paths.data_dir() / STAGE2_DIR
    if not folder.is_dir():
        return []
    return sorted(p.stem for p in folder.glob("*.json") if p.is_file())


def read_copy(dataset_id: str) -> dict[str, object]:
    """Read and check `<demo data folder>/stage2/<id>.json`.

    Basis: UI-18.
    """
    if dataset_id not in copy_names():
        raise DemoRefused(f"No Stage 2 copy of {dataset_id} in the demo data folder.")
    path = paths.data_dir() / STAGE2_DIR / f"{dataset_id}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DemoRefused(f"{path.name} cannot be read as a Stage 2 copy.") from exc
    return check_copy(data, path.name)
