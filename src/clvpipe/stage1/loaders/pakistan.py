"""Loader for Pakistan's largest e-commerce dataset, the public comparison source.

The CSV goes through the shared intake sequence with the `pakistan` maps. Its statuses are
listed first: `list_statuses` reads the status column of the file through the same Table 3.3
reader and counts every raw value, so the group maps each value under D1.2 before a load can
pass. An unmapped value stops `load` with `UnmappedStatus`. Coverage is observed (D1.4), from
every parsed order date before cleaning (SD-78), and `load` returns it with the complete months,
L and the tier, which the Table 3.7 row is checked against.
"""

from __future__ import annotations

import logging
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from clvpipe.core import config, guard
from clvpipe.core.config import DatasetConfig
from clvpipe.stage1 import canonical, formats, months
from clvpipe.stage1.loaders import CanonicalBatch, intake
from clvpipe.stage1.months import MonthsInfo

__all__ = ["PakistanBatch", "list_statuses", "load"]

log = logging.getLogger(__name__)


@dataclass
class PakistanBatch(CanonicalBatch):
    """A canonical batch with the dataset's observed coverage, complete months, L and tier.

    It is a `CanonicalBatch`, so the loader protocol and `stage1 intake` read it unchanged.
    `months` is computed from the frame that intake returns, before cleaning.

    Basis: Section 7.5; H-08; H-11; D1.4; SD-78; SD-87.
    """

    months: MonthsInfo | None = None


def _is_blank(cell: object) -> bool:
    """A cell is blank when it is empty or holds only whitespace, as intake reads it.

    Basis: SD-51.
    """
    return cell is None or (isinstance(cell, str) and not cell.strip())


def list_statuses(
    path: Path, cfg: DatasetConfig, *, config_dir: Path | None = None
) -> list[tuple[str, int]]:
    """Return every raw order status value of one export file with its row count.

    The file is read by `formats.read_export` with the dataset's column map, so the Table 3.3
    checks and the file hash apply as they do at load. A value is trimmed as intake trims it;
    an empty status is listed as `""`. Rows whose mapped cells are all blank are skipped, as
    intake skips them. The list runs from the largest count down, then by value, the order
    `UnmappedStatus` uses. The log line holds counts only.

    Basis: Table 3.4 (Required Fields); Stage 1 SPEC Section 5 (pakistan row); D1.2; SD-51;
    SD-53; SD-83.
    """
    guard.ensure_custodian(cfg)
    column_map = config.load_column_map(str(cfg.column_map), config_dir)
    header = canonical.header_text(column_map.fields["order_status"].source)
    counts: Counter[str] = Counter()
    rows = 0
    for table in formats.read_export(Path(path), 0, cfg, column_map):
        position = table.columns.index(header)
        for row in table.rows:
            if all(_is_blank(cell) for cell in row):
                continue
            rows += 1
            cell = row[position]
            counts["" if cell is None else str(cell).strip()] += 1
    listed = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    log.info("%s: %d distinct status values in %d rows", cfg.dataset_id, len(listed), rows)
    return listed


def load(cfg: DatasetConfig, *, config_dir: Path | None = None) -> PakistanBatch:
    """Return the canonical frame, field report and observed months of the Pakistan dataset.

    Intake maps each status by the `pakistan` status map (D1.2) and refuses an unmapped one.
    Coverage runs from the first to the last parsed order date, before cleaning; a last record
    before 31 August 2018 leaves August partial, so L falls by one (Stage 1 SPEC Section 5).

    Basis: Section 3.2.1.3; Section 3.2.5; Section 7.5; Table 3.2; Table 3.7 (Pakistan row);
    Stage 1 SPEC Section 5; D1.2; D1.4; D1.14; SD-78; SD-87.
    """
    guard.ensure_custodian(cfg)
    column_map = config.load_column_map(str(cfg.column_map), config_dir)
    status_map = config.load_status_map(str(cfg.status_map), config_dir)
    batch = intake(cfg, column_map, status_map)
    cov = months.coverage(cfg, months.observed_dates(batch.frame))
    info = months.months_info(cov, cfg.timezone, role=cfg.role)
    log.info(
        "%s: coverage %s to %s, L = %d, tier %s",
        cfg.dataset_id,
        info.coverage_start.isoformat(),
        info.coverage_end.isoformat(),
        info.L,
        info.tier,
    )
    return PakistanBatch(batch.frame, batch.report, info)
