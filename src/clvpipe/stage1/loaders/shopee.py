"""Loader for Shopee Seller Centre order reports, local or synthetic.

The column map and the status map named in the dataset config decide what is read; the
shared intake sequence does the rest.
"""

from __future__ import annotations

from pathlib import Path

from clvpipe.core import config, guard
from clvpipe.core.config import DatasetConfig
from clvpipe.stage1.loaders import CanonicalBatch, intake

__all__ = ["CanonicalBatch", "load"]


def load(cfg: DatasetConfig, *, config_dir: Path | None = None) -> CanonicalBatch:
    """Return the canonical frame and field report of a Shopee dataset.

    Basis: Section 7.5; Table 3.3; Table 3.4; D1.1; D1.2; SD-4.
    """
    guard.ensure_custodian(cfg)
    column_map = config.load_column_map(str(cfg.column_map), config_dir)
    status_map = config.load_status_map(str(cfg.status_map), config_dir)
    return intake(cfg, column_map, status_map)
