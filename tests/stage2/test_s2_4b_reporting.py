"""S2.4b reporting-origin scores and aggregate reports on made-up rows."""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pandas as pd
import pytest

from clvpipe.core import db, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import gate, holdout, metrics, report, reporting, selection
from clvpipe.stage2.commands import COMMANDS
from clvpipe.stage2.report import _balanced_accuracy_comparison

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


def _research(
    cfg,
    tier: str,
    *,
    incomplete_bg: bool = False,
    nonconverged_bg: bool = False,
    nonconverged_gamma: bool = False,
    nonfinite_bg: bool = False,
    nonpositive_bg: bool = False,
) -> dict[tuple[str, str], int]:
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
                incomplete = incomplete_bg and split_id == "reporting" and model == "bg_nbd"
                nonconverged = split_id == "reporting" and (
                    (
                        model == "bg_nbd"
                        and (incomplete or nonconverged_bg or nonfinite_bg or nonpositive_bg)
                    )
                    or (model == "gamma_gamma" and nonconverged_gamma)
                )
                params = {} if incomplete else MODELS[model]
                if nonfinite_bg and split_id == "reporting" and model == "bg_nbd":
                    params = {**params, "a": float("inf")}
                if nonpositive_bg and split_id == "reporting" and model == "bg_nbd":
                    params = {**params, "a": -1e-6}
                fit_id = int(
                    run.conn.execute(
                        "INSERT INTO model_fit (split_id, model, method, label, converged,"
                        " loglik, n_customers, starts, gate_run_id, run_id)"
                        " VALUES (?, ?, 'map', 'research', ?, -100.0, 10, '{}', ?, ?)",
                        (split_id, model, int(not nonconverged), GATE_RUN, run.run_id),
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
        forecasts = conn.execute(
            "SELECT count(*), count(expected_spend_amt), count(DISTINCT fit_id)"
            " FROM forecast WHERE split_id = 'reporting' AND label = 'validated_calibration'"
            " AND horizon = 'holdout'"
        ).fetchone()
        assert forecasts == (20, 10, 2)

    report_data = json.loads(result.report_json.read_text(encoding="utf-8"))
    assert report_data["headline_model"] == "bg_nbd"
    assert report_data["selected_and_scored_on_same_twelve_months"] is (tier == "short")
    assert report_data["new_customers_excluded"] == 2
    json_text = result.report_json.read_text(encoding="utf-8")
    assert "customer_key" not in json_text
    markdown = result.report_markdown.read_text(encoding="utf-8")
    assert all(key not in json_text and key not in markdown for key in CUSTOMERS)
    assert "No customer-level rows are included." in markdown
    assert "## Baseline comparison" in markdown
    assert "persistence_lower_mae" in report_data["baseline_comparison"]
    assert "hiatus_fewer_errors" in report_data["baseline_comparison"]
    assert "headline_balanced_accuracy" in report_data["baseline_comparison"]
    assert "hiatus_balanced_accuracy" in report_data["baseline_comparison"]
    assert "hiatus_vs_headline_balanced_accuracy" in report_data["baseline_comparison"]
    errors = {row["predictor"]: row for row in report_data["reporting_origin_metrics"]}
    counts = {row["predictor"]: row for row in report_data["classification_metrics"]}
    for row in counts.values():
        tp, fp, tn, fn = (row[name] for name in ("tp", "fp", "tn", "fn"))
        assert row["accuracy"] == pytest.approx((tp + tn) / (tp + fp + tn + fn))
        assert row["precision"] == pytest.approx(tp / (tp + fp) if tp + fp else 0.0)
        assert row["recall"] == pytest.approx(tp / (tp + fn) if tp + fn else 0.0)
        present_scores = []
        if tp + fn:
            present_scores.append(row["recall"])
        if tn + fp:
            present_scores.append(tn / (tn + fp) if tn + fp else 0.0)
        assert row["balanced_accuracy"] == pytest.approx(
            sum(present_scores) / len(present_scores) if present_scores else 0.0
        )
        assert row["f1"] == pytest.approx(
            2 * row["precision"] * row["recall"] / (row["precision"] + row["recall"])
            if row["precision"] + row["recall"]
            else 0.0
        )
    assert all(
        f"| {metric} |" in markdown
        for metric in ("Accuracy", "Balanced accuracy", "Precision", "Recall", "F1")
    )
    classification_table = markdown.split("## Classification metrics", 1)[1].split("\n## ", 1)[0]
    header = next(
        line for line in classification_table.splitlines() if line.startswith("| Predictor")
    )
    headers = [cell.strip() for cell in header.strip("|").split("|")]
    for predictor in counts:
        row_text = next(
            line for line in classification_table.splitlines() if line.startswith(f"| {predictor} ")
        )
        cells = [cell.strip() for cell in row_text.strip("|").split("|")]
        row = counts[predictor]
        for metric in ("accuracy", "balanced_accuracy", "precision", "recall", "f1"):
            label = {
                "accuracy": "Accuracy",
                "balanced_accuracy": "Balanced accuracy",
                "precision": "Precision",
                "recall": "Recall",
                "f1": "F1",
            }[metric]
            assert float(cells[headers.index(label)]) == pytest.approx(row[metric], abs=1e-4)
    for row in counts.values():
        score_cells = " | ".join(
            f"{row[name]:.4f}"
            for name in ("accuracy", "balanced_accuracy", "precision", "recall", "f1")
        )
        assert f"| {score_cells} |" in markdown
    headline = report_data["headline_model"]
    assert report_data["baseline_comparison"]["persistence_lower_mae"] == (
        errors["persistence"]["mae"] < errors[headline]["mae"]
    )
    assert report_data["baseline_comparison"]["hiatus_fewer_errors"] == (
        counts["hiatus"]["fp"] + counts["hiatus"]["fn"]
        < counts[headline]["fp"] + counts[headline]["fn"]
    )
    assert report_data["baseline_comparison"]["hiatus_vs_headline_balanced_accuracy"] == "equal"
    assert "balanced accuracy" in markdown
    assert all(
        row["flagged_same_data"] is (tier == "short")
        for section in ("parameters", "reporting_origin_metrics", "classification_metrics")
        for row in report_data[section]
    )
    assert ("Persistence has lower MAE" in markdown) == report_data["baseline_comparison"][
        "persistence_lower_mae"
    ]
    comparison = report_data["baseline_comparison"]
    assert (
        "Hiatus has the same balanced accuracy as the headline model (0.5000 vs 0.5000);"
        " classification errors (FP + FN) 4 vs 5."
        f" Same-data flag: {'yes' if tier == 'short' else 'no'}."
    ) in markdown
    assert (
        f"classification errors (FP + FN) {comparison['hiatus_classification_errors']} vs"
        f" {comparison['headline_classification_errors']}" in markdown
    )
    if tier == "short":
        assert "Same-data limitation" in markdown
        assert "Selected and scored on same 12 months" in markdown
        for section in ("Model parameters", "Gamma-Gamma independence", "Classification metrics"):
            table = markdown.split(f"## {section}", 1)[1].split("\n## ", 1)[0]
            assert "Same-data flag" in table
            assert all(
                "| yes |" in line
                for line in table.splitlines()
                if line.startswith("| ")
                and not line.startswith("| Model")
                and not line.startswith("| Customers")
                and not line.startswith("| Predictor")
            )


def test_t2_21_invalid_classification_counts_are_integrity_failure(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    _prepare(synthetic_cfg, "long")
    _mock_holdout(monkeypatch)
    result = reporting.run_reporting_validation(synthetic_cfg)

    with closing(db.open_main(synthetic_cfg)) as conn:
        evidence = json.loads(conn.execute("SELECT evidence FROM freeze").fetchone()[0])

        def reject_counts(counts):
            raise ValueError("classification counts must not be empty")

        monkeypatch.setattr(report.metrics, "classification_scores", reject_counts)

        with pytest.raises(IntegrityFailure, match="classification_metric"):
            report.build_report(
                conn,
                synthetic_cfg,
                run_id=result.run_id,
                fit_run_id=evidence["fit_run_id"],
                gate_run_id=GATE_RUN,
                skipped_models=[],
                n_new_excluded=2,
            )


def test_t2_17_reporting_refuses_before_freeze_without_opening_holdout(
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


def test_t2_21_stage2_report_command_is_registered() -> None:
    assert ("stage2", "report") in COMMANDS


@pytest.mark.parametrize(
    ("headline", "hiatus", "expected"),
    [
        (0.700000000, 0.800000000, "higher"),
        (0.800000000, 0.800000000, "equal"),
        (0.800000000, 0.700000000, "lower"),
        (0.800000000, 0.8000000005, "equal"),
    ],
)
def test_balanced_accuracy_comparison(headline: float, hiatus: float, expected: str) -> None:
    assert _balanced_accuracy_comparison(headline=headline, hiatus=hiatus) == expected


def test_balanced_accuracy_comparison_requires_named_arguments() -> None:
    with pytest.raises(TypeError):
        _balanced_accuracy_comparison(0.8, 0.7)


@pytest.mark.parametrize(
    ("outcome", "expected_score", "expected_sentence"),
    [
        (
            "higher",
            1.0,
            "Hiatus has higher balanced accuracy than the headline model (1.0000 vs 0.5000);"
            " classification errors (FP + FN) 0 vs 4. Same-data flag: no.",
        ),
        (
            "equal",
            0.5,
            "Hiatus has the same balanced accuracy as the headline model (0.5000 vs 0.5000);"
            " classification errors (FP + FN) 4 vs 4. Same-data flag: no.",
        ),
        (
            "lower",
            0.0,
            "Hiatus has lower balanced accuracy than the headline model (0.0000 vs 0.5000);"
            " classification errors (FP + FN) 10 vs 4. Same-data flag: no.",
        ),
    ],
)
def test_t2_21_baseline_comparison_uses_each_predictors_scores(
    synthetic_cfg, fake_git, monkeypatch, outcome, expected_score, expected_sentence
) -> None:
    _prepare(synthetic_cfg, "long")
    _mock_holdout(monkeypatch)
    save_metrics = reporting.save_classification_metrics

    def save_with_controlled_predictions(
        conn, run_id, split_id, predictor, fit_id, actual, predicted, n_new, **kwargs
    ):
        if predictor == "bg_nbd":
            predicted = actual == actual
        elif predictor == "hiatus":
            if outcome == "higher":
                predicted = actual.copy()
            elif outcome == "lower":
                predicted = ~actual
            else:
                predicted = actual == actual
        save_metrics(conn, run_id, split_id, predictor, fit_id, actual, predicted, n_new, **kwargs)

    monkeypatch.setattr(reporting, "save_classification_metrics", save_with_controlled_predictions)
    result = reporting.run_reporting_validation(synthetic_cfg)
    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    rows = {row["predictor"]: row for row in data["classification_metrics"]}
    comparison = data["baseline_comparison"]
    assert rows["bg_nbd"]["balanced_accuracy"] == pytest.approx(0.5)
    assert rows["hiatus"]["balanced_accuracy"] == pytest.approx(expected_score)
    assert comparison["headline_balanced_accuracy"] == rows["bg_nbd"]["balanced_accuracy"]
    assert comparison["hiatus_balanced_accuracy"] == rows["hiatus"]["balanced_accuracy"]
    assert comparison["hiatus_vs_headline_balanced_accuracy"] == outcome
    assert expected_sentence in result.report_markdown.read_text(encoding="utf-8")


@pytest.mark.parametrize("tier", ["short", "long"])
def test_t11_report_refuses_other_commit_before_sealed_read(
    synthetic_cfg, fake_git, monkeypatch, tier: str
) -> None:
    _prepare(synthetic_cfg, tier)
    fake_git(commit="b" * 40)
    monkeypatch.setattr(holdout, "read_holdout_actual", lambda *args: pytest.fail("sealed read"))
    with pytest.raises(IntegrityFailure, match="commit recorded"):
        reporting.run_reporting_validation(synthetic_cfg)


def test_t2_19_changed_gate_refuses_before_sealed_read(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    _prepare(synthetic_cfg, "long")
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id="b" * 32))
    monkeypatch.setattr(holdout, "read_holdout_actual", lambda *args: pytest.fail("sealed read"))
    with pytest.raises(IntegrityFailure, match="current gate"):
        reporting.run_reporting_validation(synthetic_cfg)


def test_t2_19_incomplete_nonconverged_fit_skipped(synthetic_cfg, fake_git, monkeypatch) -> None:
    _stage1(synthetic_cfg, "short")
    _research(synthetic_cfg, "short", incomplete_bg=True)
    selection.select_and_freeze(synthetic_cfg)
    _mock_holdout(monkeypatch)
    result = reporting.run_reporting_validation(synthetic_cfg)
    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    assert data["skipped_models"] == ["bg_nbd"]
    assert "bg_nbd" not in {row["predictor"] for row in data["reporting_origin_metrics"]}
    assert "its parameters were incomplete, not finite or not positive" in (
        result.report_markdown.read_text(encoding="utf-8")
    )


def test_t2_19_nonconverged_models_and_gamma_fallback(synthetic_cfg, fake_git, monkeypatch) -> None:
    _stage1(synthetic_cfg, "short")
    _research(synthetic_cfg, "short", nonconverged_bg=True, nonconverged_gamma=True)
    selection.select_and_freeze(synthetic_cfg)
    _mock_holdout(monkeypatch)
    result = reporting.run_reporting_validation(synthetic_cfg)
    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    bg = next(row for row in data["reporting_origin_metrics"] if row["predictor"] == "bg_nbd")
    assert bg["converged"] is False
    assert "| bg_nbd | no |" in result.report_markdown.read_text(encoding="utf-8")
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        assert conn.execute(
            "SELECT count(*), count(expected_spend_amt) FROM forecast WHERE split_id = 'reporting'"
        ).fetchone() == (20, 0)


def test_t2_19_nonfinite_fit_skipped_and_report_remains_json(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    _stage1(synthetic_cfg, "short")
    _research(synthetic_cfg, "short", nonfinite_bg=True)
    selection.select_and_freeze(synthetic_cfg)
    _mock_holdout(monkeypatch)
    result = reporting.run_reporting_validation(synthetic_cfg)
    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    assert data["skipped_models"] == ["bg_nbd"]
    bg = next(row for row in data["parameters"] if row["model"] == "bg_nbd")
    assert bg["parameters"]["a"] is None


def test_t2_19_nonpositive_nonconverged_fit_skipped(synthetic_cfg, fake_git, monkeypatch) -> None:
    """A fit that did not converge with a negative parameter is skipped, not fatal (D2.12)."""
    _stage1(synthetic_cfg, "short")
    _research(synthetic_cfg, "short", nonpositive_bg=True)
    selection.select_and_freeze(synthetic_cfg)
    _mock_holdout(monkeypatch)
    result = reporting.run_reporting_validation(synthetic_cfg)
    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    assert data["skipped_models"] == ["bg_nbd"]
    assert "bg_nbd" not in {row["predictor"] for row in data["reporting_origin_metrics"]}


def test_t2_19_long_tier_scores_a_frozen_fit_that_did_not_converge(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    """A usable headline fit that did not converge is reported and marked (SPEC 4.6)."""
    _stage1(synthetic_cfg, "long")
    _research(synthetic_cfg, "long", nonconverged_bg=True)
    record = selection.select_and_freeze(synthetic_cfg)
    assert record.selected is not None and record.selected.model == "bg_nbd"
    _mock_holdout(monkeypatch)
    result = reporting.run_reporting_validation(synthetic_cfg)
    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    assert data["headline_model"] == "bg_nbd"
    assert data["skipped_models"] == []
    for section in ("reporting_origin_metrics", "classification_metrics"):
        rows = {row["predictor"]: row for row in data[section]}
        assert rows["bg_nbd"]["converged"] is False
        assert rows["pareto_nbd"]["converged"] is True
    assert "| bg_nbd (headline) | no |" in result.report_markdown.read_text(encoding="utf-8")


def test_t2_19_long_tier_refuses_a_frozen_fit_that_cannot_be_scored(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    """Without a score for the frozen model there is no headline: nothing is written."""
    _stage1(synthetic_cfg, "long")
    _research(synthetic_cfg, "long", nonpositive_bg=True)
    record = selection.select_and_freeze(synthetic_cfg)
    assert record.selected is not None and record.selected.model == "bg_nbd"
    _mock_holdout(monkeypatch)
    with pytest.raises(IntegrityFailure, match="no reporting-origin score"):
        reporting.run_reporting_validation(synthetic_cfg)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        assert conn.execute(
            "SELECT status FROM run WHERE step = 'report' ORDER BY rowid DESC LIMIT 1"
        ).fetchone() == ("failed",)
        assert conn.execute(
            "SELECT (SELECT count(*) FROM validation_metric WHERE split_id = 'reporting'),"
            " (SELECT count(*) FROM classification_metric WHERE split_id = 'reporting'),"
            " (SELECT count(*) FROM forecast WHERE split_id = 'reporting')"
        ).fetchone() == (0, 0, 0)


def test_t11_short_tier_rerun_refuses_before_sealed_read(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    _prepare(synthetic_cfg, "short")
    _mock_holdout(monkeypatch)
    reporting.run_reporting_validation(synthetic_cfg)
    monkeypatch.setattr(holdout, "read_holdout_actual", lambda *args: pytest.fail("sealed read"))
    with pytest.raises(IntegrityFailure, match="already recorded"):
        reporting.run_reporting_validation(synthetic_cfg)


def test_t2_21_report_redacts_text_without_corrupting_numbers(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    _prepare(synthetic_cfg, "long")
    _mock_holdout(monkeypatch)
    original = report.build_report

    def build_with_sensitive_text(*args, **kwargs):
        data = original(*args, **kwargs)
        data["independence_check"]["pearson_r"] = 1.09171234567
        data["independence_check"]["reason"] = "person@example.com"
        return data

    monkeypatch.setattr(report, "build_report", build_with_sensitive_text)
    result = reporting.run_reporting_validation(synthetic_cfg)
    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    markdown = result.report_markdown.read_text(encoding="utf-8")
    assert data["independence_check"]["pearson_r"] == 1.09171234567
    assert data["independence_check"]["reason"] == "[email]"
    assert "1.0917" in markdown and "person@example.com" not in markdown


def _locked(*args: object, **kwargs: object) -> None:
    raise sqlite3.OperationalError("database is locked")


@pytest.mark.parametrize("tier", ["long", "short"])
def test_t11_written_once_rows_commit_with_their_run_success(
    synthetic_cfg, fake_git, monkeypatch, tier: str
) -> None:
    """If the run's final update fails, the freeze and the choice still name a run that
    succeeded, so the reporting run and S2.5 can read them (SPEC 4.5, T11)."""
    _stage1(synthetic_cfg, tier)
    _research(synthetic_cfg, tier)
    with monkeypatch.context() as patch:
        patch.setattr(registry, "_mark", _locked)
        record = selection.select_and_freeze(synthetic_cfg)
    _mock_holdout(monkeypatch)
    monkeypatch.setattr(registry, "_mark", _locked)
    result = reporting.run_reporting_validation(synthetic_cfg)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        assert conn.execute(
            "SELECT status FROM run WHERE run_id IN (?, ?) ORDER BY step",
            (record.run_id, result.run_id),
        ).fetchall() == [("succeeded",), ("succeeded",)]
        choice = conn.execute("SELECT run_id FROM freeze_choice").fetchone()
        assert choice == ((result.run_id,) if tier == "short" else None)
