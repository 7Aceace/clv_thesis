"""What the synthetic pages of the demo viewer read, and the one thing they write.

This module serves the synthetic pages and the CDNOW gate panel, and checks the demo's own
folders for every page. Reads, always through read-only connections: the `run` and `artifact`
rows of the synthetic main file, to find the newest Stage 1 run and the report it recorded; that
report's JSON file; and, in the CDNOW main file, the `gate_check` rows of the pass that
`stage2.gate.require_gate` accepts. No query in this module reads a customer-level table.

Writes, only when the build button is pressed: the synthetic export of S1.2 into
`<CLV_DATA_DIR>/public/synthetic/raw/`, and one Stage 1 run of `synthetic`, which writes the
main file, the sealed file (through `stage1.splits`), the dataset key and the reports. The build
box takes no file.

The seller pages are in `local.py`, not here: "Seller results" reads a hashed extract of
customer rows (UI-10), and "Seller upload" takes a raw export of a local dataset on a custodian
laptop and runs Stage 1 on it (UI-11, UI-12). `demo_folders` and `claim_demo_folder` below keep
both kinds of page inside the marked demo folder.

Basis: FX-1 option b, conditions 5 and 8 as amended; UI-3 to UI-8; UI-10 to UI-12; 3.2.12;
3.3.3; T1.26; SD-88.
"""

from __future__ import annotations

import importlib.util
import json
import os
import sys
from collections.abc import Callable
from contextlib import closing
from pathlib import Path
from types import ModuleType

from clvpipe.core import config, db, hashing, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import GateRefused
from clvpipe.stage1 import pipeline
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


def build_and_run(
    seed: int = DEFAULT_BUILD_SEED, on_built: Callable[[], None] | None = None
) -> pipeline.RunOutcome:
    """Build the synthetic export from `seed`, then run Stage 1 of `synthetic` on it.

    `on_built`, when given, is called once the builder has written the export and before the
    run starts, so the Pipeline run page marks the build step done when it is.

    Before anything is written, the export folder may hold only the builder's own `FILES` (two
    workbooks and `fixtures/`); any other file, such as a seller export copied there by hand,
    refuses the build, because the synthetic role skips the custodian guard. The run uses the
    config's seed, as `stage1 run` does. A dirty working tree refuses unless
    `CLV_DEMO_ALLOW_DIRTY=1`, and the run row then records the tree as dirty.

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
    builder.build(seed, raw)
    if on_built is not None:
        on_built()
    allow_dirty = os.environ.get(ALLOW_DIRTY_ENV) == "1"
    return pipeline.run(cfg, seed=cfg.seed, allow_dirty=allow_dirty)
