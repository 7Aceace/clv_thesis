"""S2.4b reporting-origin scores and aggregate reports on made-up rows."""

from __future__ import annotations

import json
from contextlib import closing
from types import SimpleNamespace

import pandas as pd
import pytest

from clvpipe.core import db, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import gate, holdout, metrics, reporting, selection
from clvpipe.stage2.commands import COMMANDS

GATE_RUN = "a" * 32
CUSTOMERS = [f"{number:064x}" for number in range(1, 11)]
ACTUAL = [1, 0, 2, 1, 0, 0, 1, 2, 0, 1]
MODELS = {
    "pareto_nbd": {"r": 0.8, "alpha": 6.0, "s": 1.5, "beta": 3.0},
    "bg_nbd": {"r": 0.8, "alpha": 6.0, "a": 2.2, "b": 3.1},
    "gamma_gamma": {"p": 2.0, "q": 3.0, "gamma": 10.0},
}
SELECTION_SCORES = {"pareto_nbd": (0.7, 0.9), "bg_nbd": (0.5, 0.8)}


@pytest.fixture(autouse=True)
def current_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))


def _run(cfg, stage: int, step: str, increment: str):
    return registry.run_context(
        cfg, stage=stage, step=step, increment=increment, resolved_config={}, seed=0
    )


def _stage1(cfg, tier: str) -> None:
    with _run(cfg, 1, "run", "S1.9") as run:
        run.conn.execute("UPDATE dataset SET tier = ?", (tier,))
        windows = []
        if tier == "long":
            windows.append(("selection", "long", "2021-01-01", "2021-12-31", 12))
        windows.append(
            ("reporting", tier, "2021-01-01", "2022-12-31", 24 if tier == "long" else 12)
        )
        for split_id, split_tier, calib_start, calib_end, calib_months in windows:
            run.conn.execute(
                "INSERT INTO split (split_id, tier, calib_start, calib_end, holdout_start,"
                " holdout_end, calib_months, holdout_months, n_customers_calib,"
                " n_new_in_holdout, share_x0, run_id)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, 12, 10, 2, 0.2, ?)",
                (
                    split_id,
                    split_tier,
                    calib_start,
                    calib_end,
                    "2023-01-01" if split_id == "reporting" else "2022-01-01",
                    "2023-12-31" if split_id == "reporting" else "2022-12-31",
                    calib_months,
                    run.run_id,
                ),
            )
        for index, key in enumerate(CUSTOMERS):
            repeats = index < 5
            x = int(repeats)
            run.conn.execute(
                "INSERT INTO customer_calib (split_id, customer_key, x, t_x, t_cal, m_x_amt,"
                " v1_amt, recency_conv, frequency_conv, monetary_conv, run_id)"
                " VALUES ('reporting', ?, ?, ?, 104.0, ?, 20.0, ?, ?, 20.0, ?)",
                (
                    key,
                    x,
                    40.0 if repeats else 0.0,
                    10.0 if repeats else 0.0,
                    40.0 if repeats else 0.0,
                    x + 1,
                    run.run_id,
                ),
            )
            dates = ("2022-01-10", "2022-11-10") if repeats else ("2022-06-10",)
            for day in dates:
                run.conn.execute(
                    "INSERT INTO orders (customer_key, occasion_date, value_minor, n_orders,"
                    " n_orders_discounted, run_id) VALUES (?, ?, 100, 1, 0, ?)",
                    (key, day, run.run_id),
                )


def _research(cfg, tier: str) -> dict[tuple[str, str], int]:
    splits = ("selection", "reporting") if tier == "long" else ("reporting",)
    fit_ids = {}
    with _run(cfg, 2, "fit", "S2.2") as run:
        db.migrate(run.conn, [2])
        run.conn.execute(
            "INSERT INTO model_trigger VALUES (?, ?, 'mbg_nbd', 0.2, 0.4, 0)",
            (run.run_id, cfg.dataset_id),
        )
        for split_id in splits:
            for model in ("pareto_nbd", "bg_nbd", "gamma_gamma"):
                params = MODELS[model]
                fit_id = int(
                    run.conn.execute(
                        "INSERT INTO model_fit (split_id, model, method, label, converged,"
                        " loglik, n_customers, starts, gate_run_id, run_id)"
                        " VALUES (?, ?, 'map', 'research', 1, -100.0, 10, '{}', ?, ?)",
                        (split_id, model, GATE_RUN, run.run_id),
                    ).lastrowid
                )
                run.conn.executemany(
                    "INSERT INTO model_param (fit_id, param, estimate, run_id) VALUES (?, ?, ?, ?)",
                    [(fit_id, name, value, run.run_id) for name, value in params.items()],
                )
                if model != "gamma_gamma":
                    fit_ids[split_id, model] = fit_id
            run.conn.execute(
                "INSERT INTO independence_check (split_id, n_customers, pearson_r, ci_low,"
                " ci_high, passed, run_id) VALUES (?, 10, 0.1, -0.1, 0.2, 1, ?)",
                (split_id, run.run_id),
            )
    if tier == "long":
        with _run(cfg, 2, "validate", "S2.3a") as run:
            for model, (mae, rmse) in SELECTION_SCORES.items():
                run.conn.execute(
                    "INSERT INTO validation_metric (split_id, predictor, fit_id, mae, rmse,"
                    " n_scored, n_new_excluded, run_id)"
                    " VALUES ('selection', ?, ?, ?, ?, 10, 2, ?)",
                    (model, fit_ids["selection", model], mae, rmse, run.run_id),
                )
            run.conn.execute(
                "INSERT INTO validation_metric (split_id, predictor, mae, rmse, n_scored,"
                " n_new_excluded, run_id)"
                " VALUES ('selection', 'persistence', 0.9, 1.2, 10, 2, ?)",
                (run.run_id,),
            )
    return fit_ids


def _prepare(cfg, tier: str) -> None:
    _stage1(cfg, tier)
    _research(cfg, tier)
    selection.select_and_freeze(cfg)


def _mock_holdout(monkeypatch: pytest.MonkeyPatch) -> None:
    def read_actual(dataset, split_id: str) -> pd.DataFrame:
        assert split_id == "reporting"
        return pd.DataFrame({"customer_key": CUSTOMERS, "y": ACTUAL})

    monkeypatch.setattr(holdout, "read_holdout_actual", read_actual)


@pytest.mark.parametrize("tier", ["long", "short"])
def test_t2_19_reporting_metrics_and_t2_21_aggregate_report(
    synthetic_cfg, fake_git, monkeypatch, tier: str
) -> None:
    _prepare(synthetic_cfg, tier)
    _mock_holdout(monkeypatch)

    result = reporting.run_reporting_validation(synthetic_cfg)

    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        metrics_rows = conn.execute(
            "SELECT predictor, n_scored, n_new_excluded FROM validation_metric"
            " WHERE run_id = ? AND split_id = 'reporting' ORDER BY predictor",
            (result.run_id,),
        ).fetchall()
        assert [row[0] for row in metrics_rows] == ["bg_nbd", "pareto_nbd", "persistence"]
        assert all(row[1:] == (10, 2) for row in metrics_rows)
        classification_rows = conn.execute(
            "SELECT predictor, n_scored, n_new_excluded FROM classification_metric"
            " WHERE run_id = ? AND split_id = 'reporting' ORDER BY predictor",
            (result.run_id,),
        ).fetchall()
        assert [row[0] for row in classification_rows] == ["bg_nbd", "hiatus", "pareto_nbd"]
        assert all(row[1:] == (10, 2) for row in classification_rows)
        choice = conn.execute("SELECT selected_model, run_id FROM freeze_choice").fetchone()
        assert (choice is not None) is (tier == "short")
        if choice is not None:
            assert choice[1] == result.run_id
        artifacts = conn.execute(
            "SELECT kind FROM artifact WHERE run_id = ? ORDER BY kind", (result.run_id,)
        ).fetchall()
        assert artifacts == [("report_json",), ("report_md",)]

    report_data = json.loads(result.report_json.read_text(encoding="utf-8"))
    assert report_data["headline_model"] == ("bg_nbd" if tier == "long" else "bg_nbd")
    assert report_data["selected_and_scored_on_same_twelve_months"] is (tier == "short")
    assert report_data["new_customers_excluded"] == 2
    assert "customer_key" not in result.report_json.read_text(encoding="utf-8")
    markdown = result.report_markdown.read_text(encoding="utf-8")
    assert "No customer-level rows are included." in markdown
    if tier == "short":
        assert "Same-data limitation" in markdown
        assert "Selected and scored on same 12 months" in markdown


def test_reporting_refuses_before_freeze_without_opening_holdout(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    _stage1(synthetic_cfg, "long")
    with closing(db.open_main(synthetic_cfg)) as conn:
        db.migrate(conn, [2])

    def unexpected_read(*args, **kwargs):
        raise AssertionError("the sealed reader must not be called before the freeze")

    monkeypatch.setattr(holdout, "read_holdout_actual", unexpected_read)
    with pytest.raises(IntegrityFailure, match="needs a freeze row"):
        reporting.run_reporting_validation(synthetic_cfg)


def test_t2_20_spearman_uses_average_ranks_for_ties() -> None:
    assert metrics.spearman([1, 1, 2, 2], [4, 4, 1, 1]) == pytest.approx(-1.0)


def test_stage2_report_command_is_registered() -> None:
    assert ("stage2", "report") in COMMANDS
