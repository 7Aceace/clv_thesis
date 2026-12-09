from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pymc as pm
import pytest
import yaml
from pymc_marketing.clv.distributions import BetaGeoNBD, ModifiedBetaGeoNBD, ParetoNBD
from scipy import integrate, stats
from scipy.optimize import OptimizeResult
from scipy.special import gammainc, hyp2f1

from clvpipe.core import paths
from clvpipe.core.config import load_dataset_config
from clvpipe.core.errors import ConfigError
from clvpipe.stage1.features import rfm_t
from clvpipe.stage1.loaders.cdnow import load as load_cdnow
from clvpipe.stage2 import likelihoods
from clvpipe.stage2.likelihoods import (
    expected_m,
    expected_y_bgnbd,
    expected_y_mbgnbd,
    expected_y_pareto_nbd,
    fit_mle,
    ll_bgnbd,
    ll_gamma_gamma,
    ll_mbgnbd,
    ll_pareto_nbd,
    p_alive_bgnbd,
    p_alive_mbgnbd,
    p_alive_pareto_nbd,
)


def _pareto_conditional_likelihood(
    lam: float, mu: float, x: int, t_x: float, t_cal: float
) -> float:
    alive = lam**x * np.exp(-(lam + mu) * t_cal)
    if x == 0:
        return alive
    dead = lam**x * mu / (lam + mu) * (np.exp(-(lam + mu) * t_x) - np.exp(-(lam + mu) * t_cal))
    return alive + dead


def _pareto_integral(params: dict[str, float], x: int, t_x: float, t_cal: float) -> float:
    gamma_purchase = stats.gamma(params["r"], scale=1 / params["alpha"]).pdf
    gamma_dropout = stats.gamma(params["s"], scale=1 / params["beta"]).pdf
    return integrate.dblquad(
        lambda mu, lam: (
            gamma_purchase(lam)
            * gamma_dropout(mu)
            * _pareto_conditional_likelihood(lam, mu, x, t_x, t_cal)
        ),
        0,
        np.inf,
        0,
        np.inf,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]


def _cdnow_calibration_frame(path: Path) -> pd.DataFrame:
    """Build the published 39-week CDNOW calibration summaries from the raw sample."""
    raw = pd.read_csv(path, sep=r"\s+", header=None, dtype=str, engine="python")
    if raw.shape[1] == 5:
        customer_key, date_value = raw.iloc[:, 1], raw.iloc[:, 2]
    elif raw.shape[1] == 4:
        customer_key, date_value = raw.iloc[:, 0], raw.iloc[:, 1]
    else:
        raise ValueError(f"CDNOW file has {raw.shape[1]} columns; expected 4 or 5")

    orders = pd.DataFrame(
        {
            "customer_key": customer_key.str.strip(),
            "date": pd.to_datetime(date_value, format="%Y%m%d", errors="raise"),
        }
    )
    calibration_end = pd.Timestamp("1997-09-30")
    grouped = (
        orders.loc[orders["date"] <= calibration_end]
        .groupby("customer_key", sort=True)["date"]
        .agg(first="min", last="max", occasions="nunique")
    )
    return pd.DataFrame(
        {
            "x": grouped["occasions"].to_numpy() - 1,
            "t_x": (grouped["last"] - grouped["first"]).dt.days.to_numpy() / 7.0,
            "t_cal": (calibration_end - grouped["first"]).dt.days.to_numpy() / 7.0,
        }
    )


def test_cdnow_calibration_frame_uses_stage1_time_names(tmp_path: Path) -> None:
    path = tmp_path / "cdnow.txt"
    path.write_text(
        "001 19970101 1 10.00\n001 19970212 1 20.00\n002 19970108 1 15.00\n",
        encoding="utf-8",
    )
    data = _cdnow_calibration_frame(path)

    assert data["x"].tolist() == [1, 0]
    assert data["t_x"].tolist() == pytest.approx([6.0, 0.0])
    assert data["t_cal"].tolist() == pytest.approx([272.0 / 7.0, 265.0 / 7.0])


@pytest.mark.public_data
def test_t2_01_published_cdnow_loglikelihoods() -> None:
    cfg = load_dataset_config("cdnow")
    try:
        sources = paths.raw_paths(cfg)
    except ConfigError as exc:
        pytest.skip(f"CDNOW public data folder is unavailable: {exc}")
    if len(sources) != 1 or not sources[0].is_file():
        pytest.skip("CDNOW public data is unavailable")
    batch = load_cdnow(cfg)
    occasions = batch.occasions

    published_path = Path(__file__).parents[2] / "config" / "constants" / "published.yaml"
    published = yaml.safe_load(published_path.read_text(encoding="utf-8"))["cdnow"]
    data = rfm_t(
        occasions,
        pd.Timestamp("1997-09-30"),
        minor_unit_exp=cfg.minor_unit_exp,
    )
    assert len(data) == published["sample"]["customers"]
    assert int((data["x"] == 0).sum()) == published["sample"]["zero_repeat_calibration"]

    pareto = published["pareto_nbd"]
    bgnbd = published["bg_nbd"]
    pareto_loglik = ll_pareto_nbd(
        pareto["r"],
        pareto["alpha"],
        pareto["s"],
        pareto["beta"],
        data["x"].to_numpy(),
        data["t_x"].to_numpy(),
        data["t_cal"].to_numpy(),
    )
    bgnbd_loglik = ll_bgnbd(
        bgnbd["r"],
        bgnbd["alpha"],
        bgnbd["a"],
        bgnbd["b"],
        data["x"].to_numpy(),
        data["t_x"].to_numpy(),
        data["t_cal"].to_numpy(),
    )
    tolerance = published["log_lik_tolerance"]
    assert abs(pareto_loglik - pareto["log_lik"]) <= tolerance
    assert abs(bgnbd_loglik - bgnbd["log_lik"]) <= tolerance


@pytest.mark.parametrize(("alpha", "beta"), [(7.0, 11.0), (11.0, 7.0)])
def test_t2_02_likelihoods_match_pymc_marketing(alpha: float, beta: float) -> None:
    x = np.array([0.0, 3.0])
    t_x = np.array([0.0, 12.0])
    t_cal = np.array([26.0, 26.0])
    observed = np.column_stack((t_x, x))
    pareto = {"r": 1.6, "alpha": alpha, "s": 0.606, "beta": beta}
    bgnbd = {"r": 1.6, "alpha": 7.0, "a": 0.793, "b": 3.1}
    mbgnbd = {"r": 1.6, "alpha": 7.0, "a": 2.2, "b": 3.1}

    pareto_observed_logp = pm.logp(
        ParetoNBD.dist(
            r=pareto["r"],
            alpha=pareto["alpha"],
            s=pareto["s"],
            beta=pareto["beta"],
            T=t_cal,
        ),
        observed,
    ).eval()
    bgnbd_observed_logp = pm.logp(
        BetaGeoNBD.dist(
            a=bgnbd["a"],
            b=bgnbd["b"],
            r=bgnbd["r"],
            alpha=bgnbd["alpha"],
            T=t_cal,
        ),
        observed,
    ).eval()
    mbgnbd_observed_logp = pm.logp(
        ModifiedBetaGeoNBD.dist(
            a=mbgnbd["a"],
            b=mbgnbd["b"],
            r=mbgnbd["r"],
            alpha=mbgnbd["alpha"],
            T=t_cal,
        ),
        observed,
    ).eval()

    assert ll_pareto_nbd(**pareto, x=x, t_x=t_x, t_cal=t_cal) == pytest.approx(
        float(np.sum(pareto_observed_logp)), abs=1e-6
    )
    assert ll_bgnbd(**bgnbd, x=x, t_x=t_x, t_cal=t_cal) == pytest.approx(
        float(np.sum(bgnbd_observed_logp)), abs=1e-6
    )
    assert ll_mbgnbd(**mbgnbd, x=x, t_x=t_x, t_cal=t_cal) == pytest.approx(
        float(np.sum(mbgnbd_observed_logp)), abs=1e-6
    )


def test_t2_02_customer_outputs_are_float64_arrays() -> None:
    x = np.array([0, 1], dtype=np.int64)
    t_x = np.array([0.0, 2.0])
    t_cal = np.array([10.0, 10.0])
    outputs = [
        p_alive_pareto_nbd(1.6, 7.0, 0.606, 11.0, x, t_x, t_cal),
        expected_y_pareto_nbd(1.6, 7.0, 0.606, 11.0, x, t_x, t_cal, 4.0),
        p_alive_bgnbd(1.6, 7.0, 0.793, 3.1, x, t_x, t_cal),
        expected_y_bgnbd(1.6, 7.0, 2.2, 3.1, x, t_x, t_cal, 4.0),
        p_alive_mbgnbd(1.6, 7.0, 2.2, 3.1, x, t_x, t_cal),
        expected_y_mbgnbd(1.6, 7.0, 2.2, 3.1, x, t_x, t_cal, 4.0),
        expected_m(6.8, 3.7, 35.0, np.array([1, 2]), np.array([80.0, 120.0])),
    ]

    for output in outputs:
        assert output.dtype == np.float64
        assert output.shape == x.shape


@pytest.mark.parametrize(
    ("model", "params"),
    [
        (p_alive_pareto_nbd, (1.6, 7.0, 0.606, 11.0)),
        (p_alive_bgnbd, (1.6, 7.0, 2.2, 3.1)),
        (p_alive_mbgnbd, (1.6, 7.0, 2.2, 3.1)),
        (ll_mbgnbd, (1.6, 7.0, 2.2, 3.1)),
    ],
)
def test_t2_02_rejects_nonzero_recency_for_zero_repeats(model, params) -> None:
    with pytest.raises(ValueError, match="t_x must be zero when x is zero"):
        model(*params, x=[0, 0, 1], t_x=[0, 1, 0], t_cal=10)


def test_t2_02_mbgnbd_alive_and_expected_purchases() -> None:
    params = {"r": 1.6, "alpha": 7.0, "a": 2.2, "b": 3.1}
    x = np.array([0.0, 3.0])
    t_x = np.array([0.0, 12.0])
    t_cal = np.array([26.0, 26.0])
    future = 12.0
    shape = params["r"] + x
    dropout_ratio = (
        params["a"]
        / (params["b"] + x)
        * ((params["alpha"] + t_cal) / (params["alpha"] + t_x)) ** shape
    )
    expected_alive = 1.0 / (1.0 + dropout_ratio)
    assert p_alive_mbgnbd(**params, x=x, t_x=t_x, t_cal=t_cal) == pytest.approx(expected_alive)

    z = future / (params["alpha"] + t_cal + future)
    time_ratio = ((params["alpha"] + t_cal) / (params["alpha"] + t_cal + future)) ** shape
    expected_future = (
        (params["a"] + params["b"] + x)
        / (params["a"] - 1.0)
        * (
            1.0
            - time_ratio
            * hyp2f1(
                shape,
                params["b"] + x + 1.0,
                params["a"] + params["b"] + x,
                z,
            )
        )
        * expected_alive
    )
    assert expected_y_mbgnbd(**params, x=x, t_x=t_x, t_cal=t_cal, t=future) == pytest.approx(
        expected_future
    )
    with pytest.raises(ValueError, match="a > 1"):
        expected_y_mbgnbd(
            **{**params, "a": 1.0},
            x=x,
            t_x=t_x,
            t_cal=t_cal,
            t=future,
        )


@pytest.mark.parametrize(
    ("x", "t_x", "future", "a"),
    [
        (0, 0.0, 12.0, 2.2),
        (3, 12.0, 12.0, 2.2),
        (1, 4.0, 40.0, 1.15),
        (0, 0.0, 12.0, 0.7),
        (3, 12.0, 12.0, 0.7),
    ],
)
def test_t2_02_mbgnbd_forecast_matches_latent_probability_integral(
    x: int, t_x: float, future: float, a: float
) -> None:
    r, alpha, b, t_cal = 1.6, 7.0, 3.1, 26.0
    beta_density = stats.beta(a, b).pdf
    shape = r + x
    rate = alpha + t_cal

    def alive_weight(p: float) -> float:
        return beta_density(p) * (1 - p) ** (x + 1)

    def dead_weight(p: float) -> float:
        return beta_density(p) * p * (1 - p) ** x

    alive_mass = integrate.quad(alive_weight, 0, 1, epsabs=1e-12)[0]
    dead_mass = integrate.quad(dead_weight, 0, 1, epsabs=1e-12)[0]
    denominator = alive_mass + dead_mass * (rate / (alpha + t_x)) ** shape

    def future_weight(p: float) -> float:
        # Integrate the conditional Poisson/dropout expectation over the gamma rate posterior.
        expected_given_p = -np.expm1(-shape * np.log1p(p * future / rate)) / p
        return alive_weight(p) * expected_given_p

    numerator = integrate.quad(future_weight, 0, 1, epsabs=1e-12)[0]
    params = {"r": r, "alpha": alpha, "a": a, "b": b, "x": x, "t_x": t_x, "t_cal": t_cal}
    assert p_alive_mbgnbd(**params) == pytest.approx(alive_mass / denominator, rel=1e-9, abs=1e-9)
    assert expected_y_mbgnbd(**params, t=future) == pytest.approx(
        numerator / denominator, rel=1e-9, abs=1e-9
    )


def test_t2_02_pareto_nbd_alpha_ge_beta_matches_independent_integral() -> None:
    params = {"r": 1.6, "alpha": 11.0, "s": 0.606, "beta": 7.0}
    x, t_x, t_cal = 3, 12.0, 26.0
    expected = _pareto_integral(params, x, t_x, t_cal)
    actual = np.exp(
        ll_pareto_nbd(
            **params,
            x=np.array([x]),
            t_x=np.array([t_x]),
            t_cal=np.array([t_cal]),
        )
    )
    assert np.isclose(actual, expected, rtol=1e-5)


def test_t2_02_likelihood_forecast_and_alive_values() -> None:
    x, t_x, t_cal, future = 3, 12.0, 26.0, 12.0
    pareto_params = {"r": 1.6, "alpha": 7.0, "s": 0.606, "beta": 11.0}
    pareto_denominator = _pareto_integral(pareto_params, x, t_x, t_cal)
    assert np.isclose(
        np.exp(
            ll_pareto_nbd(
                **pareto_params,
                x=np.array([x]),
                t_x=np.array([t_x]),
                t_cal=np.array([t_cal]),
            )
        ),
        pareto_denominator,
        rtol=1e-5,
    )
    gamma_purchase = stats.gamma(pareto_params["r"], scale=1 / pareto_params["alpha"]).pdf
    gamma_dropout = stats.gamma(pareto_params["s"], scale=1 / pareto_params["beta"]).pdf
    pareto_alive = integrate.dblquad(
        lambda mu, lam: (
            gamma_purchase(lam) * gamma_dropout(mu) * lam**x * np.exp(-(lam + mu) * t_cal)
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
            * np.exp(-(lam + mu) * t_cal)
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
        p_alive_pareto_nbd(**pareto_params, x=x, t_x=t_x, t_cal=t_cal),
        pareto_alive / pareto_denominator,
        rtol=1e-5,
    )
    assert np.isclose(
        expected_y_pareto_nbd(**pareto_params, x=x, t_x=t_x, t_cal=t_cal, t=future),
        pareto_numerator / pareto_denominator,
        rtol=1e-5,
    )

    bgnbd_params = {"r": 1.6, "alpha": 7.0, "a": 0.793, "b": 3.1}
    gamma_purchase = stats.gamma(bgnbd_params["r"], scale=1 / bgnbd_params["alpha"]).pdf
    beta_dropout = stats.beta(bgnbd_params["a"], bgnbd_params["b"]).pdf

    def future_purchases(lam: float, probability: float) -> float:
        count = np.arange(1, 100)
        return float(np.sum((1 - probability) ** (count - 1) * gammainc(count, lam * future)))

    bgnbd_denominator = integrate.dblquad(
        lambda probability, lam: (
            gamma_purchase(lam)
            * beta_dropout(probability)
            * (
                (1 - probability) ** x * lam**x * np.exp(-lam * t_cal)
                + probability * (1 - probability) ** (x - 1) * lam**x * np.exp(-lam * t_x)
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
        lambda probability, lam: (
            gamma_purchase(lam)
            * beta_dropout(probability)
            * (1 - probability) ** x
            * lam**x
            * np.exp(-lam * t_cal)
        ),
        0,
        np.inf,
        0,
        1,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]
    bgnbd_numerator = integrate.dblquad(
        lambda probability, lam: (
            gamma_purchase(lam)
            * beta_dropout(probability)
            * (1 - probability) ** x
            * lam**x
            * np.exp(-lam * t_cal)
            * future_purchases(lam, probability)
        ),
        0,
        np.inf,
        0,
        1,
        epsabs=1e-12,
        epsrel=1e-6,
    )[0]
    assert np.isclose(
        np.exp(
            ll_bgnbd(
                **bgnbd_params,
                x=np.array([x]),
                t_x=np.array([t_x]),
                t_cal=np.array([t_cal]),
            )
        ),
        bgnbd_denominator,
        rtol=1e-5,
    )
    assert np.isclose(
        p_alive_bgnbd(**bgnbd_params, x=x, t_x=t_x, t_cal=t_cal),
        bgnbd_alive / bgnbd_denominator,
        rtol=1e-5,
    )
    assert np.isclose(
        expected_y_bgnbd(**bgnbd_params, x=x, t_x=t_x, t_cal=t_cal, t=future),
        bgnbd_numerator / bgnbd_denominator,
        rtol=1e-4,
    )
    with pytest.raises(ValueError, match="s == 1"):
        expected_y_pareto_nbd(
            **{**pareto_params, "s": 1.0},
            x=x,
            t_x=t_x,
            t_cal=t_cal,
            t=future,
        )
    with pytest.raises(ValueError, match="a == 1"):
        expected_y_bgnbd(
            **{**bgnbd_params, "a": 1.0},
            x=x,
            t_x=t_x,
            t_cal=t_cal,
            t=future,
        )


def test_t2_02_gamma_gamma_loglik_and_expected_m() -> None:
    p, q, gamma = 6.8, 3.7, 35.0
    m_x = np.array([80.0, 120.0])
    x = np.array([4.0, 8.0])
    expected = sum(
        stats.betaprime(a=p * count, b=q, scale=gamma / count).logpdf(mean)
        for count, mean in zip(x, m_x, strict=True)
    )
    gamma_params = {"p": p, "q": q, "gamma": gamma}
    assert ll_gamma_gamma(**gamma_params, x=x, m_x=m_x) == pytest.approx(expected, abs=1e-10)

    count, mean = 4.0, 80.0
    denominator = p * count + q - 1.0
    expected_value = (q - 1.0) / denominator * (
        p * gamma / (q - 1.0)
    ) + p * count / denominator * mean
    assert expected_m(**gamma_params, x=count, m_x=mean) == pytest.approx(expected_value)
    with pytest.raises(ValueError, match="q > 1"):
        expected_m(p, 1.0, gamma, count, mean)


def _simulate_bgnbd(
    n: int, params: dict[str, float], t_cal: float, seed: int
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
            if time > t_cal:
                break
            frequency[customer] += 1
            recency[customer] = time
            if rng.random() < dropout[customer]:
                break
    return frequency, recency, np.full(n, t_cal)


def _simulate_pareto_nbd(
    n: int, params: dict[str, float], t_cal: float, seed: int
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(seed)
    purchase_rate = rng.gamma(params["r"], 1 / params["alpha"], n)
    dropout_rate = rng.gamma(params["s"], 1 / params["beta"], n)
    frequency = np.zeros(n, dtype=np.int64)
    recency = np.zeros(n)
    for customer in range(n):
        dropout_time = rng.exponential(1 / dropout_rate[customer])
        time = 0.0
        while True:
            time += rng.exponential(1 / purchase_rate[customer])
            if time > min(t_cal, dropout_time):
                break
            frequency[customer] += 1
            recency[customer] = time
    return frequency, recency, np.full(n, t_cal)


def test_t2_03_fit_mle_recovers_pareto_nbd_and_improves_start() -> None:
    truth = {"r": 1.6, "alpha": 7.0, "s": 0.8, "beta": 10.0}
    x, t_x, t_cal = _simulate_pareto_nbd(20_000, truth, 52.0, seed=13)
    data: dict[str, object] = {"x": x, "t_x": t_x, "t_cal": t_cal}
    starts = [
        {"r": 0.8, "alpha": 12.0, "s": 0.4, "beta": 6.0},
        {"r": 0.5, "alpha": 12.0, "s": 0.4, "beta": 6.0},
        {"r": 1.5, "alpha": 5.0, "s": 1.2, "beta": 15.0},
        {"r": 2.0, "alpha": 10.0, "s": 0.6, "beta": 8.0},
        {"r": 0.8, "alpha": 6.0, "s": 1.0, "beta": 12.0},
    ]

    fit = fit_mle("pareto_nbd", data, starts)
    start_loglik = ll_pareto_nbd(**starts[0], x=x, t_x=t_x, t_cal=t_cal)

    assert fit["converged"] is True
    assert len(fit["starts"]) == len(starts)
    for attempt, start in zip(fit["starts"], starts, strict=True):
        assert any(abs(attempt["params"][name] - start[name]) > 1e-6 for name in start)
    assert fit["loglik"] > start_loglik
    for name, value in truth.items():
        assert fit["params"][name] == pytest.approx(value, rel=0.1)


def test_t2_03_fit_mle_recovers_bgnbd_from_multiple_starts() -> None:
    truth = {"r": 1.6, "alpha": 7.0, "a": 2.2, "b": 3.1}
    data: dict[str, object] = dict(
        zip(
            ("x", "t_x", "t_cal"),
            _simulate_bgnbd(20_000, truth, 52.0, seed=7),
            strict=True,
        )
    )
    starts = [
        {"r": 0.8, "alpha": 12.0, "a": 1.2, "b": 5.0},
        {"r": 3.0, "alpha": 4.0, "a": 3.5, "b": 2.0},
        {"r": 1.0, "alpha": 9.0, "a": 0.8, "b": 4.0},
        {"r": 2.5, "alpha": 6.0, "a": 1.7, "b": 3.8},
    ]
    fit = fit_mle("bg_nbd", data, starts)
    assert fit["converged"] is True
    assert len(fit["starts"]) == len(starts)
    assert all(
        set(start) == {"params", "loglik", "success", "status", "message"}
        for start in fit["starts"]
    )
    for name, value in truth.items():
        assert fit["params"][name] == pytest.approx(value, rel=0.1)


def test_t2_03_fit_mle_continues_after_a_failed_start(monkeypatch: pytest.MonkeyPatch) -> None:
    truth = {"r": 1.6, "alpha": 7.0, "a": 2.2, "b": 3.1}
    data: dict[str, object] = dict(
        zip(
            ("x", "t_x", "t_cal"),
            _simulate_bgnbd(5_000, truth, 52.0, seed=9),
            strict=True,
        )
    )
    starts = [
        {"r": 0.8, "alpha": 12.0, "a": 1.2, "b": 5.0},
        {"r": 3.0, "alpha": 4.0, "a": 3.5, "b": 2.0},
    ]
    scipy_minimize = likelihoods.minimize
    calls = 0

    def fail_first_start(*args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            raise ValueError("simulated invalid optimizer iterate")
        return scipy_minimize(*args, **kwargs)

    monkeypatch.setattr(likelihoods, "minimize", fail_first_start)
    fit = fit_mle("bg_nbd", data, starts)
    assert len(fit["starts"]) == 2
    assert fit["starts"][0]["success"] is False
    assert fit["starts"][0]["params"] == starts[0]
    assert fit["converged"] is True


def test_t2_03_fit_mle_uses_l_bfgs_b_over_log_parameters(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    params = {"r": 1.6, "alpha": 7.0, "a": 2.2, "b": 3.1}
    data = pd.DataFrame({"x": [0, 1], "t_x": [0.0, 2.0], "t_cal": [10.0, 10.0]})

    def return_initial(objective, initial, args, **kwargs):
        assert kwargs["method"] == "L-BFGS-B"
        assert kwargs["bounds"] == [(-20.0, 20.0)] * 4
        assert np.all(np.asarray(initial) < 20.0)
        return OptimizeResult(
            x=initial,
            fun=objective(initial, *args),
            success=True,
            status=0,
            message="converged",
        )

    monkeypatch.setattr(likelihoods, "minimize", return_initial)
    fit = fit_mle("bg_nbd", data, [params, params])
    assert fit["converged"] is True


@pytest.mark.parametrize(
    ("model", "params"),
    [
        ("pareto_nbd", {"r": 1.6, "alpha": 7.0, "s": 0.606, "beta": 11.0}),
        ("bg_nbd", {"r": 1.6, "alpha": 7.0, "a": 0.793, "b": 3.1}),
        ("mbg_nbd", {"r": 1.6, "alpha": 7.0, "a": 2.2, "b": 3.1}),
    ],
)
def test_t2_03_fit_mle_model_ids_and_dataframe_input(
    monkeypatch: pytest.MonkeyPatch, model: str, params: dict[str, float]
) -> None:
    def return_initial(objective, initial, args, **kwargs):
        return OptimizeResult(
            x=initial,
            fun=objective(initial, *args),
            success=True,
            status=0,
            message="converged",
        )

    monkeypatch.setattr(likelihoods, "minimize", return_initial)
    data = pd.DataFrame({"x": [0, 1], "t_x": [0.0, 2.0], "t_cal": [10.0, 10.0]})
    fit = fit_mle(model, data, [params, params])

    assert set(fit) == {"params", "loglik", "converged", "starts"}
    assert set(fit["params"]) == set(params)
    assert fit["converged"] is True
    for name, value in params.items():
        assert fit["starts"][0]["params"][name] == pytest.approx(value)


def test_t2_03_fit_mle_records_nonfinite_start(monkeypatch: pytest.MonkeyPatch) -> None:
    params = {"r": 1.6, "alpha": 7.0, "a": 2.2, "b": 3.1}
    data = pd.DataFrame({"x": [0, 1], "t_x": [0.0, 2.0], "t_cal": [10.0, 10.0]})
    scipy_minimize = likelihoods.minimize
    calls = 0

    def return_nonfinite_once(objective, initial, args, **kwargs):
        nonlocal calls
        calls += 1
        if calls == 1:
            return OptimizeResult(
                x=np.full_like(initial, np.nan),
                fun=np.nan,
                success=False,
                status=2,
                message="non-finite objective",
            )
        return scipy_minimize(objective, initial, args=args, **kwargs)

    monkeypatch.setattr(likelihoods, "minimize", return_nonfinite_once)
    fit = fit_mle("mbg_nbd", data, [params, params])

    assert fit["starts"][0] == {
        "params": params,
        "loglik": None,
        "success": False,
        "status": 2,
        "message": "non-finite objective",
    }
    assert fit["converged"] is True


def test_t2_03_fit_mle_uses_best_finite_start_when_none_converge(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    first = {"r": 0.8, "alpha": 12.0, "a": 1.2, "b": 5.0}
    second = {"r": 3.0, "alpha": 4.0, "a": 3.5, "b": 2.0}
    data = {"x": [0, 1], "t_x": [0.0, 2.0], "t_cal": [10.0, 10.0]}
    objectives = iter((10.0, 5.0))

    def return_unconverged(objective, initial, args, **kwargs):
        return OptimizeResult(
            x=initial,
            fun=next(objectives),
            success=False,
            status=1,
            message="iteration limit",
        )

    monkeypatch.setattr(likelihoods, "minimize", return_unconverged)
    fit = fit_mle("bg_nbd", data, [first, second])

    assert fit["converged"] is False
    for name, value in second.items():
        assert fit["params"][name] == pytest.approx(value)
    assert fit["loglik"] == pytest.approx(-10.0)


def test_t2_03_fit_mle_keeps_highest_likelihood_even_if_unconverged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unconverged = {"r": 0.8, "alpha": 12.0, "a": 1.2, "b": 5.0}
    converged = {"r": 3.0, "alpha": 4.0, "a": 3.5, "b": 2.0}
    data = {"x": [0, 1], "t_x": [0.0, 2.0], "t_cal": [10.0, 10.0]}
    objectives = iter((1.0, 5.0))
    statuses = iter((False, True))

    def return_results(objective, initial, args, **kwargs):
        success = next(statuses)
        return OptimizeResult(
            x=initial,
            fun=next(objectives),
            success=success,
            status=0 if success else 1,
            message="converged" if success else "iteration limit",
        )

    monkeypatch.setattr(likelihoods, "minimize", return_results)
    fit = fit_mle("bg_nbd", data, [unconverged, converged])

    assert fit["converged"] is False
    assert fit["params"] == pytest.approx(unconverged)
    assert fit["loglik"] == pytest.approx(-2.0)


def test_t2_03_fit_mle_selects_lower_converged_start_within_near_tie(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    highest = {"r": 2.0, "alpha": 8.0, "a": 1.0, "b": 3.0}
    lower = {"r": 1.0, "alpha": 8.0, "a": 1.0, "b": 3.0}
    data = {"x": [0, 1], "t_x": [0.0, 2.0], "t_cal": [10.0, 10.0]}

    def return_near_tie(objective, initial, args, **kwargs):
        converged = round(float(np.exp(initial[0]))) == 1
        loglik = -100.00005 if converged else -100.0
        return OptimizeResult(
            x=initial,
            fun=-loglik / len(data["x"]),
            success=converged,
            status=0 if converged else 1,
            message="converged" if converged else "iteration limit",
        )

    monkeypatch.setattr(likelihoods, "minimize", return_near_tie)
    result = fit_mle("bg_nbd", data, [highest, lower])

    assert result["params"] == pytest.approx(lower)
    assert result["loglik"] == pytest.approx(-100.00005)
    assert result["converged"] is True
