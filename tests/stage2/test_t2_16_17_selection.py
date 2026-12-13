"""Selection by the rule of Section 3.2.6 and the freeze record (S2.3b).

Every test builds a main file in a temporary data folder from made-up runs, splits, fits
and scores; no model is fitted, and the gate pass that the fits name stands in for the
current one, as in the S2.3a tests. The freeze is written through `stage2.selection`, and
the rules of `stage2.sql` check each row it writes (T6, T7, T11).

Basis: manuscript 3.2.5, 3.2.6, Equations (28) and (29); Stage 2 SPEC 4.5; D2.9, D2.12;
H-23; R3 and decision 22 of S2.1c; decisions T6, T7 and T11 of the Stage 2 defense tables
and decisions 1 to 4 of S2.3b (DECISIONS.md).
"""

from __future__ import annotations

import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from clvpipe.core import cli, config, db, registry
from clvpipe.core.errors import GateRefused, IntegrityFailure
from clvpipe.stage2 import gate, selection
from clvpipe.stage2.commands import COMMANDS

GATE_RUN = "a" * 32
OTHER_COMMIT = "c" * 40
SPLIT_SQL = (
    "INSERT OR IGNORE INTO split (split_id, tier, calib_start, calib_end, holdout_start,"
    " holdout_end, calib_months, holdout_months, run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)"
)
# The windows Stage 1 builds for each tier: split, calibration, holdout and their months.
SPLITS = {
    "long": (
        ("selection", "2021-01-01", "2021-12-31", "2022-01-01", "2022-12-31", 12, 12),
        ("reporting", "2021-01-01", "2022-12-31", "2023-01-01", "2023-12-31", 24, 12),
    ),
    "short": (("reporting", "2021-01-01", "2021-12-31", "2022-01-01", "2022-12-31", 12, 12),),
}
FIT_SQL = (
    "INSERT INTO model_fit (split_id, model, method, label, converged, loglik, n_customers,"
    " starts, gate_run_id, run_id) VALUES (?, ?, 'map', 'research', ?, ?, 10, '{}', ?, ?)"
)
METRIC_SQL = (
    "INSERT INTO validation_metric (split_id, predictor, fit_id, mae, rmse, n_scored,"
    " n_new_excluded, run_id) VALUES (?, ?, ?, ?, ?, 10, 2, ?)"
)
HIATUS_SQL = (
    "INSERT INTO classification_metric (split_id, predictor, hiatus_months, tp, fp, tn, fn,"
    " n_scored, n_new_excluded, run_id) VALUES ('reporting', 'hiatus', 4, 1, 2, 3, 4, 10, 2, ?)"
)
# The fits are written in the reverse of the D2.9 order, so no test passes by row order.
ALL_CONVERGED = {"mbg_nbd": 1, "bg_nbd": 1, "pareto_nbd": 1}
SCORES = {"mbg_nbd": (0.6, 0.8), "bg_nbd": (0.5, 0.9), "pareto_nbd": (0.7, 0.9)}


def _run(cfg, step: str, increment: str):
    stage = 1 if increment.startswith("S1") else 2
    return registry.run_context(
        cfg, stage=stage, step=step, increment=increment, resolved_config={}, seed=0
    )


def _splits(run, tier: str | None) -> None:
    """Write the split rows of a tier in this run; a split that exists already stays."""
    for split_id, *window in SPLITS.get(tier, ()):
        run.conn.execute(SPLIT_SQL, (split_id, tier, *window, run.run_id))


def _stage1(cfg, tier: str | None, *, fail: bool = False) -> None:
    """Record a Stage 1 run; a succeeded one sets the dataset's tier and builds its splits
    the first time, as Stage 1 does."""
    if fail:
        with pytest.raises(RuntimeError, match="planted"), _run(cfg, "run", "S1.9"):
            raise RuntimeError("planted Stage 1 failure")
        return
    with _run(cfg, "run", "S1.9") as run:
        run.conn.execute("UPDATE dataset SET tier = ?", (tier,))
        _splits(run, tier)


def _research(
    cfg, splits: tuple[str, ...], states: dict[str, int | None]
) -> dict[tuple[str, str], int]:
    """Record one research run with a MAP fit per split and model, as S2.2 does.

    A state of None is a fit with no finite start: NULL log-likelihood, not converged (T3).
    """
    fit_ids: dict[tuple[str, str], int] = {}
    with _run(cfg, "fit", "S2.2") as run:
        db.migrate(run.conn, [2])
        for split_id in splits:
            for model, state in states.items():
                loglik = None if state is None else -100.0
                cursor = run.conn.execute(
                    FIT_SQL, (split_id, model, state or 0, loglik, GATE_RUN, run.run_id)
                )
                fit_ids[split_id, model] = int(cursor.lastrowid)
    return fit_ids


def _validate(
    cfg,
    fit_ids: dict[tuple[str, str], int],
    scores: dict[str, tuple[float, float]],
    *,
    fail: bool = False,
) -> None:
    """Record a selection-origin validation run: one score per model and the persistence row."""

    def write(run) -> None:
        for model, (mae, rmse) in scores.items():
            run.conn.execute(
                METRIC_SQL, ("selection", model, fit_ids["selection", model], mae, rmse, run.run_id)
            )
        run.conn.execute(METRIC_SQL, ("selection", "persistence", None, 0.9, 1.2, run.run_id))

    if fail:
        with pytest.raises(RuntimeError, match="planted"), _run(cfg, "validate", "S2.3a") as run:
            write(run)
            raise RuntimeError("planted validation failure")
        return
    with _run(cfg, "validate", "S2.3a") as run:
        write(run)


def _long(cfg, states=ALL_CONVERGED, scores=SCORES) -> dict[tuple[str, str], int]:
    """A long-tier file: Stage 1, research fits on both origins, selection-origin scores."""
    _stage1(cfg, "long")
    fit_ids = _research(cfg, ("selection", "reporting"), states)
    _validate(cfg, fit_ids, scores)
    return fit_ids


def _frozen_short(cfg, states=ALL_CONVERGED) -> dict[tuple[str, str], int]:
    """A short-tier file frozen by `select_and_freeze`: candidates and the rule only (H-23)."""
    _stage1(cfg, "short")
    fit_ids = _research(cfg, ("reporting",), states)
    selection.select_and_freeze(cfg)
    return fit_ids


def _report(
    cfg,
    fit_ids: dict[tuple[str, str], int],
    scores: dict[str, tuple[float, float]],
    *,
    baselines: bool = True,
) -> selection.Choice:
    """Score the reporting origin in one run, as S2.4b does once the sealed file opens, and
    write the short tier's choice in that run."""
    with _run(cfg, "report", "S2.4b") as run:
        for model, (mae, rmse) in scores.items():
            run.conn.execute(
                METRIC_SQL, ("reporting", model, fit_ids["reporting", model], mae, rmse, run.run_id)
            )
        if baselines:
            run.conn.execute(METRIC_SQL, ("reporting", "persistence", None, 0.9, 1.2, run.run_id))
            run.conn.execute(HIATUS_SQL, (run.run_id,))
        return selection.record_choice(run.conn, run.run_id)


def _row(cfg, sql: str) -> dict | None:
    with closing(db.open_main(cfg, readonly=True)) as conn:
        conn.row_factory = sqlite3.Row
        found = conn.execute(sql).fetchone()
    if found is None:
        return None
    row = dict(found)
    if "evidence" in row:
        row["evidence"] = json.loads(row["evidence"])
    return row


def _freeze_row(cfg) -> dict | None:
    return _row(cfg, "SELECT * FROM freeze")


def _not_frozen(cfg) -> bool:
    with closing(db.open_main(cfg, readonly=True)) as conn:
        return not db.has_freeze(conn)


def _freeze_runs(cfg) -> list[tuple[str, str]]:
    with closing(db.open_main(cfg, readonly=True)) as conn:
        return conn.execute(
            "SELECT increment, status FROM run WHERE step = 'freeze' ORDER BY rowid"
        ).fetchall()


@pytest.fixture(autouse=True)
def current_gate(monkeypatch) -> None:
    """Make the gate pass that every made-up research fit names the current one."""
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))


@pytest.fixture
def frozen_long(synthetic_cfg, fake_git):
    _long(synthetic_cfg)
    selection.select_and_freeze(synthetic_cfg)
    return synthetic_cfg


# T2.16: the rule of Section 3.2.6 at the selection origin (long tier)


def test_t2_16_lowest_mae_wins(synthetic_cfg, fake_git) -> None:
    scores = {"mbg_nbd": (0.6, 0.8), "bg_nbd": (0.5, 1.4), "pareto_nbd": (0.7, 0.9)}
    fit_ids = _long(synthetic_cfg, scores=scores)
    record = selection.select_and_freeze(synthetic_cfg)

    winner = ("bg_nbd", fit_ids["selection", "bg_nbd"])
    assert (record.selected.model, record.selected.fit_id) == winner  # the worst RMSE stands
    row = _freeze_row(synthetic_cfg)
    expected = (synthetic_cfg.dataset_id, "long", "selection", *winner, 0)
    assert (
        row["dataset_id"],
        row["tier"],
        row["selected_on"],
        row["selected_model"],
        row["selected_fit_id"],
        row["flagged_same_data"],
    ) == expected
    assert row["rule"] == selection.RULES["long"]
    assert row["git_commit"] == registry.git_state().commit
    assert row["run_id"] == record.run_id
    candidates = row["evidence"]["candidates"]
    order = ["pareto_nbd", "bg_nbd", "mbg_nbd"]
    assert [entry["model"] for entry in candidates] == order
    assert [(entry["mae"], entry["rmse"]) for entry in candidates] == [scores[m] for m in order]
    assert all(entry["n_scored"] == 10 and entry["n_new_excluded"] == 2 for entry in candidates)
    assert _freeze_runs(synthetic_cfg) == [("S2.3b", "succeeded")]


@pytest.mark.parametrize(
    ("mbg_mae", "winner"),
    [(0.5 + 4e-10, "mbg_nbd"), (0.5 + 2e-9, "bg_nbd")],
    ids=["tie-within-1e-9", "no-tie-beyond-1e-9"],
)
def test_t2_16_exact_mae_tie_goes_to_lower_rmse(
    synthetic_cfg, fake_git, mbg_mae: float, winner: str
) -> None:
    scores = {"mbg_nbd": (mbg_mae, 0.8), "bg_nbd": (0.5, 0.9), "pareto_nbd": (0.7, 0.9)}
    _long(synthetic_cfg, scores=scores)
    assert selection.select_and_freeze(synthetic_cfg).selected.model == winner
    assert _freeze_row(synthetic_cfg)["selected_model"] == winner


@pytest.mark.parametrize(
    ("scores", "winner"),
    [
        ({"mbg_nbd": (0.5, 0.8), "bg_nbd": (0.5, 0.8), "pareto_nbd": (0.5, 0.8)}, "pareto_nbd"),
        ({"mbg_nbd": (0.5, 0.8), "bg_nbd": (0.5, 0.8), "pareto_nbd": (0.6, 0.8)}, "bg_nbd"),
    ],
    ids=["three-way", "bg-before-mbg"],
)
def test_t2_16_full_tie_follows_d2_9_order(
    synthetic_cfg, fake_git, scores: dict, winner: str
) -> None:
    _long(synthetic_cfg, scores=scores)
    assert selection.select_and_freeze(synthetic_cfg).selected.model == winner
    assert _freeze_row(synthetic_cfg)["selected_model"] == winner


def test_t2_16_non_converged_model_excluded(synthetic_cfg, fake_git) -> None:
    states = {"mbg_nbd": 0, "bg_nbd": 1, "pareto_nbd": 1}
    scores = {"mbg_nbd": (0.3, 0.5), "bg_nbd": (0.5, 0.8), "pareto_nbd": (0.6, 0.9)}
    fit_ids = _long(synthetic_cfg, states, scores)
    assert selection.select_and_freeze(synthetic_cfg).selected.model == "bg_nbd"
    excluded = _freeze_row(synthetic_cfg)["evidence"]["candidates"][2]
    expected = ("mbg_nbd", fit_ids["selection", "mbg_nbd"], 0, 0.3)
    assert (
        excluded["model"],
        excluded["fit_id"],
        excluded["converged"],
        excluded["mae"],
    ) == expected


# T2.16: the short tier freezes its candidates and the rule (H-23)


def test_t2_16_short_tier_sets_flagged_same_data(synthetic_cfg, fake_git) -> None:
    _stage1(synthetic_cfg, "short")
    fit_ids = _research(synthetic_cfg, ("reporting",), {"mbg_nbd": 0, "bg_nbd": 1, "pareto_nbd": 1})
    record = selection.select_and_freeze(synthetic_cfg)

    assert record.selected is None and record.flagged_same_data
    row = _freeze_row(synthetic_cfg)
    assert (
        row["tier"],
        row["selected_on"],
        row["selected_model"],
        row["selected_fit_id"],
        row["flagged_same_data"],
    ) == ("short", "reporting", None, None, 1)
    assert row["rule"] == selection.RULES["short"]
    assert row["evidence"]["candidates"] == [
        {"model": "pareto_nbd", "fit_id": fit_ids["reporting", "pareto_nbd"], "converged": 1},
        {"model": "bg_nbd", "fit_id": fit_ids["reporting", "bg_nbd"], "converged": 1},
        {"model": "mbg_nbd", "fit_id": fit_ids["reporting", "mbg_nbd"], "converged": 0},
    ]  # no score exists before the freeze (T6, T7)
    assert not _not_frozen(synthetic_cfg)


# T2.16: the freeze row is written once and never changes


def test_t2_16_update_of_freeze_row_aborts(frozen_long) -> None:
    with closing(db.open_main(frozen_long)) as conn:
        before = conn.execute("SELECT * FROM freeze").fetchall()
        with pytest.raises(sqlite3.IntegrityError, match="cannot be changed"):
            conn.execute("UPDATE freeze SET selected_model = 'pareto_nbd'")
        assert conn.execute("SELECT * FROM freeze").fetchall() == before


def test_t2_16_delete_of_freeze_row_aborts(frozen_long) -> None:
    with closing(db.open_main(frozen_long)) as conn:
        with pytest.raises(sqlite3.IntegrityError, match="cannot be deleted"):
            conn.execute("DELETE FROM freeze")
        assert conn.execute("SELECT count(*) FROM freeze").fetchone() == (1,)


def test_t2_16_second_freeze_row_aborts(frozen_long) -> None:
    before = _freeze_row(frozen_long)
    with pytest.raises(IntegrityFailure, match="written once"):
        selection.select_and_freeze(frozen_long)
    with (
        closing(db.open_main(frozen_long)) as conn,
        pytest.raises(sqlite3.IntegrityError, match="one freeze row"),
    ):
        conn.execute("INSERT INTO freeze SELECT * FROM freeze")
    assert _freeze_row(frozen_long) == before
    assert _freeze_runs(frozen_long) == [("S2.3b", "succeeded")]  # the refusal opens no run


# T2.16 with H-23 and T11: the short tier's choice at the reporting origin


@pytest.mark.parametrize(
    ("scores", "winner"),
    [
        ({"bg_nbd": (0.5, 0.8), "pareto_nbd": (0.6, 0.7)}, "bg_nbd"),
        ({"bg_nbd": (0.5, 0.8), "pareto_nbd": (0.5 + 5e-10, 0.7)}, "pareto_nbd"),
    ],
    ids=["lowest-mae", "mae-tie-lower-rmse"],
)
def test_t2_16_short_tier_choice_follows_the_frozen_rule(
    synthetic_cfg, fake_git, scores: dict, winner: str
) -> None:
    fit_ids = _frozen_short(synthetic_cfg, {"mbg_nbd": 0, "bg_nbd": 1, "pareto_nbd": 1})
    choice = _report(synthetic_cfg, fit_ids, scores)  # mbg_nbd did not converge: no score needed

    winner_fit = fit_ids["reporting", winner]
    assert (choice.selected.model, choice.selected.fit_id) == (winner, winner_fit)
    row = _row(synthetic_cfg, "SELECT * FROM freeze_choice")
    expected = (winner, winner_fit, choice.selected.metric_id, choice.run_id)
    assert (
        row["selected_model"],
        row["selected_fit_id"],
        row["metric_id"],
        row["run_id"],
    ) == expected
    assert _freeze_row(synthetic_cfg)["selected_model"] is None  # the freeze row never changes


@pytest.mark.parametrize(
    ("scores", "winner"),
    [
        ({"mbg_nbd": (0.5, 0.8), "bg_nbd": (0.5, 0.8), "pareto_nbd": (0.5, 0.8)}, "pareto_nbd"),
        ({"mbg_nbd": (0.5, 0.8), "bg_nbd": (0.5, 0.8), "pareto_nbd": (0.6, 0.8)}, "bg_nbd"),
    ],
    ids=["three-way", "bg-before-mbg"],
)
def test_t2_16_short_tier_choice_full_tie_follows_d2_9_order(
    synthetic_cfg, fake_git, scores: dict, winner: str
) -> None:
    fit_ids = _frozen_short(synthetic_cfg)
    assert _report(synthetic_cfg, fit_ids, scores).selected.model == winner
    assert _row(synthetic_cfg, "SELECT * FROM freeze_choice")["selected_model"] == winner


# T2.17: reporting-origin scores wait for the freeze


def _reporting_metric(cfg, fit_ids: dict[tuple[str, str], int]) -> None:
    with closing(db.open_main(cfg)) as conn:
        run_id = conn.execute("SELECT run_id FROM run ORDER BY rowid DESC LIMIT 1").fetchone()[0]
        conn.execute(
            METRIC_SQL, ("reporting", "bg_nbd", fit_ids["reporting", "bg_nbd"], 0.5, 0.8, run_id)
        )


def _reporting_metrics(cfg) -> int:
    row = _row(cfg, "SELECT count(*) AS n FROM validation_metric WHERE split_id = 'reporting'")
    return row["n"]


def test_t2_17_reporting_metric_before_freeze_aborts_for_long_tier(synthetic_cfg, fake_git) -> None:
    fit_ids = _long(synthetic_cfg)
    with pytest.raises(sqlite3.IntegrityError, match="T2.17"):
        _reporting_metric(synthetic_cfg, fit_ids)
    assert _reporting_metrics(synthetic_cfg) == 0


def test_t2_17_reporting_metric_after_freeze_inserts(synthetic_cfg, fake_git) -> None:
    fit_ids = _long(synthetic_cfg)
    selection.select_and_freeze(synthetic_cfg)
    _reporting_metric(synthetic_cfg, fit_ids)
    assert _reporting_metrics(synthetic_cfg) == 1


# T2.11: a fit with no converged start is excluded from selection (D2.12)


def test_t2_11_fit_without_converged_start_is_excluded_from_selection(
    synthetic_cfg, fake_git
) -> None:
    _stage1(synthetic_cfg, "long")
    fit_ids = _research(
        synthetic_cfg, ("selection",), {"mbg_nbd": 1, "bg_nbd": 1, "pareto_nbd": None}
    )
    _validate(synthetic_cfg, fit_ids, {"mbg_nbd": (0.6, 0.9), "bg_nbd": (0.5, 0.8)})
    assert selection.select_and_freeze(synthetic_cfg).selected.model == "bg_nbd"
    # The fit is listed in the evidence as not converged, with no score.
    excluded = {"model": "pareto_nbd", "fit_id": fit_ids["selection", "pareto_nbd"], "converged": 0}
    assert _freeze_row(synthetic_cfg)["evidence"]["candidates"][0] == excluded


# Refusals of S2.3b: nothing is frozen on incomplete or out-of-date evidence


@pytest.mark.parametrize("tier", ["too_short", "none", None])
def test_s2_3b_no_freeze_for_a_tier_that_is_not_validated(
    synthetic_cfg, fake_git, tier: str | None
) -> None:
    _stage1(synthetic_cfg, tier)
    with pytest.raises(IntegrityFailure, match="not validated"):
        selection.select_and_freeze(synthetic_cfg)
    assert _not_frozen(synthetic_cfg)
    assert _freeze_runs(synthetic_cfg) == []


@pytest.mark.parametrize(
    ("case", "match"),
    [
        ("no_metrics", "no selection-origin scores"),
        ("failed_run", "did not succeed"),
        ("older_fits", "older research run"),
        ("missing_score", "no selection-origin score for mbg_nbd"),
    ],
)
def test_s2_3b_long_tier_needs_selection_metrics_of_the_newest_fits(
    synthetic_cfg, fake_git, case: str, match: str
) -> None:
    _stage1(synthetic_cfg, "long")
    fit_ids = _research(synthetic_cfg, ("selection",), ALL_CONVERGED)
    if case == "failed_run":
        _validate(synthetic_cfg, fit_ids, SCORES, fail=True)
    elif case == "older_fits":
        _validate(synthetic_cfg, fit_ids, SCORES)
        _research(synthetic_cfg, ("selection",), ALL_CONVERGED)
    elif case == "missing_score":
        _validate(synthetic_cfg, fit_ids, {"bg_nbd": (0.5, 0.9), "pareto_nbd": (0.7, 0.9)})
    with pytest.raises(IntegrityFailure, match=match):
        selection.select_and_freeze(synthetic_cfg)
    assert _not_frozen(synthetic_cfg)


@pytest.mark.parametrize(
    ("fail", "match"),
    [(False, "older than the newest Stage 1 run"), (True, "newest Stage 1 run did not succeed")],
    ids=["stage1-rerun", "stage1-failed"],
)
def test_s2_3b_refuses_fits_older_than_the_newest_stage1_run(
    synthetic_cfg, fake_git, fail: bool, match: str
) -> None:
    _long(synthetic_cfg)
    _stage1(synthetic_cfg, "long", fail=fail)
    with pytest.raises(IntegrityFailure, match=match):
        selection.select_and_freeze(synthetic_cfg)
    assert _not_frozen(synthetic_cfg)


@pytest.mark.parametrize(
    ("step", "match"),
    [
        ("fit", "newest research fit run did not succeed"),
        ("validate", "newest selection-origin validation run did not succeed"),
    ],
    ids=["fit", "validate"],
)
def test_s2_3b_reads_the_newest_fit_and_validation_runs(
    synthetic_cfg, fake_git, step: str, match: str
) -> None:
    _long(synthetic_cfg)
    # A newer run of the step fails before it writes a row; the older rows stay (T5).
    increment = "S2.2" if step == "fit" else "S2.3a"
    with pytest.raises(RuntimeError, match="planted"), _run(synthetic_cfg, step, increment):
        raise RuntimeError("planted failure")
    with pytest.raises(IntegrityFailure, match=match):
        selection.select_and_freeze(synthetic_cfg)
    assert _not_frozen(synthetic_cfg)


def test_s2_3b_refuses_a_split_built_by_a_failed_stage1_run(synthetic_cfg, fake_git) -> None:
    # A Stage 1 run builds the splits and then fails; a newer one succeeds and keeps them.
    with pytest.raises(RuntimeError, match="planted"), _run(synthetic_cfg, "run", "S1.9") as run:
        _splits(run, "long")
        raise RuntimeError("planted Stage 1 failure")
    _stage1(synthetic_cfg, "long")
    fit_ids = _research(synthetic_cfg, ("selection", "reporting"), ALL_CONVERGED)
    _validate(synthetic_cfg, fit_ids, SCORES)
    with pytest.raises(IntegrityFailure, match="selection split"):
        selection.select_and_freeze(synthetic_cfg)
    assert _not_frozen(synthetic_cfg)


@pytest.mark.parametrize("tier", ["long", "short"])
def test_s2_3b_refuses_fits_without_the_current_gate_pass(
    synthetic_cfg, fake_git, monkeypatch, tier: str
) -> None:
    if tier == "long":
        _long(synthetic_cfg)
    else:
        _stage1(synthetic_cfg, "short")
        _research(synthetic_cfg, ("reporting",), ALL_CONVERGED)
    # The gate passed again after the fits, as it must after a change to a gate file.
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id="e" * 32))
    with pytest.raises(IntegrityFailure, match="current gate pass"):
        selection.select_and_freeze(synthetic_cfg)
    assert _not_frozen(synthetic_cfg)


def test_s2_3b_refuses_without_a_gate_pass(synthetic_cfg, fake_git, monkeypatch) -> None:
    _long(synthetic_cfg)

    def refuse(**kwargs):
        raise GateRefused("no pass recorded")

    monkeypatch.setattr(gate, "require_gate", refuse)
    with pytest.raises(GateRefused, match="no pass recorded"):
        selection.select_and_freeze(synthetic_cfg)
    monkeypatch.setattr(
        config, "load_dataset_config", lambda dataset, config_dir=None: synthetic_cfg
    )
    assert cli.main(["stage2", "freeze", "--dataset", synthetic_cfg.dataset_id], COMMANDS) == 3
    assert _not_frozen(synthetic_cfg)
    assert _freeze_runs(synthetic_cfg) == []  # the refusal opens no run


@pytest.mark.parametrize("tier", ["long", "short"])
def test_s2_3b_refuses_when_no_candidate_converged(synthetic_cfg, fake_git, tier: str) -> None:
    _stage1(synthetic_cfg, tier)
    split_id = "selection" if tier == "long" else "reporting"
    fit_ids = _research(synthetic_cfg, (split_id,), {"mbg_nbd": 0, "bg_nbd": 0, "pareto_nbd": None})
    if tier == "long":
        _validate(synthetic_cfg, fit_ids, {"mbg_nbd": (0.6, 0.9), "bg_nbd": (0.5, 0.8)})
    with pytest.raises(IntegrityFailure, match="no converged transaction model"):
        selection.select_and_freeze(synthetic_cfg)
    assert _not_frozen(synthetic_cfg)


@pytest.mark.parametrize("field", ["mae", "rmse"])
@pytest.mark.parametrize("value", [None, float("nan")], ids=["missing", "nan"])
def test_s2_3b_choose_needs_a_finite_mae_and_rmse(field: str, value: float | None) -> None:
    # bg_nbd has its metric row, but one of its two scores is missing or not a number.
    scores = {"mae": 0.5, "rmse": 0.8}
    candidates = [
        selection.Candidate("pareto_nbd", 1, True, metric_id=1, mae=0.5, rmse=0.8),
        selection.Candidate("bg_nbd", 2, True, metric_id=2, **(scores | {field: value})),
        selection.Candidate("mbg_nbd", 3, True, metric_id=3, mae=0.6, rmse=0.9),
    ]
    with pytest.raises(IntegrityFailure, match="no finite MAE and RMSE for bg_nbd"):
        selection.choose(candidates)


@pytest.mark.parametrize(
    ("case", "match"),
    [
        ("long_tier", "short-tier freeze row"),
        ("no_baselines", "both baselines"),
        ("other_commit", "commit of the freeze row"),
        ("missing_score", "no reporting-origin score for mbg_nbd"),
    ],
)
def test_s2_3b_choice_needs_its_short_tier_freeze_commit_and_scores(
    synthetic_cfg, fake_git, case: str, match: str
) -> None:
    scores = {"mbg_nbd": (0.6, 0.8), "bg_nbd": (0.5, 0.9), "pareto_nbd": (0.7, 0.9)}
    if case == "long_tier":
        fit_ids = _long(synthetic_cfg)
        selection.select_and_freeze(synthetic_cfg)
    else:
        fit_ids = _frozen_short(synthetic_cfg)
    if case == "other_commit":
        fake_git(commit=OTHER_COMMIT)
    if case == "missing_score":
        del scores["mbg_nbd"]
    with pytest.raises(IntegrityFailure, match=match):
        _report(synthetic_cfg, fit_ids, scores, baselines=case != "no_baselines")
    assert _row(synthetic_cfg, "SELECT * FROM freeze_choice") is None


# The command (decision 1 of S2.3b)


def test_s2_3b_freeze_command_prints_the_record(
    synthetic_cfg, fake_git, monkeypatch, capsys
) -> None:
    _long(synthetic_cfg)
    monkeypatch.setattr(
        config, "load_dataset_config", lambda dataset, config_dir=None: synthetic_cfg
    )
    arguments = ["stage2", "freeze", "--dataset", synthetic_cfg.dataset_id]

    assert cli.main(arguments, COMMANDS) == 0
    printed = capsys.readouterr().out
    assert "bg_nbd" in printed and "selection origin" in printed
    assert cli.main(arguments, COMMANDS) == 4
    assert "written once" in capsys.readouterr().err
