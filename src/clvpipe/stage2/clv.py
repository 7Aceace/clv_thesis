"""Independent discounted CLV and its PyMC-Marketing cross-check (SPEC 4.8)."""

from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np
import pandas as pd
from pymc_marketing.clv.utils import DAYS_IN_MONTH, DAYS_IN_WEEK, customer_lifetime_value

from clvpipe.stage2.forecast import _MODELS, _calibration_frame
from clvpipe.stage2.likelihoods import expected_m

# Basis: PyMC-Marketing customer_lifetime_value uses its own month length; T2.25.
MONTH_WEEKS = DAYS_IN_MONTH / DAYS_IN_WEEK


def monthly_rate(*, annual_rate: float | None = None, monthly_rate: float | None = None) -> float:
    """Convert an explicitly supplied annual or monthly rate.

    Basis: D2.8; Stage 2 SPEC 4.8.
    """
    if (annual_rate is None) == (monthly_rate is None):
        raise ValueError("provide exactly one of annual_rate and monthly_rate")
    try:
        rate = float(annual_rate if annual_rate is not None else monthly_rate)
    except (TypeError, ValueError) as exc:
        raise ValueError("discount rate must be finite and nonnegative") from exc
    if not math.isfinite(rate) or rate < 0:
        raise ValueError("discount rate must be finite and nonnegative")
    return math.expm1(math.log1p(rate) / 12) if annual_rate is not None else rate


def clv(
    fit: Mapping[str, object],
    gg_fit: Mapping[str, float],
    data: pd.DataFrame,
    months: int,
    d: float,
) -> np.ndarray:
    """Compute Equation 9 with margin 1 for customers with usable repeat spend.

    Basis: manuscript 3.1.5, Equation 9; Stage 2 SPEC 4.8; D2.4.
    """
    d = monthly_rate(monthly_rate=d)
    if isinstance(months, bool) or not isinstance(months, int) or months <= 0:
        raise ValueError("months must be a positive integer")
    frame = _calibration_frame(data)
    if "m_x_amt" not in data:
        raise ValueError("data must contain m_x_amt")
    model, params = fit["model"], fit["params"]
    if model not in _MODELS or not isinstance(params, Mapping):
        raise ValueError("invalid transaction fit")
    names, expected, _ = _MODELS[model]
    if set(params) != set(names):
        raise ValueError("invalid transaction parameters")
    parameters = {key: float(params[key]) for key in names}
    if not np.isfinite(list(parameters.values())).all() or min(parameters.values()) <= 0:
        raise ValueError("invalid transaction parameters")
    if set(gg_fit) != {"p", "q", "gamma"}:
        raise ValueError("invalid Gamma-Gamma parameters")
    gg = {key: float(gg_fit[key]) for key in ("p", "q", "gamma")}
    if not np.isfinite(list(gg.values())).all() or min(gg.values()) <= 0 or gg["q"] <= 1:
        raise ValueError("Gamma-Gamma parameters must be positive and q > 1")
    means = data["m_x_amt"].to_numpy(dtype=float)
    eligible = (frame["x"].to_numpy(dtype=float) >= 1) & np.isfinite(means) & (means > 0)
    result = np.full(len(frame), np.nan)
    if not eligible.any():
        return result
    x, tx, tc = (frame.loc[eligible, col].to_numpy(dtype=float) for col in ("x", "t_x", "t_cal"))
    spend = expected_m(**gg, x=x, m_x=means[eligible])
    total = np.zeros(len(x))
    previous = np.zeros(len(x))
    for month in range(1, months + 1):
        current = np.asarray(expected(**parameters, x=x, t_x=tx, t_cal=tc, t=month * MONTH_WEEKS))
        total += (current - previous) * spend * math.exp(-month * math.log1p(d))
        previous = current
    if not np.isfinite(total).all() or np.any(total < 0):
        raise ValueError("invalid CLV")
    result[eligible] = total
    return result


def verify_library(
    model: object,
    data: pd.DataFrame,
    gg_fit: Mapping[str, float],
    values: np.ndarray,
    *,
    months: int,
    d: float,
) -> None:
    """Refuse output if the independent result differs by more than 1e-6 relative.

    Basis: Stage 2 SPEC 4.8; T2.25.
    """
    eligible = np.isfinite(values)
    if not eligible.any():
        return
    subset = data.loc[eligible]
    library_data = pd.DataFrame(
        {
            "customer_id": np.arange(len(subset)),
            "frequency": subset["x"].to_numpy(dtype=float),
            "recency": subset["t_x"].to_numpy(dtype=float),
            "T": subset["t_cal"].to_numpy(dtype=float),
            "future_spend": expected_m(
                **gg_fit,
                x=subset["x"].to_numpy(dtype=float),
                m_x=subset["m_x_amt"].to_numpy(dtype=float),
            ),
        }
    )
    library = customer_lifetime_value(
        model, library_data, future_t=months, discount_rate=d, time_unit="W"
    )
    actual = np.asarray(library.sel(customer_id=library_data["customer_id"].to_numpy())).reshape(-1)
    if not np.allclose(values[eligible], actual, rtol=1e-6, atol=1e-10):
        raise ValueError("independent CLV disagrees with PyMC-Marketing")
