"""Forecast transaction activity and optional spend over a holdout horizon."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime

import numpy as np
import pandas as pd

from clvpipe.stage2.likelihoods import (
    expected_m,
    expected_y_bgnbd,
    expected_y_mbgnbd,
    expected_y_pareto_nbd,
    p_alive_bgnbd,
    p_alive_mbgnbd,
    p_alive_pareto_nbd,
)

type DayLike = str | date | datetime | pd.Timestamp

log = logging.getLogger(__name__)


class InvalidForecast(ValueError):
    """A model returned expected counts or P(alive) values outside their valid range."""


@dataclass(frozen=True)
class ForecastSplit:
    """Calibration data and dates needed to forecast one validation split."""

    split_id: str
    calib_start: DayLike
    calib_end: DayLike
    holdout_end: DayLike
    customer_calib: pd.DataFrame


_MODELS = {
    "pareto_nbd": (
        ("r", "alpha", "s", "beta"),
        expected_y_pareto_nbd,
        p_alive_pareto_nbd,
    ),
    "bg_nbd": (("r", "alpha", "a", "b"), expected_y_bgnbd, p_alive_bgnbd),
    "mbg_nbd": (("r", "alpha", "a", "b"), expected_y_mbgnbd, p_alive_mbgnbd),
}


def _day(value: DayLike, name: str) -> pd.Timestamp:
    result = pd.Timestamp(value)
    if result.tzinfo is not None:
        raise ValueError(f"{name} must be a timezone-naive local date")
    return result.normalize()


def _calibration_data(split: ForecastSplit) -> tuple[pd.DataFrame, pd.Timestamp, pd.Timestamp]:
    if not isinstance(split, ForecastSplit):
        raise TypeError("split must be a ForecastSplit")
    if not split.split_id:
        raise ValueError("split_id must not be empty")

    calib_start = _day(split.calib_start, "calib_start")
    calib_end = _day(split.calib_end, "calib_end")
    holdout_end = _day(split.holdout_end, "holdout_end")
    if calib_start > calib_end:
        raise ValueError("calib_start must not follow calib_end")
    if holdout_end <= calib_end:
        raise ValueError("holdout_end must follow calib_end")

    return _calibration_frame(split.customer_calib), calib_end, holdout_end


def _calibration_frame(customer_calib: pd.DataFrame) -> pd.DataFrame:
    required = {"customer_key", "x", "t_x", "t_cal"}
    if not required.issubset(customer_calib.columns):
        raise ValueError("customer_calib must contain customer_key, x, t_x, and t_cal")
    frame = customer_calib.loc[:, ["customer_key", "x", "t_x", "t_cal"]].copy()
    if frame.empty:
        raise ValueError("customer_calib must contain at least one customer")
    if frame["customer_key"].isna().any() or frame["customer_key"].duplicated().any():
        raise ValueError("customer_calib customer_key values must be non-null and unique")

    try:
        values = frame.loc[:, ["x", "t_x", "t_cal"]].to_numpy(dtype=float)
    except (TypeError, ValueError) as exc:
        raise ValueError("customer_calib model features must be numeric") from exc
    if not np.isfinite(values).all():
        raise ValueError("customer_calib model features must be finite")
    x, t_x, t_cal = values.T
    if np.any(x < 0) or np.any(x != np.floor(x)):
        raise ValueError("x must contain non-negative integer frequencies")
    if np.any(t_x < 0) or np.any(t_cal < t_x):
        raise ValueError("customer_calib times must satisfy 0 <= t_x <= t_cal")
    frame.loc[:, ["x", "t_x", "t_cal"]] = values
    return frame


def forecast_split(
    fit: Mapping[str, object],
    split: ForecastSplit,
    *,
    gamma_fit: Mapping[str, float] | None = None,
) -> pd.DataFrame:
    """Forecast each calibration customer over the split's holdout horizon.

    ``fit`` contains a model ID and its ``params`` mapping, as returned by ``fit_map``
    or ``fit_mle`` with the model ID added. ``split`` carries the matching calibration
    frame and the calibration and holdout end dates. When ``gamma_fit`` is supplied,
    expected spend is forecast for repeat buyers with finite positive mean spend using the
    paired Gamma-Gamma parameters. Other customers have no monetary forecast.

    Basis: manuscript §3.2.6; Stage 2 SPEC §§4.4 and D2.7; T2.12.
    """
    frame, calib_end, holdout_end = _calibration_data(split)
    return forecast_horizon(
        fit,
        split.customer_calib,
        (holdout_end - calib_end).days / 7.0,
        split_id=split.split_id,
        gamma_fit=gamma_fit,
    )


def forecast_horizon(
    fit: Mapping[str, object],
    customer_data: pd.DataFrame,
    horizon_weeks: float,
    *,
    split_id: str,
    gamma_fit: Mapping[str, float] | None = None,
) -> pd.DataFrame:
    """Forecast a specified horizon in weeks, including fractional weeks.

    Basis: manuscript 3.2.6, 3.2.13; Stage 2 SPEC 4.8; T2.24, T2.26.
    """
    if not split_id or not np.isfinite(horizon_weeks) or horizon_weeks <= 0:
        raise ValueError("split_id and a finite positive horizon are required")
    try:
        model = fit["model"]
        params = fit["params"]
    except KeyError as exc:
        raise ValueError("fit must contain model and params") from exc
    if not isinstance(model, str) or model not in _MODELS:
        raise ValueError("model must be 'pareto_nbd', 'bg_nbd', or 'mbg_nbd'")
    if not isinstance(params, Mapping):
        raise ValueError("fit params must be a parameter mapping")
    names, expected_fn, alive_fn = _MODELS[model]
    if set(params) != set(names):
        raise ValueError(f"params for {model} must contain exactly: {', '.join(names)}")
    try:
        parameters = {name: float(params[name]) for name in names}
    except (TypeError, ValueError) as exc:
        raise ValueError("fit parameters must be numeric") from exc
    parameter_values = np.asarray(list(parameters.values()), dtype=float)
    if not np.isfinite(parameter_values).all() or np.any(parameter_values <= 0):
        raise ValueError("fit parameters must be finite and positive")

    frame = _calibration_frame(customer_data)
    x = frame["x"].to_numpy(dtype=float)
    t_x = frame["t_x"].to_numpy(dtype=float)
    t_cal = frame["t_cal"].to_numpy(dtype=float)
    expected = expected_fn(**parameters, x=x, t_x=t_x, t_cal=t_cal, t=horizon_weeks)
    alive = alive_fn(**parameters, x=x, t_x=t_x, t_cal=t_cal)
    expected = np.asarray(expected, dtype=float)
    alive = np.asarray(alive, dtype=float)
    if (
        not np.isfinite(expected).all()
        or np.any(expected < 0)
        or not np.isfinite(alive).all()
        or np.any((alive < 0) | (alive > 1))
    ):
        raise InvalidForecast("model returned invalid forecast values")

    result = pd.DataFrame(
        {
            "split_id": split_id,
            "customer_key": frame["customer_key"].to_numpy(copy=True),
            "expected_txn": expected,
            "p_alive": alive,
            "label": "deployment_unvalidated" if split_id == "full" else "validated_calibration",
        }
    )
    if gamma_fit is not None:
        if set(gamma_fit) != {"p", "q", "gamma"}:
            raise ValueError("gamma_fit must contain exactly p, q, and gamma")
        try:
            gamma_params = {name: float(gamma_fit[name]) for name in ("p", "q", "gamma")}
        except (TypeError, ValueError) as exc:
            raise ValueError("Gamma-Gamma parameters must be numeric") from exc
        gamma_values = np.asarray(list(gamma_params.values()), dtype=float)
        if not np.isfinite(gamma_values).all() or np.any(gamma_values <= 0):
            raise ValueError("Gamma-Gamma parameters must be finite and positive")
        if "m_x_amt" not in customer_data:
            raise ValueError("customer_calib must contain m_x_amt for expected spend")
        repeat = frame["x"].to_numpy(dtype=float) >= 1
        means = customer_data["m_x_amt"].to_numpy(dtype=float)
        eligible = repeat & np.isfinite(means) & (means > 0)
        n_missing = int(np.count_nonzero(repeat & ~eligible))
        if n_missing:
            log.warning(
                "No monetary forecast for %d repeat buyers with invalid mean spend", n_missing
            )
        expected_spend = np.full(len(frame), np.nan, dtype=float)
        expected_spend[eligible] = expected[eligible] * expected_m(
            **gamma_params,
            x=frame.loc[eligible, "x"].to_numpy(dtype=float),
            m_x=means[eligible],
        )
        if not np.isfinite(expected_spend[eligible]).all() or np.any(expected_spend[eligible] < 0):
            raise ValueError("model returned invalid expected spend values")
        result["expected_spend_amt"] = expected_spend
    return result
