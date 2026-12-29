"""RD-4: `trace gate`, `fit`, `validate` and `freeze` show the recorded Stage 2 tables.

The traces read; they fit nothing and score nothing. Each figure on screen must be the figure
in its table row, a fit that did not converge must be shown and marked, and a step whose run
is missing must refuse and name the command that makes it.

What these tests fix, so the code can be written against them (docs/redefense/PLAN.md 3.2):

    step      tables (columns named as in stage2.sql)
    gate      checks:       model, method, param, published, estimate, difference,
                            tolerance, tolerance_kind, passed
    fit       fits:         split_id, model, status, converged, loglik, n_customers
              params:       split_id, model, param, estimate
              starts:       split_id, model, attempt, param, start, loglik, success
              trigger:      model, share_x0, threshold, enabled
              independence: split_id, n_customers, pearson_r, ci_low, ci_high, passed, reason
    validate  metrics:      predictor, mae, rmse, spearman, n_scored, n_new_excluded, status
              forecast:     model, customer_key, expected_txn, actual
              classification: predictor, threshold, hiatus_months, tp, fp, tn, fn
    freeze    candidates:   model, fit_id, converged, mae, status
              choice:       selected_model, selected_fit_id, rule

`status` is "candidate" or begins with "excluded", followed by the reason. In `metrics` it can
also be "baseline", or begin with "skipped" for a fit that the run gave no score.

A short-tier dataset has no selection split. Its `validate` is a note file, and its `freeze` has
no model until `stage2 report` has run (H-23, T11).

The actual is `y` of `holdout_actual` in the main file, split `selection`, as
`stage2.validation` reads it; `clvpipe.stage2.holdout` is never imported. The forecast table is
always shown for synthetic data, and for a public or seller dataset only after its freeze
(SD-126, SD-127, UI-19). Its customers are sorted by key prefix, never by an amount (UI-10). It
has no `p_alive`, which SD-127 lists for a seller only under the deployment forecast.
"""

from __future__ import annotations

import json
import math
from contextlib import closing
from types import SimpleNamespace

import openpyxl
import pytest
from helpers import stage2_rows as rows
from helpers.gate import make_world

from clvpipe.core import cli, db, guard, hashing, paths, sealed
from clvpipe.core.errors import CustodianRefused, IntegrityFailure
from clvpipe.stage2 import gate, holdout, reporting, research, selection, validation
from clvpipe.trace import commands, policy, source, writers
from clvpipe.trace.model import Table, Trace, TraceRefused

HEX64 = writers.HEX64
STEPS = ("gate", "fit", "validate", "freeze")
DATASET_STEPS = ("fit", "validate", "freeze")


# Helpers


def table(trace: Trace, name: str) -> Table:
    names = [t.name for t in trace.tables]
    assert name in names, f"no table {name!r} in {names}"
    return next(t for t in trace.tables if t.name == name)


def records(found: Table) -> list[dict[str, object]]:
    return [dict(zip(found.columns, row, strict=True)) for row in found.rows]


def same(shown: object, stored: object) -> bool:
    """Equal to the stored value with no rounding: a REAL comes back as the same float."""
    if isinstance(stored, float) and isinstance(shown, float):
        return shown == stored or (math.isnan(shown) and math.isnan(stored))
    return shown == stored


def in_excel(cell: object, value: object) -> bool:
    """Equal as far as Excel can hold it: openpyxl saves a number to 16 significant digits."""
    if isinstance(value, float) and isinstance(cell, int | float):
        return math.isclose(cell, value, rel_tol=1e-15)
    return cell == value


def snapshot(cfg) -> str:
    return hashing.sha256_file(paths.main_path(cfg))


# Fixtures


@pytest.fixture
def stage2_run(stage1_run, monkeypatch):
    """Return a factory: a Stage 1 run (seed 11), then Stage 2 rows up to `upto`."""
    monkeypatch.setattr(gate, "require_gate", lambda **kw: SimpleNamespace(run_id=rows.GATE_RUN))

    def make(
        upto="freeze",
        *,
        kind="synthetic",
        not_converged=(),
        independence=True,
        params=None,
        also=(),
    ):
        cfg = stage1_run(kind=kind, seed=11)
        if kind == "local":
            guard._confirmed.add(cfg.dataset_id)  # as the custodian's own terminal gives
        if upto == "stage1":
            return cfg
        ids = rows.write_fits(
            cfg,
            not_converged=frozenset(not_converged),
            independence=independence,
            splits=("reporting",) if kind == "short" else ("selection", "reporting"),
            params=params,
        )
        if upto in ("validate", "freeze") and kind != "short":
            rows.write_validation(cfg, ids, also=also)
        if upto in ("freeze", "report"):
            selection.select_and_freeze(cfg)
        if upto == "report":
            rows.write_reporting(cfg, ids)
        return cfg

    return make


@pytest.fixture
def gate_world(tmp_path, monkeypatch, data_dirs):
    """A CDNOW main file with a passed gate run of made-up fits and its 30 checks."""
    world = make_world(tmp_path, monkeypatch)
    world.run()
    return world


@pytest.fixture
def ready(request):
    """Return a factory: the config of a dataset on which the step can be shown."""

    def make(step: str):
        if step == "gate":
            return request.getfixturevalue("gate_world").cfg
        return request.getfixturevalue("stage2_run")("freeze")

    return make


def forbid_computing(monkeypatch) -> None:
    """Make every fit, forecast, score and freeze of Stage 2 fail from here on."""

    def computed(*args, **kwargs):
        raise AssertionError("a trace fitted, scored or froze something")

    for module, name in [
        (gate, "run_gate"),
        (research, "fit_research_map"),
        (validation, "transaction_forecast"),
        (validation, "score_selection"),
        (validation, "save_error_metrics"),
        (validation, "save_classification_metrics"),
        (validation, "run_selection_validation"),
        (reporting, "run_reporting_validation"),
        (selection, "select_and_freeze"),
        (selection, "record_choice"),
    ]:
        monkeypatch.setattr(module, name, computed)


def forbid_sealed(monkeypatch) -> None:
    """Make every way into the sealed file fail from here on."""

    def opened(*args, **kwargs):
        raise AssertionError("a trace opened the sealed file")

    monkeypatch.setattr(sealed, "open_sealed_reader", opened)
    for name in ("open_reporting", "read_customer_full", "read_holdout_actual"):
        monkeypatch.setattr(holdout, name, opened)


# The commands exist


def test_rd4_the_four_steps_are_commands():
    for step in STEPS:
        assert step in commands.STEPS
        assert ("trace", step) in commands.COMMANDS


# gate


GATE_COLUMNS = (
    "model",
    "method",
    "param",
    "published",
    "estimate",
    "difference",
    "tolerance",
    "tolerance_kind",
    "passed",
)


def test_rd4_gate_shows_the_30_checks_as_recorded(gate_world):
    trace, _ = commands.run_step(gate_world.cfg, "gate")
    found = table(trace, "checks")
    assert set(GATE_COLUMNS) <= set(found.columns)
    shown = sorted(records(found), key=lambda r: (r["model"], r["method"], r["param"]))
    stored = gate_world.query(
        "SELECT f.model, f.method, c.param, c.published, c.estimate, c.difference, c.tolerance,"
        " c.tolerance_kind, c.passed FROM gate_check c JOIN model_fit f USING (fit_id)"
        " WHERE c.run_id = ? ORDER BY f.model, f.method, c.param",
        gate_world.require().run_id,
    )
    assert len(shown) == len(stored) == 30
    for row, want in zip(shown, stored, strict=True):
        for name, value in zip(GATE_COLUMNS, want, strict=True):
            if name == "passed":
                assert bool(row[name]) is bool(value)
            else:
                assert same(row[name], value), (name, row[name], value)


def test_rd4_gate_shows_only_the_pass_that_require_gate_accepts(gate_world):
    older = gate_world.require().run_id
    gate_world.run()
    current = gate_world.require().run_id
    assert current != older
    trace, _ = commands.run_step(gate_world.cfg, "gate")
    assert trace.source_run_id == current
    assert older not in trace.to_json().decode("utf-8")


def test_rd4_gate_refuses_without_a_pass_and_names_the_command(tmp_path, monkeypatch, data_dirs):
    world = make_world(tmp_path, monkeypatch)
    with pytest.raises(TraceRefused, match=r"stage2 gate --dataset cdnow") as found:
        commands.run_step(world.cfg, "gate")
    assert found.value.exit_code == 3


# fit


def test_rd4_fit_shows_every_fit_and_parameter_as_recorded(stage2_run):
    cfg = stage2_run("fit")
    trace, _ = commands.run_step(cfg, "fit")
    fits = {(r["split_id"], r["model"]): r for r in records(table(trace, "fits"))}
    params = {(r["split_id"], r["model"], r["param"]): r for r in records(table(trace, "params"))}
    with rows.main(cfg) as conn:
        stored = conn.execute(
            "SELECT split_id, model, converged, loglik, n_customers FROM model_fit"
            " WHERE label = 'research'"
        ).fetchall()
        stored_params = conn.execute(
            "SELECT f.split_id, f.model, p.param, p.estimate FROM model_param p"
            " JOIN model_fit f USING (fit_id) WHERE f.label = 'research'"
        ).fetchall()
    assert len(fits) == len(stored) == 6
    for split_id, model, converged, loglik, n in stored:
        row = fits[split_id, model]
        assert bool(row["converged"]) == bool(converged)
        assert same(row["loglik"], loglik)
        assert row["n_customers"] == n
    assert len(params) == len(stored_params)
    for split_id, model, name, estimate in stored_params:
        assert same(params[split_id, model, name]["estimate"], estimate)


def test_rd4_fit_shows_every_start_exactly(stage2_run):
    cfg = stage2_run("fit")
    trace, files = commands.run_step(cfg, "fit")
    starts = records(table(trace, "starts"))
    assert len({(r["split_id"], r["model"], r["attempt"]) for r in starts}) == 6 * 5
    for model in rows.MODELS:
        want = rows.attempts(model)
        for attempt, recorded in enumerate(want):
            shown = [
                r
                for r in starts
                if r["split_id"] == "selection" and r["model"] == model and r["attempt"] == attempt
            ]
            assert {r["param"]: r["start"] for r in shown} == recorded["start"]
            assert {same(r["loglik"], recorded["loglik"]) for r in shown} == {True}
    # The JSON file keeps every bit, too.
    again = Trace.from_json(files.json.read_bytes())
    assert table(again, "starts").rows == table(trace, "starts").rows


def test_rd4_fit_shows_the_mbg_trigger(stage2_run):
    trace, _ = commands.run_step(stage2_run("fit"), "fit")
    (trigger,) = records(table(trace, "trigger"))
    assert trigger["model"] == "mbg_nbd"
    assert same(trigger["share_x0"], 0.254) and same(trigger["threshold"], 0.4)
    assert bool(trigger["enabled"]) is False


@pytest.mark.parametrize("defined", [True, False])
def test_rd4_fit_shows_the_independence_check(stage2_run, defined):
    trace, _ = commands.run_step(stage2_run("fit", independence=defined), "fit")
    found = {r["split_id"]: r for r in records(table(trace, "independence"))}
    assert set(found) == {"selection", "reporting"}
    if defined:
        assert same(found["reporting"]["pearson_r"], -0.0683)
        assert bool(found["reporting"]["passed"]) is True
    else:
        assert found["reporting"]["pearson_r"] is None
        assert found["reporting"]["reason"] == "fewer than three repeat buyers"


def test_rd4_a_fit_that_did_not_converge_is_shown_and_marked(stage2_run):
    trace, files = commands.run_step(
        stage2_run("fit", not_converged=[("reporting", "bg_nbd")]), "fit"
    )
    fits = {(r["split_id"], r["model"]): r for r in records(table(trace, "fits"))}
    bad = fits["reporting", "bg_nbd"]
    assert bool(bad["converged"]) is False
    assert str(bad["status"]).startswith("excluded")
    assert "converge" in str(bad["status"])
    assert fits["selection", "bg_nbd"]["status"] == "candidate"
    assert "excluded" in writers.terminal_text(trace)
    assert "fits" in openpyxl.load_workbook(files.xlsx, read_only=True).sheetnames


# validate


def test_rd4_validate_shows_the_recorded_scores(stage2_run):
    cfg = stage2_run("validate")
    trace, _ = commands.run_step(cfg, "validate")
    shown = {r["predictor"]: r for r in records(table(trace, "metrics"))}
    with rows.main(cfg) as conn:
        stored = conn.execute(
            "SELECT predictor, mae, rmse, spearman, n_scored, n_new_excluded"
            " FROM validation_metric WHERE split_id = 'selection'"
        ).fetchall()
    assert set(shown) == {"pareto_nbd", "bg_nbd", "persistence"}
    for predictor, mae, rmse, spearman, n, new in stored:
        row = shown[predictor]
        assert same(row["mae"], mae) and same(row["rmse"], rmse)
        assert same(row["spearman"], spearman)
        assert (row["n_scored"], row["n_new_excluded"]) == (n, new)


def check_forecast(cfg, trace: Trace) -> None:
    """Every stored forecast is shown beside its own actual, by key prefix and in that order."""
    with rows.main(cfg) as conn:
        found = conn.execute(
            "SELECT m.model, f.customer_key, f.expected_txn, a.y FROM forecast f"
            " JOIN model_fit m USING (fit_id)"
            " JOIN holdout_actual a ON a.split_id = f.split_id AND a.customer_key = f.customer_key"
            " WHERE f.split_id = 'selection' AND f.horizon = 'holdout'"
        ).fetchall()
    stored = {(model, key[:12]): (expected, y) for model, key, expected, y in found}
    assert len(stored) == 2 * rows.N_FORECAST
    assert any(y > 0 for _, y in stored.values())
    found = table(trace, "forecast")
    assert set(found.columns) == {"model", "customer_key", "expected_txn", "actual"}
    shown = records(found)
    assert len(shown) == len(stored)
    for row in shown:
        expected, y = stored[row["model"], row["customer_key"]]
        assert same(row["expected_txn"], expected)
        assert row["actual"] == y
    for model in rows.SELECTION:
        keys = [r["customer_key"] for r in shown if r["model"] == model]
        assert keys == sorted(keys)
        assert len(set(keys)) == rows.N_FORECAST


def test_rd4_validate_shows_each_forecast_beside_the_actual(stage2_run):
    cfg = stage2_run("validate")
    trace, _ = commands.run_step(cfg, "validate")
    check_forecast(cfg, trace)
    assert trace.withheld is None


@pytest.mark.parametrize("kind", ["public", "local"])
def test_rd4_validate_shows_no_customer_before_the_freeze(stage2_run, kind):
    cfg = stage2_run("validate", kind=kind)
    trace, files = commands.run_step(cfg, "validate")
    names = {t.name for t in trace.tables}
    assert "forecast" not in names
    assert {"metrics", "classification"} <= names  # the scores name no customer
    assert trace.withheld is not None
    assert trace.withheld.rows["forecast"] == 2 * rows.N_FORECAST
    assert "forecast" not in openpyxl.load_workbook(files.xlsx).sheetnames
    text = files.json.read_text(encoding="utf-8") + writers.terminal_text(trace)
    assert not [key for key in rows.customers(cfg) if key[:12] in text]


@pytest.mark.parametrize("kind", ["public", "local"])
def test_rd4_validate_shows_the_customers_after_the_freeze(stage2_run, kind):
    cfg = stage2_run("freeze", kind=kind)
    trace, _ = commands.run_step(cfg, "validate")
    check_forecast(cfg, trace)


def test_rd4_validate_shows_the_classification_table(stage2_run):
    trace, _ = commands.run_step(stage2_run("validate"), "validate")
    names = ("threshold", "hiatus_months", "tp", "fp", "tn", "fn")
    found = records(table(trace, "classification"))
    assert {r["predictor"]: tuple(r[n] for n in names) for r in found} == rows.CLASSIFICATION


# freeze


def test_rd4_freeze_shows_the_candidates_the_rule_and_the_choice(stage2_run):
    cfg = stage2_run("freeze")
    trace, _ = commands.run_step(cfg, "freeze")
    with rows.main(cfg) as conn:
        model, fit_id, rule, evidence = conn.execute(
            "SELECT selected_model, selected_fit_id, rule, evidence FROM freeze"
        ).fetchone()
    (choice,) = records(table(trace, "choice"))
    assert (choice["selected_model"], choice["selected_fit_id"]) == (model, fit_id)
    assert choice["rule"] == rule
    shown = {r["fit_id"]: r for r in records(table(trace, "candidates"))}
    for entry in json.loads(evidence)["candidates"]:
        assert int(entry["fit_id"]) in shown
    assert model == "pareto_nbd"  # the lower selection MAE of the two converged models
    assert shown[fit_id]["status"] == "candidate"


def test_rd4_freeze_shows_a_model_left_out_and_why(stage2_run):
    cfg = stage2_run("freeze", not_converged=[("selection", "bg_nbd")])
    trace, _ = commands.run_step(cfg, "freeze")
    shown = {r["model"]: r for r in records(table(trace, "candidates"))}
    assert str(shown["bg_nbd"]["status"]).startswith("excluded")
    assert "converge" in str(shown["bg_nbd"]["status"])
    (choice,) = records(table(trace, "choice"))
    assert choice["selected_model"] == "pareto_nbd"


# Tables that name no customer (`policy.make_score_table`)


@pytest.mark.parametrize("kind", ["public", "local"])
@pytest.mark.parametrize(
    ("step", "upto", "names"),
    [
        ("fit", "fit", {"fits", "params", "starts", "trigger", "independence"}),
        ("freeze", "freeze", {"candidates", "choice"}),
    ],
)
def test_rd4_the_scores_are_shown_for_public_and_seller_data(stage2_run, kind, step, upto, names):
    trace, _ = commands.run_step(stage2_run(upto, kind=kind), step)
    assert {t.name for t in trace.tables} == names
    assert all(t.rows and "customer_key" not in t.columns for t in trace.tables)


# Before a step has run


@pytest.mark.parametrize(
    ("step", "upto", "command"),
    [
        ("fit", "stage1", "stage2 fit"),
        ("validate", "fit", "stage2 validate"),
        ("freeze", "validate", "stage2 freeze"),
    ],
)
def test_rd4_a_missing_run_refuses_and_names_the_command(stage2_run, step, upto, command):
    cfg = stage2_run(upto)
    before = snapshot(cfg)
    with pytest.raises(TraceRefused, match=command) as found:
        commands.run_step(cfg, step)
    assert found.value.exit_code == 3
    assert f"--dataset {cfg.dataset_id}" in str(found.value)
    assert snapshot(cfg) == before
    assert not (paths.reports_dir(cfg) / "trace").exists()


def test_rd4_a_missing_run_exits_3_on_the_command_line(stage2_run, capsys):
    cfg = stage2_run("stage1")
    code = cli.main(["trace", "fit", "--dataset", cfg.dataset_id], commands.COMMANDS)
    assert code == 3
    assert "stage2 fit" in capsys.readouterr().err


# What every step promises


@pytest.mark.parametrize("step", STEPS)
def test_rd4_a_trace_fits_and_scores_nothing(ready, monkeypatch, step):
    cfg = ready(step)
    forbid_computing(monkeypatch)
    commands.run_step(cfg, step)


@pytest.mark.parametrize("step", STEPS)
def test_rd4_a_trace_never_opens_the_sealed_file(ready, monkeypatch, step):
    cfg = ready(step)
    forbid_sealed(monkeypatch)
    commands.run_step(cfg, step)


@pytest.mark.parametrize("step", STEPS)
def test_rd4_the_main_file_is_the_same_after_a_trace(ready, step):
    cfg = ready(step)
    before = snapshot(cfg)
    commands.run_step(cfg, step)
    assert snapshot(cfg) == before


@pytest.mark.parametrize("step", STEPS)
def test_rd4_no_full_key_in_any_output(ready, step):
    trace, files = commands.run_step(ready(step), step)
    book = openpyxl.load_workbook(files.xlsx, read_only=True)
    cells = " ".join(
        str(v) for s in book for row in s.iter_rows(values_only=True) for v in row if v is not None
    )
    for text in (files.json.read_text(), writers.terminal_text(trace), cells):
        assert not HEX64.search(text)


@pytest.mark.parametrize("step", STEPS)
def test_rd4_terminal_json_and_excel_show_the_same_figures(ready, step):
    trace, files = commands.run_step(ready(step), step)
    assert trace.tables
    assert Trace.from_json(files.json.read_bytes()) == trace
    book = openpyxl.load_workbook(files.xlsx)
    assert book.sheetnames == ["summary", *(t.name for t in trace.tables)]
    text = writers.terminal_text(trace, width=10_000)  # wide enough for every column
    blocks = {block.split(":")[0]: block.splitlines() for block in text.split("\n\n")}
    for found in trace.tables:
        names, *cells = book[found.name].values
        assert names == found.columns
        assert len(cells) == len(found.rows)
        for row, want in zip(cells, found.rows, strict=True):
            assert all(map(in_excel, row, want)), (found.name, row, want)
        lines = blocks[found.name][2:]  # after the row count and the column names
        assert len(lines) == min(len(found.rows), writers.TERMINAL_ROWS)
        for line, row in zip(lines, found.rows, strict=False):
            for value in row:  # the terminal cuts a long cell and ends it with "~"
                assert ("" if value is None else str(value))[: writers.CELL_WIDTH - 1] in line


@pytest.mark.parametrize("step", STEPS)
def test_rd4_a_trace_is_the_same_twice(ready, step):
    cfg = ready(step)
    _, first = commands.run_step(cfg, step)
    data = first.json.read_bytes()
    _, second = commands.run_step(cfg, step)
    assert second.json.read_bytes() == data


@pytest.mark.parametrize("step", DATASET_STEPS)
def test_rd4_a_seller_trace_needs_the_custodian(stage2_run, step):
    cfg = stage2_run("freeze", kind="local")
    guard._confirmed.discard(cfg.dataset_id)
    with pytest.raises(CustodianRefused):
        commands.run_step(cfg, step)
    assert not (paths.reports_dir(cfg) / "trace").exists()


# The two kinds of step


def test_rd4_the_stage1_steps_are_named_in_order():
    cleaning = ("export", "read", "canonical", "hash", "r1", "r2", "r3", "r4", "r5")
    customers = ("occasions", "splits", "sealed", "peak", "rfmt", "journey")
    assert cleaning + customers == commands.STAGE1_STEPS
    assert not set(STEPS) & set(commands.STAGE1_STEPS)
    after = {"report", "seasonality", "deploy"}  # RD-5
    assert set(commands.STEPS) == {*commands.STAGE1_STEPS, *STEPS, *after}


@pytest.mark.parametrize("kind", ["synthetic", "short", "local"])
def test_rd4_fit_starts_from_what_rfmt_passes_on(stage2_run, kind):
    """The panel sees one content code on the Output line of `rfmt` and the Input line of `fit`."""
    cfg = stage2_run("fit", kind=kind)
    before, _ = commands.run_step(cfg, "rfmt")
    trace, _ = commands.run_step(cfg, "fit")
    assert (before.next_step, trace.previous_step) == ("fit", "rfmt")
    assert before.output_digest == trace.input_digest


@pytest.mark.parametrize("step", STEPS)
def test_rd4_stage2_steps_never_load_the_export(ready, monkeypatch, step):
    def loaded(*args, **kwargs):
        raise AssertionError("a Stage 2 trace read the raw export")

    cfg = ready(step)
    monkeypatch.setattr(source, "load", loaded)
    commands.run_step(cfg, step)


def test_rd4_the_gate_is_refused_for_another_dataset(stage1_run):
    with pytest.raises(TraceRefused, match="trace gate --dataset cdnow"):
        commands.run_step(stage1_run(seed=11), "gate")


def test_rd4_a_step_that_never_runs_on_cdnow_is_refused(gate_world):
    for step in DATASET_STEPS:
        with pytest.raises(TraceRefused, match="cdnow"):
            commands.run_step(gate_world.cfg, step)


# Fits that failed, scores and reruns


def test_rd4_a_start_with_no_loglik_is_empty(stage2_run):
    cfg = stage2_run("fit", params={("selection", "bg_nbd"): {}})
    trace, _ = commands.run_step(cfg, "fit")
    place = ("selection", "bg_nbd")
    starts = [r for r in records(table(trace, "starts")) if (r["split_id"], r["model"]) == place]
    assert len({r["attempt"] for r in starts}) == 5
    assert {r["loglik"] for r in starts} == {None}
    assert {r["param"]: r["start"] for r in starts if r["attempt"] == 0} == rows.attempts("bg_nbd")[
        0
    ]["start"]
    (bad,) = [r for r in records(table(trace, "fits")) if (r["split_id"], r["model"]) == place]
    assert bad["loglik"] is None
    assert rows.NO_START in bad["status"]
    assert place not in {(r["split_id"], r["model"]) for r in records(table(trace, "params"))}


def test_rd4_an_infinite_parameter_is_empty_and_noted(stage2_run):
    other = {**rows.MODELS["bg_nbd"], "a": math.inf}
    trace, _ = commands.run_step(stage2_run("fit", params={("selection", "bg_nbd"): other}), "fit")
    empty = [r for r in records(table(trace, "params")) if r["estimate"] is None]
    assert [(r["split_id"], r["model"], r["param"]) for r in empty] == [
        ("selection", "bg_nbd", "a")
    ]
    assert any("not finite" in note for note in trace.notes)


def test_rd4_validate_marks_a_scored_fit_that_did_not_converge(stage2_run):
    cfg = stage2_run("validate", not_converged=[("selection", "bg_nbd")], also=["bg_nbd"])
    trace, _ = commands.run_step(cfg, "validate")
    shown = {r["predictor"]: r for r in records(table(trace, "metrics"))}
    assert (shown["bg_nbd"]["mae"], shown["bg_nbd"]["rmse"]) == rows.SELECTION["bg_nbd"]
    assert shown["bg_nbd"]["status"] == "excluded: did not converge"
    assert shown["pareto_nbd"]["status"] == "candidate"
    assert shown["persistence"]["status"] == "baseline"


@pytest.mark.parametrize(
    ("params", "reason"),
    [({}, "no usable fit parameters"), (rows.MODELS["bg_nbd"], "its forecast was invalid")],
    ids=["no_parameters", "invalid_forecast"],
)
def test_rd4_validate_lists_a_skipped_fit_and_why(stage2_run, params, reason):
    cfg = stage2_run("validate", params={("selection", "bg_nbd"): params})
    trace, _ = commands.run_step(cfg, "validate")
    shown = {r["predictor"]: r for r in records(table(trace, "metrics"))}
    skipped = shown.pop("bg_nbd")
    assert skipped.pop("status") == f"skipped: {reason}"
    assert skipped.pop("predictor") == "bg_nbd"
    assert set(skipped.values()) == {None}
    assert set(shown) == {"pareto_nbd", "persistence"}


def test_rd4_a_converged_fit_without_a_score_stops_the_trace(stage2_run, monkeypatch):
    monkeypatch.setattr(rows, "SELECTION", {"pareto_nbd": rows.SELECTION["pareto_nbd"]})
    cfg = stage2_run("validate")
    with pytest.raises(IntegrityFailure, match="bg_nbd"):
        commands.run_step(cfg, "validate")


def test_rd4_validate_shows_forecasts_that_an_earlier_run_saved(stage2_run):
    """A second `stage2 validate` adds scores and reuses the forecasts of the same fits."""
    cfg = stage2_run("fit")
    with rows.main(cfg) as conn:
        ids = {
            (s, m): i for i, s, m in conn.execute("SELECT fit_id, split_id, model FROM model_fit")
        }
    rows.write_validation(cfg, ids)
    newest = rows.write_validation(cfg, ids, shift=0.5, forecasts=False)
    trace, _ = commands.run_step(cfg, "validate")
    assert trace.source_run_id == newest
    check_forecast(cfg, trace)
    shown = {r["predictor"]: r["mae"] for r in records(table(trace, "metrics"))}
    assert shown["pareto_nbd"] == rows.SELECTION["pareto_nbd"][0] + 0.5


def test_rd4_scores_of_older_fits_are_refused(stage2_run):
    cfg = stage2_run("validate")
    rows.write_fits(cfg)
    with pytest.raises(TraceRefused, match="stage2 validate"):
        commands.run_step(cfg, "validate")


def test_rd4_after_the_freeze_the_frozen_runs_are_shown(stage2_run):
    cfg = stage2_run("freeze")
    with rows.main(cfg) as conn:
        evidence = json.loads(conn.execute("SELECT evidence FROM freeze").fetchone()[0])
    rows.write_validation(cfg, rows.write_fits(cfg), shift=0.5)
    assert commands.run_step(cfg, "fit")[0].source_run_id == evidence["fit_run_id"]
    trace, _ = commands.run_step(cfg, "validate")
    assert trace.source_run_id == evidence["metric_run_id"]
    shown = {r["predictor"]: r["mae"] for r in records(table(trace, "metrics"))}
    assert shown["pareto_nbd"] == rows.SELECTION["pareto_nbd"][0]
    assert table(trace, "forecast").rows_total == 2 * rows.N_FORECAST


def test_rd4_fit_names_the_gate_run_whose_pass_the_fits_used(stage2_run, monkeypatch):
    cfg = stage2_run("freeze")
    used = rows.GATE_RUN
    monkeypatch.setattr(rows, "GATE_RUN", "b" * 32)
    rows.write_fits(cfg)  # newer fits after a second gate run, which the freeze does not name
    trace, _ = commands.run_step(cfg, "fit")
    (note,) = [n for n in trace.notes if "gate run" in n]
    assert f"gate run {used[:12]}." in note
    assert "same data folder" in note
    assert note.endswith("python -m clvpipe trace gate --dataset cdnow")
    assert "3.2.1.3" in trace.basis
    assert note in writers.terminal_text(trace)


def test_rd4_fits_that_name_two_gate_runs_stop_the_trace(stage2_run):
    cfg = stage2_run("fit")
    with closing(db.connect(paths.main_path(cfg), readonly=False)) as conn:
        conn.execute(
            "INSERT INTO model_fit (split_id, model, method, label, converged, loglik,"
            " n_customers, starts, gate_run_id, run_id)"
            " SELECT split_id, 'mbg_nbd', method, label, converged, loglik, n_customers, starts,"
            " ?, run_id FROM model_fit WHERE split_id = 'selection' AND model = 'bg_nbd'",
            ("b" * 32,),
        )
    with pytest.raises(IntegrityFailure, match="one gate run"):
        commands.run_step(cfg, "fit")


def test_rd4_a_fit_run_without_fits_stops_the_trace(stage2_run):
    cfg = stage2_run("stage1")
    rows.write_fits(cfg, splits=())
    with pytest.raises(IntegrityFailure, match="no research fits"):
        commands.run_step(cfg, "fit")


def test_rd4_a_step_receives_what_the_step_before_passed_on(stage2_run):
    cfg = stage2_run("freeze")
    fit, validate, freeze = (commands.run_step(cfg, step)[0] for step in DATASET_STEPS)
    assert (fit.next_step, validate.next_step) == (validate.step, freeze.step)
    assert (validate.previous_step, freeze.previous_step) == (fit.step, validate.step)
    assert (fit.output_digest, validate.output_digest) == (
        validate.input_digest,
        freeze.input_digest,
    )


@pytest.mark.parametrize("step", STEPS)
def test_rd4_the_terminal_shows_the_content_codes_that_link_the_steps(ready, step):
    trace, _ = commands.run_step(ready(step), step)
    lines = [line.strip() for line in writers.terminal_text(trace).splitlines()]
    came_from, goes_to = trace.previous_step or "the start", trace.next_step or "the end"
    assert trace.input_digest and trace.output_digest
    assert f"Input      from {came_from}, content {trace.input_digest}" in lines
    assert f"Output     to {goes_to}, content {trace.output_digest}" in lines


@pytest.mark.parametrize(("step", "upto"), [("fit", "fit"), ("validate", "validate")])
def test_rd4_only_the_map_fits_are_shown(stage2_run, step, upto):
    """Stage 2 scores and freezes the MAP fits only, so another method changes no trace."""
    cfg = stage2_run(upto)
    before, _ = commands.run_step(cfg, step)
    with closing(db.connect(paths.main_path(cfg), readonly=False)) as conn:
        fit_id = conn.execute(
            "INSERT INTO model_fit (split_id, model, method, label, converged, loglik,"
            " n_customers, starts, gate_run_id, run_id)"
            " SELECT split_id, model, 'mcmc', label, converged, loglik, n_customers, starts,"
            " gate_run_id, run_id FROM model_fit WHERE split_id = 'selection' AND model = 'bg_nbd'"
        ).lastrowid
        conn.execute(
            "INSERT INTO model_param (fit_id, param, estimate, run_id)"
            " SELECT fit_id, 'r', 9.9, run_id FROM model_fit WHERE fit_id = ?",
            (fit_id,),
        )
    assert commands.run_step(cfg, step)[0] == before


@pytest.mark.parametrize(
    ("rule", "delete", "problem"),
    [
        (
            "DROP TRIGGER model_fit_no_delete",
            "DELETE FROM model_fit WHERE split_id = 'selection' AND model = 'bg_nbd'",
            "a fit that the freeze names",
        ),
        (
            "DROP TRIGGER model_trigger_no_delete",
            "DELETE FROM model_trigger",
            "the MBG/NBD trigger",
        ),
    ],
    ids=["candidate", "trigger"],
)
def test_rd4_freeze_stops_when_a_row_it_needs_is_gone(stage2_run, rule, delete, problem):
    cfg = stage2_run("freeze")
    with closing(db.connect(paths.main_path(cfg), readonly=False)) as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute(rule)  # the schema forbids the edit below
        assert conn.execute(delete).rowcount == 1
    with pytest.raises(IntegrityFailure, match=problem) as found:
        commands.run_step(cfg, "freeze")
    assert found.value.exit_code == 4
    assert not (paths.reports_dir(cfg) / "trace").exists()


def test_rd4_a_cut_forecast_table_says_so(stage2_run, monkeypatch):
    monkeypatch.setattr(policy, "ROW_LIMIT", 4)
    trace, _ = commands.run_step(stage2_run("validate"), "validate")
    found = table(trace, "forecast")
    assert (len(found.rows), found.rows_total) == (4, 2 * rows.N_FORECAST)
    assert any("first 4 rows are kept of 10" in note for note in trace.notes)


def test_rd4_freeze_says_why_mbg_nbd_was_not_fitted(stage2_run):
    trace, _ = commands.run_step(stage2_run("freeze"), "freeze")
    (note,) = [n for n in trace.notes if n.startswith("MBG/NBD")]
    assert "25.4%" in note and "40%" in note


# The short tier: no selection split, and a model only after `stage2 report`


def test_rd4_short_validate_writes_a_note_file(stage2_run):
    cfg = stage2_run("stage1", kind="short")
    trace, files = commands.run_step(cfg, "validate")
    with rows.main(cfg) as conn:
        run_id, commit = conn.execute(
            "SELECT s.run_id, r.git_commit FROM split s JOIN run r USING (run_id)"
            " WHERE s.split_id = 'reporting'"
        ).fetchone()
    assert (trace.source_run_id, trace.source_commit) == (run_id, commit)
    assert files.json == paths.reports_dir(cfg) / "trace" / run_id / "validate.json"
    assert files.xlsx.exists()
    assert (trace.step, trace.counts, trace.tables, trace.withheld) == ("validate", (), (), None)
    (note,) = trace.notes
    assert "no selection split" in note
    assert f"python -m clvpipe stage2 report --dataset {cfg.dataset_id}" in note
    assert Trace.from_json(files.json.read_bytes()) == trace


def test_rd4_short_note_has_no_empty_count_header(stage2_run):
    trace, files = commands.run_step(stage2_run("stage1", kind="short"), "validate")
    text = writers.terminal_text(trace)
    assert "recorded by the run" not in text and "before" not in text
    assert "  Input " not in text and "  Output " not in text  # it passes nothing on
    assert trace.notes[0] in text
    book = openpyxl.load_workbook(files.xlsx)
    assert book.sheetnames == ["summary"]
    first = [row[0] for row in book["summary"].iter_rows(values_only=True)]
    assert "count" not in first and "note" in first


def test_rd4_short_validate_exits_0_on_the_command_line(stage2_run, monkeypatch, capsys):
    cfg = stage2_run("fit", kind="short")
    monkeypatch.setattr(commands.config, "load_dataset_config", lambda *args: cfg)
    code = cli.main(["trace", "validate", "--dataset", cfg.dataset_id], commands.COMMANDS)
    assert code == 0
    assert "no selection split" in capsys.readouterr().out


def test_rd4_short_freeze_before_the_choice(stage2_run):
    cfg = stage2_run("freeze", kind="short")
    trace, _ = commands.run_step(cfg, "freeze")
    shown = records(table(trace, "candidates"))
    assert {r["model"]: (r["mae"], r["status"]) for r in shown} == {
        "pareto_nbd": (None, "candidate"),
        "bg_nbd": (None, "candidate"),
    }
    (choice,) = records(table(trace, "choice"))
    assert (choice["selected_model"], choice["selected_fit_id"]) == (None, None)
    assert choice["rule"] == selection.RULES["short"]
    (note,) = [n for n in trace.notes if "no model has been chosen yet" in n.lower()]
    assert f"python -m clvpipe stage2 report --dataset {cfg.dataset_id}" in note


def test_rd4_short_freeze_after_the_choice(stage2_run):
    cfg = stage2_run("report", kind="short")
    trace, _ = commands.run_step(cfg, "freeze")
    with rows.main(cfg) as conn:
        chosen = conn.execute(
            "SELECT selected_model, selected_fit_id FROM freeze_choice"
        ).fetchone()
    assert chosen[0] == "bg_nbd"
    (choice,) = records(table(trace, "choice"))
    assert (choice["selected_model"], choice["selected_fit_id"]) == chosen
    shown = {r["model"]: r["mae"] for r in records(table(trace, "candidates"))}
    assert shown == {model: mae for model, (mae, _) in rows.REPORTING.items()}
    assert "no model has been chosen yet" not in " ".join(trace.notes).lower()


def test_rd4_short_freeze_shows_only_the_scores_of_the_choice_run(stage2_run):
    cfg = stage2_run("report", kind="short")
    with rows.main(cfg) as conn:
        ids = {
            (s, m): i for i, s, m in conn.execute("SELECT fit_id, split_id, model FROM model_fit")
        }
    rows.write_reporting(cfg, ids, shift=0.5, choose=False)
    trace, _ = commands.run_step(cfg, "freeze")
    shown = {r["model"]: r["mae"] for r in records(table(trace, "candidates"))}
    assert shown == {model: mae for model, (mae, _) in rows.REPORTING.items()}


def test_rd4_short_freeze_refuses_before_stage2_freeze(stage2_run):
    cfg = stage2_run("fit", kind="short")
    with pytest.raises(TraceRefused, match="stage2 freeze") as found:
        commands.run_step(cfg, "freeze")
    assert "stage2 validate" not in str(found.value)
    assert not (paths.reports_dir(cfg) / "trace").exists()
