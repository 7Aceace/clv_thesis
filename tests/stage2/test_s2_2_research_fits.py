from __future__ import annotations

import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from helpers.gate import GateWorld, make_world

from clvpipe.core import db, hashing, paths, registry
from clvpipe.core.errors import GateRefused, IntegrityFailure
from clvpipe.stage2 import gate, likelihoods, research


@pytest.fixture
def world(tmp_path, monkeypatch, data_dirs) -> GateWorld:
    return make_world(tmp_path, monkeypatch)


def _calibration() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "x": [0, 1, 2, 1, 3],
            "t_x": [0.0, 2.0, 5.0, 3.0, 8.0],
            "t_cal": [12.0] * 5,
            "m_x_amt": [0.0, 20.0, 30.0, 40.0, 18.0],
        }
    )


def test_t2_07_mbgnbd_trigger_uses_strict_threshold_and_is_recorded(world) -> None:
    gate_pass = world.run()

    assert research.mbgnbd_enabled(0.400001) is True
    assert research.mbgnbd_enabled(0.40) is False
    with closing(db.connect(world.main_path, readonly=False)) as conn:
        assert research._insert_trigger(conn, world.cfg.dataset_id, gate_pass.run_id, 0.40) is False

    assert world.query(
        "SELECT model, share_x0, threshold, enabled FROM model_trigger WHERE run_id = ?",
        gate_pass.run_id,
    ) == [("mbg_nbd", 0.4, 0.4, 0)]


def test_t2_09_independence_check_filters_and_reports_fisher_interval(world) -> None:
    data = _calibration()
    result = research.gamma_gamma_independence(data)

    assert result.n_customers == 4
    assert result.correlation == pytest.approx(np.corrcoef([1, 2, 1, 3], [20, 30, 40, 18])[0, 1])
    assert result.ci_low is not None
    assert result.ci_high is not None
    assert result.ci_low < result.correlation < result.ci_high

    gate_pass = world.run()
    expected_passed = {"pass": 1, "fail": 0, "undefined": None}[result.status]
    with closing(db.connect(world.main_path, readonly=False)) as conn:
        research._record_independence(conn, gate_pass.run_id, "selection", data)
    assert world.query(
        "SELECT n_customers, pearson_r, ci_low, ci_high, passed, reason"
        " FROM independence_check WHERE run_id = ? AND split_id = 'selection'",
        gate_pass.run_id,
    )[0] == (4, result.correlation, result.ci_low, result.ci_high, expected_passed, None)
    correlated = pd.DataFrame({"x": [1, 2, 3, 4, 5], "m_x_amt": [10, 20, 30, 40, 50]})
    with closing(db.connect(world.main_path, readonly=False)) as conn:
        research._record_independence(conn, gate_pass.run_id, "reporting", correlated)
    correlation, ci_low, ci_high, passed = world.query(
        "SELECT pearson_r, ci_low, ci_high, passed FROM independence_check"
        " WHERE run_id = ? AND split_id = 'reporting'",
        gate_pass.run_id,
    )[0]
    assert correlation == pytest.approx(1.0)
    assert ci_low is not None
    assert ci_high is not None
    assert passed == 0


def test_t2_09_three_customers_store_correlation_without_interval(world) -> None:
    data = pd.DataFrame({"x": [1, 2, 3], "m_x_amt": [10, 20, 30]})
    gate_pass = world.run()

    with closing(db.connect(world.main_path, readonly=False)) as conn:
        research._record_independence(conn, gate_pass.run_id, "selection", data)

    n_customers, correlation, ci_low, ci_high, passed, reason = world.query(
        "SELECT n_customers, pearson_r, ci_low, ci_high, passed, reason"
        " FROM independence_check WHERE run_id = ? AND split_id = 'selection'",
        gate_pass.run_id,
    )[0]
    assert n_customers == 3
    assert correlation == pytest.approx(1.0)
    assert (ci_low, ci_high, passed, reason) == (
        None,
        None,
        0,
        "95% Fisher interval requires at least four eligible customers",
    )


def test_t2_09_undefined_independence_result_has_reason_and_null_verdict(world) -> None:
    data = pd.DataFrame({"x": [1], "m_x_amt": [10]})
    gate_pass = world.run()

    with closing(db.connect(world.main_path, readonly=False)) as conn:
        research._record_independence(conn, gate_pass.run_id, "selection", data)

    assert world.query(
        "SELECT n_customers, pearson_r, passed, reason FROM independence_check"
        " WHERE run_id = ? AND split_id = 'selection'",
        gate_pass.run_id,
    ) == [(1, None, None, "fewer than two eligible customers")]


def test_five_starts_are_deterministic_and_positive() -> None:
    first = research._starts_for("mbg_nbd", np.random.default_rng(42))
    repeated = research._starts_for("mbg_nbd", np.random.default_rng(42))

    assert len(first) == 5
    assert first == repeated
    assert first[0] == research.DEFAULT_STARTS["mbg_nbd"]
    assert all(value > 0 for start in first for value in start.values())


class _Group(dict):
    pass


class _FakeDataTree(dict):
    pass


class _FakeSavedModel:
    idata: xr.DataTree

    def create_fit_data_group(self):
        return xr.Dataset()

    def set_idata_attrs(self, idata):
        return idata

    def save(self, path):
        self.idata.to_netcdf(path)


def test_t2_11_map_records_optimizer_status_and_keeps_highest_likelihood(monkeypatch) -> None:
    data = _calibration()
    candidates = [
        {"r": 0.4, "alpha": 15.0, "a": 0.7, "b": 4.0},
        {"r": 1.0, "alpha": 8.0, "a": 1.0, "b": 3.0},
        {"r": 1.5, "alpha": 5.0, "a": 1.5, "b": 4.0},
        {"r": 2.0, "alpha": 10.0, "a": 2.0, "b": 5.0},
        {"r": 0.8, "alpha": 6.0, "a": 0.8, "b": 2.5},
    ]
    scores = [
        likelihoods.ll_bgnbd(
            **candidate,
            x=data["x"].to_numpy(),
            t_x=data["t_x"].to_numpy(),
            t_cal=data["t_cal"].to_numpy(),
        )
        for candidate in candidates
    ]
    order = np.argsort(scores)[::-1]
    starts = [candidates[int(index)] for index in order]
    status_by_params = {tuple(start.values()): rank != 0 for rank, start in enumerate(starts)}

    monkeypatch.setattr(
        research, "_build_model", lambda model, data: (SimpleNamespace(model=None), ())
    )

    def find_map(*, initvals, **kwargs):
        params = dict(initvals)
        optimizer_success = status_by_params[tuple(params.values())]
        return _FakeDataTree(
            posterior=_Group(
                {
                    name: SimpleNamespace(values=np.asarray([[value]]))
                    for name, value in params.items()
                }
            ),
            optimizer_result=_Group(
                success=SimpleNamespace(values=np.asarray(optimizer_success)),
                status=SimpleNamespace(values=np.asarray(0 if optimizer_success else 1)),
                message=SimpleNamespace(
                    values=np.asarray("converged" if optimizer_success else "iteration limit")
                ),
            ),
        )

    monkeypatch.setattr(research.pm, "find_MAP", find_map)
    monkeypatch.setattr(research, "_max_log_gradient", lambda *args: 1.0)
    result = research.fit_research_map("bg_nbd", data, starts)

    assert result["params"] == starts[0]
    assert result["loglik"] == pytest.approx(scores[int(order[0])])
    assert result["starts"][0]["optimizer_success"] is False
    assert result["starts"][0]["status"] == 1
    assert [attempt["start"] for attempt in result["starts"]] == starts
    assert result["converged"] is False
    assert all(not attempt["success"] for attempt in result["starts"])


@pytest.mark.parametrize(
    ("model", "start"),
    [
        ("gamma_gamma", {"p": 0.978, "q": 8.3e181, "gamma": 9.4e181}),
        ("bg_nbd", dict(research.DEFAULT_STARTS["bg_nbd"])),
    ],
)
def test_t2_11_optimizer_failure_cannot_pass_zero_gradient(monkeypatch, model, start) -> None:
    data = _calibration()
    starts = [dict(start) for _ in range(5)]
    monkeypatch.setattr(
        research, "_build_model", lambda model, data: (SimpleNamespace(model=None), ())
    )

    def failed_fit(*, initvals, **kwargs):
        return _FakeDataTree(
            posterior=_Group(
                {
                    name: SimpleNamespace(values=np.asarray([[value]]))
                    for name, value in initvals.items()
                }
            ),
            optimizer_result=_Group(
                success=SimpleNamespace(values=np.asarray(False)),
                status=SimpleNamespace(values=np.asarray(2)),
                message=SimpleNamespace(values=np.asarray("ABNORMAL")),
            ),
        )

    monkeypatch.setattr(research.pm, "find_MAP", failed_fit)
    monkeypatch.setattr(research, "_loglik", lambda *args: 0.0)
    monkeypatch.setattr(research, "_max_log_gradient", lambda *args: 0.0)

    result = research.fit_research_map(model, data, starts)

    assert result["converged"] is False
    assert all(attempt["optimizer_success"] is False for attempt in result["starts"])
    assert all(attempt["success"] is False for attempt in result["starts"])
    assert result["fallback"] == (
        "selected start did not pass the optimizer and MAP gradient convergence checks"
    )


def test_t2_11_all_failed_starts_record_fallback(monkeypatch, world) -> None:
    data = _calibration()
    starts = [dict(research.DEFAULT_STARTS["bg_nbd"]) for _ in range(5)]
    monkeypatch.setattr(
        research, "_build_model", lambda model, data: (SimpleNamespace(model=None), ())
    )

    def invalid_fit(*, initvals, **kwargs):
        return _FakeDataTree(
            posterior=_Group(
                {name: SimpleNamespace(values=np.asarray([[np.nan]])) for name in initvals}
            ),
            optimizer_result=_Group(
                success=SimpleNamespace(values=np.asarray(False)),
                status=SimpleNamespace(values=np.asarray(2)),
                message=SimpleNamespace(values=np.asarray("non-finite objective")),
            ),
        )

    monkeypatch.setattr(research.pm, "find_MAP", invalid_fit)
    result = research.fit_research_map("bg_nbd", data, starts)

    assert result["params"] == {}
    assert result["loglik"] is None
    assert result["converged"] is False
    assert "all five optimizer starts failed" in result["fallback"]
    assert all(start["success"] is False for start in result["starts"])
    gate_pass = world.run()
    with closing(db.connect(world.main_path, readonly=False)) as conn:
        fit_id = research._save_fit(
            conn, world.cfg, gate_pass.run_id, gate_pass.run_id, "selection", "bg_nbd", result
        )
    converged, starts_json = world.query(
        "SELECT converged, starts FROM model_fit WHERE fit_id = ?", fit_id
    )[0]
    assert converged == 0
    assert json.loads(starts_json)["fallback"] == result["fallback"]


@pytest.mark.parametrize(
    ("best_score", "second_score", "second_gradient", "expected_index"),
    [
        (-100.0, -100.00005, 0.0, 1),
        (-100.0, -100.0002, 0.0, 0),
        (-100.0, -100.00005, 1.0, 0),
        (-1000000.0, -1000001.0, 0.0, 1),
        (0.0, -0.00000001, 0.0, 0),
    ],
)
def test_t2_11_near_tie_prefers_converged_start(
    monkeypatch, best_score, second_score, second_gradient, expected_index
) -> None:
    starts = [{**research.DEFAULT_STARTS["bg_nbd"], "r": float(index + 1)} for index in range(5)]
    scores = [best_score, second_score, best_score - 10, best_score - 20, best_score - 30]
    monkeypatch.setattr(
        research, "_build_model", lambda model, data: (SimpleNamespace(model=None), ())
    )

    def find_map(*, initvals, **kwargs):
        return _FakeDataTree(
            posterior=_Group(
                {
                    name: SimpleNamespace(values=np.asarray([[value]]))
                    for name, value in initvals.items()
                }
            ),
            optimizer_result=_Group(
                success=SimpleNamespace(values=np.asarray(True)),
                status=SimpleNamespace(values=np.asarray(0)),
                message=SimpleNamespace(values=np.asarray("done")),
            ),
        )

    monkeypatch.setattr(research.pm, "find_MAP", find_map)
    monkeypatch.setattr(
        research, "_loglik", lambda model, params, data: scores[int(params["r"]) - 1]
    )
    monkeypatch.setattr(
        research,
        "_max_log_gradient",
        lambda model, params, data: second_gradient if params["r"] == 2.0 else 1.0,
    )

    result = research.fit_research_map("bg_nbd", _calibration(), starts)
    assert result["params"] == starts[expected_index]
    assert result["loglik"] == scores[expected_index]
    assert result["converged"] is (expected_index == 1)


def _mbg_starts_with(
    monkeypatch, scores, gradients, optimizer_successes=(True,) * 5
) -> list[dict[str, float]]:
    """Patch MAP so start `r = i + 1` ends at its start with the given LL, gradient and success."""
    starts = [{**research.DEFAULT_STARTS["mbg_nbd"], "r": float(index + 1)} for index in range(5)]
    monkeypatch.setattr(
        research, "_build_model", lambda model, data: (SimpleNamespace(model=None), ())
    )

    def find_map(*, initvals, **kwargs):
        optimizer_success = optimizer_successes[int(initvals["r"]) - 1]
        return _FakeDataTree(
            posterior=_Group(
                {
                    name: SimpleNamespace(values=np.asarray([[value]]))
                    for name, value in initvals.items()
                }
            ),
            optimizer_result=_Group(
                success=SimpleNamespace(values=np.asarray(optimizer_success)),
                status=SimpleNamespace(values=np.asarray(0 if optimizer_success else 2)),
                message=SimpleNamespace(
                    values=np.asarray("done" if optimizer_success else "ABNORMAL")
                ),
            ),
        )

    monkeypatch.setattr(research.pm, "find_MAP", find_map)
    monkeypatch.setattr(
        research, "_loglik", lambda model, params, data: scores[int(params["r"]) - 1]
    )
    monkeypatch.setattr(
        research, "_max_log_gradient", lambda model, params, data: gradients[int(params["r"]) - 1]
    )
    return starts


@pytest.mark.parametrize(
    ("first_gradient", "first_optimizer_success", "first_blocks"),
    [
        (4e7, True, False),
        (math.inf, True, False),
        (research.MAP_DEGENERATE_GRADIENT, True, False),
        (1.0, True, True),  # not degenerate: still sets the window, as D2.12 requires
        (7.7e3, False, True),  # optimizer failure is not degenerate: still sets the window
        (math.inf, False, True),
    ],
)
def test_t2_11_degenerate_start_cannot_set_near_tie_window(
    monkeypatch, first_gradient, first_optimizer_success, first_blocks
) -> None:
    """Synthetic scores: start 1 converges, and only a degenerate start 0 lets it be selected."""
    scores = [4929.0, -1200.0, -1250.0, -1300.0, -1350.0]
    starts = _mbg_starts_with(
        monkeypatch,
        scores,
        [first_gradient, 1e-6, 1.0, 1.0, 1.0],
        [first_optimizer_success, True, True, True, True],
    )

    result = research.fit_research_map("mbg_nbd", _calibration(), starts)

    expected_index = 0 if first_blocks else 1
    assert result["params"] == starts[expected_index]
    assert result["loglik"] == scores[expected_index]
    assert result["converged"] is not first_blocks
    assert len(result["starts"]) == 5


def test_t2_11_issue_66_case_drops_degenerate_start_but_stays_non_converged(monkeypatch) -> None:
    """Ecie's figures from issue 66, patched in because not every machine gives the +4929 point.

    No other start passes the 1e-4 gradient check, so the fit stays non-converged (D2.12).
    """
    scores = [-1110.369996, 4929.235016, -1110.369903, -1110.369906, -1110.369973]
    starts = _mbg_starts_with(monkeypatch, scores, [6.76e-4, 4.25e7, 7.61e-3, 6.71e-3, 1.72e-3])

    result = research.fit_research_map("mbg_nbd", _calibration(), starts)

    assert result["params"] == starts[2]
    assert result["loglik"] == scores[2]
    assert result["converged"] is False
    assert result["starts"][1]["loglik"] == scores[1]
    assert result["starts"][1]["max_log_gradient"] == 4.25e7


def test_t2_11_all_degenerate_starts_keep_best_finite(monkeypatch) -> None:
    scores = [4929.0, 10.0, 5.0, 1.0, 0.5]
    starts = _mbg_starts_with(monkeypatch, scores, [4e7] * 5)

    result = research.fit_research_map("mbg_nbd", _calibration(), starts)

    assert result["params"] == starts[0]
    assert result["converged"] is False


def test_t2_10_netcdf_and_fit_registry_point_to_each_other(world) -> None:
    gate_pass = world.run()
    inference_data = xr.DataTree.from_dict(
        {
            "posterior": xr.Dataset(
                {
                    "r": (("chain", "draw"), np.asarray([[1.0]])),
                    "alpha": (("chain", "draw"), np.asarray([[8.0]])),
                }
            )
        }
    )
    result = {
        "params": {"r": 1.0, "alpha": 8.0},
        "loglik": -12.0,
        "converged": True,
        "n_customers": 5,
        "starts": [{"status": 0, "success": True, "message": "converged"}],
        "inference_data": inference_data,
        "fitted_model": _FakeSavedModel(),
        "fallback": None,
    }

    with closing(db.connect(world.main_path, readonly=False)) as conn:
        fit_id = research._save_fit(
            conn,
            world.cfg,
            gate_pass.run_id,
            gate_pass.run_id,
            "selection",
            "bg_nbd",
            result,
        )

    fit_row = world.query(
        "SELECT artifact_id, gate_run_id, converged, loglik, n_customers"
        " FROM model_fit WHERE fit_id = ?",
        fit_id,
    )[0]
    artifact = world.query(
        "SELECT rel_path, size_bytes, sha256 FROM artifact WHERE artifact_id = ?",
        fit_row[0],
    )[0]
    artifact_path = paths.dataset_dir(world.cfg) / Path(artifact[0])

    assert fit_row[1:] == (gate_pass.run_id, 1, -12.0, 5)
    assert artifact[1] > 0
    assert artifact[2] == hashing.sha256_file(artifact_path)
    assert artifact_path.is_file()
    with xr.open_datatree(artifact_path) as saved:
        assert saved["posterior"]["r"].values.reshape(-1)[0] == 1.0
    assert world.query("SELECT param, estimate FROM model_param WHERE fit_id = ?", fit_id) == [
        ("alpha", 8.0),
        ("r", 1.0),
    ]


def test_t2_07_run_records_trigger_before_fitting_research_windows(
    world, make_cfg, monkeypatch
) -> None:
    cfg = make_cfg("research_t2", "synthetic")
    with registry.run_context(
        cfg,
        stage=1,
        step="build",
        increment="S1.7",
        resolved_config=cfg.model_dump(mode="json"),
        seed=0,
    ) as stage1:
        stage1.conn.execute(
            "INSERT INTO split (split_id, tier, calib_start, calib_end, holdout_start,"
            " holdout_end, calib_months, holdout_months, skipped, n_customers_calib,"
            " n_new_in_holdout, share_x0, run_id)"
            " VALUES ('selection', 'long', '2020-01-01', '2020-12-31', '2021-01-01',"
            " '2021-12-31', 12, 12, 0, 6, 0, 0.5, ?)",
            (stage1.run_id,),
        )
        stage1.conn.execute(
            "INSERT INTO split (split_id, tier, calib_start, calib_end, holdout_start,"
            " holdout_end, calib_months, holdout_months, skipped, n_customers_calib,"
            " n_new_in_holdout, share_x0, run_id)"
            " VALUES ('reporting', 'long', '2020-01-01', '2021-12-31', '2022-01-01',"
            " '2022-12-31', 24, 12, 0, 6, 0, 0.1, ?)",
            (stage1.run_id,),
        )
        stage1.conn.execute(
            "INSERT INTO split (split_id, tier, calib_start, calib_end, holdout_start,"
            " holdout_end, calib_months, holdout_months, skipped, n_customers_calib,"
            " n_new_in_holdout, share_x0, run_id)"
            " VALUES ('adversarial', 'long', '2018-01-01', '2019-12-31', '2020-01-01',"
            " '2020-12-31', 24, 12, 0, 6, 0, 0.0, ?)",
            (stage1.run_id,),
        )
        for index in range(6):
            x = max(0, index - 2)
            for split_id in ("selection", "reporting"):
                stage1.conn.execute(
                    "INSERT INTO customer_calib (split_id, customer_key, x, t_x, t_cal, m_x_amt,"
                    " v1_amt, recency_conv, frequency_conv, monetary_conv, run_id)"
                    " VALUES (?, ?, ?, ?, 52.0, ?, 20.0, 5.0, ?, 15.0, ?)",
                    (
                        split_id,
                        f"{index + 1:064x}",
                        x,
                        0.0 if x == 0 else float(x * 2),
                        0.0 if x == 0 else float(x * 10),
                        x + 1,
                        stage1.run_id,
                    ),
                )

    world.run()
    gate_pass = world.require()
    monkeypatch.setattr(research.gate, "require_gate", lambda **kwargs: gate_pass)

    def fake_fit(model, data, starts):
        with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
            assert conn.execute("SELECT share_x0, enabled FROM model_trigger").fetchone() == (
                0.5,
                1,
            )
            config = cfg.model_dump(mode="json")
            config["mbg_nbd"] = {"share_x0": 0.5, "threshold": 0.4, "enabled": True}
            assert conn.execute(
                "SELECT config_sha256 FROM run WHERE stage = 2 AND step = 'fit'"
            ).fetchone() == (hashing.config_sha256(config),)
        names = research.PARAMETERS[model]
        params = dict.fromkeys(names, 1.0)
        return {
            "params": params,
            "loglik": -10.0,
            "converged": True,
            "n_customers": len(data),
            "starts": [{"status": 0, "success": True, "message": "converged"} for _ in starts],
            "inference_data": xr.DataTree.from_dict(
                {"posterior": xr.Dataset({"estimate": (("chain", "draw"), [[1.0]])})}
            ),
            "fitted_model": _FakeSavedModel(),
            "fallback": None,
        }

    monkeypatch.setattr(research, "fit_research_map", fake_fit)
    result = research.run_research_fits(cfg, config_dir=world.config_dir, seed=10)

    assert result.gate_run_id == gate_pass.run_id
    assert len(result.fit_ids) == 8
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        assert conn.execute(
            "SELECT split_id, model, converged, gate_run_id FROM model_fit ORDER BY split_id, model"
        ).fetchall() == [
            (split_id, model, 1, gate_pass.run_id)
            for split_id in ("reporting", "selection")
            for model in ("bg_nbd", "gamma_gamma", "mbg_nbd", "pareto_nbd")
        ]
        assert conn.execute(
            "SELECT share_x0, threshold, enabled FROM model_trigger WHERE run_id = ?",
            (result.run_id,),
        ).fetchone() == (0.5, 0.4, 1)
        assert conn.execute(
            "SELECT count(*) FROM independence_check WHERE run_id = ?",
            (result.run_id,),
        ).fetchone() == (2,)
        assert conn.execute(
            "SELECT count(*) FROM artifact WHERE run_id = ?",
            (result.run_id,),
        ).fetchone() == (8,)
        assert conn.execute(
            "SELECT status FROM run WHERE run_id = ?", (result.run_id,)
        ).fetchone() == ("succeeded",)


def test_t2_08_gamma_gamma_uses_only_repeat_customers_with_positive_spend() -> None:
    data = pd.DataFrame({"x": [0, 1, 2, 3], "m_x_amt": [10, 20, 0, 40]})
    eligible = research._gamma_frame(data)
    assert eligible["frequency"].tolist() == [1, 3]
    assert eligible["monetary_value"].tolist() == [20.0, 40.0]


def test_t2_08_zero_eligible_customers_are_not_misreported(world) -> None:
    data = pd.DataFrame({"x": [0, 1], "m_x_amt": [0.0, 0.0]})
    starts = research._starts_for("gamma_gamma", np.random.default_rng(42))
    result = research.fit_research_map("gamma_gamma", data, starts)
    assert result["n_customers"] == 0
    assert result["fallback"] == "no eligible customers for this model"
    gate_pass = world.run()
    with closing(db.connect(world.main_path, readonly=False)) as conn:
        fit_id = research._save_fit(
            conn,
            world.cfg,
            gate_pass.run_id,
            gate_pass.run_id,
            "selection",
            "gamma_gamma",
            result,
        )

    converged, loglik, n_customers, starts_json = world.query(
        "SELECT converged, loglik, n_customers, starts FROM model_fit WHERE fit_id = ?",
        fit_id,
    )[0]
    assert (converged, loglik, n_customers) == (0, None, 0)
    saved = json.loads(starts_json)
    assert saved["fallback"] == result["fallback"]
    assert len(saved["attempts"]) == 5


@pytest.mark.slow
@pytest.mark.parametrize("model", ["bg_nbd", "mbg_nbd", "gamma_gamma"])
def test_t2_10_real_model_fit_save_and_reload(model, world) -> None:
    rng = np.random.default_rng(42)
    x = rng.integers(0, 6, 120)
    data = pd.DataFrame(
        {
            "x": x,
            "t_x": np.where(x == 0, 0.0, rng.uniform(2.0, 40.0, len(x))),
            "t_cal": 52.0,
            "m_x_amt": np.where(x == 0, 0.0, rng.gamma(3.0, 15.0, len(x))),
        }
    )
    data.loc[1, "m_x_amt"] = 0.0
    result = research.fit_research_map(model, data, research._starts_for(model, rng))
    expected_count = len(research._gamma_frame(data)) if model == "gamma_gamma" else len(data)
    assert result["n_customers"] == expected_count
    assert result["loglik"] is not None
    assert len(result["starts"]) == 5
    assert all("status" in attempt and "message" in attempt for attempt in result["starts"])
    gate_pass = world.run()
    with closing(db.connect(world.main_path, readonly=False)) as conn:
        fit_id = research._save_fit(
            conn, world.cfg, gate_pass.run_id, gate_pass.run_id, "selection", model, result
        )
    artifact = world.query(
        "SELECT a.rel_path, a.sha256 FROM artifact a JOIN model_fit f"
        " ON f.artifact_id = a.artifact_id WHERE f.fit_id = ?",
        fit_id,
    )[0]
    assert world.query("SELECT n_customers FROM model_fit WHERE fit_id = ?", fit_id) == [
        (expected_count,)
    ]
    artifact_path = paths.dataset_dir(world.cfg) / Path(artifact[0])
    assert hashing.sha256_file(artifact_path) == artifact[1]
    loaded = type(result["fitted_model"]).load(str(artifact_path))
    for name, value in result["params"].items():
        posterior_name = "v" if name == "gamma" else name
        assert float(
            loaded.idata["posterior"][posterior_name].values.reshape(-1)[0]
        ) == pytest.approx(value)


def test_research_rejects_benchmark_cut_before_gate(monkeypatch, make_cfg) -> None:
    cfg = make_cfg(
        "orii_bench",
        "benchmark_cut",
        files=[{"path": "public/benchmark.txt", "sha256": "0" * 64}],
        benchmark_cut={"start": "2010-01-01", "end": "2010-12-31"},
        split=False,
        r5=False,
    )
    monkeypatch.setattr(research.gate, "require_gate", lambda **kwargs: pytest.fail("gate called"))
    with pytest.raises(GateRefused, match="benchmark-cut"):
        research.run_research_fits(cfg)


def test_stage1_check_refuses_a_failed_split_builder_even_after_new_success() -> None:
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE run (run_id TEXT, stage INTEGER, status TEXT)")
        conn.execute("CREATE TABLE split (split_id TEXT, run_id TEXT)")
        conn.execute("INSERT INTO run VALUES ('old', 1, 'failed'), ('new', 1, 'succeeded')")
        conn.execute("INSERT INTO split VALUES ('selection', 'old'), ('reporting', 'new')")
        assert not gate.stage1_run_succeeded(conn, ["selection", "reporting"])
        conn.execute("UPDATE split SET run_id = 'new' WHERE split_id = 'selection'")
        assert gate.stage1_run_succeeded(conn, ["selection", "reporting"])


def test_research_closes_its_read_connection_when_it_refuses(
    make_cfg, data_dirs, fake_git, monkeypatch
) -> None:
    """The read-only main connection is closed, not only ended as a transaction."""
    cfg = make_cfg("research_close", "synthetic")
    with (
        pytest.raises(RuntimeError),
        registry.run_context(
            cfg, stage=1, step="build", increment="S1.7", resolved_config={}, seed=0
        ),
    ):
        raise RuntimeError("the Stage 1 run fails")
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id="a" * 32))
    opened: list[sqlite3.Connection] = []
    original = db.open_main

    def track(*args, **kwargs):
        conn = original(*args, **kwargs)
        opened.append(conn)
        return conn

    monkeypatch.setattr(db, "open_main", track)
    with pytest.raises(IntegrityFailure):
        research.run_research_fits(cfg)
    assert len(opened) == 1
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        opened[0].execute("SELECT 1")
