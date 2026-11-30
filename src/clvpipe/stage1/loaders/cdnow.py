"""Loader for the published CDNOW systematic sample."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd

from clvpipe.core import hashing, keys, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import FileContentRefused, ParseFailure
from clvpipe.stage1 import pseudonymize

FIRST_COVERAGE_DAY = date(1997, 1, 1)
LAST_COVERAGE_DAY = date(1998, 6, 30)
FIRST_MONTH = "1997-01"
LAST_MONTH = "1998-06"

_COLUMNS_BY_WIDTH = {
    4: ("sample_id", "date", "cds", "amount"),
    5: ("master_id", "sample_id", "date", "cds", "amount"),
}
_DISCOUNT_COLUMNS = (
    "platform_voucher_minor",
    "seller_voucher_minor",
    "bundle_discount_minor",
    "coin_cashback_minor",
    "card_discount_minor",
)
_OCCASION_COLUMNS = (
    "occasion_id",
    "customer_key",
    "occasion_date",
    "value_minor",
    "n_orders",
    "n_orders_discounted",
    *_DISCOUNT_COLUMNS,
)


@dataclass(frozen=True)
class MonthsInfo:
    """Published coverage and the complete months used by the CDNOW gate."""

    first_complete_month: str
    last_complete_month: str
    n_complete_months: int
    tier: Literal["gate"]
    coverage_basis: Literal["published"]
    coverage_start: date
    coverage_end: date

    @property
    def L(self) -> int:
        return self.n_complete_months


@dataclass(frozen=True)
class CdnowBatch:
    """CDNOW purchase occasions and the dataset's published month metadata."""

    occasions: pd.DataFrame
    months: MonthsInfo


def _read_raw(source: Path) -> pd.DataFrame:
    try:
        raw = pd.read_csv(
            source,
            sep=r"\s+",
            header=None,
            dtype=str,
            engine="python",
            keep_default_na=False,
        )
    except (OSError, UnicodeDecodeError, pd.errors.ParserError) as exc:
        raise FileContentRefused(
            "CDNOW sample is not a readable whitespace-delimited file."
        ) from exc

    columns = _COLUMNS_BY_WIDTH.get(raw.shape[1])
    if columns is None:
        raise FileContentRefused(f"CDNOW sample has {raw.shape[1]} columns; expected 4 or 5.")
    raw.columns = columns
    if raw.empty or (raw["sample_id"].str.strip() == "").any():
        raise FileContentRefused("CDNOW sample has no rows or an empty sample identifier.")
    return raw


def _parse_amount(value: str, minor_unit_exp: int) -> int | None:
    try:
        amount = Decimal(value)
        if not amount.is_finite():
            return None
        rounded = amount.quantize(Decimal(1).scaleb(-minor_unit_exp), rounding=ROUND_HALF_EVEN)
        minor = int(rounded * 10**minor_unit_exp)
    except (InvalidOperation, ValueError, OverflowError):
        return None
    if not np.iinfo(np.int64).min <= minor <= np.iinfo(np.int64).max:
        return None
    return minor


def _to_occasions(raw: pd.DataFrame, cfg: DatasetConfig, source_name: str) -> pd.DataFrame:
    dates = pd.to_datetime(raw["date"], format="%Y%m%d", errors="coerce").astype("datetime64[ns]")
    invalid_dates = dates.isna()
    if invalid_dates.any():
        rows = (raw.index[invalid_dates] + 1).tolist()
        raise ParseFailure("date", len(rows), source_name, rows[:5])

    amounts = [_parse_amount(value, cfg.minor_unit_exp) for value in raw["amount"]]
    invalid_amounts = [index for index, value in enumerate(amounts) if value is None]
    if invalid_amounts:
        rows = [index + 1 for index in invalid_amounts]
        raise ParseFailure("amount", len(rows), source_name, rows[:5])

    outside = (dates < pd.Timestamp(FIRST_COVERAGE_DAY)) | (dates > pd.Timestamp(LAST_COVERAGE_DAY))
    if outside.any():
        raise FileContentRefused("CDNOW sample contains dates outside its published coverage.")

    key = keys.ensure_key(cfg)
    customer_keys = pseudonymize.hash_usernames(raw["sample_id"].tolist(), key)
    if any(customer_key is None for customer_key in customer_keys):
        raise FileContentRefused("CDNOW sample has an empty sample identifier.")

    orders = pd.DataFrame(
        {
            "customer_key": customer_keys,
            "occasion_date": dates,
            "value_minor": np.asarray(amounts, dtype="int64"),
        }
    )
    occasions = (
        orders.groupby(["customer_key", "occasion_date"], sort=True, as_index=False)
        .agg(value_minor=("value_minor", "sum"), n_orders=("value_minor", "size"))
        .sort_values(["occasion_date", "customer_key"], kind="stable")
        .reset_index(drop=True)
    )
    occasions["occasion_id"] = np.arange(1, len(occasions) + 1, dtype="int64")
    occasions["n_orders_discounted"] = 0
    for column in _DISCOUNT_COLUMNS:
        occasions[column] = 0
    return occasions.loc[:, list(_OCCASION_COLUMNS)].astype(
        {
            "occasion_id": "int64",
            "value_minor": "int64",
            "n_orders": "int64",
            "n_orders_discounted": "int64",
            **{column: "int64" for column in _DISCOUNT_COLUMNS},
        }
    )


def load(cfg: DatasetConfig, *, config_dir: Path | None = None) -> CdnowBatch:
    """Load CDNOW from its configured file and return hashed customer-day occasions."""
    del config_dir
    if len(cfg.files) != 1:
        raise FileContentRefused("CDNOW config must name exactly one sample file.")
    sources = paths.raw_paths(cfg)
    if len(sources) != 1:
        raise FileContentRefused("CDNOW config must resolve to exactly one sample file.")

    expected_hash = cfg.files[0].sha256
    if expected_hash is None:
        raise FileContentRefused("CDNOW config must declare the sample file SHA-256.")
    try:
        actual_hash = hashing.sha256_file(sources[0])
    except OSError as exc:
        raise FileContentRefused("CDNOW sample file cannot be read.") from exc
    if actual_hash != expected_hash:
        raise FileContentRefused("CDNOW sample file content does not match its configured SHA-256.")

    raw = _read_raw(sources[0])
    occasions = _to_occasions(raw, cfg, cfg.files[0].path)
    months = MonthsInfo(
        first_complete_month=FIRST_MONTH,
        last_complete_month=LAST_MONTH,
        n_complete_months=18,
        tier="gate",
        coverage_basis="published",
        coverage_start=FIRST_COVERAGE_DAY,
        coverage_end=LAST_COVERAGE_DAY,
    )
    return CdnowBatch(occasions=occasions, months=months)
