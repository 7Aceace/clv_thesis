"""Customer RFM-T statistics built from customer-day occasions.

Basis: Equations 2, 3, 11 to 14; Table 3.5; D1.7.
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd

_INPUT_COLUMNS = ("customer_key", "occasion_date", "value_minor")
_OUTPUT_COLUMNS = (
    "customer_key",
    "x",
    "t_x",
    "t_cal",
    "m_x_amt",
    "v1_amt",
    "recency_conv",
    "frequency_conv",
    "monetary_conv",
    "y",
)

DayLike = str | date | datetime | pd.Timestamp


def _day(value: DayLike) -> pd.Timestamp:
    """Return a naive, local calendar day.

    Basis: D1.14; Table 3.5.
    """
    result = pd.Timestamp(value)
    if result.tzinfo is not None:
        raise ValueError("RFM-T dates must be timezone-naive local dates.")
    return result.normalize()


def _validate_occasions(occasions: pd.DataFrame) -> pd.DataFrame:
    """Validate and canonicalise the occasions-frame contract.

    Basis: Table 3.5; D1.7.
    """
    missing = [column for column in _INPUT_COLUMNS if column not in occasions]
    if missing:
        raise ValueError(f"Occasions are missing required columns: {missing}.")
    frame = occasions.loc[:, list(_INPUT_COLUMNS)].copy()
    frame["occasion_date"] = pd.to_datetime(frame["occasion_date"], errors="raise")
    if getattr(frame["occasion_date"].dt, "tz", None) is not None:
        raise ValueError("occasion_date must be timezone-naive local dates.")
    frame["occasion_date"] = frame["occasion_date"].dt.normalize()
    if frame.isna().any().any() or (frame["value_minor"] <= 0).any():
        raise ValueError("Occasions need non-null keys, dates and positive value_minor values.")
    if frame.duplicated(["customer_key", "occasion_date"]).any():
        raise ValueError("Occasions must contain at most one row per customer-day.")
    return frame.sort_values(["customer_key", "occasion_date"], kind="stable")


def rfm_t(
    occasions: pd.DataFrame,
    calib_end: DayLike,
    holdout_end: DayLike | None = None,
    *,
    minor_unit_exp: int = 2,
) -> pd.DataFrame:
    """Compute RFM-T, conventional RFM, and optional holdout counts.

    Amounts are converted from integer minor units to currency units. Customers first
    seen in the holdout are excluded; with no holdout, every returned ``y`` is zero.
    Basis: Equations 2, 3, 11 to 14; Table 3.5; D1.7.
    """
    if minor_unit_exp < 0:
        raise ValueError("minor_unit_exp must be non-negative.")
    calibration_end = _day(calib_end)
    reporting_end = _day(holdout_end) if holdout_end is not None else calibration_end
    if reporting_end < calibration_end:
        raise ValueError("holdout_end must not precede calib_end.")

    frame = _validate_occasions(occasions)
    calibration = frame.loc[frame["occasion_date"] <= calibration_end].copy()
    if calibration.empty:
        return pd.DataFrame(columns=_OUTPUT_COLUMNS)

    scale = 10**minor_unit_exp
    grouped = calibration.groupby("customer_key", sort=True)
    n = grouped.size()
    first = grouped["occasion_date"].min()
    last = grouped["occasion_date"].max()
    total_minor = grouped["value_minor"].sum()
    first_minor = grouped["value_minor"].first()
    x = (n - 1).astype("int64")
    repeat_minor = total_minor - first_minor

    result = pd.DataFrame(
        {
            "x": x,
            "t_x": (last - first).dt.days / 7,
            "t_cal": (calibration_end - first).dt.days / 7,
            "m_x_amt": (repeat_minor / x.where(x > 0, 1) / scale).where(x > 0, 0.0),
            "v1_amt": first_minor / scale,
            "recency_conv": (calibration_end - last).dt.days / 7,
            "frequency_conv": n.astype("int64"),
            "monetary_conv": total_minor / n / scale,
        }
    )
    holdout = frame.loc[
        (frame["occasion_date"] > calibration_end)
        & (frame["occasion_date"] <= reporting_end)
        & frame["customer_key"].isin(result.index)
    ]
    result["y"] = holdout.groupby("customer_key").size().reindex(result.index, fill_value=0)
    result = result.reset_index()
    return result.loc[:, list(_OUTPUT_COLUMNS)].astype(
        {"x": "int64", "frequency_conv": "int64", "y": "int64"}
    )


def rfm_t_reference(
    occasions: pd.DataFrame,
    calib_end: DayLike,
    holdout_end: DayLike | None = None,
    *,
    minor_unit_exp: int = 2,
) -> pd.DataFrame:
    """Compute the matching library RFM-T summary for the T1.18 cross-check.

    Basis: Table 3.5; T1.18.
    """
    try:
        from pymc_marketing.clv.utils import rfm_train_test_split
    except ImportError as exc:  # pragma: no cover - dependency is pinned for project runs.
        raise RuntimeError(
            "pymc-marketing is required for the RFM-T reference calculation."
        ) from exc

    frame = _validate_occasions(occasions).rename(columns={"value_minor": "value"})
    frame["value"] = frame["value"] / 10**minor_unit_exp
    calibration_end = _day(calib_end)
    reporting_end = _day(holdout_end) if holdout_end is not None else calibration_end
    raw = rfm_train_test_split(
        frame,
        customer_id_col="customer_key",
        datetime_col="occasion_date",
        train_period_end=calibration_end,
        test_period_end=reporting_end,
        time_unit="D",
        time_scaler=7,
        monetary_value_col="value",
    )
    result = raw.copy()
    if "customer_key" not in result:
        result = result.reset_index()
    if "customer_id" in result and "customer_key" not in result:
        result = result.rename(columns={"customer_id": "customer_key"})
    aliases = {
        "frequency_cal": "x",
        "frequency": "x",
        "recency_cal": "t_x",
        "recency": "t_x",
        "T_cal": "t_cal",
        "T": "t_cal",
        "monetary_value_cal": "m_x_amt",
        "monetary_value": "m_x_amt",
        "frequency_holdout": "y",
        "test_frequency": "y",
    }
    columns = {source: target for source, target in aliases.items() if source in result}
    result = result.rename(columns=columns)
    if "y" not in result:
        result["y"] = 0
    result["m_x_amt"] = result["m_x_amt"].where(result["x"] > 0, 0.0)
    independent = rfm_t(occasions, calib_end, holdout_end, minor_unit_exp=minor_unit_exp)
    result = result.merge(
        independent[["customer_key", "v1_amt", "recency_conv", "frequency_conv", "monetary_conv"]],
        on="customer_key",
        how="left",
        validate="one_to_one",
    )
    return (
        result.loc[:, list(_OUTPUT_COLUMNS)]
        .sort_values("customer_key", kind="stable")
        .reset_index(drop=True)
    )
