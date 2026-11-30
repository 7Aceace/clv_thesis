from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.optimize import OptimizeResult, minimize

from clvpipe.stage2.likelihoods import _prep, ll_bgnbd, ll_mbgnbd, ll_pareto_nbd


@dataclass(frozen=True)
class _FitAttempt:
    """Store one optimizer start, including failures.

    Basis: Stage 2 SPEC Section 4.1; D2.12.
    """

    params: dict[str, float]
    loglik: float | None
    success: bool
    status: int
    message: str


def _negative_loglik(log_params, loglik_fn, x, t_x, t_cal):
    """Evaluate a fit objective, treating invalid optimizer proposals as failed.

    Basis: Stage 2 SPEC Section 4.1; D2.12.
    """
    with np.errstate(over="ignore", invalid="ignore"):
        parameters = np.exp(log_params)
    if not np.isfinite(parameters).all() or np.any(parameters <= 0):
        return np.inf
    try:
        value = -float(loglik_fn(*parameters, x, t_x, t_cal))
    except ValueError:
        return np.inf
    return value if np.isfinite(value) else np.inf


_MLE_MODELS: dict[str, tuple[tuple[str, ...], Callable[..., float]]] = {
    "pareto_nbd": (("r", "alpha", "s", "beta"), ll_pareto_nbd),
    "bg_nbd": (("r", "alpha", "a", "b"), ll_bgnbd),
    "mbg_nbd": (("r", "alpha", "a", "b"), ll_mbgnbd),
}


def fit_mle(
    model: str,
    data: Mapping[str, object] | pd.DataFrame,
    starts: Sequence[Mapping[str, float]],
) -> dict[str, object]:
    """Fit a Stage 2 transaction model by maximum likelihood from multiple starts.

    ``data`` uses the Stage 1 calibration-frame keys ``x``, ``t_x`` and
    ``t_cal``. Flat priors make the posterior maximum equal this MLE result.

    Basis: Stage 2 SPEC Sections 4.1 and 4.2; D2.12.
    """
    if model not in _MLE_MODELS:
        raise ValueError("model must be 'pareto_nbd', 'bg_nbd', or 'mbg_nbd'")
    if len(starts) < 2:
        raise ValueError("at least two starting points are required")

    names, loglik_fn = _MLE_MODELS[model]
    try:
        x, t_x, t_cal = _prep(data["x"], data["t_x"], data["t_cal"])
    except KeyError as exc:
        raise ValueError("data must contain x, t_x, and t_cal") from exc

    attempts: list[_FitAttempt] = []
    bounds = [(-20.0, 20.0)] * len(names)
    for index, start in enumerate(starts):
        if set(start) != set(names):
            raise ValueError(
                f"start {index} must contain exactly these parameters: {', '.join(names)}"
            )
        initial = np.asarray([start[name] for name in names], dtype=float)
        if not np.isfinite(initial).all() or np.any(initial <= 0):
            raise ValueError(f"start {index} parameters must be finite and positive")
        initial_params = dict(zip(names, (float(value) for value in initial), strict=True))
        try:
            result: OptimizeResult = minimize(
                _negative_loglik,
                np.log(initial),
                args=(loglik_fn, x, t_x, t_cal),
                method="L-BFGS-B",
                bounds=bounds,
            )
        except (FloatingPointError, OverflowError, RuntimeError, ValueError) as exc:
            attempts.append(_FitAttempt(initial_params, None, False, -1, str(exc)))
            continue

        with np.errstate(over="ignore", invalid="ignore"):
            parameters = np.exp(result.x)
        if (
            not np.isfinite(result.fun)
            or not np.isfinite(parameters).all()
            or np.any(parameters <= 0)
        ):
            attempts.append(
                _FitAttempt(initial_params, None, False, int(result.status), str(result.message))
            )
            continue
        attempts.append(
            _FitAttempt(
                dict(zip(names, (float(value) for value in parameters), strict=True)),
                float(-result.fun),
                bool(result.success),
                int(result.status),
                str(result.message),
            )
        )

    usable = [attempt for attempt in attempts if attempt.loglik is not None]
    if not usable:
        raise RuntimeError("all fit_mle starts produced non-finite log-likelihoods")
    converged = [attempt for attempt in usable if attempt.success]
    best = max(converged or usable, key=lambda attempt: attempt.loglik)
    if best.loglik is None:
        raise RuntimeError("the selected fit_mle attempt has no finite log-likelihood")
    return {
        "params": best.params,
        "loglik": best.loglik,
        "converged": best.success,
        "starts": [
            {
                "params": attempt.params,
                "loglik": attempt.loglik,
                "success": attempt.success,
                "status": attempt.status,
                "message": attempt.message,
            }
            for attempt in attempts
        ],
    }
