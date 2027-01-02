"""RD-6c: the Stage 2 steps the viewer lists, and the run that each of their traces shows.

`trace validate` and `trace deploy` write their files in the folder of the Stage 2 run they
show. The viewer finds that run with the same function the trace uses (`models.validate_run`
and `results.deploy_run`), so the two can never name different runs. A seller dataset (role
`local`) writes only the tables that the viewer lists for it (`tracepage.LOCAL_TABLES`).

The Stage 2 rows are written by `tests/helpers/stage2_rows.py` and the freeze by
`selection.select_and_freeze`, as in `test_rd5_results.py`; no model is fitted. Every value is
synthetic or made up.

Basis: docs/redefense/PLAN.md Sections 2.1 and 3.6 (RD-6c); UI-19; SD-126; SD-127.
"""

from __future__ import annotations

import pytest
import test_rd5_results
from helpers import stage2_rows as rows
from test_rd5_results import fit_ids, show

from clvpipe.demo import tracepage
from clvpipe.trace import commands, models, policy, results
from clvpipe.trace.model import TraceRefused
from clvpipe.trace.policy import Policy

recorded = test_rd5_results.recorded  # the factory of Stage 2 rows, shared with RD-5


# ---------------------------------------------------------------------------------------------
# The steps


def test_rd6c_the_stage2_steps_are_those_of_the_commands():
    assert commands.STAGE2_STEPS == (
        "gate", "fit", "validate", "freeze", "report", "seasonality", "deploy",
    )  # fmt: skip
    assert tuple(commands.STEPS) == commands.STAGE1_STEPS + commands.STAGE2_STEPS


@pytest.mark.parametrize("kind", ["synthetic", "public", "local"])
def test_rd6c_the_stage2_steps_that_apply_are_those_step_applies_allows(stage1_run, kind):
    cfg = stage1_run(kind=kind)
    for decided in (Policy("all"), Policy("counts_only", "made up by the test")):
        allowed = tuple(
            step for step in commands.STAGE2_STEPS if policy.step_applies(step, cfg, decided)
        )
        assert commands.applicable_stage2_steps(cfg, decided) == allowed


def test_rd6c_a_stage2_step_that_step_applies_refuses_is_left_out(stage1_run, monkeypatch):
    cfg = stage1_run()
    monkeypatch.setattr(commands, "step_applies", lambda step, cfg, policy: step != "validate")
    steps = commands.applicable_stage2_steps(cfg, Policy("all"))
    assert steps == tuple(s for s in commands.STAGE2_STEPS if s != "validate")


# ---------------------------------------------------------------------------------------------
# The run each trace shows


def _validate_run(cfg) -> models.Run:
    with rows.main(cfg) as conn:
        return models.validate_run(conn, cfg)


def _deploy_run(cfg) -> models.Run:
    with rows.main(cfg) as conn:
        return results.deploy_run(conn, cfg)


def test_rd6c_validate_run_is_the_newest_validate_run_before_the_freeze(recorded):
    cfg = recorded("validate")
    newest = rows.write_validation(cfg, fit_ids(cfg), shift=0.5, forecasts=False)
    found = _validate_run(cfg)
    assert found.run_id == newest
    assert show(cfg, "validate").source_run_id == newest


def test_rd6c_validate_run_is_the_run_the_freeze_names_after_it(recorded):
    cfg = recorded("freeze")
    frozen = show(cfg, "validate").source_run_id
    newer = rows.write_validation(cfg, rows.write_fits(cfg), shift=0.5)
    found = _validate_run(cfg)
    assert found.run_id == frozen != newer
    assert show(cfg, "validate").source_run_id == frozen


def test_rd6c_validate_run_of_the_short_tier_is_the_stage1_run_of_its_note(recorded):
    """A short-tier dataset has no validate run; its note is kept with the reporting split."""
    cfg = recorded("fit", kind="short")
    with rows.main(cfg) as conn:
        (split_run,) = conn.execute(
            "SELECT run_id FROM split WHERE split_id = 'reporting'"
        ).fetchone()
        (stage,) = conn.execute("SELECT stage FROM run WHERE run_id = ?", (split_run,)).fetchone()
    assert stage == 1
    assert _validate_run(cfg).run_id == split_run == show(cfg, "validate").source_run_id


@pytest.mark.parametrize("kind", ["synthetic", "short"])
def test_rd6c_deploy_run_is_the_newest_that_succeeded(recorded, kind):
    cfg = recorded(kind=kind)
    chosen = "bg_nbd" if kind == "short" else "pareto_nbd"
    newest = rows.write_deploy(cfg, fit_ids(cfg), model=chosen, shift=0.5)
    rows.fail_run(cfg, "deploy")
    assert _deploy_run(cfg).run_id == newest == show(cfg, "deploy").source_run_id


def test_rd6c_each_run_found_is_the_one_in_the_ledger(recorded):
    cfg = recorded()
    with rows.main(cfg) as conn:
        for step, found in (("validate", _validate_run(cfg)), ("deploy", _deploy_run(cfg))):
            assert found == models.read_run(conn, show(cfg, step).source_run_id)


@pytest.mark.parametrize(
    ("step", "upto", "kind"),
    [
        ("validate", "stage1", "synthetic"),
        ("validate", "fit", "synthetic"),
        ("deploy", "fit", "synthetic"),
        ("deploy", "freeze", "synthetic"),
        ("deploy", "fit", "short"),
        ("deploy", "freeze", "short"),
    ],
)
def test_rd6c_a_missing_run_refuses_as_the_trace_does(recorded, step, upto, kind):
    cfg = recorded(upto, kind=kind)
    finder = _validate_run if step == "validate" else _deploy_run
    with pytest.raises(TraceRefused) as by_finder:
        finder(cfg)
    with pytest.raises(TraceRefused) as by_trace:
        show(cfg, step)
    assert str(by_finder.value) == str(by_trace.value)
    assert "Run python -m clvpipe stage2" in str(by_finder.value)


def test_rd6c_a_failed_validate_run_refuses_before_the_freeze(recorded):
    cfg = recorded("validate")
    rows.fail_run(cfg, "validate")
    with pytest.raises(TraceRefused, match="stage2 validate on synthetic is failed"):
        _validate_run(cfg)


# ---------------------------------------------------------------------------------------------
# What a seller run writes


def test_rd6c_a_seller_run_writes_exactly_the_tables_the_viewer_lists(recorded):
    cfg = recorded(kind="local")  # the factory confirms the custodian, as RD-5 does
    for step, listed in tracepage.LOCAL_TABLES.items():
        assert {t.name for t in show(cfg, step).tables} == listed, step


def test_rd6c_the_seller_tables_are_listed_by_step_and_table_name():
    listed = {  # UI-19; SD-127; the forecast of validate only after the freeze
        "rfmt": frozenset({"customers"}),
        "validate": frozenset({"metrics", "classification", "forecast"}),
        "deploy": frozenset({results.FORECAST, results.TOTALS}),
    }
    assert listed == tracepage.LOCAL_TABLES


@pytest.mark.parametrize("kind", ["public", "local"])
def test_rd6c_validate_before_the_freeze_shows_no_customer(recorded, kind):
    trace = show(recorded("validate", kind=kind), "validate")
    assert {t.name for t in trace.tables} == {"metrics", "classification"}
    assert trace.withheld is not None
    assert trace.withheld.reason == models.HIDDEN
    assert set(trace.withheld.rows) == {"forecast"}
    assert trace.withheld.rows["forecast"] > 0
