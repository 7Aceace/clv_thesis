from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass

import numpy as np
from scipy.optimize import OptimizeResult, minimize
from scipy.special import betaln, gammaln, hyp2f1


def _prep(x, t_x, t_cal):
    """Broadcast and validate the Stage 1 calibration-frame inputs.

    Basis: Stage 1 schema ``customer_calib``; Stage 2 SPEC Section 4.1.
    """
    x, t_x, t_cal = (
        np.array(value, dtype=float) for value in np.broadcast_arrays(x, t_x, t_cal)
    )
    if np.any(x < 0) or np.any(x != np.floor(x)):
        raise ValueError("x must contain non-negative integer frequencies")
    if np.any(t_x < 0) or np.any(t_x > t_cal):
        raise ValueError("times must satisfy 0 <= t_x <= t_cal")
    return x, t_x, t_cal


def _check_positive(**parameters):
    """Reject model parameters outside their positive support.

    Basis: Stage 2 SPEC Section 4.1; parameter domains in Fader, Hardie and Lee (2005).
    """
    for name, value in parameters.items():
        if not value > 0:
            raise ValueError(f"parameter {name} must be > 0, got {value}")


def _pareto_log_a0(r, alpha, s, beta, x, t_x, t_cal):
    """Evaluate the two A0 forms for the Pareto/NBD likelihood.

    Basis: Fader, Hardie and Lee (2005), note 008, Eq. 5; Stage 2 SPEC Section 4.1.
    """
    n = r + s + x
    if alpha >= beta:
        base, difference = alpha, alpha - beta
        second = s + 1.0
    else:
        base, difference = beta, beta - alpha
        second = r + x
    with np.errstate(divide="ignore", invalid="ignore"):
        at_recency = np.log(
            hyp2f1(n, second, n + 1.0, difference / (base + t_x))
        ) - n * np.log(base + t_x)
        at_calibration = np.log(
            hyp2f1(n, second, n + 1.0, difference / (base + t_cal))
        ) - n * np.log(base + t_cal)
        return at_recency + np.log(-np.expm1(at_calibration - at_recency))


def _pareto_terms(r, alpha, s, beta, x, t_x, t_cal):
    """Return the two log terms in the Pareto/NBD likelihood.

    Basis: Fader, Hardie and Lee (2005), note 008, Eq. 5.
    """
    alive = -(r + x) * np.log(alpha + t_cal) - s * np.log(beta + t_cal)
    dropout = np.log(s / (r + s + x)) + _pareto_log_a0(
        r, alpha, s, beta, x, t_x, t_cal
    )
    return alive, dropout


def _pareto_loglik_i(r, alpha, s, beta, x, t_x, t_cal):
    """Compute each customer's Pareto/NBD log-likelihood contribution.

    Basis: Fader, Hardie and Lee (2005), note 008, Eq. 5.
    """
    _check_positive(r=r, alpha=alpha, s=s, beta=beta)
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    alive, dropout = _pareto_terms(r, alpha, s, beta, x, t_x, t_cal)
    constant = gammaln(r + x) + r * np.log(alpha) + s * np.log(beta) - gammaln(r)
    return constant + np.logaddexp(alive, dropout)


def ll_pareto_nbd(r, alpha, s, beta, x, t_x, t_cal):
    """Return the summed Pareto/NBD log-likelihood for a calibration frame.

    Basis: Fader, Hardie and Lee (2005), note 008, Eq. 5; Stage 2 SPEC Section 4.1.
    """
    return float(np.sum(_pareto_loglik_i(r, alpha, s, beta, x, t_x, t_cal)))


def p_alive_pareto_nbd(r, alpha, s, beta, x, t_x, t_cal):
    """Return each customer's conditional probability of being alive.

    Basis: Stage 2 SPEC Section 4.1, Eq. 4; Fader, Hardie and Lee (2005), Section 3.1.4.
    """
    _check_positive(r=r, alpha=alpha, s=s, beta=beta)
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    alive, dropout = _pareto_terms(r, alpha, s, beta, x, t_x, t_cal)
    return np.exp(alive - np.logaddexp(alive, dropout))


def expected_y_pareto_nbd(r, alpha, s, beta, x, t_x, t_cal, t):
    """Return expected future purchases during horizon ``t``.

    Basis: Stage 2 SPEC Section 4.1, Eq. 5; Fader, Hardie and Lee (2005), Section 3.1.4.
    """
    _check_positive(r=r, alpha=alpha, s=s, beta=beta)
    if s == 1:
        raise ValueError("Expected purchases under Pareto/NBD are undefined when s == 1")
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    t = np.asarray(t, dtype=float)
    rate = (r + x) * (beta + t_cal) / ((alpha + t_cal) * (s - 1.0))
    window = -np.expm1(
        (s - 1.0) * (np.log(beta + t_cal) - np.log(beta + t_cal + t))
    )
    return rate * window * p_alive_pareto_nbd(r, alpha, s, beta, x, t_x, t_cal)


def _bgnbd_terms(r, alpha, a, b, x, t_x, t_cal):
    """Return the two log terms in the BG/NBD likelihood.

    Basis: Fader, Hardie and Lee (2005), Marketing Science, Section 3.1.5.
    """
    b_adjusted = np.where(x > 0, b + x - 1.0, 1.0)
    alive = betaln(a, b + x) - betaln(a, b) - (r + x) * np.log(alpha + t_cal)
    dropout = (
        betaln(a + 1.0, b_adjusted)
        - betaln(a, b)
        - (r + x) * np.log(alpha + t_x)
    )
    dropout = np.where(x > 0, dropout, -np.inf)
    return alive, dropout


def _bgnbd_loglik_i(r, alpha, a, b, x, t_x, t_cal):
    """Compute each customer's BG/NBD log-likelihood contribution.

    Basis: Fader, Hardie and Lee (2005), Marketing Science, Section 3.1.5.
    """
    _check_positive(r=r, alpha=alpha, a=a, b=b)
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    alive, dropout = _bgnbd_terms(r, alpha, a, b, x, t_x, t_cal)
    constant = gammaln(r + x) + r * np.log(alpha) - gammaln(r)
    return constant + np.logaddexp(alive, dropout)


def ll_bgnbd(r, alpha, a, b, x, t_x, t_cal):
    """Return the summed BG/NBD log-likelihood for a calibration frame.

    Basis: Fader, Hardie and Lee (2005), Marketing Science, Section 3.1.5; Stage 2 SPEC Section 4.1.
    """
    return float(np.sum(_bgnbd_loglik_i(r, alpha, a, b, x, t_x, t_cal)))


def p_alive_bgnbd(r, alpha, a, b, x, t_x, t_cal):
    """Return each customer's conditional probability of being alive.

    Basis: Stage 2 SPEC Section 4.1, Eq. 7; Fader, Hardie and Lee (2005), Section 3.1.5.
    """
    _check_positive(r=r, alpha=alpha, a=a, b=b)
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    alive, dropout = _bgnbd_terms(r, alpha, a, b, x, t_x, t_cal)
    return np.exp(alive - np.logaddexp(alive, dropout))


def expected_y_bgnbd(r, alpha, a, b, x, t_x, t_cal, t):
    """Return expected future purchases during horizon ``t``.

    Basis: Stage 2 SPEC Section 4.1, Eq. 6; Fader, Hardie and Lee (2005), Section 3.1.5.
    """
    _check_positive(r=r, alpha=alpha, a=a, b=b)
    if a == 1:
        raise ValueError("Expected purchases under BG/NBD are undefined when a == 1")
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    t = np.asarray(t, dtype=float)
    z = t / (alpha + t_cal + t)
    ratio = np.exp((r + x) * (np.log(alpha + t_cal) - np.log(alpha + t_cal + t)))
    bracket = 1.0 - ratio * hyp2f1(r + x, b + x, a + b + x - 1.0, z)
    return (
        (a + b + x - 1.0)
        / (a - 1.0)
        * bracket
        * p_alive_bgnbd(r, alpha, a, b, x, t_x, t_cal)
    )


def _mbgnbd_loglik_i(r, alpha, a, b, x, t_x, t_cal):
    """Compute each customer's modified BG/NBD log-likelihood contribution.

    Basis: Batislam, Denizel and Filiztekin (2007), Eq. 4; Stage 2 SPEC Section 4.1.
    """
    _check_positive(r=r, alpha=alpha, a=a, b=b)
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    p_x = r + x
    log_alive = (
        gammaln(p_x)
        - gammaln(r)
        + r * np.log(alpha)
        + betaln(a, b + x + 1.0)
        - betaln(a, b)
        - p_x * np.log(alpha + t_cal)
    )
    log_dropout_ratio = (
        np.log(a)
        - np.log(b + x)
        + p_x * (np.log(alpha + t_cal) - np.log(alpha + t_x))
    )
    return log_alive + np.logaddexp(0.0, log_dropout_ratio)


def ll_mbgnbd(r, alpha, a, b, x, t_x, t_cal):
    """Return the summed modified BG/NBD log-likelihood.

    Basis: Batislam, Denizel and Filiztekin (2007), Eq. 4; Stage 2 SPEC Section 4.1.
    """
    return float(np.sum(_mbgnbd_loglik_i(r, alpha, a, b, x, t_x, t_cal)))


def p_alive_mbgnbd(r, alpha, a, b, x, t_x, t_cal):
    """Return each customer's conditional probability of being alive.

    Basis: Batislam, Denizel and Filiztekin (2007), Eq. 5; Stage 2 SPEC Section 4.1.
    """
    _check_positive(r=r, alpha=alpha, a=a, b=b)
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    log_dropout_ratio = (
        np.log(a)
        - np.log(b + x)
        + (r + x) * (np.log(alpha + t_cal) - np.log(alpha + t_x))
    )
    return np.exp(-np.logaddexp(0.0, log_dropout_ratio))


def expected_y_mbgnbd(r, alpha, a, b, x, t_x, t_cal, t):
    """Return expected future purchases during horizon ``t``.

    Basis: Batislam, Denizel and Filiztekin (2007), Eq. 6; Stage 2 SPEC Section 4.1.
    """
    _check_positive(r=r, alpha=alpha, a=a, b=b)
    if a <= 1:
        raise ValueError("Expected purchases under MBG/NBD need a > 1")
    x, t_x, t_cal = _prep(x, t_x, t_cal)
    t = np.asarray(t, dtype=float)
    shape = r + x
    z = t / (alpha + t_cal + t)
    time_ratio = np.exp(
        shape * (np.log(alpha + t_cal) - np.log(alpha + t_cal + t))
    )
    future_if_alive = (
        (a + b + x)
        / (a - 1.0)
        * (
            1.0
            - time_ratio
            * hyp2f1(shape, b + x + 1.0, a + b + x, z)
        )
    )
    return future_if_alive * p_alive_mbgnbd(r, alpha, a, b, x, t_x, t_cal)


def _gamma_gamma_loglik_i(p, q, gamma, m_x, x):
    """Compute each customer's Gamma-Gamma log-density contribution.

    Basis: Fader and Hardie (2013), note 025, Eq. 3; Stage 2 SPEC Section 4.1.
    """
    _check_positive(p=p, q=q, gamma=gamma)
    m_x, x = (np.asarray(value, dtype=float) for value in np.broadcast_arrays(m_x, x))
    if np.any(x < 1) or np.any(m_x <= 0):
        raise ValueError("Gamma-Gamma needs x >= 1 and m_x > 0")
    p_x = p * x
    return (
        gammaln(p_x + q)
        - gammaln(p_x)
        - gammaln(q)
        + q * np.log(gamma)
        + (p_x - 1.0) * np.log(m_x)
        + p_x * np.log(x)
        - (p_x + q) * np.log(gamma + m_x * x)
    )


def ll_gamma_gamma(p, q, gamma, m_x, x):
    """Return the summed Gamma-Gamma log-likelihood.

    Basis: Fader and Hardie (2013), note 025, Eq. 3; Stage 2 SPEC Section 4.1.
    """
    return float(np.sum(_gamma_gamma_loglik_i(p, q, gamma, m_x, x)))


def expected_m(p, q, gamma, m_x, x):
    """Return expected monetary value conditional on repeat frequency and mean.

    Basis: Stage 2 SPEC Section 4.1, Eq. 8; Fader and Hardie (2013), note 025.
    """
    _check_positive(p=p, q=q, gamma=gamma)
    if q <= 1:
        raise ValueError("Expected monetary value needs q > 1")
    m_x, x = (np.asarray(value, dtype=float) for value in np.broadcast_arrays(m_x, x))
    if np.any(x < 1) or np.any(m_x <= 0):
        raise ValueError("Gamma-Gamma needs x >= 1 and m_x > 0")
    p_x = p * x
    w_population = (q - 1.0) / (p_x + q - 1.0)
    w_customer = p_x / (p_x + q - 1.0)
    return w_population * (p * gamma / (q - 1.0)) + w_customer * m_x


@dataclass(frozen=True)
class _FitAttempt:
    """Store one optimizer start, including failures.

    Basis: Stage 2 SPEC Section 4.1; D2.12.
    """

    success: bool
    status: int
    message: str
    iterations: int
    loglik: float | None
    params: np.ndarray | None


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
    "bgnbd": (("r", "alpha", "a", "b"), ll_bgnbd),
    "paretonbd": (("r", "alpha", "s", "beta"), ll_pareto_nbd),
}


def fit_mle(
    model: str,
    data: Mapping[str, object],
    starts: Sequence[Mapping[str, float]],
) -> dict[str, object]:
    """Fit BG/NBD or Pareto/NBD by maximum likelihood from multiple starts.

    ``data`` uses the Stage 1 calibration-frame keys ``x``, ``t_x`` and
    ``t_cal``. A failed optimizer start is recorded while the remaining starts
    continue.

    Basis: Stage 2 SPEC Sections 4.1 and 4.2; D2.12.
    """
    model_key = model.lower().replace("/", "").replace("-", "").replace("_", "")
    if model_key not in _MLE_MODELS:
        raise ValueError(f"unsupported model {model!r}; use 'bgnbd' or 'pareto_nbd'")
    if len(starts) < 2:
        raise ValueError("at least two starting points are required")

    names, loglik_fn = _MLE_MODELS[model_key]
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
        try:
            result: OptimizeResult = minimize(
                _negative_loglik,
                np.log(initial),
                args=(loglik_fn, x, t_x, t_cal),
                method="L-BFGS-B",
                bounds=bounds,
            )
        except (FloatingPointError, OverflowError, RuntimeError, ValueError) as exc:
            attempts.append(
                _FitAttempt(False, -1, str(exc), 0, None, None)
            )
            continue

        if (
            not np.isfinite(result.fun)
            or not np.isfinite(result.x).all()
            or np.any(np.exp(result.x) <= 0)
        ):
            attempts.append(
                _FitAttempt(
                    False,
                    int(result.status),
                    str(result.message),
                    int(result.nit),
                    None,
                    None,
                )
            )
            continue
        attempts.append(
            _FitAttempt(
                bool(result.success),
                int(result.status),
                str(result.message),
                int(result.nit),
                float(-result.fun),
                np.exp(result.x),
            )
        )

    usable = [attempt for attempt in attempts if attempt.loglik is not None]
    if not usable:
        messages = "; ".join(
            f"start {index}: {attempt.message}" for index, attempt in enumerate(attempts)
        )
        raise RuntimeError(f"all fit_mle starts failed: {messages}")
    converged = [attempt for attempt in usable if attempt.success]
    best = max(converged or usable, key=lambda attempt: attempt.loglik)
    if best.params is None or best.loglik is None:
        raise RuntimeError("the selected fit_mle attempt has no finite result")
    return {
        "params": dict(zip(names, best.params, strict=True)),
        "loglik": best.loglik,
        "status": {
            "success": best.success,
            "status": best.status,
            "message": best.message,
            "iterations": best.iterations,
            "attempts": len(attempts),
            "successful_attempts": len(converged),
            "starts": [
                {
                    "success": attempt.success,
                    "status": attempt.status,
                    "message": attempt.message,
                    "loglik": attempt.loglik,
                }
                for attempt in attempts
            ],
        },
    }
