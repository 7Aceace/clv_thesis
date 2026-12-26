"""One finished Stage 1 run per seed, built once and copied into each test's own folders.

Every value is synthetic. A copy keeps its recorded hashes, because Stage 1 records paths
relative to the data folder.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

import pytest
from helpers.runs import synthetic_export

from clvpipe.core import config, guard, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.stage1 import pipeline

COMMIT = "0123456789abcdef0123456789abcdef01234567"
# "short" keeps the first workbook only: 24 complete months with seed 11, so the short tier.
ROLES = {
    "synthetic": "synthetic",
    "public": "comparison",
    "short": "comparison",
    "local": "local",
}


def _config(kind: str, data: Path) -> DatasetConfig:
    """The config of the synthetic dataset, or the same export under another role."""
    base = config.load_dataset_config("synthetic")
    if kind == "synthetic":
        return base
    fields = base.model_dump(mode="json")
    folder = "local" if kind == "local" else "public"
    fields.update(dataset_id=f"{kind}_t", role=ROLES[kind])
    fields["files"] = [{"path": f"{folder}/{kind}_t/raw/", "sha256": None}]
    if ROLES[kind] == "comparison":
        from clvpipe.core.hashing import sha256_file

        raw = data / "public" / f"{kind}_t" / "raw"
        fields["files"] = [
            {"path": f"public/{kind}_t/raw/{p.name}", "sha256": sha256_file(p)}
            for p in sorted(raw.glob("*.xlsx"))
        ]
    elif kind == "local":
        fields["files"][0].update(declared_start="2021-06-15", declared_end="2025-01-09")
        fields["coverage_basis"] = "declared"
    return DatasetConfig.model_validate(fields)


@pytest.fixture(scope="session")
def _built(tmp_path_factory: pytest.TempPathFactory) -> Callable[[str, int], tuple]:
    done: dict[tuple[str, int], tuple] = {}

    def build(kind: str, seed: int) -> tuple:
        if (kind, seed) in done:
            return done[kind, seed]
        root = tmp_path_factory.mktemp(f"{kind}_{seed}")
        data, secrets = root / "data", root / "secrets"
        data.mkdir()
        folder = synthetic_export(data, seed)
        if kind != "synthetic":
            group = "local" if kind == "local" else "public"
            target = data / group / f"{kind}_t"
            target.parent.mkdir(exist_ok=True)
            folder.parent.rename(target)
            if kind == "short":
                (target / "raw" / "shopee_like_b.xlsx").unlink()
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(data))
            patch.setenv("CLV_SECRETS_DIR", str(secrets))
            patch.setattr(registry, "git_state", lambda: registry.GitState(COMMIT, False))
            cfg = _config(kind, data)
            if kind == "local":
                guard._confirmed.add(cfg.dataset_id)
            pipeline.run(cfg, seed=cfg.seed)
        done[kind, seed] = (root, cfg)
        return done[kind, seed]

    return build


@pytest.fixture
def stage1_run(_built, data_dirs, fake_git) -> Callable[..., DatasetConfig]:
    """Return a factory that copies a finished run into this test's folders."""

    def make(kind: str = "synthetic", seed: int = 7) -> DatasetConfig:
        root, cfg = _built(kind, seed)
        shutil.copytree(root / "data", data_dirs.data, dirs_exist_ok=True)
        if (root / "secrets").exists():
            shutil.copytree(root / "secrets", data_dirs.secrets)
        guard._confirmed.discard(cfg.dataset_id)
        return cfg

    return make
