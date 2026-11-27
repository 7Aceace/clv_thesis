from __future__ import annotations

from collections.abc import Mapping, Sequence

import numpy as np
from scipy.optimize import minimize

from .likelihoods import bgnbd_loglik, gamma_gamma_loglik, pareto_loglik, prep

_MLE_MODELS = {
    "bgnbd": (("r", "alpha", "a", "b"), bgnbd_loglik),
    "paretonbd": (("r", "alpha", "s", "beta"), pareto_loglik),
}


def _fit(neg_ll, start, names):
    res = minimize(lambda u: neg_ll(np.exp(u)), np.log(start), method="L-BFGS-B")
    if not np.isfinite(res.fun):
        raise RuntimeError("optimizer returned a non-finite value")
    out = dict(zip(names, np.exp(res.x), strict=True))
    out["loglik"] = float(-res.fun)
    out["converged"] = bool(res.success)
    return out


def fit_mle(
    model: str,
    data: Mapping[str, object],
    starts: Sequence[Mapping[str, float]],
) -> dict[str, object]:
    """Fit BG/NBD or Pareto/NBD from multiple starts and return optimizer status."""
    model_key = model.lower().replace("/", "").replace("-", "").replace("_", "")
    if model_key not in _MLE_MODELS:
        raise ValueError(f"unsupported model {model!r}; use 'bgnbd' or 'pareto_nbd'")
    if len(starts) < 2:
        raise ValueError("at least two starting points are required")

    names, loglik_fn = _MLE_MODELS[model_key]
    try:
        x, tx, T = prep(data["x"], data["tx"], data["T"])
    except KeyError as exc:
        raise ValueError("data must contain x, tx, and T") from exc

    attempts = []
    bounds = [(-20.0, 20.0)] * len(names)
    for index, start in enumerate(starts):
        if set(start) != set(names):
            raise ValueError(
                f"start {index} must contain exactly these parameters: {', '.join(names)}"
            )
        initial = np.asarray([start[name] for name in names], dtype=float)
        if not np.isfinite(initial).all() or np.any(initial <= 0):
            raise ValueError(f"start {index} parameters must be finite and positive")
        result = minimize(
            lambda log_params: -loglik_fn(*np.exp(log_params), x, tx, T),
            np.log(initial),
            method="L-BFGS-B",
            bounds=bounds,
        )
        if not np.isfinite(result.fun):
            raise RuntimeError(f"optimizer start {index} returned a non-finite log-likelihood")
        attempts.append((result, float(-result.fun)))

    converged = [attempt for attempt in attempts if attempt[0].success]
    result, best_loglik = max(converged or attempts, key=lambda attempt: attempt[1])
    return {
        "params": dict(zip(names, np.exp(result.x), strict=True)),
        "loglik": best_loglik,
        "status": {
            "success": bool(result.success),
            "status": int(result.status),
            "message": str(result.message),
            "iterations": int(result.nit),
            "attempts": len(attempts),
            "successful_attempts": len(converged),
            "starts": [
                {
                    "success": bool(opt.success),
                    "status": int(opt.status),
                    "message": str(opt.message),
                    "loglik": loglik,
                }
                for opt, loglik in attempts
            ],
        },
    }


def _expanded_starts(names, start):
    base = np.asarray(start, dtype=float)
    if base.shape != (len(names),) or not np.isfinite(base).all() or np.any(base <= 0):
        raise ValueError("start parameters must be finite and positive")
    factors = (
        (1.0, 1.0, 1.0, 1.0),
        (0.5, 2.0, 0.5, 2.0),
        (2.0, 0.5, 2.0, 0.5),
        (0.75, 1.5, 1.5, 0.75),
        (1.5, 0.75, 0.75, 1.5),
    )
    return [dict(zip(names, base * scale, strict=True)) for scale in factors]


def _legacy_mle_result(model, x, tx, T, start):
    names, _ = _MLE_MODELS[model]
    result = fit_mle(
        model,
        {"x": x, "tx": tx, "T": T},
        _expanded_starts(names, start),
    )
    return {
        **result["params"],
        "loglik": result["loglik"],
        "converged": result["status"]["success"],
        "status": result["status"],
    }


def fit_pareto_nbd(x, tx, T, start=(1.0, 1.0, 1.0, 1.0)):
    x, tx, T = prep(x, tx, T)
    return _legacy_mle_result("paretonbd", x, tx, T, start)


def fit_bgnbd(x, tx, T, start=(1.0, 1.0, 1.0, 1.0)):
    x, tx, T = prep(x, tx, T)
    return _legacy_mle_result("bgnbd", x, tx, T, start)


def fit_gamma_gamma(mx, x, start=(1.0, 1.0, 1.0)):
    """Fit on customers with x >= 1 and mx > 0 only (rows failing this are dropped)."""
    mx, x = (np.asarray(v, dtype=float) for v in np.broadcast_arrays(mx, x))
    keep = (x >= 1) & (mx > 0)
    mx, x = mx[keep], x[keep]
    return _fit(lambda th: -gamma_gamma_loglik(*th, mx, x), np.array(start), ["p", "q", "gamma"])
