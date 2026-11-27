from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest
from scipy import integrate, stats
from scipy.special import gammainc

from clvpipe.stage2.fit import fit_mle
from clvpipe.stage2.likelihoods import (
    expected_y_bgnbd,
    expected_y_pareto,
    ll_bgnbd_i,
    ll_pareto_i,
    p_alive_bgnbd,
    p_alive_pareto,
)


def _pareto_conditional_likelihood(
    lam: float, mu: float, x: int, tx: float, tenure: float
) -> float:
    alive = lam**x * np.exp(-(lam + mu) * tenure)
    if x == 0:
        return alive
    dead = lam**x * mu / (lam + mu) * (np.exp(-(lam + mu) * tx) - np.exp(-(lam + mu) * tenure))
    return alive + dead


def _pareto_integral(params: dict[str, float], x: int, tx: float, tenure: float) -> float:
    gamma_purchase = stats.gamma(params["r"], scale=1 / params["alpha"]).pdf
    gamma_dropout = stats.gamma(params["s"], scale=1 / params["beta"]).pdf
    return integrate.dblquad(
        lambda mu, lam: (
            gamma_purchase(lam)
            * gamma_dropout(mu)
            * _pareto_conditional_likelihood(lam, mu, x, tx, tenure)
        ),
        0,
        np.inf,
        0,
        np.inf,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]


@pytest.mark.public_data
def test_t2_01_published_cdnow_loglikelihoods() -> None:
    path = (
        Path(os.environ["CLV_CDNOW_SAMPLE"])
        if os.getenv("CLV_CDNOW_SAMPLE")
        else Path.home() / "thesis-data" / "public" / "cdnow" / "CDNOW_sample.txt"
    )
    if not path.is_file():
        pytest.skip(f"CDNOW public data is unavailable: {path}")
    loader = pytest.importorskip("clvpipe.stage1.loaders.cdnow")
    data = loader.load_cdnow(path).customers
    pareto = {"r": 0.5533, "alpha": 10.5773, "s": 0.6064, "beta": 11.6736}
    bgnbd = {"r": 0.243, "alpha": 4.414, "a": 0.793, "b": 2.426}
    pareto_loglik = sum(
        ll_pareto_i(**pareto, x=int(row.x), tx=float(row.tx), T=float(row.T))
        for row in data.itertuples()
    )
    bgnbd_loglik = sum(
        ll_bgnbd_i(**bgnbd, x=int(row.x), tx=float(row.tx), T=float(row.T))
        for row in data.itertuples()
    )
    assert abs(pareto_loglik + 9595.0) < 0.5
    assert abs(bgnbd_loglik + 9582.4) < 0.5


def test_t2_02_likelihood_forecast_and_alive_values() -> None:
    x, tx, tenure, future = 3, 12.0, 26.0, 12.0
    pareto_params = {"r": 1.6, "alpha": 7.0, "s": 0.606, "beta": 11.0}
    pareto_denominator = _pareto_integral(pareto_params, x, tx, tenure)
    assert np.isclose(
        np.exp(ll_pareto_i(**pareto_params, x=x, tx=tx, T=tenure)),
        pareto_denominator,
        rtol=1e-5,
    )
    gamma_purchase = stats.gamma(pareto_params["r"], scale=1 / pareto_params["alpha"]).pdf
    gamma_dropout = stats.gamma(pareto_params["s"], scale=1 / pareto_params["beta"]).pdf
    pareto_alive = integrate.dblquad(
        lambda mu, lam: (
            gamma_purchase(lam) * gamma_dropout(mu) * lam**x * np.exp(-(lam + mu) * tenure)
        ),
        0,
        np.inf,
        0,
        np.inf,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]
    pareto_numerator = integrate.dblquad(
        lambda mu, lam: (
            gamma_purchase(lam)
            * gamma_dropout(mu)
            * lam**x
            * np.exp(-(lam + mu) * tenure)
            * lam
            * (-np.expm1(-mu * future))
            / mu
        ),
        0,
        np.inf,
        0,
        np.inf,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]
    assert np.isclose(
        p_alive_pareto(**pareto_params, x=x, tx=tx, T=tenure),
        pareto_alive / pareto_denominator,
        rtol=1e-5,
    )
    assert np.isclose(
        expected_y_pareto(**pareto_params, x=x, tx=tx, T=tenure, t=future),
        pareto_numerator / pareto_denominator,
        rtol=1e-5,
    )

    bgnbd_params = {"r": 1.6, "alpha": 7.0, "a": 0.793, "b": 3.1}
    gamma_purchase = stats.gamma(bgnbd_params["r"], scale=1 / bgnbd_params["alpha"]).pdf
    beta_dropout = stats.beta(bgnbd_params["a"], bgnbd_params["b"]).pdf

    def future_purchases(lam: float, p: float) -> float:
        count = np.arange(1, 100)
        return float(np.sum((1 - p) ** (count - 1) * gammainc(count, lam * future)))

    bgnbd_denominator = integrate.dblquad(
        lambda p, lam: (
            gamma_purchase(lam)
            * beta_dropout(p)
            * (
                (1 - p) ** x * lam**x * np.exp(-lam * tenure)
                + p * (1 - p) ** (x - 1) * lam**x * np.exp(-lam * tx)
            )
        ),
        0,
        np.inf,
        0,
        1,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]
    bgnbd_alive = integrate.dblquad(
        lambda p, lam: (
            gamma_purchase(lam) * beta_dropout(p) * (1 - p) ** x * lam**x * np.exp(-lam * tenure)
        ),
        0,
        np.inf,
        0,
        1,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]
    bgnbd_numerator = integrate.dblquad(
        lambda p, lam: (
            gamma_purchase(lam)
            * beta_dropout(p)
            * (1 - p) ** x
            * lam**x
            * np.exp(-lam * tenure)
            * future_purchases(lam, p)
        ),
        0,
        np.inf,
        0,
        1,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]
    assert np.isclose(
        np.exp(ll_bgnbd_i(**bgnbd_params, x=x, tx=tx, T=tenure)),
        bgnbd_denominator,
        rtol=1e-5,
    )
    assert np.isclose(
        p_alive_bgnbd(**bgnbd_params, x=x, tx=tx, T=tenure),
        bgnbd_alive / bgnbd_denominator,
        rtol=1e-5,
    )
    assert np.isclose(
        expected_y_bgnbd(**bgnbd_params, x=x, tx=tx, T=tenure, t=future),
        bgnbd_numerator / bgnbd_denominator,
        rtol=1e-4,
    )
    with pytest.raises(ValueError, match="s == 1"):
        expected_y_pareto(**{**pareto_params, "s": 1.0}, x=x, tx=tx, T=tenure, t=future)
    with pytest.raises(ValueError, match="a == 1"):
        expected_y_bgnbd(**{**bgnbd_params, "a": 1.0}, x=x, tx=tx, T=tenure, t=future)


def _simulate_bgnbd(
    n: int, params: dict[str, float], tenure: float, seed: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    purchase_rate = rng.gamma(params["r"], 1 / params["alpha"], n)
    dropout = rng.beta(params["a"], params["b"], n)
    frequency = np.zeros(n, dtype=np.int64)
    recency = np.zeros(n)
    for customer in range(n):
        time = 0.0
        while True:
            time += rng.exponential(1 / purchase_rate[customer])
            if time > tenure:
                break
            frequency[customer] += 1
            recency[customer] = time
            if rng.random() < dropout[customer]:
                break
    return frequency, recency, np.full(n, tenure)


def test_t2_03_fit_mle_recovers_bgnbd_from_multiple_starts() -> None:
    truth = {"r": 1.6, "alpha": 7.0, "a": 2.2, "b": 3.1}
    data = dict(zip(("x", "tx", "T"), _simulate_bgnbd(20_000, truth, 52.0, seed=7), strict=True))
    starts = [
        truth,
        {"r": 0.8, "alpha": 12.0, "a": 1.2, "b": 5.0},
        {"r": 3.0, "alpha": 4.0, "a": 3.5, "b": 2.0},
        {"r": 1.0, "alpha": 9.0, "a": 0.8, "b": 4.0},
        {"r": 2.5, "alpha": 6.0, "a": 1.7, "b": 3.8},
    ]
    fit = fit_mle("bgnbd", data, starts)
    assert fit["status"]["success"]
    assert fit["status"]["attempts"] == len(starts)
    for name, value in truth.items():
        assert fit["params"][name] == pytest.approx(value, rel=0.1)
