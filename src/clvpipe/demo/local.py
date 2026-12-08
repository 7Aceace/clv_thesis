"""The results of a seller dataset for the defense, one row per customer, with hashed keys.

Two halves, in two processes. The custodian runs `python -m clvpipe.demo extract --dataset ato
--to <demo data folder>` in the plain terminal of the custodian laptop. That command passes the
custodian guard, reads the newest succeeded Stage 1 run from the main file, and writes
`<demo data folder>/extracts/<id>.json`: the run's report and the calibration features of every
customer, each customer named only by the first 12 characters of its keyed hash. The viewer,
started with that demo data folder, reads only this file. It never loads a local config, opens
a file under `local/` or `~/thesis-secrets/`, or reads the key, so the guard keeps the raw
export and the key away from it.

What the file can hold is fixed: the report (counts, dates and hash prefixes, T1.26) and the
columns in `CUSTOMER_COLUMNS`. No username, name, phone, address, order ID or province exists in
the main file to copy (SD-67, SD-68). The sealed file is never opened, so nothing from the
holdout reaches the screen before the freeze (Rule S).

Basis: SD-117; UI-10; SD-116; SD-89 (12-character prefixes); T1.26; 3.3.3; Rule S.
"""

from __future__ import annotations

import json
import os
import re
from contextlib import closing
from pathlib import Path

from clvpipe.core import config, db, guard, hashing, paths
from clvpipe.demo.source import DemoRefused

EXTRACT_DIR = "extracts"
FORMAT = 1
PREFIX_LENGTH = 12
EXTRACT_ROLES = frozenset({"local", "synthetic"})
CUSTOMER_COLUMNS = ("customer", "split_id", "x", "t_x", "t_cal", "m_x_amt")
TOP_KEYS = frozenset(
    {"format", "dataset_id", "role", "currency", "run_id", "created_at", "report", "customers"}
)
SPLITS = frozenset({"selection", "reporting"})
_PREFIX = re.compile(rf"[0-9a-f]{{{PREFIX_LENGTH}}}")


def _inside(path: Path, folder: Path) -> bool:
    folder = folder.expanduser().resolve(strict=False)
    return path == folder or folder in path.parents


def _target_folder(out_dir: Path) -> Path:
    """Return the demo data folder the extract goes to, or refuse.

    It must exist and lie outside the repository, the real data folder and the secrets
    folder, and it must not hold a `local` folder, which the viewer refuses (UI-4).

    Basis: UI-4; UI-10; CONTRIBUTING Section 1, rule 1; 3.3.3.
    """
    target = Path(out_dir).expanduser().resolve(strict=False)
    if not target.is_dir():
        raise DemoRefused(f"The demo data folder {target} does not exist.")
    for folder, name in (
        (paths.repo_root(), "the repository"),
        (paths.data_dir(), "the data folder"),
        (paths.secrets_dir(), "the secrets folder"),
    ):
        if _inside(target, folder):
            raise DemoRefused(f"The extract cannot go inside {name}. Use the demo data folder.")
    if (target / "local").exists():
        raise DemoRefused("The demo data folder holds a local folder. Use a folder without one.")
    return target


def _newest_run(conn) -> str:
    newest = conn.execute(
        "SELECT run_id, status FROM run WHERE stage = 1 AND step = 'run'"
        " ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if newest is None:
        raise DemoRefused("The dataset has no Stage 1 run yet.")
    if newest[1] != "succeeded":
        raise DemoRefused(f"The newest Stage 1 run is {newest[1]}. Nothing is extracted.")
    return newest[0]


def _report(conn, cfg, run_id: str) -> dict[str, object]:
    recorded = conn.execute(
        "SELECT rel_path, sha256 FROM artifact WHERE run_id = ? AND kind = 'report_json'",
        (run_id,),
    ).fetchone()
    path = None if recorded is None else paths.dataset_dir(cfg) / recorded[0]
    if path is None or not path.is_file() or hashing.sha256_file(path) != recorded[1]:
        raise DemoRefused("reports/stage1_run.json is not the report the newest run wrote.")
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("run", {}).get("run_id") != run_id:
        raise DemoRefused("The report names another run than the newest Stage 1 run.")
    return report


def _customers(conn) -> tuple[list[dict[str, object]], set[str]]:
    rows = conn.execute(
        "SELECT split_id, customer_key, x, t_x, t_cal, m_x_amt FROM customer_calib"
        " ORDER BY split_id, customer_key"
    ).fetchall()
    customers = []
    seen: set[tuple[str, str]] = set()
    for split_id, key, x, t_x, t_cal, m_x_amt in rows:
        if split_id not in SPLITS:
            raise DemoRefused(f"customer_calib of the main file holds split {split_id}.")
        prefix = key[:PREFIX_LENGTH]
        if (split_id, prefix) in seen:
            raise DemoRefused(
                "Two customers share a 12-character key prefix. Nothing is extracted."
            )
        seen.add((split_id, prefix))
        customers.append(
            dict(zip(CUSTOMER_COLUMNS, (prefix, split_id, x, t_x, t_cal, m_x_amt), strict=True))
        )
    return customers, {row[1] for row in rows}


def write_extract(dataset_id: str, out_dir: Path, *, config_dir: Path | None = None) -> Path:
    """Write the hashed customer-level extract of `dataset_id` into the demo data folder.

    In order: the dataset's role must be local or synthetic (synthetic is for rehearsal); the
    custodian guard of a local dataset; the target folder; the newest Stage 1 run must have
    succeeded and its report must be the one it recorded. The main file is opened read-only
    and the sealed file is never opened. The file is written whole, then renamed, owner-only.

    Basis: SD-117; UI-10; SD-14; SD-41; SD-89; T1.26; 3.3.3; Rule S.
    """
    cfg = config.load_dataset_config(dataset_id, config_dir)
    if cfg.role not in EXTRACT_ROLES:
        raise DemoRefused(f"Only a local or synthetic dataset is extracted, not role {cfg.role}.")
    guard.ensure_custodian(cfg)
    target = _target_folder(out_dir)
    main = paths.main_path(cfg)
    if not main.is_file():
        raise DemoRefused(f"{dataset_id} has no main file yet. Run Stage 1 first.")
    with closing(db.connect(main, readonly=True)) as conn:
        run_id = _newest_run(conn)
        report = _report(conn, cfg, run_id)
        customers, keys = _customers(conn)
    payload = {
        "format": FORMAT,
        "dataset_id": cfg.dataset_id,
        "role": cfg.role,
        "currency": cfg.currency,
        "run_id": run_id,
        "created_at": db.utc_now(),
        "report": report,
        "customers": customers,
    }
    text = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=1)
    if any(key in text for key in keys):
        raise DemoRefused("The extract would hold a full customer key. Nothing is written.")
    folder = target / EXTRACT_DIR
    folder.mkdir(mode=0o700, exist_ok=True)
    final = folder / f"{cfg.dataset_id}.json"
    partial = folder / f".{cfg.dataset_id}.json.partial"
    descriptor = os.open(partial, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
        handle.write(text)
    partial.replace(final)
    return final


def _check(data: object, name: str) -> dict[str, object]:
    """Return the extract if it has exactly the fixed shape; otherwise refuse.

    Basis: UI-10; SD-117; SD-89.
    """
    if not isinstance(data, dict) or set(data) != TOP_KEYS or data.get("format") != FORMAT:
        raise DemoRefused(f"{name} is not an extract this viewer reads.")
    if data["dataset_id"] != Path(name).stem or data["role"] not in EXTRACT_ROLES:
        raise DemoRefused(f"{name} names another dataset or role.")
    customers = data["customers"]
    if not isinstance(customers, list) or not isinstance(data["report"], dict):
        raise DemoRefused(f"{name} is not an extract this viewer reads.")
    for row in customers:
        if not isinstance(row, dict) or tuple(sorted(row)) != tuple(sorted(CUSTOMER_COLUMNS)):
            raise DemoRefused(f"{name} holds a customer row with other columns.")
        if not isinstance(row["customer"], str) or not _PREFIX.fullmatch(row["customer"]):
            raise DemoRefused(f"{name} holds a customer that is not a 12-character hash prefix.")
        if row["split_id"] not in SPLITS:
            raise DemoRefused(f"{name} holds a customer of split {row['split_id']}.")
    return data


def extract_names() -> list[str]:
    """Return the dataset IDs with an extract in the demo data folder, in name order.

    Basis: UI-10.
    """
    folder = paths.data_dir() / EXTRACT_DIR
    if not folder.is_dir():
        return []
    return sorted(p.stem for p in folder.glob("*.json") if p.is_file())


def read_extract(dataset_id: str) -> dict[str, object]:
    """Read and check `<demo data folder>/extracts/<id>.json`.

    Basis: UI-10; SD-117.
    """
    if dataset_id not in extract_names():
        raise DemoRefused(f"No extract of {dataset_id} in the demo data folder.")
    path = paths.data_dir() / EXTRACT_DIR / f"{dataset_id}.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DemoRefused(f"{path.name} cannot be read as an extract.") from exc
    return _check(data, path.name)
