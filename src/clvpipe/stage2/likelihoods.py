from __future__ import annotations

import numpy as np
from scipy.special import betaln, gammaln, hyp2f1


def prep(x, tx, T):
    x, tx, T = (np.array(v, dtype=float) for v in np.broadcast_arrays(x, tx, T))
    if np.any(x < 0) or np.any(x != np.floor(x)):
        raise ValueError("x must contain non-negative integer frequencies")
    if np.any(tx < 0) or np.any(tx > T):
        raise ValueError("times must satisfy 0 <= tx <= T")
    return x, tx, T


def check_positive(**kw):
    for k, v in kw.items():
        if not v > 0:
            raise ValueError(f"parameter {k} must be > 0, got {v}")


def pareto_logAO(r, alpha, s, beta, x, tx, T):
    n = r + s + x
    if alpha >= beta:
        base, d = alpha, alpha - beta
        second = s + 1.0
    else:
        second = r + x
        base, d = beta, beta - alpha
    with np.errstate(divide="ignore", invalid="ignore"):
        l1 = np.log(hyp2f1(n, second, n + 1.0, d / (base + tx))) - n * np.log(base + tx)
        l2 = np.log(hyp2f1(n, second, n + 1.0, d / (base + T))) - n * np.log(base + T)

        return l1 + np.log(-np.expm1(l2 - l1))


def pareto_terms(r, alpha, s, beta, x, tx, T):
    logL1 = -(r + x) * np.log(alpha + T) - s * np.log(beta + T)
    logL2 = np.log(s / (r + s + x)) + pareto_logAO(r, alpha, s, beta, x, tx, T)

    return logL1, logL2


def pareto_loglik_i(r, alpha, s, beta, x, tx, T):
    check_positive(r=r, alpha=alpha, s=s, beta=beta)
    x, tx, T = prep(x, tx, T)
    l1, l2 = pareto_terms(r, alpha, s, beta, x, tx, T)
    const = gammaln(r + x) + r * np.log(alpha) + s * np.log(beta) - gammaln(r)

    return const + np.logaddexp(l1, l2)


def pareto_loglik(r, alpha, s, beta, x, tx, T):
    return float(np.sum(pareto_loglik_i(r, alpha, s, beta, x, tx, T)))


def pareto_palive(r, alpha, s, beta, x, tx, T):
    check_positive(r=r, alpha=alpha, s=s, beta=beta)
    x, tx, T = prep(x, tx, T)
    l1, l2 = pareto_terms(r, alpha, s, beta, x, tx, T)

    return np.exp(l1 - np.logaddexp(l1, l2))


def pareto_expected_purchases(r, alpha, s, beta, x, tx, T, t):
    check_positive(r=r, alpha=alpha, s=s, beta=beta)
    if s == 1:
        raise ValueError("Expected purchases under Pareto/NBD are undefined when s == 1")
    x, tx, T = prep(x, tx, T)
    t = np.asarray(t, dtype=float)
    rate = (r + x) * (beta + T) / ((alpha + T) * (s - 1.0))
    window = -np.expm1((s - 1.0) * (np.log(beta + T) - np.log(beta + T + t)))

    return rate * window * pareto_palive(r, alpha, s, beta, x, tx, T)


def bgnbd_terms(r, alpha, a, b, x, tx, T):
    bb = np.where(x > 0, b + x - 1.0, 1.0)
    logL1 = betaln(a, b + x) - betaln(a, b) - (r + x) * np.log(alpha + T)
    logL2 = betaln(a + 1.0, bb) - betaln(a, b) - (r + x) * np.log(alpha + tx)
    logL2 = np.where(x > 0, logL2, -np.inf)

    return logL1, logL2


def bgnbd_loglik_i(r, alpha, a, b, x, tx, T):
    check_positive(r=r, alpha=alpha, a=a, b=b)
    x, tx, T = prep(x, tx, T)
    l1, l2 = bgnbd_terms(r, alpha, a, b, x, tx, T)
    const = gammaln(r + x) + r * np.log(alpha) - gammaln(r)

    return const + np.logaddexp(l1, l2)


def bgnbd_loglik(r, alpha, a, b, x, tx, T):
    return float(np.sum(bgnbd_loglik_i(r, alpha, a, b, x, tx, T)))


def bgnbd_palive(r, alpha, a, b, x, tx, T):
    check_positive(r=r, alpha=alpha, a=a, b=b)
    x, tx, T = prep(x, tx, T)
    l1, l2 = bgnbd_terms(r, alpha, a, b, x, tx, T)

    return np.exp(l1 - np.logaddexp(l1, l2))


def bgnbd_expected_purchases(r, alpha, a, b, x, tx, T, t):
    check_positive(r=r, alpha=alpha, a=a, b=b)
    if a == 1:
        raise ValueError("Expected purchases under BG/NBD are undefined when a == 1")
    x, tx, T = prep(x, tx, T)
    t = np.asarray(t, dtype=float)
    z = t / (alpha + T + t)
    ratio = np.exp((r + x) * (np.log(alpha + T) - np.log(alpha + T + t)))
    bracket = 1.0 - ratio * hyp2f1(r + x, b + x, a + b + x - 1.0, z)

    return (a + b + x - 1.0) / (a - 1.0) * bracket * bgnbd_palive(r, alpha, a, b, x, tx, T)


def gamma_gamma_loglik_i(p, q, gamma, mx, x):
    check_positive(p=p, q=q, gamma=gamma)
    mx, x = (np.asarray(v, dtype=float) for v in np.broadcast_arrays(mx, x))
    if np.any(x < 1) or np.any(mx <= 0):
        raise ValueError("Gamma-Gamma needs x >= 1 and mx > 0")
    px = p * x
    return (
        gammaln(px + q)
        - gammaln(px)
        - gammaln(q)
        + q * np.log(gamma)
        + (px - 1.0) * np.log(mx)
        + px * np.log(x)
        - (px + q) * np.log(gamma + mx * x)
    )


def gamma_gamma_loglik(p, q, gamma, mx, x):
    return float(np.sum(gamma_gamma_loglik_i(p, q, gamma, mx, x)))


def gamma_gamma_expected_monetary_value(p, q, gamma, mx, x):
    check_positive(p=p, q=q, gamma=gamma)
    if q <= 1:
        raise ValueError("Expected monetary value needs q > 1")
    mx, x = (np.asarray(v, dtype=float) for v in np.broadcast_arrays(mx, x))
    px = p * x
    w_pop = (q - 1.0) / (px + q - 1.0)
    w_own = px / (px + q - 1.0)
    return w_pop * (p * gamma / (q - 1.0)) + w_own * mx


def gamma_gamma_population_mean(p, q, gamma):
    return p * gamma / (q - 1.0)


def ll_pareto_i(r, alpha, s, beta, x, tx, T):
    return pareto_loglik_i(r, alpha, s, beta, x, tx, T)


def ll_pareto(r, alpha, s, beta, x, tx, T):
    return pareto_loglik(r, alpha, s, beta, x, tx, T)


def expected_y_pareto(r, alpha, s, beta, x, tx, T, t):
    return pareto_expected_purchases(r, alpha, s, beta, x, tx, T, t)


def p_alive_pareto(r, alpha, s, beta, x, tx, T):
    return pareto_palive(r, alpha, s, beta, x, tx, T)


def ll_bgnbd_i(r, alpha, a, b, x, tx, T):
    return bgnbd_loglik_i(r, alpha, a, b, x, tx, T)


def ll_bgnbd(r, alpha, a, b, x, tx, T):
    return bgnbd_loglik(r, alpha, a, b, x, tx, T)


def expected_y_bgnbd(r, alpha, a, b, x, tx, T, t):
    return bgnbd_expected_purchases(r, alpha, a, b, x, tx, T, t)


def p_alive_bgnbd(r, alpha, a, b, x, tx, T):
    return bgnbd_palive(r, alpha, a, b, x, tx, T)


def clv(
    expected_purchases_fn, expected_value, margin, horizon_periods, period_length, discount_rate
):
    total = 0.0
    prev = 0.0

    for k in range(1, horizon_periods + 1):
        cur = expected_purchases_fn(k * period_length)
        total = total + (cur - prev) / (1.0 + discount_rate) ** k
        prev = cur
    return margin * np.asarray(expected_value) * total
