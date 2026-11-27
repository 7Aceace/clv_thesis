"""Maximum-likelihood fitting for the independent Stage 2 models."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
from scipy.optimize import minimize

from .likelihoods import ll_bgnbd, ll_pareto

_PARAMETERS = {
    "bgnbd": ("r", "alpha", "a", "b"),
    "paretonbd": ("r", "alpha", "s", "beta"),
}


def _model_key(model: str) -> str:
    key = model.lower().replace("/", "").replace("-", "").replace("_", "")
    if key not in _PARAMETERS:
        raise ValueError(f"unsupported model {model!r}; use 'bgnbd' or 'pareto_nbd'")
    return key


def _observations(data: Mapping[str, object]) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    try:
        x = np.asarray(data["x"], dtype=float)
        tx = np.asarray(data["tx"], dtype=float)
        tenure = np.asarray(data["T"], dtype=float)
    except KeyError as exc:
        raise ValueError("data must contain x, tx, and T columns") from exc
    if x.ndim != 1 or tx.ndim != 1 or tenure.ndim != 1:
        raise ValueError("x, tx, and T must be one-dimensional")
    if x.size == 0 or x.shape != tx.shape or x.shape != tenure.shape:
        raise ValueError("x, tx, and T must have the same non-zero length")
    if (
        not np.isfinite(x).all()
        or not np.isfinite(tx).all()
        or not np.isfinite(tenure).all()
        or (x < 0).any()
        or (x != np.floor(x)).any()
        or (tx < 0).any()
        or (tenure < tx).any()
    ):
        raise ValueError("data must have finite non-negative counts and valid times")
    return x.astype(np.int64), tx, tenure


def fit_mle(
    model: str,
    data: Mapping[str, object],
    starts: Sequence[Mapping[str, float]],
) -> dict[str, object]:
    """Fit a transaction model from multiple positive-parameter starting points.

    Parameters are optimized on the log scale with L-BFGS-B. The highest
    likelihood among converged starts is returned, with optimizer status
    details; if none converges, the best attempted point is still reported as
    non-converged.
    """
    key = _model_key(model)
    names = _PARAMETERS[key]
    if len(starts) < 2:
        raise ValueError("at least two starting points are required")
    x, tx, tenure = _observations(data)
    dataset_ll = ll_bgnbd if key == "bgnbd" else ll_pareto
    attempts: list[tuple[np.ndarray, float, object]] = []
    bounds = [(-20.0, 20.0)] * len(names)

    for index, start in enumerate(starts):
        if set(start) != set(names):
            raise ValueError(
                f"start {index} must contain exactly these parameters: {', '.join(names)}"
            )
        initial = np.asarray([start[name] for name in names], dtype=float)
        if not np.isfinite(initial).all() or (initial <= 0).any():
            raise ValueError(f"start {index} parameters must be finite and positive")

        def objective(log_params: np.ndarray) -> float:
            params = np.exp(log_params)
            return -dataset_ll(
                dict(zip(names, params, strict=True)),
                {"x": x, "tx": tx, "T": tenure},
            )

        result = minimize(
            objective,
            np.log(initial),
            method="L-BFGS-B",
            bounds=bounds,
        )
        point = np.exp(result.x)
        attempts.append((point, float(-result.fun), result))

    converged = [attempt for attempt in attempts if attempt[2].success]
    point, loglik, result = max(converged or attempts, key=lambda attempt: attempt[1])
    return {
        "params": dict(zip(names, map(float, point), strict=True)),
        "loglik": loglik,
        "status": {
            "success": bool(result.success),
            "status": int(result.status),
            "message": str(result.message),
            "iterations": int(result.nit),
            "attempts": len(attempts),
            "successful_attempts": len(converged),
        },
    }
