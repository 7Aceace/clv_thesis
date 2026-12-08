"""Rules of the Stage 2 defense tables in `stage2.sql`.

Every test builds a main file in a temporary data folder with made-up rows.

Basis: Stage 2 SPEC 2, 4.3 to 4.8; D2.3, D2.4, D2.12; R1, R2; H-23; decision 9 of S2.1c;
decisions T1 to T11 of the Stage 2 defense tables (DECISIONS.md).
"""

from __future__ import annotations

import json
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
    "freeze_choice",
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
    " VALUES (?, ?, ?, ?, ?, ?, ?, 'lowest MAE', ?, ?, ?)"
)
HIATUS_SQL = (
    "INSERT INTO classification_metric (split_id, predictor, hiatus_months, tp, fp, tn, fn,"
    " n_scored, n_new_excluded, run_id) VALUES (?, 'hiatus', 4, 1, 2, 3, 4, 10, 0, ?)"
)
CHOICE_SQL = (
    "INSERT INTO freeze_choice (dataset_id, selected_model, selected_fit_id, metric_id,"
    " created_at, run_id) VALUES (?, ?, ?, ?, ?, ?)"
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
        gate_run_id: str | None = GATE_RUN,
    ) -> int:
        cursor = self.conn.execute(
            FIT_SQL,
            (split_id, model, label, converged, loglik, n_customers, gate_run_id, self.run_id),
        )
        return int(cursor.lastrowid)

    def freeze(
        self, fit_id: int | None, candidates: list[int] | None = None, **changes: object
    ) -> None:
        selected_on = "selection" if self.tier == "long" else "reporting"
        if candidates is None:
            candidates = [fit_id if fit_id is not None else self.fit(split_id=selected_on)]
        row = {
            "dataset_id": self.dataset_id,
            "tier": self.tier,
            "selected_on": "selection" if self.tier == "long" else "reporting",
            "selected_model": None if fit_id is None else "bg_nbd",
            "selected_fit_id": fit_id,
            "flagged_same_data": int(self.tier == "short"),
            "evidence": json.dumps({"candidates": [self._evidence(c) for c in candidates]}),
            "git_commit": self.commit,
            "created_at": CREATED,
            "run_id": self.run_id,
        }
        row.update(changes)
        self.conn.execute(FREEZE_SQL, tuple(row.values()))

    def _evidence(self, fit_id: int) -> dict[str, object]:
        """Return one candidate of the evidence; a converged long-tier one names its metric."""
        model, split_id, converged = self.conn.execute(
            "SELECT model, split_id, converged FROM model_fit WHERE fit_id = ?", (fit_id,)
        ).fetchone()
        entry: dict[str, object] = {"fit_id": fit_id, "converged": converged}
        if self.tier == "long" and converged == 1 and split_id == "selection":
            found = self.conn.execute(
                "SELECT metric_id, mae, rmse FROM validation_metric"
                " WHERE fit_id = ? AND split_id = 'selection'",
                (fit_id,),
            ).fetchone()
            if found is None:
                cursor = self.conn.execute(
                    METRIC_SQL, ("selection", model, fit_id, 0.5, 0.8, self.run_id)
                )
                found = (cursor.lastrowid, 0.5, 0.8)
            entry.update(zip(("metric_id", "mae", "rmse"), found, strict=True))
        return entry

    def score_baselines(self, run_id: str | None = None) -> None:
        """Score persistence and hiatus at the reporting origin (H-23)."""
        run_id = run_id or self.run_id
        self.conn.execute(METRIC_SQL, ("reporting", "persistence", None, 0.6, 0.9, run_id))
        self.conn.execute(HIATUS_SQL, ("reporting", run_id))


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
            (long_main.dataset_id, "long", "selection", None, None, 0,
             '{"candidates": [{"fit_id": 1}]}', long_main.commit, CREATED, long_main.run_id),
        )  # fmt: skip
    assert conn.execute("SELECT count(*), max(rule) FROM freeze").fetchone() == (1, "lowest MAE")


@pytest.mark.parametrize(
    ("fit", "changes", "match"),
    [
        ({"converged": 0}, {}, "converged research fit"),
        ({"split_id": "reporting"}, {}, "on the split named in selected_on"),
        ({"model": "pareto_nbd"}, {}, "converged research fit"),
        ({}, {"git_commit": OTHER_COMMIT}, "committed code"),
        ({}, {"tier": "short", "selected_on": "reporting", "flagged_same_data": 1}, "its tier"),
        ({"split_id": "reporting"}, {"selected_on": "reporting"}, "name its selection metric"),
        ({}, {"flagged_same_data": 1}, "CHECK constraint failed"),
        ({}, {"candidates": "other"}, "one of the candidates"),
    ],
)
def test_freeze_refuses_a_row_that_breaks_its_rules(
    long_main: Main, fit: dict, changes: dict, match: str
) -> None:
    fit_id = long_main.fit(**fit)
    if changes.get("candidates") == "other":
        changes["candidates"] = [long_main.fit(model="pareto_nbd")]
    with pytest.raises(sqlite3.IntegrityError, match=match):
        long_main.freeze(fit_id, **changes)
    assert long_main.conn.execute("SELECT count(*) FROM freeze").fetchone() == (0,)


def test_long_tier_freeze_names_its_fit(long_main: Main) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        long_main.freeze(None)


def test_short_tier_freeze_is_flagged_same_data(short_main: Main) -> None:
    short_main.freeze(None)
    assert short_main.conn.execute(
        "SELECT selected_on, flagged_same_data, selected_fit_id FROM freeze"
    ).fetchone() == ("reporting", 1, None)
    assert db.has_freeze(short_main.conn)


def test_h23_short_tier_freeze_names_no_fit(short_main: Main) -> None:
    fit_id = short_main.fit(split_id="reporting")
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        short_main.freeze(fit_id)
    assert short_main.conn.execute("SELECT count(*) FROM freeze").fetchone() == (0,)


def test_t7_short_tier_candidates_are_on_the_reporting_split(short_main: Main) -> None:
    candidate = short_main.fit(split_id="selection")
    with pytest.raises(sqlite3.IntegrityError, match="on the split named in selected_on"):
        short_main.freeze(None, candidates=[candidate])
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        short_main.freeze(None, candidates=[])
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        short_main.freeze(None, candidates=[candidate], selected_on="selection")
    assert short_main.conn.execute("SELECT count(*) FROM freeze").fetchone() == (0,)


# The short tier's choice (H-23, T11)


def _frozen_short_tier(main: Main, b_mae: float = 0.6, b_rmse: float = 0.7) -> dict[str, int]:
    """Freeze three reporting candidates and score the two that converged."""
    a = main.fit(split_id="reporting")
    b = main.fit(split_id="reporting", model="pareto_nbd")
    c = main.fit(split_id="reporting", model="mbg_nbd", converged=0)
    main.freeze(None, candidates=[a, b, c])
    a_metric = main.conn.execute(METRIC_SQL, ("reporting", "bg_nbd", a, 0.5, 0.8, main.run_id))
    b_metric = main.conn.execute(
        METRIC_SQL, ("reporting", "pareto_nbd", b, b_mae, b_rmse, main.run_id)
    )
    main.score_baselines()
    return {"a": a, "b": b, "c": c, "a_metric": a_metric.lastrowid, "b_metric": b_metric.lastrowid}


def _choose(main: Main, model: str, fit_id: int, metric_id: int) -> None:
    main.conn.execute(CHOICE_SQL, (main.dataset_id, model, fit_id, metric_id, CREATED, main.run_id))


def test_t11_short_tier_choice_is_the_lowest_mae_and_written_once(short_main: Main) -> None:
    ids = _frozen_short_tier(short_main)
    _choose(short_main, "bg_nbd", ids["a"], ids["a_metric"])
    conn = short_main.conn
    with pytest.raises(sqlite3.IntegrityError, match="cannot be changed"):
        conn.execute("UPDATE freeze_choice SET selected_model = 'pareto_nbd'")
    with pytest.raises(sqlite3.IntegrityError, match="cannot be deleted"):
        conn.execute("DELETE FROM freeze_choice")
    with pytest.raises(sqlite3.IntegrityError, match="written once"):
        _choose(short_main, "pareto_nbd", ids["b"], ids["b_metric"])
    replace_sql = CHOICE_SQL.replace("INSERT INTO", "INSERT OR REPLACE INTO")
    with pytest.raises(sqlite3.IntegrityError, match="written once"):
        conn.execute(
            replace_sql,
            (short_main.dataset_id, "pareto_nbd", ids["b"], ids["b_metric"], CREATED,
             short_main.run_id),
        )  # fmt: skip
    assert conn.execute("SELECT selected_fit_id FROM freeze_choice").fetchall() == [(ids["a"],)]
    assert conn.execute("SELECT selected_fit_id FROM freeze").fetchone() == (None,)


def test_t11_short_tier_choice_breaks_an_exact_mae_tie_by_rmse(short_main: Main) -> None:
    ids = _frozen_short_tier(short_main, b_mae=0.5, b_rmse=0.7)
    with pytest.raises(sqlite3.IntegrityError, match="lower RMSE"):
        _choose(short_main, "bg_nbd", ids["a"], ids["a_metric"])
    _choose(short_main, "pareto_nbd", ids["b"], ids["b_metric"])


@pytest.mark.parametrize(
    ("case", "match"),
    [
        ("higher_mae", "lower MAE"),
        ("not_converged", "converged candidate"),
        ("not_a_candidate", "converged candidate"),
        ("wrong_model", "converged candidate"),
        ("metric_of_another_fit", "reporting metric of the selected fit"),
        ("candidate_not_scored", "every converged candidate"),
    ],
)
def test_t11_short_tier_choice_refuses_a_row_that_breaks_the_rule(
    short_main: Main, case: str, match: str
) -> None:
    if case == "candidate_not_scored":
        a = short_main.fit(split_id="reporting")
        b = short_main.fit(split_id="reporting", model="pareto_nbd")
        short_main.freeze(None, candidates=[a, b])
        metric = short_main.conn.execute(
            METRIC_SQL, ("reporting", "bg_nbd", a, 0.5, 0.8, short_main.run_id)
        )
        short_main.score_baselines()
        choice = ("bg_nbd", a, metric.lastrowid)
    else:
        ids = _frozen_short_tier(short_main)
        choice = {
            "higher_mae": ("pareto_nbd", ids["b"], ids["b_metric"]),
            "not_converged": ("mbg_nbd", ids["c"], ids["a_metric"]),
            "not_a_candidate": ("bg_nbd", short_main.fit(split_id="reporting"), ids["a_metric"]),
            "wrong_model": ("pareto_nbd", ids["a"], ids["a_metric"]),
            "metric_of_another_fit": ("bg_nbd", ids["a"], ids["b_metric"]),
        }[case]
    with pytest.raises(sqlite3.IntegrityError, match=match):
        _choose(short_main, *choice)
    assert short_main.conn.execute("SELECT count(*) FROM freeze_choice").fetchone() == (0,)


def test_t11_choice_needs_a_short_tier_freeze(long_main: Main, short_main: Main) -> None:
    with pytest.raises(sqlite3.IntegrityError, match="short-tier freeze row"):
        _choose(short_main, "bg_nbd", short_main.fit(split_id="reporting"), 1)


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


def test_t2_24_deployment_fit_is_on_full_and_of_the_frozen_family(long_main: Main) -> None:
    long_main.freeze(long_main.fit())  # the frozen family is bg_nbd
    with pytest.raises(sqlite3.IntegrityError, match="split full"):
        long_main.fit(split_id="selection", label="deployment_unvalidated")
    with pytest.raises(sqlite3.IntegrityError, match="frozen family"):
        long_main.fit(split_id="full", model="pareto_nbd", label="deployment_unvalidated")
    long_main.fit(split_id="full", label="deployment_unvalidated")
    long_main.fit(split_id="full", model="gamma_gamma", label="deployment_unvalidated")


def test_t2_24_deployment_fit_names_its_pass(long_main: Main) -> None:
    long_main.freeze(long_main.fit())
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        long_main.fit(split_id="full", label="deployment_unvalidated", gate_run_id=None)


def test_t2_24_short_tier_deployment_waits_for_its_choice(short_main: Main) -> None:
    ids = _frozen_short_tier(short_main)
    with pytest.raises(sqlite3.IntegrityError, match="frozen family"):
        short_main.fit(split_id="full", label="deployment_unvalidated")
    _choose(short_main, "bg_nbd", ids["a"], ids["a_metric"])
    short_main.fit(split_id="full", label="deployment_unvalidated")
    with pytest.raises(sqlite3.IntegrityError, match="frozen family"):
        short_main.fit(split_id="full", model="pareto_nbd", label="deployment_unvalidated")


SPEND_SQL = (
    "INSERT INTO forecast (fit_id, monetary_fit_id, split_id, customer_key, label, horizon,"
    " horizon_weeks, expected_txn, p_alive, expected_spend_amt, run_id)"
    " VALUES (?, ?, ?, ?, ?, ?, 52.0, 1.5, 0.8, 30.0, ?)"
)


def test_t4_forecast_comes_from_a_fit_of_its_split_and_label(long_main: Main) -> None:
    research = long_main.fit()
    research_spend = long_main.fit(model="gamma_gamma")
    long_main.freeze(research)
    deployed = long_main.fit(split_id="full", label="deployment_unvalidated")
    deployed_spend = long_main.fit(
        split_id="full", model="gamma_gamma", label="deployment_unvalidated"
    )
    run_id = long_main.run_id
    validated = ("validated_calibration", "holdout", run_id)
    deployment = ("deployment_unvalidated", "30_days", run_id)
    for row in [
        (research, "reporting", KEY, *validated),  # a fit of another split
        (research, "full", KEY, *deployment),  # a research fit for a deployment
        (research_spend, "selection", KEY, *validated),  # Gamma-Gamma as the transaction fit
    ]:
        _refused(long_main, FORECAST_SQL, row, "T4")
    for row in [
        (deployed, research_spend, "full", KEY, *deployment),  # spend from another split and label
        (research, research, "selection", KEY, *validated),  # spend from a transaction fit
    ]:
        _refused(long_main, SPEND_SQL, row, "T4")
    assert long_main.conn.execute("SELECT count(*) FROM forecast").fetchone() == (0,)
    long_main.conn.execute(SPEND_SQL, (research, research_spend, "selection", KEY, *validated))
    long_main.conn.execute(SPEND_SQL, (deployed, deployed_spend, "full", KEY, *deployment))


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
    _refused(long_main, sql, (*params, 0.41, 1), "append-only")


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
    _refused(long_main, sql, ("selection", 50, 0.1, 0.0, 0.2, 1, None, run_id), "append-only")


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
    _refused(long_main, sql, (fit_id, spend, KEY, long_main.run_id), "append-only")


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


# The tables of a run are append-only (T5), so the rules checked on insert still hold


def _one_row_in_each_run_table(main: Main) -> None:
    """Write one row in each table of a run, after a freeze of a long-tier dataset."""
    run_id = main.run_id
    fit_id = main.fit()
    main.freeze(fit_id)
    main.conn.execute(
        "INSERT INTO model_param (fit_id, param, estimate, run_id) VALUES (?, 'r', 0.5, ?)",
        (fit_id, run_id),
    )
    main.conn.execute(CLASS_SQL, ("selection", fit_id, run_id))
    main.conn.execute(
        FORECAST_SQL, (fit_id, "selection", KEY, "validated_calibration", "holdout", run_id)
    )
    main.conn.execute(
        "INSERT INTO independence_check (split_id, n_customers, pearson_r, ci_low, ci_high,"
        " passed, reason, run_id) VALUES ('selection', 50, 0.1, 0.0, 0.2, 1, NULL, ?)",
        (run_id,),
    )
    main.conn.execute(
        "INSERT INTO model_trigger (run_id, dataset_id, model, share_x0, threshold, enabled)"
        " VALUES (?, ?, 'mbg_nbd', 0.5, 0.4, 1)",
        (run_id, main.dataset_id),
    )
    main.conn.execute(
        "INSERT INTO seasonality_gap (split_id, month, fit_id, actual, expected, ratio, gap,"
        " run_id) VALUES ('reporting', 'all', ?, 22, 20.0, 1.1, NULL, ?)",
        (fit_id, run_id),
    )


def test_t5_run_tables_cannot_be_edited_deleted_or_replaced(long_main: Main) -> None:
    _one_row_in_each_run_table(long_main)
    changes = {
        "model_fit": "converged = 0",
        "model_param": "estimate = 0.0",
        "validation_metric": "mae = 9.0, rmse = 9.0",
        "classification_metric": "tp = tp",
        "forecast": "expected_txn = 0.0",
        "independence_check": "passed = 0",
        "model_trigger": "share_x0 = share_x0",
        "seasonality_gap": "actual = actual",
    }
    conn = long_main.conn
    for table, change in changes.items():
        before = conn.execute(f"SELECT * FROM {table}").fetchall()  # noqa: S608
        assert before, table
        for sql in (
            f"UPDATE {table} SET {change}",  # noqa: S608
            f"DELETE FROM {table}",  # noqa: S608
            f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",  # noqa: S608
        ):
            with pytest.raises(sqlite3.IntegrityError, match=f"{table} is append-only"):
                conn.execute(sql)
        assert conn.execute(f"SELECT * FROM {table}").fetchall() == before  # noqa: S608


def test_t6_and_t2_24_cannot_be_reached_by_an_update(long_main: Main) -> None:
    research = long_main.fit()
    long_main.conn.execute(
        METRIC_SQL, ("selection", "bg_nbd", research, 0.5, 0.8, long_main.run_id)
    )
    long_main.conn.execute(CLASS_SQL, ("selection", research, long_main.run_id))
    for sql in (
        "UPDATE validation_metric SET split_id = 'reporting'",
        "UPDATE classification_metric SET split_id = 'reporting'",
        "UPDATE model_fit SET label = 'deployment_unvalidated', split_id = 'full'",
    ):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            long_main.conn.execute(sql)
    assert long_main.conn.execute(
        "SELECT count(*) FROM validation_metric WHERE split_id = 'reporting'"
    ).fetchone() == (0,)


def test_t11_the_evidence_of_a_choice_cannot_change(short_main: Main) -> None:
    ids = _frozen_short_tier(short_main)
    _choose(short_main, "bg_nbd", ids["a"], ids["a_metric"])
    replace_sql = (
        "INSERT OR REPLACE INTO validation_metric (metric_id, split_id, predictor, fit_id, mae,"
        " rmse, n_scored, n_new_excluded, run_id)"
        " VALUES (?, 'reporting', 'bg_nbd', ?, 9.0, 9.0, 10, 0, ?)"
    )
    conn = short_main.conn
    for sql, params in (
        (
            "UPDATE validation_metric SET mae = 9.0, rmse = 9.0 WHERE metric_id = ?",
            (ids["a_metric"],),
        ),
        (replace_sql, (ids["a_metric"], ids["a"], short_main.run_id)),
        ("DELETE FROM validation_metric WHERE metric_id = ?", (ids["b_metric"],)),
        ("UPDATE model_fit SET converged = 0 WHERE fit_id = ?", (ids["a"],)),
        ("DELETE FROM model_fit WHERE fit_id = ?", (ids["c"],)),
    ):
        with pytest.raises(sqlite3.IntegrityError, match="append-only"):
            conn.execute(sql, params)
    assert conn.execute(
        "SELECT mae FROM validation_metric WHERE metric_id = ?", (ids["a_metric"],)
    ).fetchone() == (0.5,)


def test_t7_candidates_are_different_models(short_main: Main) -> None:
    a = short_main.fit(split_id="reporting")
    b = short_main.fit(split_id="reporting")
    with pytest.raises(sqlite3.IntegrityError, match="different model"):
        short_main.freeze(None, candidates=[a, b])
    with pytest.raises(sqlite3.IntegrityError, match="different model"):
        short_main.freeze(None, candidates=[a, a])
    assert short_main.conn.execute("SELECT count(*) FROM freeze").fetchone() == (0,)


# The evidence of the freeze, the commit of the choice and the baselines (T7, T11, H-23)


def _other_run(main: Main, commit: str) -> str:
    """Add a running Stage 2 run of another commit, as a later process would."""
    run_id = "e" * 32
    main.conn.execute(
        "INSERT INTO run SELECT ?, dataset_id, stage, step, increment, status, ?, git_dirty,"
        " allow_dirty, config_sha256, seed, lib_versions, started_at, finished_at, error_class"
        " FROM run WHERE run_id = ?",
        (run_id, commit, main.run_id),
    )
    return run_id


def _evidence(*entries: dict[str, object]) -> dict[str, str]:
    return {"evidence": json.dumps({"candidates": list(entries)})}


@pytest.mark.parametrize(
    ("entry", "match"),
    [
        ({}, "convergence of its fit"),
        ({"converged": 0}, "convergence of its fit"),
        ({"converged": 1}, "name its selection metric"),
        ({"converged": 1, "metric": True, "mae": 0.4}, "name its selection metric"),
    ],
)
def test_t7_long_tier_evidence_names_convergence_and_selection_scores(
    long_main: Main, entry: dict, match: str
) -> None:
    fit_id = long_main.fit()
    candidate: dict[str, object] = {"fit_id": fit_id, **entry}
    if candidate.pop("metric", None):
        cursor = long_main.conn.execute(
            METRIC_SQL, ("selection", "bg_nbd", fit_id, 0.5, 0.8, long_main.run_id)
        )
        candidate.update(metric_id=cursor.lastrowid, rmse=0.8)
    with pytest.raises(sqlite3.IntegrityError, match=match):
        long_main.freeze(fit_id, **_evidence(candidate))


def test_t7_long_tier_evidence_names_a_metric_of_the_selection_split(long_main: Main) -> None:
    fit_id = long_main.fit()
    other = long_main.fit(model="pareto_nbd")
    cursor = long_main.conn.execute(
        METRIC_SQL, ("selection", "pareto_nbd", other, 0.5, 0.8, long_main.run_id)
    )
    wrong = {"fit_id": fit_id, "converged": 1, "metric_id": cursor.lastrowid, "mae": 0.5}
    with pytest.raises(sqlite3.IntegrityError, match="name its selection metric"):
        long_main.freeze(fit_id, **_evidence({**wrong, "rmse": 0.8}))


def test_t7_long_tier_metrics_come_from_one_run(long_main: Main) -> None:
    a = long_main.fit()
    b = long_main.fit(model="pareto_nbd")
    later = _other_run(long_main, long_main.commit)
    a_metric = long_main.conn.execute(
        METRIC_SQL, ("selection", "bg_nbd", a, 0.5, 0.8, long_main.run_id)
    )
    b_metric = long_main.conn.execute(METRIC_SQL, ("selection", "pareto_nbd", b, 0.6, 0.9, later))
    entries = (
        {"fit_id": a, "converged": 1, "metric_id": a_metric.lastrowid, "mae": 0.5, "rmse": 0.8},
        {"fit_id": b, "converged": 1, "metric_id": b_metric.lastrowid, "mae": 0.6, "rmse": 0.9},
    )
    with pytest.raises(sqlite3.IntegrityError, match="one run"):
        long_main.freeze(a, **_evidence(*entries))


def test_t7_long_tier_selected_fit_has_the_lowest_mae_then_rmse(long_main: Main) -> None:
    a = long_main.fit()
    b = long_main.fit(model="pareto_nbd")
    long_main.conn.execute(METRIC_SQL, ("selection", "bg_nbd", a, 0.5, 0.8, long_main.run_id))
    long_main.conn.execute(METRIC_SQL, ("selection", "pareto_nbd", b, 0.4, 0.9, long_main.run_id))
    with pytest.raises(sqlite3.IntegrityError, match="lower MAE"):
        long_main.freeze(a, candidates=[a, b])
    long_main.freeze(b, candidates=[a, b], selected_model="pareto_nbd")


def test_t7_long_tier_exact_mae_tie_goes_to_the_lower_rmse(long_main: Main) -> None:
    a = long_main.fit()
    b = long_main.fit(model="pareto_nbd")
    long_main.conn.execute(METRIC_SQL, ("selection", "bg_nbd", a, 0.5, 0.8, long_main.run_id))
    long_main.conn.execute(METRIC_SQL, ("selection", "pareto_nbd", b, 0.5, 0.7, long_main.run_id))
    with pytest.raises(sqlite3.IntegrityError, match="lower RMSE"):
        long_main.freeze(a, candidates=[a, b])
    long_main.freeze(b, candidates=[a, b], selected_model="pareto_nbd")


def test_t7_short_tier_candidate_carries_no_score(short_main: Main) -> None:
    fit_id = short_main.fit(split_id="reporting")
    for extra in ({"mae": 0.5}, {"rmse": 0.8}, {"metric_id": 1}):
        with pytest.raises(sqlite3.IntegrityError, match="carries no score"):
            short_main.freeze(None, **_evidence({"fit_id": fit_id, "converged": 1, **extra}))
    assert short_main.conn.execute("SELECT count(*) FROM freeze").fetchone() == (0,)


def test_t11_choice_runs_on_the_commit_of_the_freeze(short_main: Main) -> None:
    ids = _frozen_short_tier(short_main)
    later = _other_run(short_main, OTHER_COMMIT)
    short_main.conn.execute(METRIC_SQL, ("reporting", "bg_nbd", ids["a"], 0.5, 0.8, later))
    with pytest.raises(sqlite3.IntegrityError, match="commit in the freeze row"):
        short_main.conn.execute(
            CHOICE_SQL, (short_main.dataset_id, "bg_nbd", ids["a"], ids["a_metric"], CREATED, later)
        )
    _choose(short_main, "bg_nbd", ids["a"], ids["a_metric"])


def test_h23_choice_needs_both_baselines_in_its_run(short_main: Main) -> None:
    a = short_main.fit(split_id="reporting")
    short_main.freeze(None, candidates=[a])
    metric = short_main.conn.execute(
        METRIC_SQL, ("reporting", "bg_nbd", a, 0.5, 0.8, short_main.run_id)
    ).lastrowid
    with pytest.raises(sqlite3.IntegrityError, match="both baselines"):
        _choose(short_main, "bg_nbd", a, metric)
    short_main.conn.execute(
        METRIC_SQL, ("reporting", "persistence", None, 0.6, 0.9, short_main.run_id)
    )
    with pytest.raises(sqlite3.IntegrityError, match="both baselines"):
        _choose(short_main, "bg_nbd", a, metric)
    short_main.conn.execute(HIATUS_SQL, ("reporting", short_main.run_id))
    _choose(short_main, "bg_nbd", a, metric)


# A model's metric is the score of its own fit (T5, T7, T11)


def _metric(main: Main, table: str, split_id: str, predictor: str, fit_id: int) -> None:
    if table == "validation_metric":
        main.conn.execute(METRIC_SQL, (split_id, predictor, fit_id, 0.5, 0.8, main.run_id))
    else:
        sql = CLASS_SQL.replace("'bg_nbd'", "?")
        main.conn.execute(sql, (split_id, predictor, fit_id, main.run_id))


@pytest.mark.parametrize("table", ["validation_metric", "classification_metric"])
def test_t5_metric_predictor_and_split_match_its_fit(long_main: Main, table: str) -> None:
    long_main.freeze(long_main.fit())  # reporting metrics may follow the freeze (T6)
    pareto = long_main.fit(model="pareto_nbd")
    reporting_mbg = long_main.fit(model="mbg_nbd", split_id="reporting")
    spend = long_main.fit(model="gamma_gamma")
    for split_id, predictor, fit_id in [
        ("selection", "mbg_nbd", pareto),  # a pareto_nbd fit scored under another model
        ("selection", "mbg_nbd", reporting_mbg),  # a reporting fit scored at the selection origin
        ("reporting", "pareto_nbd", pareto),  # a selection fit scored at the reporting origin
        ("reporting", "mbg_nbd", spend),  # a Gamma-Gamma fit scored as a transaction model
    ]:
        with pytest.raises(sqlite3.IntegrityError, match="predictor must be the model of its fit"):
            _metric(long_main, table, split_id, predictor, fit_id)
    assert long_main.conn.execute(
        f"SELECT count(*) FROM {table} WHERE fit_id IN (?, ?, ?)",  # noqa: S608
        (pareto, reporting_mbg, spend),
    ).fetchone() == (0,)
    _metric(long_main, table, "selection", "pareto_nbd", pareto)
    _metric(long_main, table, "reporting", "mbg_nbd", reporting_mbg)


def test_t11_choice_cannot_rest_on_another_model_s_score(short_main: Main) -> None:
    a = short_main.fit(split_id="reporting")
    b = short_main.fit(split_id="reporting", model="pareto_nbd")
    short_main.freeze(None, candidates=[a, b])
    # Scoring fit a under pareto_nbd would let a borrow b's place in the comparison.
    _refused(
        short_main, METRIC_SQL, ("reporting", "pareto_nbd", a, 0.1, 0.2, short_main.run_id),
        "predictor must be the model of its fit",
    )  # fmt: skip
