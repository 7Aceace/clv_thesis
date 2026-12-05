"""Small datasets for full Stage 1 runs in a temporary data folder.

`gate_sample` writes a CDNOW-format sample of six made-up customers; a gate run on it takes
about a second. `synthetic_export` writes the seeded Shopee-like export of S1.2. Every value is
made up at test time.
"""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path

from clvpipe.core import hashing, paths
from clvpipe.core.config import DatasetConfig

GATE_ID = "gate_t9"
GATE_SOURCE = f"public/{GATE_ID}/raw/sample.txt"
GATE_ROWS = (
    "000001 19970101 1 10.00\n"
    "000001 19970215 2 20.00\n"
    "000002 19970110 1 5.00\n"
    "000003 19970301 1 7.50\n"
    "000003 19971105 1 9.00\n"
    "000004 19970320 1 12.00\n"
    "000005 19970105 1 3.00\n"
    "000005 19980210 1 4.00\n"
    "000006 19970228 1 6.00\n"
)


def gate_sample(data: Path, text: str = GATE_ROWS) -> Path:
    """Write a CDNOW-format sample into the data folder and return its path."""
    path = data / GATE_SOURCE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def gate_config(make_cfg: Callable[..., DatasetConfig], **overrides: object) -> DatasetConfig:
    """Return a gate config like `cdnow.yaml` for the sample that `gate_sample` wrote."""
    source = paths.data_dir() / GATE_SOURCE
    fields: dict[str, object] = {
        "loader": "cdnow",
        "currency": "USD",
        "timezone": "America/New_York",
        "coverage_basis": "published",
        "files": [{"path": GATE_SOURCE, "sha256": hashing.sha256_file(source)}],
        "column_map": None,
        "status_map": None,
    }
    fields.update(overrides)
    return make_cfg(GATE_ID, "gate", **fields)


def gate_yaml(make_cfg: Callable[..., DatasetConfig]) -> dict[str, object]:
    """Return the gate config as plain YAML fields, for a config folder of a command test."""
    return gate_config(make_cfg).model_dump(mode="json", exclude_defaults=True)


def synthetic_export(data: Path, seed: int = 7) -> Path:
    """Write the seeded synthetic export into `public/synthetic/raw` and return the folder."""
    from synthetic import shopee_like

    folder = data / "public" / "synthetic" / "raw"
    shopee_like.build(seed, folder)
    return folder


def write_key(cfg: DatasetConfig, key: bytes) -> None:
    """Write a fixed 32-byte key where `keys.load_key` reads it, owner-only."""
    path = paths.key_path(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(key)
    if os.name == "posix":
        path.chmod(0o600)
