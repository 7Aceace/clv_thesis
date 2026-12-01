"""Loader for UCI Online Retail II and its clustering benchmark cut, orii_bench.

Both datasets read the same workbook through the shared intake sequence with the
`online_retail_ii` maps: an invoice that starts with `C` is cancelled (D1.2). `online_retail_ii`
reads both sheets; `orii_bench` reads the second sheet and keeps only the days of its
`benchmark_cut` (D1.16). Lines with a non-product stock code, such as postage or bank
charges, stay in the frame and are counted (D1.11). The counts travel on the returned batch,
and a log line gives them as numbers only.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from clvpipe.core import config, guard
from clvpipe.core.config import BenchmarkCut, DatasetConfig
from clvpipe.stage1.loaders import CanonicalBatch, intake

__all__ = [
    "NON_PRODUCT_CODES",
    "NON_PRODUCT_PREFIXES",
    "OnlineRetailBatch",
    "apply_cut",
    "is_non_product",
    "load",
]

log = logging.getLogger(__name__)

# Postage, carriage, fees, manual and adjustment lines, samples, test lines and gift vouchers.
# The DCGS gift sets and SP1002 are sold items and count as products (SD-81).
NON_PRODUCT_CODES = frozenset(
    {
        "POST",
        "DOT",
        "C2",
        "C3",
        "M",
        "m",
        "D",
        "S",
        "B",
        "BANK CHARGES",
        "ADJUST",
        "ADJUST2",
        "AMAZONFEE",
        "PADS",
        "CRUK",
        "TEST001",
        "TEST002",
        "GIFT",
    }
)
NON_PRODUCT_PREFIXES = ("gift_0001_",)


@dataclass
class OnlineRetailBatch(CanonicalBatch):
    """A canonical batch with the two counts this source adds.

    It is a `CanonicalBatch`, so the loader protocol and `stage1 intake` read it unchanged.
    `non_product_lines` counts the frame's lines with a non-product stock code;
    `rows_outside_cut` counts the rows that the benchmark cut leaves out.

    Basis: Section 7.5; H-08; D1.11; D1.16; SD-80.
    """

    non_product_lines: int = 0
    rows_outside_cut: int = 0


def is_non_product(code: object) -> bool:
    """Return whether a stock code names a non-product line.

    Basis: D1.11; SD-81.
    """
    if code is None:
        return False
    text = str(code).strip()
    return text in NON_PRODUCT_CODES or text.startswith(NON_PRODUCT_PREFIXES)


def apply_cut(frame: pd.DataFrame, cut: BenchmarkCut) -> tuple[pd.DataFrame, int]:
    """Keep the rows whose local order date lies in the cut, both end days included.

    A row without an order timestamp, which only a row for R1 can be (SD-52), stays for R1.
    The result has a fresh index and the frame's `attrs`.

    Basis: Table 3.2; D1.16; SD-10; SD-52; SD-79.
    """
    day = frame["order_timestamp"].str.slice(0, 10)
    inside = day.isna() | day.between(cut.start.isoformat(), cut.end.isoformat())
    kept = frame.loc[inside.to_numpy(dtype=bool)].reset_index(drop=True)
    kept.attrs = dict(frame.attrs)
    return kept, int((~inside).sum())


def load(cfg: DatasetConfig, *, config_dir: Path | None = None) -> OnlineRetailBatch:
    """Return the canonical frame, field report and counts of an Online Retail II dataset.

    The cut runs right after intake, before cleaning, so the cleaning ledger and observed
    coverage see only the cut. The field report describes the rows read, before the cut;
    `rows_outside_cut` reconciles the two.

    Basis: Section 3.2.1.3; Section 7.5; Tables 3.2 and 3.3; D1.2; D1.11; D1.16; SD-79 to SD-81.
    """
    guard.ensure_custodian(cfg)
    column_map = config.load_column_map(str(cfg.column_map), config_dir)
    status_map = config.load_status_map(str(cfg.status_map), config_dir)
    batch = intake(cfg, column_map, status_map)
    frame, outside = batch.frame, 0
    if cfg.benchmark_cut is not None:
        frame, outside = apply_cut(frame, cfg.benchmark_cut)
    non_product = int(frame["sku_id"].map(is_non_product).sum())
    log.info(
        "%s: %d lines with a non-product stock code; %d rows outside the benchmark cut",
        cfg.dataset_id,
        non_product,
        outside,
    )
    return OnlineRetailBatch(frame, batch.report, non_product, outside)
