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

Basis: UI-15; UI-7; UI-8; UI-11 (the view); SD-117 (12-character prefixes); 3.2.1.3; 3.3.3;
T1.26; Rule S.
"""

from __future__ import annotations

import hashlib
import os
from collections.abc import Callable
from contextlib import closing
from pathlib import Path

from clvpipe.core import config, db, paths
from clvpipe.core.config import DatasetConfig, FileSpec
from clvpipe.demo import local, source
from clvpipe.demo.source import DemoRefused
from clvpipe.stage1 import pipeline

PUBLIC_DATASETS = ("online_retail_ii", "pakistan")
PUBLIC_ROLES = frozenset({"benchmark", "comparison"})
HASH_SHOWN = 12
# Public datasets the page does not offer yet, with the reason it shows. Stage 1 refuses the
# published Pakistan file until SD-86 is implemented (15 rows with an empty status cell,
# `docs/stages/stage1/DECISIONS.md`; found again on 10 December 2026), so an upload could only
# end in a refusal. Remove the entry once a Stage 1 run of the published file succeeds.
WAITING = {
    "pakistan": (
        "Pakistan is not offered yet: Stage 1 refuses the published file until SD-86 is"
        " implemented (15 rows with an empty status cell)."
    ),
}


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
    bytes must have the pinned SHA-256. A refusal names the expected file and the first 12
    characters of both hashes. Then the file is written whole and renamed into place, and
    `stage1.pipeline.run` loads it and writes the main file, the sealed file and the report in
    the demo folder. Only `stage1.splits` writes the sealed file, and the viewer never opens it.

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
