"""Independent NumPy/SciPy likelihoods and conditional expectations for Stage 2."""

from __future__ import annotations

import numpy as np
from scipy.special import betaln, gammaln, gammasgn, hyp2f1, logsumexp


def _validate_observation(x: int, tx: float, T: float) -> None:
    if isinstance(x, bool) or int(x) != x or x < 0:
        raise ValueError("x must be a non-negative integer")
    if not np.isfinite(tx) or not np.isfinite(T) or tx < 0 or tx > T:
        raise ValueError("times must be finite and satisfy 0 <= tx <= T")


def _positive_parameters(**params: float) -> None:
    if any(not np.isfinite(value) or value <= 0 for value in params.values()):
        raise ValueError("model parameters must be finite and positive")


def ll_pareto_i(
    r: float, alpha: float, s: float, beta: float, x: int, tx: float, T: float
) -> float:
    """Pareto/NBD individual log-likelihood (Fader and Hardie, note 008)."""
    _positive_parameters(r=r, alpha=alpha, s=s, beta=beta)
    _validate_observation(x, tx, T)
    order = r + x + s
    constant = gammaln(r + x) - gammaln(r) + r * np.log(alpha) + s * np.log(beta)

    def primitive(time: float) -> float:
        rate = alpha + time
        z = (alpha - beta) / rate
        return rate ** (-order) / order * hyp2f1(order, s + 1.0, order + 1.0, z)

    alive = np.exp(-(r + x) * np.log(alpha + T) - s * np.log(beta + T))
    dead_integral = primitive(tx) - primitive(T)
    dead = s * dead_integral
    if dead < 0 or not np.isfinite(dead):
        raise FloatingPointError("Pareto/NBD dropout likelihood term is not finite and positive")
    log_dead = np.log(dead) if dead > 0 else -np.inf
    return float(constant + logsumexp([np.log(alive), log_dead]))


def ll_bgnbd_i(r: float, alpha: float, a: float, b: float, x: int, tx: float, T: float) -> float:
    """BG/NBD individual log-likelihood (Fader, Hardie and Lee, 2005)."""
    _positive_parameters(r=r, alpha=alpha, a=a, b=b)
    _validate_observation(x, tx, T)
    if x == 0:
        return float(r * (np.log(alpha) - np.log(alpha + T)))

    exponent = r + x
    log_dropout_odds = (
        np.log(a) - np.log(b + x - 1.0) + exponent * (np.log(alpha + T) - np.log(alpha + tx))
    )
    return float(
        gammaln(r + x)
        - gammaln(r)
        + r * np.log(alpha)
        + betaln(a, b + x)
        - betaln(a, b)
        - exponent * np.log(alpha + T)
        + np.logaddexp(0.0, log_dropout_odds)
    )


def p_alive_pareto(
    r: float, alpha: float, s: float, beta: float, x: int, tx: float, T: float
) -> float:
    """Return P(alive at T | x, tx, T) for Pareto/NBD (Equation 4)."""
    _positive_parameters(r=r, alpha=alpha, s=s, beta=beta)
    _validate_observation(x, tx, T)
    alive_ll = (
        gammaln(r + x)
        - gammaln(r)
        + r * np.log(alpha)
        + s * np.log(beta)
        - (r + x) * np.log(alpha + T)
        - s * np.log(beta + T)
    )
    return float(np.exp(alive_ll - ll_pareto_i(r, alpha, s, beta, x, tx, T)))


def p_alive_bgnbd(r: float, alpha: float, a: float, b: float, x: int, tx: float, T: float) -> float:
    """Return P(alive at T | x, tx, T) for BG/NBD (Equation 7)."""
    _positive_parameters(r=r, alpha=alpha, a=a, b=b)
    _validate_observation(x, tx, T)
    if x == 0:
        return 1.0
    log_odds = np.log(a) - np.log(b + x - 1.0) + (r + x) * (np.log(alpha + T) - np.log(alpha + tx))
    return float(np.exp(-np.logaddexp(0.0, log_odds)))


def expected_y_pareto(
    r: float,
    alpha: float,
    s: float,
    beta: float,
    x: int,
    tx: float,
    T: float,
    t: float,
) -> float:
    """Expected future purchases over t for Pareto/NBD (Equation 5)."""
    _positive_parameters(r=r, alpha=alpha, s=s, beta=beta)
    _validate_observation(x, tx, T)
    if s == 1.0:
        raise ValueError("expected purchases are undefined by this form when s == 1")
    if not np.isfinite(t) or t < 0:
        raise ValueError("t must be finite and non-negative")
    if t == 0:
        return 0.0

    power_difference = (beta + T) ** (1 - s) - (beta + T + t) ** (1 - s)
    if power_difference == 0.0:
        return 0.0
    log_numerator = (
        gammaln(r + x + 1)
        - gammaln(r)
        + r * np.log(alpha)
        - (r + x + 1) * np.log(alpha + T)
        + s * np.log(beta)
        + gammaln(s - 1)
        - gammaln(s)
        + np.log(abs(power_difference))
    )
    sign = gammasgn(s - 1) * np.sign(power_difference)
    result = np.exp(log_numerator - ll_pareto_i(r, alpha, s, beta, x, tx, T))
    return float(result * sign)


def expected_y_bgnbd(
    r: float,
    alpha: float,
    a: float,
    b: float,
    x: int,
    tx: float,
    T: float,
    t: float,
) -> float:
    """Expected future purchases over t for BG/NBD (Equation 6)."""
    _positive_parameters(r=r, alpha=alpha, a=a, b=b)
    _validate_observation(x, tx, T)
    if a == 1.0:
        raise ValueError("expected purchases are undefined by this form when a == 1")
    if not np.isfinite(t) or t < 0:
        raise ValueError("t must be finite and non-negative")
    if t == 0:
        return 0.0
    c = a + b + x - 1.0
    if c <= 0:
        raise ValueError("a + b + x must exceed 1 for the BG/NBD forecast formula")
    ratio = (alpha + T) / (alpha + T + t)
    value = (c / (a - 1.0)) * (
        1.0 - ratio ** (r + x) * hyp2f1(r + x, b + x, c, t / (alpha + T + t))
    )
    return float(value * p_alive_bgnbd(r, alpha, a, b, x, tx, T))


def ll_pareto(params: dict[str, float], data: dict[str, np.ndarray]) -> float:
    """Sum the Pareto/NBD individual log-likelihoods for an RFM-T dataset."""
    r, alpha, s, beta = (params[name] for name in ("r", "alpha", "s", "beta"))
    _positive_parameters(r=r, alpha=alpha, s=s, beta=beta)
    x = np.asarray(data["x"], dtype=float)
    tx = np.asarray(data["tx"], dtype=float)
    tenure = np.asarray(data["T"], dtype=float)
    if (
        x.ndim != 1
        or tx.shape != x.shape
        or tenure.shape != x.shape
        or x.size == 0
        or not np.isfinite(x).all()
        or not np.isfinite(tx).all()
        or not np.isfinite(tenure).all()
        or (x < 0).any()
        or (x != np.floor(x)).any()
        or (tx < 0).any()
        or (tenure < tx).any()
    ):
        raise ValueError("data must have finite counts and times with 0 <= tx <= T")

    order = r + x + s
    z_tx = (alpha - beta) / (alpha + tx)
    z_t = (alpha - beta) / (alpha + tenure)
    primitive_tx = (alpha + tx) ** (-order) / order * hyp2f1(order, s + 1.0, order + 1.0, z_tx)
    primitive_t = (alpha + tenure) ** (-order) / order * hyp2f1(order, s + 1.0, order + 1.0, z_t)
    dead = s * (primitive_tx - primitive_t)
    if (dead < 0).any() or not np.isfinite(dead).all():
        raise FloatingPointError("Pareto/NBD dropout likelihood term is not finite and positive")
    alive = np.exp(-(r + x) * np.log(alpha + tenure) - s * np.log(beta + tenure))
    log_dead = np.full_like(dead, -np.inf)
    positive_dead = dead > 0
    log_dead[positive_dead] = np.log(dead[positive_dead])
    return float(
        np.sum(
            gammaln(r + x)
            - gammaln(r)
            + r * np.log(alpha)
            + s * np.log(beta)
            + logsumexp(np.stack((np.log(alive), log_dead)), axis=0)
        )
    )


def ll_bgnbd(params: dict[str, float], data: dict[str, np.ndarray]) -> float:
    """Sum the BG/NBD individual log-likelihoods for an RFM-T dataset."""
    r, alpha, a, b = (params[name] for name in ("r", "alpha", "a", "b"))
    _positive_parameters(r=r, alpha=alpha, a=a, b=b)
    x = np.asarray(data["x"], dtype=float)
    tx = np.asarray(data["tx"], dtype=float)
    tenure = np.asarray(data["T"], dtype=float)
    if (
        x.ndim != 1
        or tx.shape != x.shape
        or tenure.shape != x.shape
        or x.size == 0
        or not np.isfinite(x).all()
        or not np.isfinite(tx).all()
        or not np.isfinite(tenure).all()
        or (x < 0).any()
        or (x != np.floor(x)).any()
        or (tx < 0).any()
        or (tenure < tx).any()
    ):
        raise ValueError("data must have finite counts and times with 0 <= tx <= T")

    repeated = x > 0
    values = np.full_like(x, r * (np.log(alpha) - np.log(alpha + tenure)))
    if repeated.any():
        count = x[repeated]
        exponent = r + count
        log_odds = (
            np.log(a)
            - np.log(b + count - 1.0)
            + exponent * (np.log(alpha + tenure[repeated]) - np.log(alpha + tx[repeated]))
        )
        values[repeated] = (
            gammaln(r + count)
            - gammaln(r)
            + r * np.log(alpha)
            + betaln(a, b + count)
            - betaln(a, b)
            - exponent * np.log(alpha + tenure[repeated])
            + np.logaddexp(0.0, log_odds)
        )
    return float(np.sum(values))
