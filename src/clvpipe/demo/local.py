"""Seller datasets in the demo viewer: a raw upload hashed by the pipeline, and hashed extracts.

Upload (UI-11, SD-118, SD-119). Each of the three members' laptops is a custodian laptop for the
defense. There the member starts the viewer from the plain terminal with `CLV_CUSTODIAN=1` and
the demo's own data and secrets folders. The Seller upload page takes the raw Seller Centre
export of a local dataset, the member types the dataset ID at the guard in that terminal, and
`ingest_upload` writes the files into `local/<id>/raw/` of the demo folder and runs Stage 1 on
them. The loader replaces every buyer by a keyed hash with the demo folder's own key, so the
recorded runs in Ayes's real folders are never touched. The page then shows the run's report and
one row per calibration customer, by hash prefix.

Extract (UI-10, SD-117). `python -m clvpipe.demo extract --dataset ato --to <demo data folder>`
writes the same view of a recorded run into `extracts/<id>.json`, which the Seller results page
reads.

What reaches the screen is fixed in both: the Stage 1 report (counts, dates and hash prefixes,
T1.26) and the columns in `CUSTOMER_COLUMNS`. No raw row is shown, and no username, name, phone,
address, order ID or province exists in the main file to copy (SD-67, SD-68). The sealed file is
never opened, so nothing from the holdout reaches the screen before the freeze (Rule S).

Basis: SD-118; SD-117; UI-11; UI-10; SD-14; SD-89 (12-character prefixes); T1.26; 3.3.3;
Rule S.
"""

from __future__ import annotations

import json
import os
import re
from contextlib import closing
from pathlib import Path

from clvpipe.core import config, db, guard, hashing, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.demo import source
from clvpipe.demo.source import DemoRefused
from clvpipe.stage1 import pipeline

EXTRACT_DIR = "extracts"
FORMAT = 1
PREFIX_LENGTH = 12
EXTRACT_ROLES = frozenset({"local", "synthetic"})
CUSTOMER_COLUMNS = ("customer", "split_id", "x", "t_x", "t_cal", "m_x_amt")
TOP_KEYS = frozenset(
    {"format", "dataset_id", "role", "currency", "run_id", "created_at", "report", "customers"}
)
SPLITS = frozenset({"selection", "reporting"})
UPLOAD_DATASETS = ("ato", "joenel")
UPLOAD_SUFFIXES = frozenset(paths.EXPORT_SUFFIXES)
_PREFIX = re.compile(rf"[0-9a-f]{{{PREFIX_LENGTH}}}")


def _inside(path: Path, folder: Path) -> bool:
    folder = folder.expanduser().resolve(strict=False)
    return path == folder or folder in path.parents


def _target_folder(out_dir: Path) -> Path:
    """Return the demo data folder the extract goes to, or refuse.

    It must exist and lie outside the repository, the real data folder and the secrets
    folder, and carry the demo marker or hold no `local/` folder (UI-4).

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
    source.claim_demo_folder(target)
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


def _raw_folder(cfg: DatasetConfig) -> Path:
    """Return `<demo data folder>/<the config's raw folder>`, the one place an upload goes.

    Basis: UI-11; Section 4.1 (FileSpec); D1.15.
    """
    if len(cfg.files) != 1 or not cfg.files[0].path.endswith("/"):
        raise DemoRefused(f"The config of {cfg.dataset_id} does not name one raw folder.")
    folder = paths.data_dir() / cfg.files[0].path
    if paths.guarded_dataset(folder) != cfg.dataset_id:
        raise DemoRefused(f"The raw folder of {cfg.dataset_id} is not under local/.")
    return folder


def _upload_name(name: str) -> str:
    base = Path(name.replace("\\", "/")).name
    if (
        not base
        or base.startswith(paths.SKIPPED_PREFIXES)
        or Path(base).suffix.lower() not in UPLOAD_SUFFIXES
    ):
        raise DemoRefused("Upload a Seller Centre export: an .xlsx, .csv or .zip file.")
    return base


def ingest_upload(
    dataset_id: str, files: list[tuple[str, bytes]], *, config_dir: Path | None = None
) -> pipeline.RunOutcome:
    """Write an uploaded raw export of a local dataset into the demo folder and run Stage 1.

    In order: the demo folders (UI-4); the dataset must be `ato` or `joenel` with role local;
    the custodian guard, which asks for the dataset ID in the terminal that started the viewer;
    the file names. Only then is anything written: the export files of an earlier upload in the
    raw folder are removed, the new files are written owner-only, and `stage1.pipeline.run`
    loads them, hashes every buyer with the demo folder's own key and writes the report. The
    real data folder, the real key and the recorded runs are never opened.

    Basis: UI-11; SD-118; SD-14; SD-41; 3.2.1; 3.2.12 (keyed hash); 3.3.3.
    """
    source.demo_folders()
    if dataset_id not in UPLOAD_DATASETS:
        raise DemoRefused(f"Uploads are for the local datasets {', '.join(UPLOAD_DATASETS)} only.")
    cfg = config.load_dataset_config(dataset_id, config_dir)
    if cfg.role != "local":
        raise DemoRefused(f"The config of {dataset_id} does not have role local.")
    guard.ensure_custodian(cfg)
    if not files:
        raise DemoRefused("Choose at least one export file.")
    names = [_upload_name(name) for name, _data in files]
    if len(set(names)) != len(names):
        raise DemoRefused("Two uploaded files have the same name.")
    raw = _raw_folder(cfg)
    raw.mkdir(mode=0o700, parents=True, exist_ok=True)
    for old in raw.iterdir():
        if old.is_file() and old.suffix.lower() in UPLOAD_SUFFIXES:
            old.unlink()
    for name, (_given, data) in zip(names, files, strict=True):
        descriptor = os.open(raw / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(data)
    allow_dirty = os.environ.get(source.ALLOW_DIRTY_ENV) == "1"
    return pipeline.run(cfg, seed=cfg.seed, allow_dirty=allow_dirty, config_dir=config_dir)


def seller_view(dataset_id: str, *, config_dir: Path | None = None) -> dict[str, object]:
    """Return the report and the prefixed customers of the newest upload run, in extract shape.

    The dataset must have passed the guard in this process, as `ingest_upload` does; the main
    file of the demo folder is opened read-only and the sealed file never.

    Basis: UI-11; SD-118; SD-89; T1.26; Rule S.
    """
    source.demo_folders()
    if dataset_id not in UPLOAD_DATASETS:
        raise DemoRefused(f"Uploads are for the local datasets {', '.join(UPLOAD_DATASETS)} only.")
    cfg = config.load_dataset_config(dataset_id, config_dir)
    guard.ensure_custodian(cfg)
    main = paths.main_path(cfg)
    if not main.is_file():
        raise DemoRefused(f"No upload of {dataset_id} in this demo folder yet.")
    with closing(db.connect(main, readonly=True)) as conn:
        run_id = _newest_run(conn)
        report = _report(conn, cfg, run_id)
        customers, _keys = _customers(conn)
    view = {
        "format": FORMAT,
        "dataset_id": cfg.dataset_id,
        "role": cfg.role,
        "currency": cfg.currency,
        "run_id": run_id,
        "created_at": db.utc_now(),
        "report": report,
        "customers": customers,
    }
    return _check(view, f"{cfg.dataset_id}.json")
