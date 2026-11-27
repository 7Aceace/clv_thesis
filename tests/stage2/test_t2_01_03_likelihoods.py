from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pytest
from scipy import integrate, stats
from scipy.special import gammainc

from clvpipe.stage1.loaders.cdnow import default_cdnow_path, load_cdnow
from clvpipe.stage2.fit import fit_mle
from clvpipe.stage2.likelihoods import (
    expected_y_bgnbd,
    expected_y_pareto,
    ll_bgnbd,
    ll_bgnbd_i,
    ll_pareto,
    ll_pareto_i,
    p_alive_bgnbd,
    p_alive_pareto,
)


def _conditional_pareto_likelihood(
    lam: float, mu: float, x: int, tx: float, tenure: float
) -> float:
    alive = lam**x * np.exp(-(lam + mu) * tenure)
    if x == 0:
        return alive
    dead = lam**x * mu / (lam + mu) * (np.exp(-(lam + mu) * tx) - np.exp(-(lam + mu) * tenure))
    return alive + dead


def _integrated_pareto_likelihood(
    params: dict[str, float], x: int, tx: float, tenure: float
) -> float:
    gamma_purchase = stats.gamma(params["r"], scale=1 / params["alpha"]).pdf
    gamma_dropout = stats.gamma(params["s"], scale=1 / params["beta"]).pdf
    value, _ = integrate.dblquad(
        lambda mu, lam: (
            gamma_purchase(lam)
            * gamma_dropout(mu)
            * _conditional_pareto_likelihood(lam, mu, x, tx, tenure)
        ),
        0,
        np.inf,
        0,
        np.inf,
        epsabs=1e-12,
        epsrel=1e-6,
    )
    return value


@pytest.mark.public_data
def test_t2_01_published_cdnow_loglikelihoods() -> None:
    path = (
        Path(os.environ["CLV_CDNOW_SAMPLE"])
        if os.getenv("CLV_CDNOW_SAMPLE")
        else default_cdnow_path()
    )
    if not path.is_file():
        pytest.skip(f"CDNOW public data is unavailable: {path}")

    cohort = load_cdnow(path)
    data = cohort.customers
    published = {
        "pareto": {"r": 0.5533, "alpha": 10.5773, "s": 0.6064, "beta": 11.6736},
        "bgnbd": {"r": 0.243, "alpha": 4.414, "a": 0.793, "b": 2.426},
    }
    pareto_ll = sum(
        ll_pareto_i(
            **published["pareto"],
            x=int(row.x),
            tx=float(row.tx),
            T=float(row.T),
        )
        for row in data.itertuples()
    )
    bgnbd_ll = sum(
        ll_bgnbd_i(
            **published["bgnbd"],
            x=int(row.x),
            tx=float(row.tx),
            T=float(row.T),
        )
        for row in data.itertuples()
    )

    assert abs(pareto_ll - (-9595.0)) < 0.5
    assert abs(bgnbd_ll - (-9582.4)) < 0.5


def test_t2_02_likelihood_and_expected_purchase_formulas() -> None:
    x, tx, tenure, future = 3, 12.0, 26.0, 12.0
    for pareto in (
        {"r": 1.6, "alpha": 7.0, "s": 0.606, "beta": 11.0},
        {"r": 1.6, "alpha": 11.0, "s": 1.9, "beta": 7.0},
    ):
        expected_ll = _integrated_pareto_likelihood(pareto, x, tx, tenure)
        actual_ll = np.exp(ll_pareto_i(**pareto, x=x, tx=tx, T=tenure))
        assert np.isclose(actual_ll, expected_ll, rtol=1e-5)

    pareto = {"r": 1.6, "alpha": 7.0, "s": 0.606, "beta": 11.0}
    expected_ll = _integrated_pareto_likelihood(pareto, x, tx, tenure)
    gamma_purchase = stats.gamma(pareto["r"], scale=1 / pareto["alpha"]).pdf
    gamma_dropout = stats.gamma(pareto["s"], scale=1 / pareto["beta"]).pdf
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
    assert np.isclose(
        p_alive_pareto(**pareto, x=x, tx=tx, T=tenure),
        pareto_alive / expected_ll,
        rtol=1e-5,
    )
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
        expected_y_pareto(**pareto, x=x, tx=tx, T=tenure, t=future),
        pareto_numerator / expected_ll,
        rtol=1e-5,
    )

    bgnbd = {"r": 1.6, "alpha": 7.0, "a": 0.793, "b": 3.1}
    gamma_purchase = stats.gamma(bgnbd["r"], scale=1 / bgnbd["alpha"]).pdf
    beta_dropout = stats.beta(bgnbd["a"], bgnbd["b"]).pdf

    def future_purchases(lam: float, p: float) -> float:
        counts = np.arange(1, 100)
        return float(np.sum((1 - p) ** (counts - 1) * gammainc(counts, lam * future)))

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
    assert np.isclose(
        np.exp(ll_bgnbd_i(**bgnbd, x=x, tx=tx, T=tenure)),
        bgnbd_denominator,
        rtol=1e-5,
    )
    assert np.isclose(
        p_alive_bgnbd(**bgnbd, x=x, tx=tx, T=tenure),
        bgnbd_alive / bgnbd_denominator,
        rtol=1e-5,
    )
    assert np.isclose(
        expected_y_bgnbd(**bgnbd, x=x, tx=tx, T=tenure, t=future),
        bgnbd_numerator / bgnbd_denominator,
        rtol=1e-4,
    )
    observations = {
        "x": np.array([0, x]),
        "tx": np.array([0.0, tx]),
        "T": np.array([tenure, tenure]),
    }
    assert np.isclose(
        ll_pareto(pareto, observations),
        sum(
            ll_pareto_i(**pareto, x=int(row_x), tx=float(row_tx), T=tenure)
            for row_x, row_tx in zip(observations["x"], observations["tx"], strict=True)
        ),
    )
    assert np.isclose(
        ll_bgnbd(bgnbd, observations),
        sum(
            ll_bgnbd_i(**bgnbd, x=int(row_x), tx=float(row_tx), T=tenure)
            for row_x, row_tx in zip(observations["x"], observations["tx"], strict=True)
        ),
    )
    with pytest.raises(ValueError, match="s == 1"):
        expected_y_pareto(**{**pareto, "s": 1.0}, x=x, tx=tx, T=tenure, t=future)
    with pytest.raises(ValueError, match="a == 1"):
        expected_y_bgnbd(**{**bgnbd, "a": 1.0}, x=x, tx=tx, T=tenure, t=future)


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


def test_t2_03_fit_mle_recovers_bgnbd_parameters_from_multiple_starts() -> None:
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
    assert set(fit["params"]) == set(truth)
    for name, value in truth.items():
        assert fit["params"][name] == pytest.approx(value, rel=0.1)
    assert fit["loglik"] > -np.inf
    assert fit["status"]["attempts"] == len(starts)
