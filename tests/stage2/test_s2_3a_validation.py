"""Selection scoring with synthetic Stage 1 data and persisted research fits."""

from contextlib import closing
from types import SimpleNamespace

import numpy as np
import pytest

from clvpipe.core import db, hashing, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import forecast, gate, validation

KEYS = ("a" * 64, "b" * 64, "c" * 64)
GATE_RUN = "d" * 32
PARAMS = {
    "bg_nbd": {"r": 1.0, "alpha": 10.0, "a": 2.0, "b": 3.0},
    "mbg_nbd": {"r": 1.0, "alpha": 10.0, "a": 0.7, "b": 3.0},
    "pareto_nbd": {"r": 1.0, "alpha": 10.0, "s": 2.0, "beta": 3.0},
    "gamma_gamma": {"p": 2.0, "q": 3.0, "gamma": 10.0},
}


@pytest.fixture
def ready(request, synthetic_cfg, fake_git, monkeypatch):
    options = getattr(request, "param", {})
    with registry.run_context(
        synthetic_cfg, stage=1, step="run", increment="S1.6", resolved_config={}, seed=0
    ) as run:
        db.migrate(run.conn, [2])
        run.conn.execute("UPDATE dataset SET tier = 'long'")
        run.conn.execute(
            "INSERT INTO split (split_id, tier, calib_start, calib_end, holdout_start,"
            " holdout_end, calib_months, holdout_months, n_customers_calib,"
            " n_new_in_holdout, share_x0, run_id)"
            " VALUES ('selection', 'long', '2024-01-01', '2024-12-31',"
            " '2025-01-01', '2025-12-31', 12, 12, 3, 2, 0.6666667, ?)",
            (run.run_id,),
        )
        for key, x, tx, m, y in (
            (KEYS[0], 1, 4.0, 20.0, 2),
            (KEYS[1], 0, 0.0, 0.0, 0),
            (KEYS[2], 0, 0.0, 0.0, 1),
        ):
            run.conn.execute(
                "INSERT INTO customer_calib (split_id, customer_key, x, t_x, t_cal,"
                " m_x_amt, v1_amt, recency_conv, frequency_conv, monetary_conv, run_id)"
                " VALUES ('selection', ?, ?, ?, 40.0, ?, 20.0, 1.0, ?, 20.0, ?)",
                (key, x, tx, m, x + 1, run.run_id),
            )
            run.conn.execute(
                "INSERT INTO holdout_actual VALUES ('selection', ?, ?, ?)",
                (key, y, run.run_id),
            )
        for occasion_id, key, day in (
            (1, KEYS[0], "2024-01-01"),
            (2, KEYS[0], "2024-02-01"),
            (3, KEYS[1], "2024-03-01"),
            (4, KEYS[2], "2024-12-01"),
        ):
            run.conn.execute(
                "INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor,"
                " n_orders, n_orders_discounted, run_id) VALUES (?, ?, ?, 100, 1, 0, ?)",
                (occasion_id, key, day, run.run_id),
            )
    with registry.run_context(
        synthetic_cfg, stage=2, step="fit", increment="S2.2", resolved_config={}, seed=0
    ) as run:
        run.conn.execute(
            "INSERT INTO model_trigger VALUES (?, ?, 'mbg_nbd', 0.6666667, 0.4, 1)",
            (run.run_id, synthetic_cfg.dataset_id),
        )
        for model, params in PARAMS.items():
            params = dict(params)
            if model == "gamma_gamma" and "gamma_q" in options:
                params["q"] = options["gamma_q"]
            if model == options.get("negative_model"):
                params[next(iter(params))] = -0.01
            failed = (
                model == options.get("failed_model")
                or model in options.get("failed_models", ())
                or model == options.get("nonconverged_model")
            )
            fit_id = run.conn.execute(
                "INSERT INTO model_fit (split_id, model, method, label, converged, loglik,"
                " n_customers, starts, gate_run_id, run_id) VALUES"
                " ('selection', ?, 'map', 'research', ?, ?, 3, '{}', ?, ?)",
                (model, int(not failed), None if failed else -1.0, GATE_RUN, run.run_id),
            ).lastrowid
            run.conn.executemany(
                "INSERT INTO model_param (fit_id, param, estimate, run_id) VALUES (?, ?, ?, ?)",
                []
                if failed and model != options.get("nonconverged_model")
                else [(fit_id, name, value, run.run_id) for name, value in params.items()],
            )
        fit_run = run.run_id
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))
    return SimpleNamespace(cfg=synthetic_cfg, fit_run=fit_run)


@pytest.mark.parametrize("ready", [{"failed_model": "mbg_nbd"}], indirect=True)
def test_failed_transaction_fit_does_not_block_other_scores(ready, caplog):
    run_id = validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        rows = conn.execute(
            "SELECT predictor FROM validation_metric WHERE run_id = ? ORDER BY predictor", (run_id,)
        ).fetchall()
        assert [row[0] for row in rows] == ["bg_nbd", "pareto_nbd", "persistence"]
        assert conn.execute(
            "SELECT count(*) FROM classification_metric WHERE run_id = ?", (run_id,)
        ).fetchone() == (3,)
        recorded = conn.execute(
            "SELECT config_sha256 FROM run WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        config = {
            **ready.cfg.model_dump(mode="json"),
            "fit_run_id": ready.fit_run,
            "skipped_models": ["mbg_nbd"],
            "gamma_fallback": None,
        }
        assert recorded == hashing.config_sha256(config)
    assert "mbg_nbd" in caplog.text


@pytest.mark.parametrize(
    "ready", [{"failed_models": ("bg_nbd", "mbg_nbd", "pareto_nbd")}], indirect=True
)
def test_all_failed_transaction_fits_are_refused(ready):
    with pytest.raises(IntegrityFailure, match="no transaction fit has finite parameters"):
        validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM validation_metric").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM classification_metric").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM forecast").fetchone() == (0,)


@pytest.mark.parametrize(
    ("ready", "reason"),
    [
        ({"failed_model": "gamma_gamma"}, "no finite parameters"),
        ({"gamma_q": 0.8}, "q is not greater than 1"),
        ({"nonconverged_model": "gamma_gamma"}, "fit did not converge"),
    ],
    indirect=["ready"],
)
def test_unusable_gamma_does_not_block_transaction_scores(ready, reason, caplog):
    run_id = validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute(
            "SELECT count(*) FROM validation_metric WHERE run_id = ?", (run_id,)
        ).fetchone() == (4,)
        assert conn.execute(
            "SELECT count(*) FROM forecast WHERE run_id = ? AND"
            " expected_spend_amt IS NULL AND monetary_fit_id IS NULL",
            (run_id,),
        ).fetchone() == (9,)
        recorded = conn.execute(
            "SELECT config_sha256 FROM run WHERE run_id = ?", (run_id,)
        ).fetchone()[0]
        assert recorded == hashing.config_sha256(
            {
                **ready.cfg.model_dump(mode="json"),
                "fit_run_id": ready.fit_run,
                "skipped_models": [],
                "gamma_fallback": reason,
            }
        )
    assert f"Gamma-Gamma spend forecasts unavailable: {reason}" in caplog.text


def test_changed_fallback_is_refused_before_scoring(ready, monkeypatch):
    original = validation._research_fits
    calls = 0

    def changed_fits(conn, fit_run_id):
        nonlocal calls
        fits, gamma, skipped, fallback = original(conn, fit_run_id)
        calls += 1
        if calls > 1:
            fallback = "no finite parameters"
        return fits, gamma, skipped, fallback

    monkeypatch.setattr(validation, "_research_fits", changed_fits)
    with pytest.raises(IntegrityFailure, match="fit fallbacks changed during validation"):
        validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM forecast").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM validation_metric").fetchone() == (0,)


def test_selection_writes_all_models_and_baselines_and_supports_reruns(ready):
    first = validation.run_selection_validation(ready.cfg)
    second = validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM forecast").fetchone() == (9,)
        assert conn.execute(
            "SELECT count(*) FROM forecast WHERE monetary_fit_id IS NOT NULL"
            " AND expected_spend_amt IS NOT NULL"
        ).fetchone() == (3,)
        for run_id in (first, second):
            scores = conn.execute(
                "SELECT predictor, mae, rmse, n_scored, n_new_excluded"
                " FROM validation_metric WHERE run_id = ? ORDER BY predictor",
                (run_id,),
            ).fetchall()
            assert {row[0] for row in scores} == {"bg_nbd", "mbg_nbd", "pareto_nbd", "persistence"}
            assert all(row[2] >= row[1] and row[3:] == (3, 2) for row in scores)
            assert scores[-1][1:3] == pytest.approx((2 / 3, np.sqrt(2 / 3)))
            for predictor, mae, rmse, _, _ in scores[:-1]:
                values = conn.execute(
                    "SELECT f.expected_txn, h.y FROM forecast f"
                    " JOIN model_fit m ON m.fit_id = f.fit_id"
                    " JOIN holdout_actual h ON h.split_id = f.split_id"
                    " AND h.customer_key = f.customer_key"
                    " WHERE m.model = ? ORDER BY f.customer_key",
                    (predictor,),
                ).fetchall()
                errors = np.array([predicted - actual for predicted, actual in values])
                assert mae == pytest.approx(np.mean(np.abs(errors)))
                assert rmse == pytest.approx(np.sqrt(np.mean(errors**2)))
            classification = conn.execute(
                "SELECT predictor, tp, fp, tn, fn, n_scored, n_new_excluded"
                " FROM classification_metric WHERE run_id = ?",
                (run_id,),
            ).fetchall()
            assert {row[0] for row in classification} == {
                "bg_nbd",
                "mbg_nbd",
                "pareto_nbd",
                "hiatus",
            }
            assert all(sum(row[1:5]) == 3 and row[5:] == (3, 2) for row in classification)
        assert conn.execute(
            "SELECT count(*) FROM validation_metric WHERE split_id = 'reporting'"
        ).fetchone() == (0,)


def test_missing_actual_refuses_without_writing_metrics(ready):
    with closing(db.open_main(ready.cfg)) as conn:
        conn.execute("DELETE FROM holdout_actual WHERE customer_key = ?", (KEYS[0],))
    with pytest.raises(IntegrityFailure, match="exactly the calibration customers"):
        validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM forecast").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM validation_metric").fetchone() == (0,)


def test_incomplete_latest_fit_does_not_fall_back_to_an_older_run(ready):
    with registry.run_context(
        ready.cfg, stage=2, step="fit", increment="S2.2", resolved_config={}, seed=0
    ):
        pass
    with pytest.raises(IntegrityFailure, match="trigger is missing"):
        validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM forecast").fetchone() == (0,)


def test_bad_later_fit_rolls_back_earlier_forecasts_and_metrics(ready, monkeypatch):
    original = validation.forecast_split

    def fail_later(fit, split, **kwargs):
        if fit["model"] == "mbg_nbd":
            raise ValueError("invalid MBG/NBD forecast")
        return original(fit, split, **kwargs)

    monkeypatch.setattr(validation, "forecast_split", fail_later)
    with pytest.raises(ValueError, match="invalid MBG/NBD forecast"):
        validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM forecast").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM validation_metric").fetchone() == (0,)
        assert conn.execute("SELECT count(*) FROM classification_metric").fetchone() == (0,)
        assert conn.execute(
            "SELECT status FROM run WHERE step = 'validate' ORDER BY rowid DESC LIMIT 1"
        ).fetchone() == ("failed",)


@pytest.mark.parametrize(
    "ready", [{"nonconverged_model": "pareto_nbd", "negative_model": "pareto_nbd"}], indirect=True
)
def test_nonconverged_fit_with_a_negative_parameter_is_skipped(ready, caplog):
    """A fit that did not converge is evidence only (D2.12): unusable, it is skipped."""
    run_id = validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        rows = conn.execute(
            "SELECT predictor FROM validation_metric WHERE run_id = ? ORDER BY predictor", (run_id,)
        ).fetchall()
        assert [row[0] for row in rows] == ["bg_nbd", "mbg_nbd", "persistence"]
    assert "pareto_nbd" in caplog.text


@pytest.mark.parametrize("ready", [{"negative_model": "pareto_nbd"}], indirect=True)
def test_converged_fit_with_a_negative_parameter_is_refused(ready):
    with pytest.raises(IntegrityFailure, match="not finite and positive"):
        validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM validation_metric").fetchone() == (0,)


@pytest.mark.parametrize("ready", [{"nonconverged_model": "mbg_nbd"}], indirect=True)
def test_nonconverged_fit_with_an_invalid_forecast_is_skipped(ready, monkeypatch, caplog):
    original = validation.forecast_split

    def fail_mbg(fit, split, **kwargs):
        if fit["model"] == "mbg_nbd":
            raise forecast.InvalidForecast("model returned invalid forecast values")
        return original(fit, split, **kwargs)

    monkeypatch.setattr(validation, "forecast_split", fail_mbg)
    run_id = validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        rows = conn.execute(
            "SELECT predictor FROM validation_metric WHERE run_id = ? ORDER BY predictor", (run_id,)
        ).fetchall()
        assert [row[0] for row in rows] == ["bg_nbd", "pareto_nbd", "persistence"]
        assert conn.execute(
            "SELECT count(DISTINCT fit_id) FROM forecast WHERE run_id = ?", (run_id,)
        ).fetchone() == (2,)
    assert "mbg_nbd" in caplog.text


@pytest.mark.parametrize("ready", [{"nonconverged_model": "mbg_nbd"}], indirect=True)
def test_nonconverged_fit_does_not_hide_an_error_of_the_split(ready, monkeypatch):
    """An error that does not come from the fit stops the run with its own message."""
    original = validation.forecast_split

    def fail_split(fit, split, **kwargs):
        if fit["model"] == "mbg_nbd":
            raise ValueError("customer_calib must contain at least one customer")
        return original(fit, split, **kwargs)

    monkeypatch.setattr(validation, "forecast_split", fail_split)
    with pytest.raises(ValueError, match="at least one customer"):
        validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM validation_metric").fetchone() == (0,)


def test_missing_selection_origin_is_refused_without_writes(ready):
    with closing(db.open_main(ready.cfg)) as conn:
        conn.execute("DELETE FROM holdout_actual")
        conn.execute("DELETE FROM customer_calib")
        conn.execute("DELETE FROM split")
    with pytest.raises(IntegrityFailure, match="no selection origin"):
        validation.run_selection_validation(ready.cfg)
    with closing(db.open_main(ready.cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM forecast").fetchone() == (0,)
