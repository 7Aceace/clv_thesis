"""Persistence and hiatus baselines for a calibration window."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd

from clvpipe.stage2.forecast import ForecastSplit, _day

_DAYS_PER_MONTH = 30.4375


def _occasions_frame(occasions: pd.DataFrame, split: ForecastSplit) -> pd.DataFrame:
    if not isinstance(split, ForecastSplit):
        raise TypeError("split must be a ForecastSplit")
    required = {"customer_key", "occasion_date"}
    if not required.issubset(occasions.columns):
        raise ValueError("occasions must contain customer_key and occasion_date")
    frame = occasions.loc[:, ["customer_key", "occasion_date"]].copy()
    frame["occasion_date"] = pd.to_datetime(frame["occasion_date"], errors="raise")
    if frame["customer_key"].isna().any() or frame["occasion_date"].isna().any():
        raise ValueError("occasions need non-null customer keys and dates")
    if frame["occasion_date"].dt.tz is not None:
        raise ValueError("occasion_date must be timezone-naive local dates")
    frame["occasion_date"] = frame["occasion_date"].dt.normalize()
    if frame.duplicated(["customer_key", "occasion_date"]).any():
        raise ValueError("occasions must contain at most one row per customer-day")
    calib_start = _day(split.calib_start, "calib_start")
    calib_end = _day(split.calib_end, "calib_end")
    if calib_start > calib_end:
        raise ValueError("calib_start must not follow calib_end")
    keys = _customer_keys(split)
    frame = frame.loc[
        (frame["occasion_date"] <= calib_end) & frame["customer_key"].isin(keys)
    ].copy()
    calibration_keys = frame.loc[frame["occasion_date"] >= calib_start, "customer_key"].unique()
    if not keys.isin(calibration_keys).all():
        raise ValueError("every calibration customer must have a calibration occasion")
    return frame


def _customer_keys(split: ForecastSplit) -> pd.Series:
    if not isinstance(split, ForecastSplit):
        raise TypeError("split must be a ForecastSplit")
    if "customer_key" not in split.customer_calib:
        raise ValueError("customer_calib must contain customer_key")
    keys = split.customer_calib["customer_key"]
    if keys.isna().any() or keys.duplicated().any():
        raise ValueError("customer_calib customer_key values must be non-null and unique")
    return keys.reset_index(drop=True)


def persistence(occasions: pd.DataFrame, split: ForecastSplit) -> pd.DataFrame:
    """Forecast repeat occasions in the last twelve complete calibration months.

    A customer's first-ever occasion is excluded only when it falls inside those twelve
    months. The result contains every calibration customer, including zero forecasts.

    Basis: manuscript §3.2.6; Stage 2 SPEC §4.4 and D2.5; T2.14.
    """
    frame = _occasions_frame(occasions, split)
    calib_start = _day(split.calib_start, "calib_start")
    calib_end = _day(split.calib_end, "calib_end")
    last_complete_month = calib_end.to_period("M")
    if last_complete_month.end_time.normalize() > calib_end:
        last_complete_month -= 1
    window_start = max(
        calib_start,
        (last_complete_month - 11).start_time.normalize(),
    )
    window_end = last_complete_month.end_time.normalize()
    in_window = frame.loc[
        frame["occasion_date"].between(window_start, window_end, inclusive="both")
    ]
    counts = in_window.groupby("customer_key").size()
    first_dates = frame.groupby("customer_key")["occasion_date"].min()
    first_in_window = first_dates.between(window_start, window_end, inclusive="both")
    first_purchase_counts = first_in_window.astype("int64")

    keys = _customer_keys(split)
    expected = counts.reindex(keys).fillna(0).to_numpy(dtype=np.int64)
    first = first_purchase_counts.reindex(keys).fillna(0).to_numpy(dtype=np.int64)
    forecast = np.maximum(expected - first, 0)
    return pd.DataFrame(
        {
            "customer_key": keys.to_numpy(copy=True),
            "expected_txn": forecast,
            "baseline": "persistence",
        }
    )


def hiatus_h(occasions: pd.DataFrame, split: ForecastSplit) -> int:
    """Estimate the hiatus threshold as the rounded-up 90th-percentile gap in months.

    Basis: manuscript 3.2.6; Stage 2 SPEC 4.4; D2.6; T2.15.
    """
    frame = _occasions_frame(occasions, split)
    calib_start = _day(split.calib_start, "calib_start")
    calib_end = _day(split.calib_end, "calib_end")
    calibration = frame.loc[
        frame["occasion_date"].between(calib_start, calib_end, inclusive="both")
    ]
    gaps = (
        calibration.sort_values(["customer_key", "occasion_date"])
        .groupby("customer_key")["occasion_date"]
        .diff()
        .dt.days.dropna()
        .to_numpy(dtype=float)
    )
    if gaps.size == 0:
        raise ValueError("hiatus threshold needs at least one repeat-buyer gap")
    return math.ceil(float(np.percentile(gaps, 90)) / _DAYS_PER_MONTH)


def hiatus_active(
    occasions: pd.DataFrame, split: ForecastSplit, h_months: int | None = None
) -> pd.DataFrame:
    """Classify customers using an inclusive rolling calendar-month boundary.

    The cutoff is the calibration end minus h calendar months. An occasion exactly on
    that date is active; month-end dates are adjusted by the calendar offset.

    Basis: manuscript 3.2.6; Stage 2 SPEC 4.4; D2.6; T2.15.
    """
    if h_months is None:
        h_months = hiatus_h(occasions, split)
    if isinstance(h_months, bool) or not isinstance(h_months, int) or h_months < 1:
        raise ValueError("h_months must be a positive integer")
    frame = _occasions_frame(occasions, split)
    calib_start = _day(split.calib_start, "calib_start")
    calib_end = _day(split.calib_end, "calib_end")
    calibration = frame.loc[
        frame["occasion_date"].between(calib_start, calib_end, inclusive="both")
    ]
    last_dates = calibration.groupby("customer_key")["occasion_date"].max()
    cutoff = calib_end - pd.DateOffset(months=h_months)
    keys = _customer_keys(split)
    last_dates = last_dates.reindex(keys)
    return pd.DataFrame(
        {
            "customer_key": keys.to_numpy(copy=True),
            "hiatus_active": last_dates.ge(cutoff).fillna(False).to_numpy(dtype=bool),
            "h_months": h_months,
            "baseline": "hiatus",
        }
    )
