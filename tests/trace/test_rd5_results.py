"""RD-5: `trace report`, `seasonality` and `deploy` show what Stage 2 recorded after the freeze.

The traces read; they fit nothing and score nothing. What these tests fix
(docs/redefense/PLAN.md 3.2):

    step         tables
    report       metrics:        predictor, status, mae, rmse, spearman, n_scored, n_new_excluded
                 classification: predictor, threshold, hiatus_months, tp, fp, tn, fn
    seasonality  gap:            split_id, month, actual, expected, ratio, gap
    deploy       features:       customer_key, x, recency_conv, frequency_conv, monetary_conv
                 unvalidated_deployment_forecast: customer_key, horizon, expected_txn, p_alive,
                                 expected_spend_amt, clv_amt
                 unvalidated_totals: the figures of `stage2.deploy_report.horizon_rows`

The reporting actual of each customer is in the sealed file only, so `report` has no customer
table. A seller dataset gives no `gap` and no `features`, because SD-127 lists neither.
"""

from __future__ import annotations

import dataclasses
from importlib import import_module
from types import SimpleNamespace

import openpyxl
import pytest
from helpers import stage2_rows as rows
from test_rd4_models import (
    forbid_computing,
    forbid_sealed,
    in_excel,
    records,
    same,
    snapshot,
    table,
)

from clvpipe.core import guard, paths
from clvpipe.core.errors import CustodianRefused, IntegrityFailure
from clvpipe.stage2 import clv, deploy, deploy_report, forecast, gate, seasonality, selection
from clvpipe.trace import commands, policy, source, writers
from clvpipe.trace.model import Trace, TraceRefused

LABEL = "unvalidated deployment forecast"  # SD-126 point 6
FORECAST, TOTALS = "unvalidated_deployment_forecast", "unvalidated_totals"
STEPS = ("report", "seasonality", "deploy")
ORDER = ("stage1", "fit", "validate", "freeze", "report", "seasonality", "deploy")
LEFT_OUT = {"short": {"validate", "seasonality"}, "public": {"seasonality"}}
CLASSES = ("threshold", "hiatus_months", "tp", "fp", "tn", "fn")


@pytest.fixture
def recorded(stage1_run, monkeypatch):
    """Return a factory: the config of a dataset whose Stage 2 rows go up to `upto`."""
    monkeypatch.setattr(gate, "require_gate", lambda **kw: SimpleNamespace(run_id=rows.GATE_RUN))

    def make(upto="deploy", *, kind="synthetic", fits=None, skip=(), **deployed):
        cfg = stage1_run(kind=kind, seed=11)
        if kind == "local":
            guard._confirmed.add(cfg.dataset_id)  # as the custodian's own terminal gives
        ids = {}
        for step in ORDER[1 : ORDER.index(upto) + 1]:
            if step in LEFT_OUT.get(kind, ()):
                continue
            if step == "fit":
                splits = ("reporting",) if kind == "short" else ("selection", "reporting")
                ids = rows.write_fits(cfg, splits=splits, **(fits or {}))
            elif step == "validate":
                rows.write_validation(cfg, ids)
            elif step == "freeze":
                selection.select_and_freeze(cfg)
            elif step == "report":
                rows.write_reporting(cfg, ids, choose=kind == "short", skip=skip)
            elif step == "seasonality":
                rows.write_seasonality(cfg, ids)
            else:
                chosen = "bg_nbd" if kind == "short" else "pareto_nbd"
                rows.write_deploy(cfg, ids, model=chosen, **deployed)
        return cfg

    return make


def fit_ids(cfg) -> dict[tuple[str, str], int]:
    with rows.main(cfg) as conn:
        found = conn.execute(
            "SELECT split_id, model, fit_id FROM model_fit WHERE label = 'research'"
        ).fetchall()
    return {(split_id, model): fit_id for split_id, model, fit_id in found}


def show(cfg, step: str) -> Trace:
    return commands.run_step(cfg, step)[0]


def test_rd5_the_three_steps_are_commands():
    for step in STEPS:
        assert ("trace", step) in commands.COMMANDS
        assert step not in commands.STAGE1_STEPS


# report


def test_rd5_report_shows_the_recorded_scores(recorded):
    cfg = recorded("report")
    trace = show(cfg, "report")
    shown = {r["predictor"]: r for r in records(table(trace, "metrics"))}
    with rows.main(cfg) as conn:
        stored = conn.execute(
            "SELECT predictor, mae, rmse, spearman, n_scored, n_new_excluded, run_id"
            " FROM validation_metric WHERE split_id = 'reporting'"
        ).fetchall()
    assert set(shown) == {"pareto_nbd", "bg_nbd", "persistence"}
    assert len(stored) == 3
    for predictor, *figures, run_id in stored:
        names = ("mae", "rmse", "spearman", "n_scored", "n_new_excluded")
        assert all(same(shown[predictor][n], v) for n, v in zip(names, figures, strict=True))
        assert trace.source_run_id == run_id


def test_rd5_report_shows_the_classification_table(recorded):
    found = records(table(show(recorded("report"), "report"), "classification"))
    assert {r["predictor"]: tuple(r[n] for n in CLASSES) for r in found} == {
        "pareto_nbd": (0.5, None, *rows.REPORTING_COUNTS["pareto_nbd"]),
        "bg_nbd": (0.5, None, *rows.REPORTING_COUNTS["bg_nbd"]),
        "hiatus": (None, 6, 30, 10, 34, 10),
    }


@pytest.mark.parametrize(("kind", "chosen"), [("synthetic", "pareto_nbd"), ("short", "bg_nbd")])
def test_rd5_report_marks_the_chosen_model(recorded, kind, chosen):
    trace = show(recorded("report", kind=kind), "report")
    status = {r["predictor"]: r["status"] for r in records(table(trace, "metrics"))}
    other = ({"pareto_nbd", "bg_nbd"} - {chosen}).pop()
    assert status == {chosen: "chosen", other: "not chosen", "persistence": "baseline"}


def test_rd5_the_status_stands_beside_the_predictor(recorded):
    columns = table(show(recorded("report"), "report"), "metrics").columns
    assert list(columns[:2]) == ["predictor", "status"]


def test_rd5_report_reads_the_fits_of_the_freeze_and_not_newer_ones(recorded):
    cfg = recorded("report")
    before = show(cfg, "report")
    rows.write_fits(cfg)
    assert show(cfg, "report").tables == before.tables


def test_rd5_report_marks_a_scored_fit_that_did_not_converge(recorded):
    fits = {"not_converged": frozenset({("reporting", "bg_nbd")})}
    trace = show(recorded("report", fits=fits), "report")
    status = {r["predictor"]: r["status"] for r in records(table(trace, "metrics"))}
    assert status["bg_nbd"] == "not chosen; did not converge"


def test_rd5_report_lists_a_skipped_fit_and_why(recorded):
    cfg = recorded("report", fits={"params": {("reporting", "bg_nbd"): {}}}, skip=["bg_nbd"])
    shown = {r["predictor"]: r for r in records(table(show(cfg, "report"), "metrics"))}
    skipped = shown["bg_nbd"]
    assert skipped["status"] == "not chosen; skipped: no usable fit parameters"
    assert {skipped[n] for n in ("mae", "rmse", "spearman", "n_scored")} == {None}


def test_rd5_report_stops_when_a_converged_fit_has_no_score(recorded):
    with pytest.raises(IntegrityFailure, match="bg_nbd"):
        show(recorded("report", skip=["bg_nbd"]), "report")


def test_rd5_short_report_says_same_data(recorded):
    text = " ".join(show(recorded("report", kind="short"), "report").notes)
    assert "chosen and scored on the same months" in text


@pytest.mark.parametrize("kind", ["synthetic", "public", "local"])
def test_rd5_report_shows_no_customer_and_says_why(recorded, kind):
    trace = show(recorded("report", kind=kind), "report")
    assert {t.name for t in trace.tables} == {"metrics", "classification"}
    assert "sealed file" in " ".join(trace.notes)
    assert "chosen and scored on the same months" not in " ".join(trace.notes)


def test_rd5_report_refuses_when_the_newest_run_failed(recorded):
    """The viewer shows the newest report run only when it succeeded (UI-18)."""
    cfg = recorded("report")
    rows.fail_run(cfg, "report")
    with pytest.raises(TraceRefused, match="stage2 report"):
        show(cfg, "report")


# seasonality


def test_rd5_seasonality_shows_the_recorded_gap(recorded):
    cfg = recorded("seasonality")
    trace = show(cfg, "seasonality")
    with rows.main(cfg) as conn:
        stored = conn.execute(
            "SELECT split_id, month, actual, expected, ratio, gap FROM seasonality_gap"
            " WHERE run_id = ? ORDER BY month",
            (trace.source_run_id,),
        ).fetchall()
    found = table(trace, "gap")
    assert found.columns == ("split_id", "month", "actual", "expected", "ratio", "gap")
    assert found.rows == tuple(stored)
    assert [row[1] for row in found.rows] == ["2024-11", "2024-12", "all"]


def test_rd5_seasonality_shows_the_newest_run_that_succeeded(recorded):
    cfg = recorded("seasonality")
    newest = rows.write_seasonality(cfg, fit_ids(cfg), shift=3)
    rows.fail_run(cfg, "seasonality")
    trace = show(cfg, "seasonality")
    assert trace.source_run_id == newest
    assert records(table(trace, "gap"))[0]["actual"] == rows.GAP["2024-11"][0] + 3


@pytest.mark.parametrize("kind", ["short", "public"])
def test_rd5_seasonality_is_a_note_without_an_adversarial_split(recorded, kind):
    cfg = recorded("stage1", kind=kind)
    trace, files = commands.run_step(cfg, "seasonality")
    assert (trace.tables, trace.counts, trace.withheld) == ((), (), None)
    assert "no adversarial split" in trace.notes[0]
    assert (trace.input_digest, trace.output_digest) == ("", "")
    assert files.json.parent.name == trace.source_run_id


def test_rd5_seasonality_is_withheld_for_a_seller(recorded):
    trace, files = commands.run_step(recorded("seasonality", kind="local"), "seasonality")
    assert trace.tables == ()
    assert trace.withheld is not None and trace.withheld.rows == {"gap": 3}
    assert openpyxl.load_workbook(files.xlsx).sheetnames == ["summary"]
    text = files.json.read_text(encoding="utf-8") + writers.terminal_text(trace)
    assert "2024-11" not in text and "16.43" not in text


# deploy


def stored_forecast(cfg) -> dict[tuple[str, str], tuple]:
    with rows.main(cfg) as conn:
        found = conn.execute(
            "SELECT customer_key, horizon, expected_txn, p_alive, expected_spend_amt, clv_amt"
            " FROM forecast WHERE label = 'deployment_unvalidated' AND run_id ="
            " (SELECT run_id FROM run WHERE step = 'deploy' AND status = 'succeeded'"
            "  ORDER BY rowid DESC LIMIT 1)"
        ).fetchall()
    return {(key[:12], horizon): tuple(figures) for key, horizon, *figures in found}


@pytest.mark.parametrize("kind", ["synthetic", "public", "short", "local"])
def test_rd5_deploy_shows_every_forecast_as_recorded(recorded, kind):
    cfg = recorded(kind=kind)
    found = table(show(cfg, "deploy"), FORECAST)
    assert found.columns == (
        "customer_key",
        "horizon",
        "expected_txn",
        "p_alive",
        "expected_spend_amt",
        "clv_amt",
    )
    assert {(row[0], row[1]): row[2:] for row in found.rows} == stored_forecast(cfg)
    assert len(found.rows) == 3 * rows.N_FORECAST
    keys = [row[0] for row in found.rows]
    assert keys == sorted(keys)  # by customer, never by an amount (UI-10)
    assert [row[1] for row in found.rows[:3]] == ["30_days", "90_days", "12_months"]


def test_rd5_deploy_shows_the_features_as_recorded(recorded):
    cfg = recorded()
    found = table(show(cfg, "deploy"), "features")
    with rows.main(cfg) as conn:
        stored = conn.execute(
            "SELECT customer_key, x, recency_conv, frequency_conv, monetary_conv"
            " FROM customer_full_features ORDER BY customer_key"
        ).fetchall()
    assert found.columns[0] == "customer_key"
    assert found.rows == tuple((key[:12], *figures) for key, *figures in stored)


def test_rd5_deploy_totals_equal_horizon_rows(recorded):
    cfg = recorded()
    import pandas as pd

    with rows.main(cfg) as conn:
        frame = pd.read_sql_query("SELECT * FROM forecast WHERE split_id = 'full'", conn)
    shown = records(table(show(cfg, "deploy"), TOTALS))
    for row, want in zip(shown, deploy_report.horizon_rows(frame), strict=True):
        assert row == vars(want)


def test_rd5_deploy_without_spend_says_not_available_and_why(recorded):
    trace, files = commands.run_step(recorded(spend=False), "deploy")
    year = records(table(trace, TOTALS))[-1]
    assert (year["clv_total"], year["clv_mean"]) == ("not available", "not available")
    assert year["expected_spend_mean"] == "not available"
    (note,) = [n for n in trace.notes if "not available" in n]
    assert rows.NO_SPEND in note
    assert note in writers.terminal_text(trace)
    assert Trace.from_json(files.json.read_bytes()) == trace


@pytest.mark.parametrize(("spend", "missing"), [(True, 1), (False, rows.N_FORECAST)])
def test_rd5_deploy_never_shows_a_missing_clv_as_0(recorded, spend, missing):
    trace = show(recorded(spend=spend), "deploy")
    year = [r for r in records(table(trace, FORECAST)) if r["horizon"] == "12_months"]
    assert [r["clv_amt"] for r in year].count(None) == missing
    assert [r["expected_spend_amt"] for r in year].count(None) == missing
    assert 0 not in [r["clv_amt"] for r in year]


def test_rd5_the_preview_keeps_spend_and_clv_when_its_rows_have_none(recorded):
    """The five rows of the preview can all belong to customers who bought once."""
    trace = show(recorded(), "deploy")
    forecast = table(trace, FORECAST)
    money = ("expected_spend_amt", "clv_amt")
    blank = tuple(
        tuple(None if c in money else v for c, v in zip(forecast.columns, row, strict=True))
        for row in forecast.rows
    )
    changed = dataclasses.replace(forecast, rows=blank)
    text = writers.terminal_text(dataclasses.replace(trace, tables=(changed,)))
    assert all(name in text.split("\n", 3)[-1] for name in money)


def test_rd5_deploy_names_each_discount_rate_with_its_period(recorded):
    notes = " ".join(show(recorded(), "deploy").notes)
    assert "Discount rate: 7.0549% a year, 0.5698% a month (D2.8)" in notes


def test_rd5_deploy_says_how_many_customers_have_no_clv(recorded):
    notes = " ".join(show(recorded(), "deploy").notes)
    assert "1 of 5 customers" in notes
    assert "not available" not in notes


@pytest.mark.parametrize("kind", ["synthetic", "local"])
@pytest.mark.parametrize("spend", [True, False])
def test_rd5_deploy_label_is_in_every_output(recorded, kind, spend):
    trace, files = commands.run_step(recorded(kind=kind, spend=spend), "deploy")
    assert LABEL in trace.title.lower()
    assert any(LABEL in note for note in trace.notes)
    assert LABEL in writers.terminal_text(trace).splitlines()[0].lower()
    assert LABEL in files.json.read_text(encoding="utf-8")
    book = openpyxl.load_workbook(files.xlsx)
    summary = [str(v).lower() for row in book["summary"].values for v in row if v is not None]
    assert any(LABEL in text for text in summary)
    assert {FORECAST, TOTALS} <= set(book.sheetnames)
    assert LABEL.replace(" ", "_") == FORECAST


def test_rd5_deploy_seller_columns_are_those_of_sd127(recorded):
    trace, files = commands.run_step(recorded(kind="local"), "deploy")
    assert {t.name for t in trace.tables} == {FORECAST, TOTALS}
    assert set(table(trace, FORECAST).columns) <= policy.LOCAL_COLUMNS
    assert trace.withheld is not None and trace.withheld.rows == {"features": rows.N_FORECAST}
    assert "monetary_conv" not in files.json.read_text(encoding="utf-8").split('"notes"')[0]


def test_rd5_deploy_leaves_out_the_reporting_clv_rows(recorded):
    cfg = recorded()
    with rows.main(cfg) as conn:
        assert conn.execute(
            "SELECT count(*) FROM forecast WHERE clv_amt = ?", (rows.STAGE3_CLV,)
        ).fetchone() == (rows.N_FORECAST,)
    _, files = commands.run_step(cfg, "deploy")
    assert str(rows.STAGE3_CLV) not in files.json.read_text(encoding="utf-8")


def test_rd5_deploy_shows_the_run_that_deploy_report_shows(recorded):
    """`stage2 deploy-report` reads the newest run that succeeded, and so does the trace."""
    cfg = recorded()
    newest = rows.write_deploy(cfg, fit_ids(cfg), shift=0.5)
    rows.fail_run(cfg, "deploy")
    trace = show(cfg, "deploy")
    assert trace.source_run_id == newest
    assert deploy_report.write_deploy_report(cfg).deploy_run_id == newest
    assert table(trace, FORECAST).rows_total == 3 * rows.N_FORECAST


def test_rd5_deploy_stops_on_a_changed_settings_file(recorded):
    cfg = recorded()
    run_id = show(cfg, "deploy").source_run_id
    path = rows.settings_file(cfg, run_id)
    path.write_text(path.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(IntegrityFailure, match="missing or changed") as found:
        show(cfg, "deploy")
    assert found.value.exit_code == 4


def test_rd5_deploy_stops_when_the_features_are_of_other_customers(recorded):
    with pytest.raises(IntegrityFailure, match="count different customers"):
        show(recorded(features=rows.N_FORECAST - 1), "deploy")


def test_rd5_a_cut_forecast_table_says_so(recorded, monkeypatch):
    monkeypatch.setattr(policy, "ROW_LIMIT", 4)
    trace = show(recorded(), "deploy")
    assert (len(table(trace, FORECAST).rows), table(trace, FORECAST).rows_total) == (4, 15)
    assert any("first 4 rows are kept of 15" in note for note in trace.notes)


# Before a step has run


@pytest.mark.parametrize(
    ("step", "upto", "kind", "steps"),
    [
        ("report", "freeze", "synthetic", ["report"]),
        ("report", "validate", "synthetic", ["freeze", "report"]),
        ("report", "fit", "synthetic", ["validate", "freeze", "report"]),
        ("report", "fit", "short", ["freeze", "report"]),
        ("seasonality", "report", "synthetic", ["seasonality"]),
        ("seasonality", "validate", "synthetic", ["freeze", "seasonality"]),
        ("deploy", "seasonality", "synthetic", ["deploy"]),
        ("seasonality", "fit", "synthetic", ["validate", "freeze", "seasonality"]),
        ("deploy", "fit", "synthetic", ["validate", "freeze", "deploy"]),
        ("deploy", "stage1", "synthetic", ["fit", "validate", "freeze", "deploy"]),
        ("deploy", "freeze", "short", ["report", "deploy"]),
        ("deploy", "fit", "short", ["freeze", "report", "deploy"]),
    ],
)
def test_rd5_a_missing_run_refuses_and_names_the_command(recorded, step, upto, kind, steps):
    cfg = recorded(upto, kind=kind)
    before = snapshot(cfg)
    with pytest.raises(TraceRefused) as found:
        show(cfg, step)
    assert found.value.exit_code == 3
    todo = [f"python -m clvpipe stage2 {s} --dataset {cfg.dataset_id}" for s in steps]
    assert str(found.value).endswith(". Run " + ", then ".join(todo))
    assert snapshot(cfg) == before
    assert not (paths.reports_dir(cfg) / "trace").exists()


# What every step promises


def test_rd5_the_files_are_in_the_folder_of_the_stage2_run_they_show(recorded):
    """The viewer finds a trace by this path, for the steps of RD-4 and of RD-5."""
    cfg = recorded()
    with rows.main(cfg) as conn:
        made = dict(conn.execute("SELECT step, run_id FROM run WHERE stage = 2"))
    for step in ("fit", "validate", "freeze", *STEPS):
        _, files = commands.run_step(cfg, step)
        folder = paths.reports_dir(cfg) / "trace" / made[step]
        assert (files.json, files.xlsx) == (folder / f"{step}.json", folder / f"{step}.xlsx")
        assert sorted(folder.iterdir()) == [files.json, files.xlsx]


def test_rd5_the_narrowest_terminal_shows_which_fit_is_excluded(recorded):
    fits = {"not_converged": frozenset({("selection", "bg_nbd")})}
    trace = show(recorded("fit", fits=fits), "fit")
    text = writers.terminal_text(trace, commands.MIN_WIDTH)
    assert "candidate" in text and "excluded: did not" in text


def test_rd5_a_trace_computes_nothing(recorded, monkeypatch):
    cfg = recorded()
    forbid_computing(monkeypatch)

    def computed(*args, **kwargs):
        raise AssertionError("a trace fitted or forecast something")

    for module, name in [
        (clv, "clv"),
        (forecast, "forecast_horizon"),
        (seasonality, "gap_table"),
        (seasonality, "run_seasonality_gap"),
        (deploy, "deploy"),
    ]:
        monkeypatch.setattr(module, name, computed)
    for step in STEPS:
        show(cfg, step)


def test_rd5_a_trace_never_opens_the_sealed_file_or_the_export(recorded, monkeypatch):
    cfg = recorded()
    forbid_sealed(monkeypatch)

    def loaded(*args, **kwargs):
        raise AssertionError("a Stage 2 trace read the raw export")

    monkeypatch.setattr(source, "load", loaded)
    for step in STEPS:
        show(cfg, step)


def test_rd5_the_main_file_is_the_same_after_a_trace(recorded):
    cfg = recorded()
    before = snapshot(cfg)
    for step in STEPS:
        show(cfg, step)
    assert snapshot(cfg) == before


@pytest.mark.parametrize("kind", ["synthetic", "local"])
def test_rd5_no_full_key_in_any_output(recorded, kind):
    cfg = recorded(kind=kind)
    for step in STEPS:
        trace, files = commands.run_step(cfg, step)
        book = openpyxl.load_workbook(files.xlsx)
        cells = " ".join(str(v) for s in book for row in s.values for v in row)
        for text in (files.json.read_text(), writers.terminal_text(trace), cells):
            assert not writers.HEX64.search(text)


@pytest.mark.parametrize("spend", [True, False])
def test_rd5_terminal_json_and_excel_show_the_same_figures(recorded, spend):
    cfg = recorded(spend=spend)
    for step in STEPS:
        trace, files = commands.run_step(cfg, step)
        assert trace.tables
        assert Trace.from_json(files.json.read_bytes()) == trace
        book = openpyxl.load_workbook(files.xlsx)
        assert book.sheetnames == ["summary", *(t.name for t in trace.tables)]
        text = writers.terminal_text(trace, width=10_000)  # wide enough for every column
        blocks = {block.split(":")[0]: block.splitlines() for block in text.split("\n\n")}
        for found in trace.tables:
            names, *cells = book[found.name].values
            assert names == found.columns
            for row, want in zip(cells, found.rows, strict=True):
                assert all(map(in_excel, row, want)), (found.name, row, want)
            lines = blocks[found.name][2:]  # after the row count and the column names
            assert len(lines) == min(len(found.rows), writers.TERMINAL_ROWS)
            for line, row in zip(lines, found.rows, strict=False):
                for value in row:
                    assert ("" if value is None else str(value))[: writers.CELL_WIDTH - 1] in line


def test_rd5_a_terminal_of_120_characters_shows_the_choice_and_the_clv_total(recorded):
    """The writer leaves out the columns that do not fit, so these stand before the others."""
    cfg = recorded()
    scores = writers.terminal_text(show(cfg, "report"))
    assert "not chosen" in scores
    trace = show(cfg, "deploy")
    total = records(table(trace, TOTALS))[-1]["clv_total"]
    text = writers.terminal_text(trace)
    assert "clv_total" in text and str(total)[: writers.CELL_WIDTH - 1] in text


def test_rd5_a_seller_trace_needs_the_custodian(recorded):
    cfg = recorded(kind="local")
    guard._confirmed.discard(cfg.dataset_id)
    for step in STEPS:
        with pytest.raises(CustodianRefused):
            show(cfg, step)
    assert not (paths.reports_dir(cfg) / "trace").exists()


@pytest.mark.parametrize(
    ("kind", "steps"),
    [
        ("synthetic", ("freeze", "report", "seasonality", "deploy")),
        ("local", ("freeze", "report", "seasonality", "deploy")),
        ("public", ("freeze", "report", "deploy")),
        ("short", ("freeze", "report", "deploy")),
    ],
)
def test_rd5_the_steps_are_linked_from_the_freeze(recorded, kind, steps):
    cfg = recorded(kind=kind)
    traces = [show(cfg, step) for step in steps]
    for before, after in zip(traces, traces[1:], strict=False):
        assert (before.next_step, after.previous_step) == (after.step, before.step)
        assert before.output_digest == after.input_digest != ""
    assert traces[-1].next_step is None
    assert traces[-1].output_digest not in ("", traces[-1].input_digest)


def test_rd5_every_function_named_exists(recorded):
    cfg = recorded()
    for step in STEPS:
        for name in show(cfg, step).functions:
            module, _, function = name.rpartition(".")
            assert callable(getattr(import_module(module), function))
