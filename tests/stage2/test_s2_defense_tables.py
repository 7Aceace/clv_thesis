"""Rules of the Stage 2 defense tables in `stage2.sql`.

Every test builds a main file in a temporary data folder with made-up rows.

Basis: Stage 2 SPEC 2, 4.3 to 4.8; D2.3, D2.4, D2.12; R1, R2; decision 9 of S2.1c; decisions
T1 to T10 of the Stage 2 defense tables (DECISIONS.md).
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from types import SimpleNamespace

import pytest

from clvpipe.core import db, registry

GATE_RUN = "a" * 32
OTHER_COMMIT = "f" * 40
CREATED = "2026-12-08T00:00:00Z"
KEY = "b" * 64
STAGE2_TABLES = (
    "model_fit",
    "model_param",
    "gate_check",
    "gate_attempt",
    "gate_pass",
    "model_trigger",
    "independence_check",
    "forecast",
    "validation_metric",
    "classification_metric",
    "freeze",
    "seasonality_gap",
    "customer_full_features",
)
FIT_SQL = (
    "INSERT INTO model_fit (split_id, model, method, label, converged, loglik, n_customers,"
    " starts, gate_run_id, run_id) VALUES (?, ?, 'map', ?, ?, ?, ?, '{}', ?, ?)"
)
FREEZE_SQL = (
    "INSERT INTO freeze (dataset_id, tier, selected_on, selected_model, selected_fit_id,"
    " flagged_same_data, evidence, rule, git_commit, created_at, run_id)"
    " VALUES (?, ?, ?, ?, ?, ?, '{}', 'lowest MAE', ?, ?, ?)"
)
METRIC_SQL = (
    "INSERT INTO validation_metric (split_id, predictor, fit_id, mae, rmse, n_scored,"
    " n_new_excluded, run_id) VALUES (?, ?, ?, ?, ?, 10, 0, ?)"
)
CLASS_SQL = (
    "INSERT INTO classification_metric (split_id, predictor, fit_id, threshold, tp, fp, tn, fn,"
    " n_scored, n_new_excluded, run_id) VALUES (?, 'bg_nbd', ?, 0.5, 1, 2, 3, 4, 10, 0, ?)"
)
FORECAST_SQL = (
    "INSERT INTO forecast (fit_id, split_id, customer_key, label, horizon, horizon_weeks,"
    " expected_txn, p_alive, run_id) VALUES (?, ?, ?, ?, ?, 52.0, 1.5, 0.8, ?)"
)


class Main(SimpleNamespace):
    """An open Stage 2 run on a main file that holds both schemas."""

    def fit(
        self,
        *,
        model: str = "bg_nbd",
        split_id: str = "selection",
        label: str = "research",
        converged: int = 1,
        loglik: float | None = -100.0,
        n_customers: int = 10,
    ) -> int:
        cursor = self.conn.execute(
            FIT_SQL,
            (split_id, model, label, converged, loglik, n_customers, GATE_RUN, self.run_id),
        )
        return int(cursor.lastrowid)

    def freeze(self, fit_id: int | None, **changes: object) -> None:
        row = {
            "dataset_id": self.dataset_id,
            "tier": self.tier,
            "selected_on": "selection" if self.tier == "long" else "reporting",
            "selected_model": None if fit_id is None else "bg_nbd",
            "selected_fit_id": fit_id,
            "flagged_same_data": int(self.tier == "short"),
            "git_commit": self.commit,
            "created_at": CREATED,
            "run_id": self.run_id,
        }
        row.update(changes)
        self.conn.execute(FREEZE_SQL, tuple(row.values()))


def _main(cfg, tier: str) -> Iterator[Main]:
    with registry.run_context(
        cfg, stage=2, step="fit", increment="S2.2", resolved_config={}, seed=0
    ) as run:
        db.migrate(run.conn, [2])
        run.conn.execute("UPDATE dataset SET tier = ?", (tier,))
        yield Main(
            conn=run.conn,
            run_id=run.run_id,
            dataset_id=cfg.dataset_id,
            tier=tier,
            commit=registry.git_state().commit,
        )


@pytest.fixture
def long_main(synthetic_cfg, fake_git) -> Iterator[Main]:
    yield from _main(synthetic_cfg, "long")


@pytest.fixture
def short_main(synthetic_cfg, fake_git) -> Iterator[Main]:
    yield from _main(synthetic_cfg, "short")


def _refused(main: Main, sql: str, params: tuple, match: str) -> None:
    with pytest.raises(sqlite3.IntegrityError, match=match):
        main.conn.execute(sql, params)


# Decision 9 of S2.1c


def test_stage2_tables_exist_and_none_links_to_split(long_main: Main) -> None:
    names = {
        row[0]
        for row in long_main.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert set(STAGE2_TABLES) <= names
    for table in STAGE2_TABLES:
        linked = {row[2] for row in long_main.conn.execute(f"PRAGMA foreign_key_list({table})")}
        assert "split" not in linked, table


# The freeze (T2.16, T7)


def test_t2_16_freeze_row_cannot_be_changed_deleted_or_replaced(long_main: Main) -> None:
    long_main.freeze(long_main.fit())
    conn = long_main.conn
    with pytest.raises(sqlite3.IntegrityError, match="cannot be changed"):
        conn.execute("UPDATE freeze SET rule = 'another rule'")
    with pytest.raises(sqlite3.IntegrityError, match="cannot be deleted"):
        conn.execute("DELETE FROM freeze")
    with pytest.raises(sqlite3.IntegrityError, match="one freeze row"):
        long_main.freeze(long_main.fit(model="pareto_nbd"), selected_model="pareto_nbd")
    replace_sql = FREEZE_SQL.replace("INSERT INTO", "INSERT OR REPLACE INTO")
    with pytest.raises(sqlite3.IntegrityError, match="one freeze row"):
        conn.execute(
            replace_sql,
            (long_main.dataset_id, "long", "selection", None, None, 0, long_main.commit, CREATED,
             long_main.run_id),
        )  # fmt: skip
    assert conn.execute("SELECT count(*), max(rule) FROM freeze").fetchone() == (1, "lowest MAE")


@pytest.mark.parametrize(
    ("fit", "changes", "match"),
    [
        ({"converged": 0}, {}, "converged research fit"),
        ({"split_id": "reporting"}, {}, "converged research fit"),
        ({"model": "pareto_nbd"}, {}, "converged research fit"),
        ({}, {"git_commit": OTHER_COMMIT}, "committed code"),
        ({}, {"tier": "short", "selected_on": "reporting", "flagged_same_data": 1}, "its tier"),
        ({"split_id": "reporting"}, {"selected_on": "reporting"}, "CHECK constraint failed"),
        ({}, {"flagged_same_data": 1}, "CHECK constraint failed"),
    ],
)
def test_freeze_refuses_a_row_that_breaks_its_rules(
    long_main: Main, fit: dict, changes: dict, match: str
) -> None:
    fit_id = long_main.fit(**fit)
    with pytest.raises(sqlite3.IntegrityError, match=match):
        long_main.freeze(fit_id, **changes)
    assert long_main.conn.execute("SELECT count(*) FROM freeze").fetchone() == (0,)


def test_long_tier_freeze_names_its_fit_and_short_tier_may_wait_for_h23(
    long_main: Main,
) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        long_main.freeze(None)


def test_short_tier_freeze_is_flagged_same_data(short_main: Main) -> None:
    short_main.freeze(None)
    assert short_main.conn.execute(
        "SELECT selected_on, flagged_same_data, selected_fit_id FROM freeze"
    ).fetchone() == ("reporting", 1, None)
    assert db.has_freeze(short_main.conn)


def test_t7_short_tier_freeze_names_a_fit_on_the_reporting_split(short_main: Main) -> None:
    fit_id = short_main.fit(split_id="reporting")
    short_main.freeze(fit_id)
    assert short_main.conn.execute(
        "SELECT selected_on, selected_model, selected_fit_id FROM freeze"
    ).fetchone() == ("reporting", "bg_nbd", fit_id)


def test_t7_short_tier_freeze_refuses_a_fit_on_the_selection_split(short_main: Main) -> None:
    fit_id = short_main.fit(split_id="selection")
    with pytest.raises(sqlite3.IntegrityError, match="on the split named in selected_on"):
        short_main.freeze(fit_id)
    assert short_main.conn.execute("SELECT count(*) FROM freeze").fetchone() == (0,)


# Rows that wait for the freeze (T2.17, Rule S, T2.24, SPEC 4.7, R2)


def test_t2_17_long_tier_reporting_metric_needs_the_freeze(long_main: Main) -> None:
    fit_id = long_main.fit()
    reporting_fit = long_main.fit(split_id="reporting")
    long_main.conn.execute(METRIC_SQL, ("selection", "bg_nbd", fit_id, 0.5, 0.8, long_main.run_id))
    long_main.conn.execute(
        METRIC_SQL, ("selection", "persistence", None, 0.6, 0.9, long_main.run_id)
    )
    long_main.conn.execute(CLASS_SQL, ("selection", fit_id, long_main.run_id))
    _refused(
        long_main, METRIC_SQL, ("reporting", "bg_nbd", reporting_fit, 0.5, 0.8, long_main.run_id),
        "T2.17",
    )  # fmt: skip
    _refused(long_main, CLASS_SQL, ("reporting", reporting_fit, long_main.run_id), "T2.17")

    long_main.freeze(fit_id)
    long_main.conn.execute(
        METRIC_SQL, ("reporting", "bg_nbd", reporting_fit, 0.5, 0.8, long_main.run_id)
    )
    long_main.conn.execute(CLASS_SQL, ("reporting", reporting_fit, long_main.run_id))


def test_t2_17_short_tier_reporting_metric_needs_the_freeze(short_main: Main) -> None:
    reporting_fit = short_main.fit(split_id="reporting")
    metric = ("reporting", "bg_nbd", reporting_fit, 0.5, 0.8, short_main.run_id)
    _refused(short_main, METRIC_SQL, metric, "Rule S")
    _refused(short_main, CLASS_SQL, ("reporting", reporting_fit, short_main.run_id), "Rule S")

    short_main.freeze(None)  # the sealed reporting holdout opens only after the freeze
    short_main.conn.execute(METRIC_SQL, metric)
    short_main.conn.execute(CLASS_SQL, ("reporting", reporting_fit, short_main.run_id))


def test_t2_24_deployment_fit_and_forecast_need_the_freeze(long_main: Main) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="T2.24"):
        long_main.fit(split_id="full", label="deployment_unvalidated")
    fit_id = long_main.fit()
    _refused(
        long_main, FORECAST_SQL,
        (fit_id, "full", KEY, "deployment_unvalidated", "30_days", long_main.run_id), "T2.24",
    )  # fmt: skip

    long_main.freeze(fit_id)
    deployed = long_main.fit(split_id="full", label="deployment_unvalidated")
    long_main.conn.execute(
        FORECAST_SQL, (deployed, "full", KEY, "deployment_unvalidated", "30_days", long_main.run_id)
    )


def test_seasonality_gap_needs_the_freeze_and_a_long_tier(
    long_main: Main, synthetic_cfg, fake_git
) -> None:
    sql = (
        "INSERT INTO seasonality_gap (split_id, month, fit_id, actual, expected, ratio, gap,"
        " run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    )
    fit_id = long_main.fit()
    month = ("adversarial", "2025-11", fit_id, 30, 20.0, 1.5, 0.4, long_main.run_id)
    _refused(long_main, sql, month, "SPEC 4.7")
    long_main.freeze(fit_id)
    long_main.conn.execute(sql, month)
    long_main.conn.execute(sql, ("reporting", "all", fit_id, 22, 20.0, 1.1, None, long_main.run_id))
    _refused(
        long_main, sql, ("adversarial", "2025-12", fit_id, 30, 20.0, 2.0, 0.9, long_main.run_id),
        "CHECK constraint failed",
    )  # fmt: skip


def test_r2_customer_full_features_need_the_freeze(long_main: Main) -> None:
    sql = (
        "INSERT INTO customer_full_features (customer_key, x, recency_conv, frequency_conv,"
        " monetary_conv, run_id) VALUES (?, 2, 30.0, 3, 15.0, ?)"
    )
    _refused(long_main, sql, (KEY, long_main.run_id), "R2")
    long_main.freeze(long_main.fit())
    long_main.conn.execute(sql, (KEY, long_main.run_id))


@pytest.mark.parametrize(
    ("row", "match"),
    [
        (("ab" * 31, 2, 30.0, 3, 15.0), "CHECK constraint failed"),  # key shorter than 64
        (("G" * 64, 2, 30.0, 3, 15.0), "CHECK constraint failed"),  # key not lower hex
        ((KEY, -1, 30.0, 0, 15.0), "CHECK constraint failed"),  # x below 0
        ((KEY, 2, -1.0, 3, 15.0), "CHECK constraint failed"),  # recency below 0
        ((KEY, 2, 30.0, 2, 15.0), "CHECK constraint failed"),  # frequency_conv is not x + 1
        ((KEY, 2, 30.0, 3, -1.0), "CHECK constraint failed"),  # money below 0
        ((KEY, 2, 30.0, 3, 0.0), "SD-99"),  # zero money outside the gate dataset
    ],
)
def test_t9_customer_full_features_keeps_the_checks_of_customer_full(
    long_main: Main, row: tuple, match: str
) -> None:
    long_main.freeze(long_main.fit())
    sql = (
        "INSERT INTO customer_full_features (customer_key, x, recency_conv, frequency_conv,"
        " monetary_conv, run_id) VALUES (?, ?, ?, ?, ?, ?)"
    )
    _refused(long_main, sql, (*row, long_main.run_id), match)


def test_t9_customer_full_features_refuses_zero_money_on_update(long_main: Main) -> None:
    long_main.freeze(long_main.fit())
    long_main.conn.execute(
        "INSERT INTO customer_full_features (customer_key, x, recency_conv, frequency_conv,"
        " monetary_conv, run_id) VALUES (?, 2, 30.0, 3, 15.0, ?)",
        (KEY, long_main.run_id),
    )
    with pytest.raises(sqlite3.IntegrityError, match="SD-99"):
        long_main.conn.execute(
            "UPDATE customer_full_features SET monetary_conv = 0 WHERE customer_key = ?", (KEY,)
        )


# The S2.2 tables (T1 to T3)


def test_model_fit_records_a_failed_fit_but_never_as_converged(long_main: Main) -> None:
    long_main.fit(converged=0, loglik=None, n_customers=0, model="gamma_gamma")
    for changes in ({"loglik": None}, {"n_customers": 0}):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            long_main.fit(converged=1, **changes)


def test_model_trigger_enabled_follows_the_strict_threshold(long_main: Main) -> None:
    sql = (
        "INSERT INTO model_trigger (run_id, dataset_id, model, share_x0, threshold, enabled)"
        " VALUES (?, ?, 'mbg_nbd', ?, 0.40, ?)"
    )
    params = (long_main.run_id, long_main.dataset_id)
    _refused(long_main, sql, (*params, 0.40, 1), "CHECK constraint failed")
    long_main.conn.execute(sql, (*params, 0.41, 1))
    _refused(long_main, sql, (*params, 0.41, 1), "UNIQUE constraint failed")


@pytest.mark.parametrize(
    ("row", "match"),
    [
        ((None, None, None, None, None), "CHECK constraint failed"),  # undefined needs a reason
        ((0.2, None, None, None, None), "CHECK constraint failed"),  # r without its verdict
        ((None, None, None, 1, None), "CHECK constraint failed"),  # verdict without r
        ((0.2, 0.1, None, 1, None), "CHECK constraint failed"),  # half an interval
        ((0.2, 0.3, 0.1, 1, None), "CHECK constraint failed"),  # interval upside down
    ],
)
def test_independence_check_rules(long_main: Main, row: tuple, match: str) -> None:
    sql = (
        "INSERT INTO independence_check (split_id, n_customers, pearson_r, ci_low, ci_high,"
        " passed, reason, run_id) VALUES ('selection', 4, ?, ?, ?, ?, ?, ?)"
    )
    _refused(long_main, sql, (*row, long_main.run_id), match)


def test_independence_check_accepts_a_result_or_a_reason_once_per_split(long_main: Main) -> None:
    sql = (
        "INSERT INTO independence_check (split_id, n_customers, pearson_r, ci_low, ci_high,"
        " passed, reason, run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
    )
    run_id = long_main.run_id
    long_main.conn.execute(sql, ("selection", 50, 0.6, 0.4, 0.75, 0, None, run_id))
    long_main.conn.execute(sql, ("reporting", 1, None, None, None, None, "one customer", run_id))
    _refused(long_main, sql, ("selection", 50, 0.1, 0.0, 0.2, 1, None, run_id), "UNIQUE")


# The S2.3 tables (T4, T5)


def test_validation_metric_rmse_is_never_below_mae_and_baselines_have_no_fit(
    long_main: Main,
) -> None:
    fit_id = long_main.fit()
    run_id = long_main.run_id
    _refused(long_main, METRIC_SQL, ("selection", "bg_nbd", fit_id, 0.9, 0.8, run_id), "CHECK")
    _refused(long_main, METRIC_SQL, ("selection", "persistence", fit_id, 0.5, 0.8, run_id), "CHECK")
    _refused(long_main, METRIC_SQL, ("selection", "bg_nbd", None, 0.5, 0.8, run_id), "CHECK")


def test_classification_counts_add_up_and_hiatus_carries_its_months(long_main: Main) -> None:
    sql = (
        "INSERT INTO classification_metric (split_id, predictor, fit_id, threshold,"
        " hiatus_months, tp, fp, tn, fn, n_scored, n_new_excluded, run_id)"
        " VALUES ('selection', ?, ?, ?, ?, 1, 2, 3, 4, ?, 0, ?)"
    )
    fit_id = long_main.fit()
    run_id = long_main.run_id
    _refused(long_main, sql, ("bg_nbd", fit_id, 0.5, None, 11, run_id), "CHECK")
    _refused(long_main, sql, ("hiatus", None, None, None, 10, run_id), "CHECK")
    _refused(long_main, sql, ("hiatus", None, 0.5, 4, 10, run_id), "CHECK")
    long_main.conn.execute(sql, ("hiatus", None, None, 4, 10, run_id))


@pytest.mark.parametrize(
    ("split_id", "label", "horizon"),
    [
        ("full", "validated_calibration", "holdout"),
        ("selection", "deployment_unvalidated", "30_days"),
        ("selection", "validated_calibration", "30_days"),
    ],
)
def test_forecast_label_split_and_horizon_agree(
    long_main: Main, split_id: str, label: str, horizon: str
) -> None:
    fit_id = long_main.fit()
    long_main.freeze(fit_id)
    _refused(
        long_main, FORECAST_SQL, (fit_id, split_id, KEY, label, horizon, long_main.run_id), "CHECK"
    )


def test_forecast_spend_needs_its_gamma_gamma_fit(long_main: Main) -> None:
    sql = (
        "INSERT INTO forecast (fit_id, monetary_fit_id, split_id, customer_key, label, horizon,"
        " horizon_weeks, expected_txn, p_alive, expected_spend_amt, run_id)"
        " VALUES (?, ?, 'selection', ?, 'validated_calibration', 'holdout', 52.0, 1.5, 0.8,"
        " 30.0, ?)"
    )
    fit_id = long_main.fit()
    _refused(long_main, sql, (fit_id, None, KEY, long_main.run_id), "CHECK")
    spend = long_main.fit(model="gamma_gamma")
    long_main.conn.execute(sql, (fit_id, spend, KEY, long_main.run_id))
    _refused(long_main, sql, (fit_id, spend, KEY, long_main.run_id), "UNIQUE")


def test_model_param_takes_mcmc_diagnostics(long_main: Main) -> None:
    fit_id = long_main.fit()
    long_main.conn.execute(
        "INSERT INTO model_param (fit_id, param, estimate, r_hat, ess_bulk, run_id)"
        " VALUES (?, 'r', 0.5, 1.004, 812.0, ?)",
        (fit_id, long_main.run_id),
    )
    _refused(
        long_main,
        "INSERT INTO model_param (fit_id, param, estimate, ess_bulk, run_id)"
        " VALUES (?, 'alpha', 4.0, -1.0, ?)",
        (fit_id, long_main.run_id),
        "CHECK",
    )
