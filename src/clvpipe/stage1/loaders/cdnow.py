"""Loader for the CDNOW systematic sample used by the implementation gate.

CDNOW never passes through ingestion and cleaning, and it never enters
clustering, the calendar layer or the dashboard. This module reads the
published 2,357-customer sample, collapses orders to purchase occasions
(one customer-day), and builds the calibration RFM-T table and the holdout
counts on the published split of 39 calibration weeks and 39 holdout weeks.

The module touches no database and makes no network call. The file is
downloaded by hand in S1.0 and its SHA-256 is recorded there.
"""

from __future__ import annotations

import hashlib
import logging
import os
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

SAMPLE_CUSTOMERS = 2357
"""Customers in the published systematic sample. Basis: Section 3.2.1.3 (CDNOW cohort)."""

ZERO_REPEAT_CUSTOMERS = 1411
"""Customers with no repeat purchase in the published calibration window."""

CALIBRATION_WEEKS = 39
HOLDOUT_WEEKS = 39
"""Published split, 39 and 39 of 78 weeks. Basis: Section 3.2.1.3 (CDNOW cohort)."""

DAYS_PER_WEEK = 7

FIRST_DAY = date(1997, 1, 1)
"""First day of the CDNOW observation window. Basis: Section 3.2.1.3 (78-week window)."""

CALIBRATION_END = FIRST_DAY + timedelta(days=CALIBRATION_WEEKS * DAYS_PER_WEEK - 1)
"""Last calibration day, 1997-09-30. Basis: Section 3.2.1.3 (first 39 weeks are calibration)."""

HOLDOUT_END = CALIBRATION_END + timedelta(days=HOLDOUT_WEEKS * DAYS_PER_WEEK)
"""Last holdout day, 1998-06-30. Basis: Section 3.2.1.3 (78 weeks in total)."""

CENTS_PER_UNIT = 100

ENV_PATH = "CLV_CDNOW_SAMPLE"
DEFAULT_RELATIVE_PATH = Path("thesis-data") / "public" / "cdnow" / "CDNOW_sample.txt"

_COLUMNS_BY_WIDTH = {
    4: ["customer_key", "date", "cds", "amount"],
    5: ["master_key", "customer_key", "date", "cds", "amount"],
}


class CdnowLoadError(ValueError):
    """Raised when the CDNOW file does not match the published sample."""


@dataclass(frozen=True)
class CdnowCohort:
    """The CDNOW sample after loading.

    `customers` holds one row per customer with the calibration RFM-T
    statistics and the holdout count: `customer_key`, `x`, `tx`, `T`,
    `mx_amt` and `holdout_count`. `tx` and `T` are in weeks, and `mx_amt` is
    NaN where x is 0. `occasions` holds one row per purchase occasion
    (customer-day) with the value in integer cents.

    Basis: Section 3.2.1.3 (CDNOW cohort).
    """

    customers: pd.DataFrame
    occasions: pd.DataFrame
    n_customers: int
    n_zero_repeat: int
    n_dropped_first_purchase_after_cutoff: int
    calibration_end: date
    holdout_end: date
    source_sha256: str


def default_cdnow_path() -> Path:
    """Return the sample file path from the environment or the default folder.

    The environment variable named by `ENV_PATH` wins. Otherwise the file is
    expected under the public-data folder outside the repository.

    Basis: Section 3.2.1.3 (CDNOW cohort).
    """
    override = os.environ.get(ENV_PATH)
    if override:
        return Path(override).expanduser()
    return Path.home() / DEFAULT_RELATIVE_PATH


def file_sha256(path: Path) -> str:
    """Return the SHA-256 of a file as lowercase hexadecimal.

    Basis: Section 3.2.1.3 (CDNOW cohort).
    """
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _read_raw(path: Path) -> pd.DataFrame:
    """Read the whitespace-delimited file into named string columns.

    A four-column file is read as customer, date, CDs, amount. A five-column
    file is read as master id, sample id, date, CDs, amount, which is the
    layout of the published sample, and the sample id is the customer key.
    Any other width is refused.

    Basis: Section 3.2.1.3 (CDNOW cohort of Fader and Hardie).
    """
    raw = pd.read_csv(path, sep=r"\s+", header=None, dtype=str, engine="python")
    names = _COLUMNS_BY_WIDTH.get(raw.shape[1])
    if names is None:
        raise CdnowLoadError(
            f"CDNOW file has {raw.shape[1]} columns; expected 4 or 5 whitespace-delimited columns"
        )
    raw.columns = names
    if raw.isna().any().any():
        raise CdnowLoadError("CDNOW file has rows with missing fields")
    return raw


def _to_occasions(raw: pd.DataFrame) -> pd.DataFrame:
    """Parse dates and amounts, then collapse orders to customer-days.

    Two orders by the same buyer on the same date count once, and their values
    add. Amounts are held as integer cents. Dates outside the 78-week window
    are refused.

    Basis: Section 3.2.1.3 (CDNOW cohort).
    """
    try:
        when = pd.to_datetime(raw["date"], format="%Y%m%d", errors="raise")
        amount = pd.to_numeric(raw["amount"], errors="raise")
    except (ValueError, TypeError) as exc:
        raise CdnowLoadError(f"CDNOW file has an unreadable date or amount: {exc}") from exc
    if not np.isfinite(amount.to_numpy(dtype="float64")).all():
        raise CdnowLoadError("CDNOW file has an unreadable date or amount: non-finite amount")
    if (raw["customer_key"].str.strip() == "").any():
        raise CdnowLoadError("CDNOW file has an empty customer key")

    first = pd.Timestamp(FIRST_DAY)
    last = pd.Timestamp(HOLDOUT_END)
    if (when < first).any() or (when > last).any():
        raise CdnowLoadError(
            f"CDNOW file has dates outside {FIRST_DAY.isoformat()} to {HOLDOUT_END.isoformat()}"
        )

    orders = pd.DataFrame(
        {
            "customer_key": raw["customer_key"].str.strip(),
            "date": when,
            "value_minor": np.rint(amount.to_numpy() * CENTS_PER_UNIT).astype("int64"),
        }
    )
    occasions = (
        orders.groupby(["customer_key", "date"], sort=True, as_index=False)["value_minor"].sum()
    )
    return occasions.sort_values(["customer_key", "date"], kind="stable").reset_index(drop=True)


def _calibration_table(occasions: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """Build x, tx, T and mx for every customer first seen in calibration.

    x is occasions minus one, tx and T are in weeks, and mx averages the
    repeat purchases only (first purchase excluded) and is NaN where x is 0.
    Customers whose first purchase falls after the calibration end are dropped
    and counted.

    Basis: Section 3.2.1.3 (CDNOW cohort).
    """
    cutoff = pd.Timestamp(CALIBRATION_END)
    calibration = occasions[occasions["date"] <= cutoff]
    grouped = calibration.groupby("customer_key", sort=True)

    first = grouped["date"].min()
    last = grouped["date"].max()
    n_occasions = grouped.size()
    total_minor = grouped["value_minor"].sum()
    first_minor = grouped["value_minor"].first()

    x = (n_occasions - 1).astype("int64")
    tx = (last - first).dt.days / DAYS_PER_WEEK
    horizon = (cutoff - first).dt.days / DAYS_PER_WEEK
    repeat_minor = (total_minor - first_minor).astype("float64")
    mx = repeat_minor.where(x >= 1) / x.where(x >= 1) / CENTS_PER_UNIT

    table = pd.DataFrame(
        {"x": x, "tx": tx.astype("float64"), "T": horizon.astype("float64"), "mx_amt": mx}
    )
    table.index.name = "customer_key"

    n_dropped = int(occasions["customer_key"].nunique() - table.shape[0])
    return table.reset_index(), n_dropped


def _holdout_counts(occasions: pd.DataFrame, keys: pd.Series) -> pd.Series:
    """Count holdout purchase occasions for each calibration customer.

    Basis: Section 3.2.1.3 (CDNOW cohort).
    """
    holdout = occasions[occasions["date"] > pd.Timestamp(CALIBRATION_END)]
    counts = holdout.groupby("customer_key").size()
    return counts.reindex(keys, fill_value=0).astype("int64").reset_index(drop=True)


def load_cdnow(
    path: Path | str | None = None,
    *,
    expected_customers: int | None = SAMPLE_CUSTOMERS,
) -> CdnowCohort:
    """Load the CDNOW sample and return the calibration table and holdout counts.

    The loader refuses a file whose customer count differs from
    `expected_customers`, so a wrong or partial file cannot reach the gate.
    Pass `None` to skip that check, which synthetic tests do.

    Basis: Section 3.2.1.3 (CDNOW cohort).
    """
    source = Path(path).expanduser() if path is not None else default_cdnow_path()
    if not source.is_file():
        raise FileNotFoundError(f"CDNOW sample file not found: {source}")

    occasions = _to_occasions(_read_raw(source))
    customers, n_dropped = _calibration_table(occasions)
    customers["holdout_count"] = _holdout_counts(occasions, customers["customer_key"])

    n_customers = int(customers.shape[0])
    if expected_customers is not None and n_customers != expected_customers:
        raise CdnowLoadError(
            f"CDNOW sample has {n_customers} calibration customers; expected {expected_customers}"
        )

    n_zero = int((customers["x"] == 0).sum())
    logger.info(
        "cdnow loaded: customers=%d zero_repeat=%d dropped_after_cutoff=%d",
        n_customers,
        n_zero,
        n_dropped,
    )
    return CdnowCohort(
        customers=customers,
        occasions=occasions,
        n_customers=n_customers,
        n_zero_repeat=n_zero,
        n_dropped_first_purchase_after_cutoff=n_dropped,
        calibration_end=CALIBRATION_END,
        holdout_end=HOLDOUT_END,
        source_sha256=file_sha256(source),
    )


def load(cfg: object) -> CdnowCohort:
    """Load CDNOW through the standard Stage 1 dataset-config protocol."""
    from clvpipe.core import paths

    sources = paths.raw_paths(cfg)
    if len(sources) != 1:
        raise CdnowLoadError(
            f"CDNOW config must name exactly one source file; found {len(sources)}"
        )
    return load_cdnow(sources[0])