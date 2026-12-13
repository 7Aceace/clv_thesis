from __future__ import annotations

from datetime import date

import arviz as az
import numpy as np
import pandas as pd
import pytest
from pymc_extras.prior import Prior

from clvpipe.stage2.baselines import hiatus_active, hiatus_h, persistence
from clvpipe.stage2.fit import build
from clvpipe.stage2.forecast import ForecastSplit, forecast_split
from clvpipe.stage2.likelihoods import expected_m, expected_y_mbgnbd, p_alive_mbgnbd
from clvpipe.stage2.metrics import classification_metrics, classification_scores, mae, rmse


def _calibration() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "customer_key": ["a", "b", "c"],
            "x": [0, 2, 4],
            "t_x": [0.0, 4.0, 9.0],
            "t_cal": [10.0, 12.0, 14.0],
        }
    )


def _split(
    customer_calib: pd.DataFrame | None = None,
    *,
    calib_start: date = date(2024, 1, 1),
    calib_end: date = date(2024, 12, 31),
    holdout_end: date = date(2025, 12, 31),
) -> ForecastSplit:
    return ForecastSplit(
        "selection",
        calib_start,
        calib_end,
        holdout_end,
        _calibration() if customer_calib is None else customer_calib,
    )


@pytest.mark.parametrize(
    ("model_id", "params"),
    [
        ("pareto_nbd", {"r": 0.8, "alpha": 6.0, "s": 1.5, "beta": 3.0}),
        ("bg_nbd", {"r": 0.8, "alpha": 6.0, "a": 2.2, "b": 3.1}),
    ],
)
def test_t2_12_forecasts_match_pymc_marketing(model_id: str, params: dict[str, float]) -> None:
    calibration = _calibration()
    split = _split(calibration)
    forecast = forecast_split({"model": model_id, "params": params}, split)
    library_data = pd.DataFrame(
        {
            "customer_id": np.arange(len(calibration)),
            "frequency": calibration["x"],
            "recency": calibration["t_x"],
            "T": calibration["t_cal"],
        }
    )
    priors = {name: Prior("HalfFlat") for name in params}
    library_model = build(model_id, calibration, priors)
    library_model.idata = az.from_dict(
        {"posterior": {name: np.array([[value]]) for name, value in params.items()}}
    )
    horizon_weeks = (split.holdout_end - split.calib_end).days / 7.0
    expected = library_model.expected_purchases(
        data=library_data, future_t=horizon_weeks
    ).values.reshape(-1)
    alive = library_model.expected_probability_alive(data=library_data).values.reshape(-1)

    assert forecast["expected_txn"].to_numpy() == pytest.approx(expected, abs=1e-6)
    assert forecast["p_alive"].to_numpy() == pytest.approx(alive, abs=1e-6)
    assert set(forecast["label"]) == {"validated_calibration"}


def test_mbgnbd_forecast_dispatches_to_likelihood_functions() -> None:
    calibration = _calibration()
    params = {"r": 0.8, "alpha": 6.0, "a": 2.2, "b": 3.1}
    split = _split(calibration)
    forecast = forecast_split({"model": "mbg_nbd", "params": params}, split)
    horizon_weeks = (split.holdout_end - split.calib_end).days / 7.0

    assert forecast["expected_txn"].to_numpy() == pytest.approx(
        expected_y_mbgnbd(
            **params,
            x=calibration["x"].to_numpy(),
            t_x=calibration["t_x"].to_numpy(),
            t_cal=calibration["t_cal"].to_numpy(),
            t=horizon_weeks,
        )
    )
    assert forecast["p_alive"].to_numpy() == pytest.approx(
        p_alive_mbgnbd(
            **params,
            x=calibration["x"].to_numpy(),
            t_x=calibration["t_x"].to_numpy(),
            t_cal=calibration["t_cal"].to_numpy(),
        )
    )


def test_forecast_includes_spend_for_repeat_customers_when_gamma_fit_is_supplied() -> None:
    calibration = _calibration().assign(m_x_amt=[0.0, 80.0, 120.0])
    params = {"r": 0.8, "alpha": 6.0, "a": 2.2, "b": 3.1}
    gamma_params = {"p": 6.8, "q": 3.7, "gamma": 35.0}
    forecast = forecast_split(
        {"model": "bg_nbd", "params": params},
        _split(calibration),
        gamma_fit=gamma_params,
    )

    assert np.isnan(forecast.loc[0, "expected_spend_amt"])
    expected_spend = forecast.loc[1:, "expected_txn"].to_numpy() * expected_m(
        **gamma_params,
        x=calibration.loc[1:, "x"].to_numpy(),
        m_x=calibration.loc[1:, "m_x_amt"].to_numpy(),
    )
    assert forecast.loc[1:, "expected_spend_amt"].to_numpy() == pytest.approx(expected_spend)


def test_forecast_keeps_transactions_when_repeat_spend_is_unusable(caplog) -> None:
    calibration = _calibration().assign(m_x_amt=[0.0, 0.0, 120.0])
    forecast = forecast_split(
        {"model": "bg_nbd", "params": {"r": 0.8, "alpha": 6.0, "a": 2.2, "b": 3.1}},
        _split(calibration),
        gamma_fit={"p": 6.8, "q": 3.7, "gamma": 35.0},
    )
    assert np.isfinite(forecast["expected_txn"]).all()
    assert np.isnan(forecast.loc[1, "expected_spend_amt"])
    assert forecast.loc[2, "expected_spend_amt"] > 0
    assert "monetary" in caplog.text


def test_t2_13_mae_and_rmse_match_hand_computed_example() -> None:
    actual = [3, 5, 2]
    predicted = [2, 2, 2]

    assert mae(actual, predicted) == pytest.approx(4 / 3)
    assert rmse(actual, predicted) == pytest.approx(np.sqrt(10 / 3))
    assert rmse(actual, predicted) >= mae(actual, predicted)


def test_t2_14_persistence_excludes_first_purchase_in_trailing_year() -> None:
    occasions = pd.DataFrame(
        {
            "customer_key": ["first", "first", "old", "old", "old", "new", "outside"],
            "occasion_date": pd.to_datetime(
                [
                    "2024-01-10",
                    "2024-12-20",
                    "2023-12-01",
                    "2024-02-01",
                    "2024-11-01",
                    "2024-12-01",
                    "2023-11-01",
                ]
            ),
        }
    )
    calibration = pd.DataFrame({"customer_key": ["first", "old", "new", "outside"]})

    split = _split(calibration, calib_start=date(2023, 1, 1))
    result = persistence(occasions, split).set_index("customer_key")

    assert result["expected_txn"].to_dict() == {
        "first": 1,
        "old": 2,
        "new": 0,
        "outside": 0,
    }
    assert mae([1, 2, 0, 0], result["expected_txn"]) == 0
    assert rmse([1, 2, 0, 0], result["expected_txn"]) == 0


def test_t2_15_hiatus_threshold_and_classification_metrics() -> None:
    occasions = pd.DataFrame(
        {
            "customer_key": ["tp", "tp", "fn", "fp", "fp", "tn"],
            "occasion_date": pd.to_datetime(
                [
                    "2024-11-01",
                    "2024-12-01",
                    "2024-09-30",
                    "2024-11-05",
                    "2024-12-15",
                    "2024-10-01",
                ]
            ),
        }
    )
    calibration = pd.DataFrame({"customer_key": ["tp", "fn", "fp", "tn"]})
    split = _split(calibration)

    h = hiatus_h(occasions, split)
    active = hiatus_active(occasions, split, h).set_index("customer_key")
    metrics = classification_metrics([True, True, False, False], active["hiatus_active"])

    assert h == 2
    assert active["hiatus_active"].to_dict() == {
        "tp": True,
        "fn": False,
        "fp": True,
        "tn": False,
    }
    assert metrics == {
        "tp": 1,
        "fp": 1,
        "tn": 1,
        "fn": 1,
        "accuracy": 0.5,
        "balanced_accuracy": 0.5,
        "precision": 0.5,
        "recall": 0.5,
        "f1": 0.5,
    }


def test_t2_15_hiatus_includes_exact_calendar_month_boundary() -> None:
    split = _split(pd.DataFrame({"customer_key": ["before", "boundary", "after"]}))
    occasions = pd.DataFrame(
        {
            "customer_key": ["before", "boundary", "after"],
            "occasion_date": ["2024-10-30", "2024-10-31", "2024-11-01"],
        }
    )
    active = hiatus_active(occasions, split, 2).set_index("customer_key")
    assert active["hiatus_active"].to_dict() == {
        "before": False,
        "boundary": True,
        "after": True,
    }


def test_t2_15_classification_scores_hand_computed() -> None:
    scores = classification_scores({"tp": 8, "fp": 2, "tn": 85, "fn": 5})
    assert scores == pytest.approx(
        {
            "accuracy": 0.93,
            "balanced_accuracy": 0.7961980548,
            "precision": 0.8,
            "recall": 8 / 13,
            "f1": 16 / 23,
        }
    )


def test_t2_15_balanced_accuracy_averages_only_present_classes() -> None:
    assert classification_scores({"tp": 0, "fp": 0, "tn": 4, "fn": 0})[
        "balanced_accuracy"
    ] == pytest.approx(1.0)
    assert classification_scores({"tp": 3, "fp": 0, "tn": 0, "fn": 0})[
        "balanced_accuracy"
    ] == pytest.approx(1.0)


def test_classification_scores_reject_empty_and_negative_counts() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        classification_scores({"tp": 0, "fp": 0, "tn": 0, "fn": 0})
    with pytest.raises(ValueError, match="non-negative"):
        classification_scores({"tp": -1, "fp": 1, "tn": 1, "fn": 0})


def test_classification_scores_without_positive_predictions_or_negative_actuals() -> None:
    assert classification_scores({"tp": 0, "fp": 0, "tn": 0, "fn": 3}) == {
        "accuracy": 0.0,
        "balanced_accuracy": 0.0,
        "precision": 0.0,
        "recall": 0.0,
        "f1": 0.0,
    }


def test_metrics_refuse_empty_or_mismatched_inputs() -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        mae([], [])
    with pytest.raises(ValueError, match="same length"):
        rmse([1], [1, 2])


def test_baselines_refuse_missing_calibration_customer() -> None:
    split = _split(pd.DataFrame({"customer_key": ["a", "missing"]}))
    occasions = pd.DataFrame({"customer_key": ["a"], "occasion_date": ["2024-12-01"]})
    with pytest.raises(ValueError, match="every calibration customer"):
        persistence(occasions, split)
    with pytest.raises(ValueError, match="every calibration customer"):
        hiatus_active(occasions, split, 1)
