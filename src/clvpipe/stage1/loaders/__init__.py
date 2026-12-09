"""Dataset loaders: one module per source, one protocol, one shared intake sequence.

The Shopee loader runs `intake` with its own maps; public loaders call the same `intake` with
theirs and add only what their source needs. CDNOW bypasses intake and returns its occasions
batch.
"""

from __future__ import annotations

import importlib
import logging
import os
from dataclasses import dataclass
from datetime import timedelta
from pathlib import Path
from typing import TYPE_CHECKING, Protocol

import pandas as pd

from clvpipe.core import guard, keys, paths
from clvpipe.core.config import ColumnMap, DatasetConfig, StatusMap
from clvpipe.core.errors import ConfigError, CoverageGap, FileFormatRefused
from clvpipe.stage1 import canonical, formats
from clvpipe.stage1.canonical import FieldReport

if TYPE_CHECKING:
    from clvpipe.stage1.loaders.cdnow import CdnowBatch

log = logging.getLogger(__name__)

_MODULES = {
    "shopee": "clvpipe.stage1.loaders.shopee",
    "online_retail_ii": "clvpipe.stage1.loaders.online_retail_ii",
    "pakistan": "clvpipe.stage1.loaders.pakistan",
    "cdnow": "clvpipe.stage1.loaders.cdnow",
}


@dataclass
class CanonicalBatch:
    """The canonical frame of one dataset and its field report.

    Basis: Section 4.4; Section 7.5; H-08.
    """

    frame: pd.DataFrame
    report: FieldReport


class Loader(Protocol):
    """The call every loader module exposes as `load`.

    Basis: Section 7.5; H-08.
    """

    def __call__(
        self, cfg: DatasetConfig, *, config_dir: Path | None = None
    ) -> CanonicalBatch | CdnowBatch: ...


def get_loader(cfg: DatasetConfig) -> Loader:
    """Return the `load` function of the dataset's loader module.

    Basis: Section 4.1 (`loader`); Section 7.5.
    """
    module = _MODULES.get(cfg.loader)
    if module is None:
        raise ConfigError(
            f"config/datasets/{cfg.dataset_id}.yaml",
            "loader",
            f"{cfg.loader} has no loader module yet (S1.8)",
        )
    return importlib.import_module(module).load


def check_declared_coverage(cfg: DatasetConfig) -> None:
    """Refuse declared export ranges whose union leaves a gap; overlaps are allowed.

    Both end dates of a range are included, so the next range may start on the day after the
    one before it ends. Files without a declared range take no part.

    Basis: D1.4; SD-16.
    """
    spans = sorted(
        (spec.declared_start, spec.declared_end)
        for spec in cfg.files
        if spec.declared_start is not None and spec.declared_end is not None
    )
    if not spans:
        return
    reach = spans[0][1]
    for start, end in spans[1:]:
        if start > reach + timedelta(days=1):
            raise CoverageGap(reach + timedelta(days=1), start - timedelta(days=1))
        reach = max(reach, end)


def _refuse_legacy_exports(cfg: DatasetConfig) -> None:
    """Refuse a `.xls` file in an export folder instead of skipping it.

    The folder rule of SD-25 lists only `.xlsx`, `.csv` and `.zip` files, so without this
    check a legacy export the seller sent would be left out without a word.

    Basis: Table 3.3; stage SPEC 4.2; SD-25; SD-59.
    """
    base = paths.data_dir()
    for spec in cfg.files:
        folder = Path(os.path.normpath(base / spec.path))
        if not folder.is_dir():
            continue
        for item in folder.iterdir():
            if (
                item.is_file()
                and not item.name.startswith(paths.SKIPPED_PREFIXES)
                and item.suffix.lower() == ".xls"
            ):
                raise FileFormatRefused(FileFormatRefused.LEGACY_XLS)


def intake(cfg: DatasetConfig, column_map: ColumnMap, status_map: StatusMap) -> CanonicalBatch:
    """Read, map and hash every export of a dataset in memory.

    In order: the custodian guard; the dataset key; the declared-coverage check; the export
    files; each file through `formats.read_export`; `canonical.to_canonical`. The raw rows
    are dropped once the frame exists. A dataset with no export file refuses.

    Basis: Section 7.5; Table 3.3; Table 3.4; 3.2.1.2 (pseudonymization at load); 3.3.1;
    3.3.3; SD-16; SD-50; SD-59.
    """
    guard.ensure_custodian(cfg)
    key = keys.ensure_key(cfg)
    check_declared_coverage(cfg)
    exports = paths.raw_paths(cfg)
    _refuse_legacy_exports(cfg)
    if not exports:
        raise FileFormatRefused(FileFormatRefused.NOT_AN_EXPORT)
    tables: list[formats.RawTable] = []
    next_file = 0
    for path in exports:
        read = formats.read_export(path, next_file, cfg, column_map)
        tables.extend(read)
        next_file = max(table.src_file for table in read) + 1
    log.info("read %d export files of %s", next_file, cfg.dataset_id)
    frame, report = canonical.to_canonical(tables, column_map, status_map, cfg, key)
    del tables
    return CanonicalBatch(frame, report)
