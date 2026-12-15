"""S2.5 rules: the seasonality gap of a real Stage 1 file, after a real freeze.

Most tests build a small long-tier dataset with the real split builder from hand-made orders
(`helpers.frames.build_orders`) and freeze it with `selection.select_and_freeze` on made-up
research fits, as the S2.3b and S2.4a tests do; the gate pass the fits name stands in for the
current one. The refit tests run the planted-peak purchases of T2.23
(`synthetic.planted_peak`, 600 customers, January 2021 to December 2023) through the same
split builder; their P is November and December 2023, so the adversarial calibration is not
the reporting one and the frozen family is fitted again with PyMC-Marketing. Every value is
made up at test time; no test reads a real export or sets CLV_CUSTODIAN.

Basis: manuscript 3.2.5, 3.2.9; 3.3.1; Stage 2 SPEC 4.7; Rule S; T2.22; T5, T6, T8; decisions
1 to 9 of S2.5 (DECISIONS.md).
"""

from __future__ import annotations

import json
import re
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pandas as pd
import pytest
from helpers.frames import build_orders, key_of
from synthetic import planted_peak

from clvpipe.core import cli, config, db, paths, registry
from clvpipe.core.errors import DirtyTreeError, IntegrityFailure
from clvpipe.stage2 import gate, holdout, research, seasonality, selection
from clvpipe.stage2.commands import COMMANDS
from clvpipe.stage2.forecast import ForecastSplit, forecast_split
from clvpipe.stage2.likelihoods import fit_mle

GATE_RUN = "a" * 32
OTHER_GATE_RUN = "b" * 32
OTHER_COMMIT = "b" * 40
PARAMS = {
    "pareto_nbd": {"r": 0.8, "alpha": 6.0, "s": 0.7, "beta": 12.0},
    "bg_nbd": {"r": 0.8, "alpha": 6.0, "a": 0.9, "b": 3.1},
}
FIT_SQL = (
    "INSERT INTO model_fit (split_id, model, method, label, converged, loglik, n_customers,"
    " starts, gate_run_id, run_id) VALUES (?, ?, 'map', 'research', ?, -100.0, 10, '{}', ?, ?)"
)
HEX64 = re.compile(r"\b[0-9a-f]{64}\b")


@pytest.fixture(autouse=True)
def current_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the gate pass that the research fits name stand in for the current one (S2.3b)."""
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))


def _orders(peak: tuple[int, ...], years: tuple[int, ...] = (2020, 2021, 2022)) -> list:
    """Orders over whole years: monthly regulars, buyers every other month, and peak fans."""
    orders = []
    for year in years:
        for month in range(1, 13):
            for n in range(4):
                orders.append((f"regular{n}", f"{year}-{month:02d}-{10 + n:02d}T09:00:00", 1000))
            if month % 2 == (year % 2):
                orders += [(f"steady{n}", f"{year}-{month:02d}-05T10:00:00", 800) for n in range(3)]
            if month in peak:
                for n in range(6):
                    orders.append((f"fan{n}", f"{year}-{month:02d}-0{n + 1}T11:00:00", 700))
                    orders.append((f"fan{n}", f"{year}-{month:02d}-2{n + 1}T11:00:00", 700))
    return orders + [
        ("new2022", "2022-03-03T08:00:00", 500),
        ("new2022", "2022-04-04T08:00:00", 500),
    ]


def _build(cfg, peak: tuple[int, ...], last: str = "2022-12") -> None:
    years = tuple(range(2020, int(last[:4]) + 1))
    build_orders(cfg, _orders(peak, years), "2020-01", last)


def _research(
    cfg,
    *,
    converged: bool = True,
    model: str = "pareto_nbd",
    params: dict[str, float] | None = None,
) -> dict[str, int]:
    """Record S2.2 fits of one model and its S2.3a selection score, as the S2.3b tests do."""
    tier = _read(cfg, "SELECT tier FROM dataset")[0][0]
    fit_ids: dict[str, int] = {}
    with registry.run_context(
        cfg, stage=2, step="fit", increment="S2.2", resolved_config={}, seed=0
    ) as run:
        db.migrate(run.conn, [2])
        splits = ("selection", "reporting") if tier == "long" else ("reporting",)
        for split_id in splits:
            ok = converged or split_id != "reporting"
            values = (split_id, model, int(ok), GATE_RUN, run.run_id)
            fit_id = int(run.conn.execute(FIT_SQL, values).lastrowid)
            run.conn.executemany(
                "INSERT INTO model_param (fit_id, param, estimate, run_id) VALUES (?, ?, ?, ?)",
                [
                    (fit_id, name, value, run.run_id)
                    for name, value in (params or PARAMS[model]).items()
                ],
            )
            fit_ids[split_id] = fit_id
    if tier == "long":
        with registry.run_context(
            cfg, stage=2, step="validate", increment="S2.3a", resolved_config={}, seed=0
        ) as run:
            run.conn.execute(
                "INSERT INTO validation_metric (split_id, predictor, fit_id, mae, rmse, n_scored,"
                " n_new_excluded, run_id) VALUES ('selection', ?, ?, 0.5, 0.9, 10, 0, ?)",
                (model, fit_ids["selection"], run.run_id),
            )
    return fit_ids


def _frozen(cfg, peak: tuple[int, ...], **research: object) -> dict[str, int]:
    _build(cfg, peak)
    fit_ids = _research(cfg, **research)
    selection.select_and_freeze(cfg)
    return fit_ids


def _read(cfg, sql: str, *params: object) -> list[tuple]:
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        return conn.execute(sql, params).fetchall()


def _no_sealed_reads(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*args: object, **kwargs: object) -> None:
        raise AssertionError("the sealed file was opened")

    monkeypatch.setattr(holdout, "open_reporting", refuse)


# The rows of a run (SPEC 4.7; T8; T2.22)


def test_s2_5_reuses_the_reporting_fit_when_p_opens_the_holdout(synthetic_cfg, fake_git) -> None:
    cfg = synthetic_cfg
    fit_ids = _frozen(cfg, peak=(1, 2))
    (split,) = _read(
        cfg, "SELECT calib_ref, holdout_start FROM split WHERE split_id = 'adversarial'"
    )
    assert split == ("reporting", "2022-01-01")
    fits_before = _read(cfg, "SELECT count(*) FROM model_fit")[0][0]

    result = seasonality.run_seasonality_gap(cfg)

    assert result.reused_reporting_fit
    assert result.adversarial_fit_id == result.reporting_fit_id == fit_ids["reporting"]
    assert _read(cfg, "SELECT count(*) FROM model_fit")[0][0] == fits_before
    rows = _read(
        cfg,
        "SELECT split_id, month, fit_id, actual, expected, ratio, gap FROM seasonality_gap"
        " WHERE run_id = ? ORDER BY split_id, month",
        result.run_id,
    )
    assert [(row[0], row[1]) for row in rows] == [
        ("adversarial", "2022-01"),
        ("adversarial", "2022-02"),
        ("reporting", "all"),
    ]
    assert {row[2] for row in rows} == {fit_ids["reporting"]}
    reporting_ratio = rows[2][5]
    for _, _, _, actual, expected, ratio, gap in rows[:2]:
        assert ratio == pytest.approx(actual / expected)
        assert gap == pytest.approx(ratio - reporting_ratio)
    assert rows[2][6] is None
    assert sum(row[3] for row in rows[:2]) == int(
        holdout.read_holdout_actual(cfg, "adversarial")["y"].sum()
    )
    assert rows[2][3] == int(holdout.read_holdout_actual(cfg, "reporting")["y"].sum())
    (run,) = _read(cfg, "SELECT status, step, increment FROM run WHERE run_id = ?", result.run_id)
    assert run == ("succeeded", "seasonality", "S2.5")


def test_t2_22_stored_months_add_up_to_the_adversarial_holdout(synthetic_cfg, fake_git) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    result = seasonality.run_seasonality_gap(cfg)

    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        calibration = pd.read_sql_query(
            "SELECT customer_key, x, t_x, t_cal FROM customer_calib WHERE split_id = 'reporting'"
            " ORDER BY customer_key",
            conn,
        )
        window = conn.execute(
            "SELECT calib_start, calib_end, holdout_end FROM split WHERE split_id = 'adversarial'"
        ).fetchone()
        stored = conn.execute(
            "SELECT sum(expected) FROM seasonality_gap"
            " WHERE run_id = ? AND split_id = 'adversarial'",
            (result.run_id,),
        ).fetchone()[0]
    whole = forecast_split(
        {"model": "pareto_nbd", "params": PARAMS["pareto_nbd"]},
        ForecastSplit("adversarial", *window, calibration),
    )["expected_txn"].sum()

    assert stored == pytest.approx(whole, rel=1e-9)


def test_s2_5_a_rerun_adds_a_new_set_and_keeps_the_first(synthetic_cfg, fake_git) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    first = seasonality.run_seasonality_gap(cfg)
    before = _read(cfg, "SELECT * FROM seasonality_gap WHERE run_id = ?", first.run_id)

    second = seasonality.run_seasonality_gap(cfg)

    assert second.run_id != first.run_id
    assert _read(cfg, "SELECT * FROM seasonality_gap WHERE run_id = ?", first.run_id) == before
    assert _read(cfg, "SELECT count(DISTINCT run_id), count(*) FROM seasonality_gap") == [(2, 6)]


def test_s2_5_report_is_aggregate_only_and_recorded(synthetic_cfg, fake_git) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    result = seasonality.run_seasonality_gap(cfg)

    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    markdown = result.report_markdown.read_text(encoding="utf-8")
    assert [row["month"] for row in data["rows"]] == ["2022-01", "2022-02", "all"]
    assert data["peak_window"] == "01-02" and data["fits"]["reused_reporting_fit"] is True
    for text in (result.report_json.read_text(encoding="utf-8"), markdown):
        assert not HEX64.search(text)
        assert key_of("fan0") not in text and "fan0" not in text
    assert "| adversarial | 2022-01 |" in markdown
    kinds = _read(cfg, "SELECT kind FROM artifact WHERE run_id = ? ORDER BY kind", result.run_id)
    assert kinds == [("report_json",), ("report_md",)]


def test_s2_5_command_prints_the_rows(synthetic_cfg, fake_git, monkeypatch, capsys) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    monkeypatch.setattr(config, "load_dataset_config", lambda *args, **kwargs: cfg)
    args = SimpleNamespace(dataset=cfg.dataset_id, seed=None, config_dir=None, allow_dirty=False)

    assert COMMANDS["stage2", "seasonality"].run(args) == 0

    out = capsys.readouterr().out
    assert "2022-01" in out and "2022-02" in out and "all" in out
    assert not HEX64.search(out)


# Refusals: nothing is written and the sealed file is never opened


def _refused(cfg, monkeypatch: pytest.MonkeyPatch, message: str) -> None:
    _no_sealed_reads(monkeypatch)
    with pytest.raises(IntegrityFailure, match=message):
        seasonality.run_seasonality_gap(cfg)
    assert not _read(cfg, "SELECT 1 FROM run WHERE step = 'seasonality'")


def test_s2_5_refuses_without_a_freeze(synthetic_cfg, fake_git, monkeypatch) -> None:
    cfg = synthetic_cfg
    _build(cfg, peak=(1, 2))
    _research(cfg)

    _refused(cfg, monkeypatch, "needs the freeze row")


def test_s2_5_refuses_a_short_tier(synthetic_cfg, fake_git, monkeypatch) -> None:
    cfg = synthetic_cfg
    _build(cfg, peak=(1, 2), last="2021-12")  # L = 24: short tier, no adversarial split
    _research(cfg)
    selection.select_and_freeze(cfg)

    _refused(cfg, monkeypatch, "only a long-tier dataset")


def test_s2_5_refuses_a_skipped_adversarial_split(synthetic_cfg, fake_git, monkeypatch) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(12, 1))  # P = (Dec, Jan) crosses the end of the reporting holdout
    (skipped,) = _read(cfg, "SELECT skipped_reason FROM split WHERE split_id = 'adversarial'")
    assert skipped == ("peak_crosses_holdout_boundary",)

    _refused(cfg, monkeypatch, "is skipped")


def test_s2_5_refuses_holdout_months_that_are_not_p(synthetic_cfg, fake_git, monkeypatch) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    with closing(db.connect(paths.main_path(cfg), readonly=False)) as conn, conn:
        conn.execute("UPDATE split SET peak_window = '03-04' WHERE split_id = 'reporting'")

    _refused(cfg, monkeypatch, "are not the peak window P")


def test_s2_5_a_report_that_cannot_be_written_leaves_no_row(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("the reports folder cannot be written")

    monkeypatch.setattr(seasonality, "_write_report", fail)
    with pytest.raises(IntegrityFailure, match=r"could not be written \(OSError\)"):
        seasonality.run_seasonality_gap(cfg)

    assert _read(cfg, "SELECT status FROM run WHERE step = 'seasonality'") == [("failed",)]
    assert not _read(cfg, "SELECT 1 FROM seasonality_gap")


def test_s2_5_a_failed_second_report_file_leaves_no_file_and_no_path(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    """The JSON file is written, the Markdown file fails; neither stays, no path is quoted."""
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    home_path = r"C:\Users\someone\thesis-data\reports\report.md"

    def fail(*args: object, **kwargs: object) -> str:
        raise PermissionError(13, "Permission denied", home_path)

    monkeypatch.setattr(seasonality, "_markdown", fail)
    with pytest.raises(IntegrityFailure) as refused:
        seasonality.run_seasonality_gap(cfg)

    assert "PermissionError, errno 13" in refused.value.message
    assert "someone" not in str(refused.value) and "Users" not in str(refused.value)
    assert refused.value.__cause__ is None and refused.value.__suppress_context__
    assert not list(paths.reports_dir(cfg).glob(f"{seasonality.REPORT_PREFIX}*"))
    assert _read(cfg, "SELECT status FROM run WHERE step = 'seasonality'") == [("failed",)]
    assert not _read(
        cfg, "SELECT 1 FROM artifact JOIN run USING (run_id) WHERE run.step = 'seasonality'"
    )
    assert not _read(cfg, "SELECT 1 FROM seasonality_gap")


def test_s2_5_refuses_a_reporting_fit_that_did_not_converge(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2), converged=False)

    _refused(cfg, monkeypatch, "did not converge")


def test_s2_5_refuses_when_the_gate_ran_again_after_the_freeze(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    # A change to the model code after the freeze needs a new gate pass (T2.06), and the
    # frozen reporting fit does not name it.
    monkeypatch.setattr(
        gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=OTHER_GATE_RUN)
    )

    _refused(cfg, monkeypatch, "current gate")


def test_s2_5_refuses_after_a_failed_stage1_run(synthetic_cfg, fake_git, monkeypatch) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    with (
        pytest.raises(RuntimeError),
        registry.run_context(
            cfg, stage=1, step="run", increment="S1.9", resolved_config={}, seed=0
        ),
    ):
        raise RuntimeError("a Stage 1 run that fails")

    _refused(cfg, monkeypatch, "Stage 1 run")


# The freeze commit and a clean tree (decision 4 of S2.5; Andre's review of pull request 50)


def _seasonality_runs(cfg) -> list[tuple]:
    return _read(cfg, "SELECT status FROM run WHERE step = 'seasonality'")


def test_s2_5_refuses_uncommitted_changes_at_the_freeze_commit(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    fake_git(dirty=True)  # the freeze commit, with uncommitted changes
    _no_sealed_reads(monkeypatch)

    with pytest.raises(DirtyTreeError):
        seasonality.run_seasonality_gap(cfg)
    with pytest.raises(TypeError):
        seasonality.run_seasonality_gap(cfg, allow_dirty=True)  # the Python API has no option
    assert not _seasonality_runs(cfg)


def test_s2_5_refuses_a_clean_tree_on_another_commit(synthetic_cfg, fake_git, monkeypatch) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    fake_git(commit=OTHER_COMMIT)

    _refused(cfg, monkeypatch, "commit recorded in the freeze row")


def test_s2_5_checks_the_commit_of_its_run_row_before_any_sealed_read(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    """HEAD moves between the check and the run row: the run fails before the sealed file."""
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    ((frozen_commit,),) = _read(cfg, "SELECT git_commit FROM freeze")
    states = [
        registry.GitState(commit=frozen_commit, dirty=False),
        registry.GitState(commit=OTHER_COMMIT, dirty=False),
    ]
    monkeypatch.setattr(
        registry, "git_state", lambda: states.pop(0) if len(states) > 1 else states[0]
    )
    _no_sealed_reads(monkeypatch)

    with pytest.raises(IntegrityFailure, match="commit recorded in the freeze row"):
        seasonality.run_seasonality_gap(cfg)
    assert _seasonality_runs(cfg) == [("failed",)]
    assert _read(cfg, "SELECT COUNT(*) FROM seasonality_gap") == [(0,)]


@pytest.mark.parametrize(
    ("git", "code", "message"),
    [
        ({"dirty": True}, 2, "uncommitted changes"),
        ({"commit": OTHER_COMMIT}, 4, "commit recorded in the freeze row"),
    ],
    ids=["dirty_at_the_freeze_commit", "clean_on_another_commit"],
)
def test_s2_5_command_refuses_with_allow_dirty(
    synthetic_cfg, fake_git, monkeypatch, capsys, git, code, message
) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    fake_git(**git)
    monkeypatch.setattr(config, "load_dataset_config", lambda *args, **kwargs: cfg)
    _no_sealed_reads(monkeypatch)

    argv = ["stage2", "seasonality", "--dataset", cfg.dataset_id, "--allow-dirty"]
    assert cli.main(argv, COMMANDS) == code
    assert message in capsys.readouterr().err
    assert not _seasonality_runs(cfg)


def test_s2_5_allow_dirty_changes_nothing_on_a_clean_freeze_commit(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(1, 2))
    monkeypatch.setattr(config, "load_dataset_config", lambda *args, **kwargs: cfg)

    argv = ["stage2", "seasonality", "--dataset", cfg.dataset_id, "--allow-dirty"]
    assert cli.main(argv, COMMANDS) == 0
    assert _read(
        cfg,
        "SELECT run.git_commit = freeze.git_commit, run.git_dirty, run.allow_dirty"
        " FROM run, freeze WHERE run.step = 'seasonality'",
    ) == [(1, 0, 0)]


def test_s2_5_rows_wait_for_the_freeze_in_the_schema(synthetic_cfg, fake_git) -> None:
    """The table itself refuses a row before the freeze, whatever the code does (T6)."""
    cfg = synthetic_cfg
    _build(cfg, peak=(1, 2))
    fit_ids = _research(cfg)
    with (
        registry.run_context(
            cfg, stage=2, step="seasonality", increment="S2.5", resolved_config={}, seed=0
        ) as run,
        pytest.raises(sqlite3.IntegrityError, match="needs the freeze row"),
    ):
        run.conn.execute(
            "INSERT INTO seasonality_gap (split_id, month, fit_id, actual, expected, ratio, gap,"
            " run_id) VALUES ('reporting', 'all', ?, 1, 1.0, 1.0, NULL, ?)",
            (fit_ids["reporting"], run.run_id),
        )


# The refit of the frozen family on a sealed adversarial calibration (SPEC 4.7 step 1)


def _planted_peak_export(cfg) -> None:
    """Run the planted-peak purchases of T2.23 through the real split builder (H-28).

    600 customers keep the run short; P is November and December, so the adversarial
    calibration ends on 31 October 2023 and is not the reporting one.
    """
    occasions = planted_peak.build(5, population=planted_peak.Population(customers=600))
    orders = [
        (key, f"{day:%Y-%m-%d}T12:00:00", int(value))
        for key, day, value in occasions.itertuples(index=False, name=None)
    ]
    build_orders(cfg, orders, "2021-01", "2023-12")


def _reporting_mle(cfg, model: str) -> dict[str, float]:
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        calibration = pd.read_sql_query(
            "SELECT x, t_x, t_cal FROM customer_calib WHERE split_id = 'reporting'"
            " ORDER BY customer_key",
            conn,
        )
    fit = fit_mle(model, calibration, [PARAMS[model], {"r": 0.5, "alpha": 4.0, "a": 1.5, "b": 6.0}])
    assert fit["converged"]
    return fit["params"]


def test_s2_5_refits_the_frozen_family_on_the_sealed_calibration(synthetic_cfg, fake_git) -> None:
    cfg = synthetic_cfg
    _planted_peak_export(cfg)
    (split,) = _read(
        cfg,
        "SELECT calib_ref, calib_end, holdout_start, holdout_end FROM split"
        " WHERE split_id = 'adversarial'",
    )
    assert split == (None, "2023-10-31", "2023-11-01", "2023-12-31")
    # BG/NBD is frozen here because a PyMC-Marketing MAP fit of it takes seconds; the same
    # five-start path fits Pareto/NBD (S2.2), only more slowly.
    fit_ids = _research(cfg, model="bg_nbd", params=_reporting_mle(cfg, "bg_nbd"))
    selection.select_and_freeze(cfg)

    result = seasonality.run_seasonality_gap(cfg, seed=3)

    assert not result.reused_reporting_fit
    (fit,) = _read(
        cfg,
        "SELECT fit_id, split_id, model, method, label, converged, gate_run_id, artifact_id,"
        " n_customers FROM model_fit WHERE run_id = ?",
        result.run_id,
    )
    assert fit[0] == result.adversarial_fit_id
    assert fit[1:7] == ("adversarial", "bg_nbd", "map", "research", 1, GATE_RUN)
    assert fit[8] == len(holdout.read_adversarial_calib(cfg))
    (path,) = _read(cfg, "SELECT rel_path FROM artifact WHERE artifact_id = ?", fit[7])
    assert (paths.dataset_dir(cfg) / path[0]).is_file()
    params = dict(_read(cfg, "SELECT param, estimate FROM model_param WHERE fit_id = ?", fit[0]))
    assert set(params) == set(PARAMS["bg_nbd"])
    rows = _read(
        cfg,
        "SELECT split_id, month, fit_id, ratio FROM seasonality_gap WHERE run_id = ?"
        " ORDER BY split_id, month",
        result.run_id,
    )
    assert [row[:3] for row in rows] == [
        ("adversarial", "2023-11", result.adversarial_fit_id),
        ("adversarial", "2023-12", result.adversarial_fit_id),
        ("reporting", "all", fit_ids["reporting"]),
    ]
    assert sum(row.actual for row in result.rows if row.split_id == "adversarial") == int(
        holdout.read_holdout_actual(cfg, "adversarial")["y"].sum()
    )
    # T2.23 end to end: the planted peak shows in the stored rows of the run.
    for row in rows[:2]:
        assert row[3] > 1.3 and row[3] > rows[2][3]


def test_s2_5_a_rolled_back_refit_leaves_no_netcdf_file(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    """A converged refit is saved, then the report fails: its NetCDF file goes with its row."""
    cfg = synthetic_cfg
    _planted_peak_export(cfg)
    _research(cfg, model="bg_nbd", params=_reporting_mle(cfg, "bg_nbd"))
    selection.select_and_freeze(cfg)

    def fail(*args: object, **kwargs: object) -> None:
        raise OSError("the reports folder cannot be written")

    monkeypatch.setattr(seasonality, "_write_report", fail)
    with pytest.raises(IntegrityFailure, match="could not be written"):
        seasonality.run_seasonality_gap(cfg, seed=3)

    (run,) = _read(cfg, "SELECT run_id, status FROM run WHERE step = 'seasonality'")
    assert run[1] == "failed"
    assert not _read(cfg, "SELECT 1 FROM model_fit WHERE run_id = ?", run[0])
    assert not _read(cfg, "SELECT 1 FROM artifact WHERE run_id = ?", run[0])
    assert not list((paths.artifacts_dir(cfg) / "research").glob(f"{run[0]}_*"))


def test_s2_5_a_refit_that_does_not_converge_stops_before_any_row(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(6, 7))  # P = (Jun, Jul) inside the holdout: the calibration is refitted

    def not_converged(model, data, starts):
        """What `fit_research_map` returns when no start passes the convergence checks (D2.12)."""
        attempt = {"start": dict(starts[0]), "params": dict(starts[0]), "loglik": -50.0}
        return {
            "params": dict(PARAMS[model]),
            "loglik": -50.0,
            "converged": False,
            "n_customers": len(data),
            "starts": [{**attempt, "success": False}] * 5,
            "inference_data": None,
            "fallback": (
                "selected start did not pass the optimizer and MAP gradient convergence checks"
            ),
        }

    monkeypatch.setattr(research, "fit_research_map", not_converged)

    with pytest.raises(IntegrityFailure, match="did not converge"):
        seasonality.run_seasonality_gap(cfg)

    (run,) = _read(cfg, "SELECT run_id, status FROM run WHERE step = 'seasonality'")
    assert run[1] == "failed"
    assert _read(cfg, "SELECT split_id, converged FROM model_fit WHERE run_id = ?", run[0]) == [
        ("adversarial", 0)
    ]
    assert not _read(cfg, "SELECT 1 FROM seasonality_gap")


def test_s2_5_a_converged_refit_is_not_kept_when_a_later_check_fails(
    synthetic_cfg, fake_git, monkeypatch
) -> None:
    cfg = synthetic_cfg
    _frozen(cfg, peak=(6, 7))  # P = (Jun, Jul) inside the holdout: the calibration is refitted

    def converged(model, data, starts):
        """A converged `fit_research_map` result, without the NetCDF model (D2.12)."""
        attempt = {"start": dict(starts[0]), "params": dict(PARAMS[model]), "loglik": -50.0}
        return {
            "params": dict(PARAMS[model]),
            "loglik": -50.0,
            "converged": True,
            "n_customers": len(data),
            "starts": [{**attempt, "success": True}] * 5,
            "inference_data": None,
            "fallback": None,
        }

    def counts_disagree(*args: object, **kwargs: object) -> None:
        raise IntegrityFailure("adversarial_actual", "the monthly occasions do not add up")

    monkeypatch.setattr(research, "fit_research_map", converged)
    monkeypatch.setattr(seasonality, "_check_counts", counts_disagree)

    with pytest.raises(IntegrityFailure, match="do not add up"):
        seasonality.run_seasonality_gap(cfg)

    (run,) = _read(cfg, "SELECT run_id, status FROM run WHERE step = 'seasonality'")
    assert run[1] == "failed"
    assert not _read(cfg, "SELECT 1 FROM model_fit WHERE run_id = ?", run[0])
    assert not _read(cfg, "SELECT 1 FROM seasonality_gap")
