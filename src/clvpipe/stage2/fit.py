
from __future__ import annotations

import numpy as np
from scipy.optimize import minimize

from .likelihoods import bgnbd_loglik, gamma_gamma_loglik, pareto_loglik, prep


def _fit(neg_ll, start, names):
    res = minimize(lambda u: neg_ll(np.exp(u)), np.log(start), method="L-BFGS-B")
    if not np.isfinite(res.fun):
        raise RuntimeError("optimizer returned a non-finite value")
    out = dict(zip(names, np.exp(res.x)))
    out["loglik"] = float(-res.fun)
    out["converged"] = bool(res.success)
    return out


def fit_pareto_nbd(x, tx, T, start=(1.0, 1.0, 1.0, 1.0)):
    x, tx, T = prep(x, tx, T)
    return _fit(lambda th: -pareto_loglik(*th, x, tx, T), np.array(start), ["r", "alpha", "s", "beta"])


def fit_bgnbd(x, tx, T, start=(1.0, 1.0, 1.0, 1.0)):
    x, tx, T = prep(x, tx, T)
    return _fit(lambda th: -bgnbd_loglik(*th, x, tx, T), np.array(start), ["r", "alpha", "a", "b"])


def fit_gamma_gamma(mx, x, start=(1.0, 1.0, 1.0)):
    """Fit on customers with x >= 1 and mx > 0 only (rows failing this are dropped)."""
    mx, x = (np.asarray(v, dtype=float) for v in np.broadcast_arrays(mx, x))
    keep = (x >= 1) & (mx > 0)
    mx, x = mx[keep], x[keep]
    return _fit(lambda th: -gamma_gamma_loglik(*th, mx, x), np.array(start), ["p", "q", "gamma"])
