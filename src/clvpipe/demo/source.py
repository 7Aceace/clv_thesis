"""What the demo viewer reads, and the one thing it writes.

Reads, always through read-only connections: the `run` and `artifact` rows of the synthetic main
file, to find the newest succeeded Stage 1 run and the report it recorded; that report's JSON
file; and the `gate_check` rows of the newest gate pass in the CDNOW main file. No query reads a
customer-level table, so no customer key or customer row reaches the viewer.

Writes, only when the build button is pressed: the synthetic export of S1.2 into
`<CLV_DATA_DIR>/public/synthetic/raw/`, and one Stage 1 run of `synthetic`. There is no file
upload, so no seller export can enter through the viewer.

Basis: FX-1 option b (pending initials); UI-3 to UI-8 (Proposed); 3.2.12; 3.3.3; T1.26; SD-88.
"""

from __future__ import annotations

import importlib
import json
import os
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from types import ModuleType

from clvpipe.core import config, db, hashing, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.stage1 import pipeline

DATASET_ID = "synthetic"
GATE_ID = "cdnow"
ALLOWED = (DATASET_ID, GATE_ID)
ALLOWED_ROLES = {DATASET_ID: "synthetic", GATE_ID: "gate"}
DEFAULT_BUILD_SEED = 7
ALLOW_DIRTY_ENV = "CLV_DEMO_ALLOW_DIRTY"
GATE_COLUMNS = (
    "param",
    "published",
    "estimate",
    "difference",
    "tolerance",
    "tolerance_kind",
    "passed",
)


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
        raise DemoRefused(f"The config of {dataset_id} does not have role {cfg.role}.")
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
    data folder must not hold a `local` folder; the check looks for the name only and opens
    nothing inside it.

    Basis: UI-4; REAL_DATA_PROTOCOL Section 1; 3.3.3.
    """
    data = _own_folder("CLV_DATA_DIR", "thesis-data")
    secrets = _own_folder("CLV_SECRETS_DIR", "thesis-secrets")
    paths.data_dir()  # exists and lies outside the repository
    paths.secrets_dir()
    if (data / "local").exists():
        raise DemoRefused("The demo data folder holds a local folder. Use a folder without one.")
    return data, secrets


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
    """Return the run ID and `gate_check` rows of the newest gate pass, or None.

    None when the CDNOW main file, its Stage 2 tables or a gate pass do not exist; the screen
    then shows its placeholder and no number.

    Basis: UI-6; S2.1c; Table 3.12 (gate_check, gate_pass).
    """
    demo_folders()
    cfg = dataset_config(GATE_ID)
    main = paths.main_path(cfg)
    if not main.is_file():
        return None
    with closing(db.connect(main, readonly=True)) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if not {"gate_check", "gate_attempt", "gate_pass"} <= tables:
            return None
        newest = conn.execute(
            "SELECT a.run_id FROM gate_pass AS p JOIN gate_attempt AS a USING (attempt_id)"
            " ORDER BY p.attempt_id DESC LIMIT 1"
        ).fetchone()
        if newest is None:
            return None
        rows = conn.execute(
            f"SELECT {', '.join(GATE_COLUMNS)} FROM gate_check WHERE run_id = ? ORDER BY param",  # noqa: S608
            newest,
        ).fetchall()
    if not rows:
        return None
    return newest[0], [dict(zip(GATE_COLUMNS, row, strict=True)) for row in rows]


def _builder() -> ModuleType:
    """Import the S1.2 synthetic builder from the repository's tests folder."""
    tests = str(paths.repo_root() / "tests")
    if tests not in sys.path:
        sys.path.insert(0, tests)
    return importlib.import_module("synthetic.shopee_like")


def build_and_run(seed: int = DEFAULT_BUILD_SEED) -> pipeline.RunOutcome:
    """Build the synthetic export from `seed`, then run Stage 1 of `synthetic` on it.

    Before anything is written, the export folder may hold only names the builder itself
    writes; any other file, such as a seller export copied there by hand, refuses the build,
    because the synthetic role skips the custodian guard. The run uses the config's seed, as
    `stage1 run` does. A dirty working tree refuses unless `CLV_DEMO_ALLOW_DIRTY=1`, and the run
    row then records the tree as dirty.

    Basis: UI-3; UI-8; S1.2 (T1.08); 3.2.11; 3.3.3; SD-109.
    """
    demo_folders()
    cfg = dataset_config(DATASET_ID)
    builder = _builder()
    with tempfile.TemporaryDirectory() as scratch:
        builder.build(seed, Path(scratch))
        own_names = {p.name for p in Path(scratch).iterdir()}
    raw = paths.data_dir() / "public" / DATASET_ID / "raw"
    if raw.is_dir():
        foreign = sorted(p.name for p in raw.iterdir() if p.name not in own_names)
        if foreign:
            raise DemoRefused(
                f"The synthetic export folder holds {len(foreign)} file(s) the builder did not"
                " write. Empty public/synthetic/raw/ and build again."
            )
    builder.build(seed, raw)
    allow_dirty = os.environ.get(ALLOW_DIRTY_ENV) == "1"
    return pipeline.run(cfg, seed=cfg.seed, allow_dirty=allow_dirty)
