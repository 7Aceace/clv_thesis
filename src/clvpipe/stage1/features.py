"""Customer RFM-T statistics built from customer-day occasions.

Basis: Equations 2, 3, 11 to 14; Table 3.5; D1.7.
"""

from __future__ import annotations

from datetime import date, datetime

import pandas as pd

from clvpipe.core.errors import IntegrityFailure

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
_LIBRARY_COLUMNS = ("customer_key", "x", "t_x", "t_cal", "m_x_amt")
_INDEPENDENT_COLUMNS = ("x", "t_x", "t_cal", "m_x_amt")
CROSSCHECK_TOLERANCE = 1e-9
"""T1.18: the two RFM-T implementations agree to 1e-9, absolute for `x`, `t_x` and `t_cal`.

For the amounts of `_AMOUNT_COLUMNS` the limit is absolute up to 1 and relative above it. An
amount in currency units carries a float rounding of about 2.2e-16 times its size, so an
absolute 1e-9 refuses a correct customer from about 4.5 million currency units of spend.
Counts and weeks never reach that size, so they need no relative reading.

Basis: T1.18; Stage 1 SPEC 4.9; SD-121.
"""
_AMOUNT_COLUMNS = ("m_x_amt", "v1_amt")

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

    Basis: c44; Table 3.5; D1.7.
    """
    missing = [column for column in _INPUT_COLUMNS if column not in occasions]
    if missing:
        raise ValueError(f"Occasions are missing required columns: {missing}.")
    frame = occasions.loc[:, list(_INPUT_COLUMNS)].copy()
    frame["occasion_date"] = pd.to_datetime(frame["occasion_date"], errors="raise")
    if getattr(frame["occasion_date"].dt, "tz", None) is not None:
        raise ValueError("occasion_date must be timezone-naive local dates.")
    frame["occasion_date"] = frame["occasion_date"].dt.normalize()
    if frame.isna().any().any() or (frame["value_minor"] < 0).any():
        raise ValueError(
            "Occasions need non-null keys, dates and values, and non-negative value_minor values."
        )
    if frame.duplicated(["customer_key", "occasion_date"]).any():
        raise ValueError("Occasions must contain at most one row per customer-day.")
    return frame.sort_values(["customer_key", "occasion_date"], kind="stable")


def rfm_t(
    occasions: pd.DataFrame,
    calib_end: DayLike,
    holdout_end: DayLike | None = None,
    *,
    minor_unit_exp: int,
) -> pd.DataFrame:
    """Compute RFM-T, conventional RFM, and optional holdout counts.

    Amounts are converted from integer minor units to currency units. Zero-valued occasions
    are valid; negative values are refused. Customers first seen in the holdout are excluded.
    ``y`` is present only when ``holdout_end`` is given.
    Basis: c44; Equations 2, 3, 11 to 14; Table 3.5; D1.7.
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
        return _empty_result(include_y=holdout_end is not None)

    scale = 10**minor_unit_exp
    reference = _library_rfm_t(
        frame,
        calibration_end,
        reporting_end,
        minor_unit_exp=minor_unit_exp,
        include_y=holdout_end is not None,
    )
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
    reference = reference.set_index("customer_key")
    if (
        len(reference) != len(result)
        or not reference.index.isin(result.index).all()
        or not result.index.isin(reference.index).all()
    ):
        raise IntegrityFailure(
            "rfm_t_library_crosscheck",
            "the independent and PyMC-Marketing customer sets differ",
        )
    if holdout_end is not None:
        result["y"] = reference["y"].reindex(result.index, fill_value=0)
    library_v1_amt = total_minor / scale - reference["x"].reindex(result.index) * reference[
        "m_x_amt"
    ].reindex(result.index)
    library_values = {
        column: reference[column].reindex(result.index) for column in _INDEPENDENT_COLUMNS
    }
    library_values["v1_amt"] = library_v1_amt
    for column, library_value in library_values.items():
        difference = (result[column] - library_value).abs()
        is_amount = column in _AMOUNT_COLUMNS
        scale_above_1 = library_value.abs().clip(lower=1.0) if is_amount else 1.0
        tolerance = CROSSCHECK_TOLERANCE * scale_above_1
        if difference.gt(tolerance).any():
            raise IntegrityFailure(
                "rfm_t_library_crosscheck",
                f"independent and PyMC-Marketing values differ for {column} by more than 1e-9"
                + (" (relative above 1)" if is_amount else " (absolute)"),
            )
    result = result.reset_index()
    columns = _OUTPUT_COLUMNS if holdout_end is not None else _OUTPUT_COLUMNS[:-1]
    dtypes = {"x": "int64", "frequency_conv": "int64"}
    if holdout_end is not None:
        dtypes["y"] = "int64"
    return result.loc[:, list(columns)].astype(dtypes)


def rfm_t_reference(
    occasions: pd.DataFrame,
    calib_end: DayLike,
    holdout_end: DayLike | None = None,
    *,
    minor_unit_exp: int,
) -> pd.DataFrame:
    """Return PyMC-Marketing's RFM-T values for the T1.18 cross-check.

    Basis: Table 3.5; T1.18.
    """
    calibration_end = _day(calib_end)
    reporting_end = _day(holdout_end) if holdout_end is not None else calibration_end
    frame = _validate_occasions(occasions)
    return _library_rfm_t(
        frame,
        calibration_end,
        reporting_end,
        minor_unit_exp=minor_unit_exp,
        include_y=holdout_end is not None,
    )


def _empty_result(*, include_y: bool) -> pd.DataFrame:
    dtypes = {
        "customer_key": "object",
        "x": "int64",
        "t_x": "float64",
        "t_cal": "float64",
        "m_x_amt": "float64",
        "v1_amt": "float64",
        "recency_conv": "float64",
        "frequency_conv": "int64",
        "monetary_conv": "float64",
    }
    if include_y:
        dtypes["y"] = "int64"
    return pd.DataFrame({column: pd.Series(dtype=dtype) for column, dtype in dtypes.items()})


def _library_rfm_t(
    frame: pd.DataFrame,
    calibration_end: pd.Timestamp,
    reporting_end: pd.Timestamp,
    *,
    minor_unit_exp: int,
    include_y: bool,
) -> pd.DataFrame:
    """Compute library RFM-T values, using a calibration-only summary for empty holdouts."""
    calibration = frame.loc[frame["occasion_date"] <= calibration_end].copy()
    if calibration.empty:
        columns = list(_LIBRARY_COLUMNS)
        dtypes = {
            "customer_key": "object",
            "x": "int64",
            "t_x": "float64",
            "t_cal": "float64",
            "m_x_amt": "float64",
        }
        if include_y:
            columns.append("y")
            dtypes["y"] = "int64"
        return pd.DataFrame({column: pd.Series(dtype=dtypes[column]) for column in columns})

    transactions = frame.rename(columns={"value_minor": "value"}).copy()
    transactions["value"] = transactions["value"] / 10**minor_unit_exp
    holdout = frame.loc[
        (frame["occasion_date"] > calibration_end) & (frame["occasion_date"] <= reporting_end)
    ]

    try:
        from pymc_marketing.clv.utils import rfm_summary, rfm_train_test_split
    except ImportError as exc:  # pragma: no cover - dependency is pinned for project runs.
        raise RuntimeError("pymc-marketing is required for RFM-T calculation.") from exc

    if include_y and not holdout.empty:
        raw = rfm_train_test_split(
            transactions,
            customer_id_col="customer_key",
            datetime_col="occasion_date",
            train_period_end=calibration_end,
            test_period_end=reporting_end,
            time_unit="D",
            time_scaler=7,
            monetary_value_col="value",
        )
        raw = raw.rename(
            columns={
                "customer_id": "customer_key",
                "frequency": "x",
                "recency": "t_x",
                "T": "t_cal",
                "monetary_value": "m_x_amt",
                "test_frequency": "y",
            }
        )
        return (
            raw.loc[:, [*_LIBRARY_COLUMNS, "y"]]
            .sort_values("customer_key", kind="stable")
            .reset_index(drop=True)
        )

    raw = rfm_summary(
        calibration.rename(columns={"value_minor": "value"}).assign(
            value=lambda rows: rows["value"] / 10**minor_unit_exp
        ),
        customer_id_col="customer_key",
        datetime_col="occasion_date",
        observation_period_end=calibration_end,
        time_unit="D",
        time_scaler=7,
        monetary_value_col="value",
    )
    raw = raw.rename(
        columns={
            "customer_id": "customer_key",
            "frequency": "x",
            "recency": "t_x",
            "T": "t_cal",
            "monetary_value": "m_x_amt",
        }
    )
    result = raw.loc[:, list(_LIBRARY_COLUMNS)]
    if include_y:
        result["y"] = 0
    return result.sort_values("customer_key", kind="stable").reset_index(drop=True)
