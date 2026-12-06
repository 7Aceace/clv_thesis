from __future__ import annotations

from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from helpers.gate import GateWorld, make_world

from clvpipe.core import db, paths, registry
from clvpipe.stage2 import likelihoods, research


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


def test_t2_08_independence_check_filters_and_reports_fisher_interval(world) -> None:
    data = _calibration()
    result = research.gamma_gamma_independence(data)

    assert result.n_customers == 4
    assert result.correlation == pytest.approx(np.corrcoef([1, 2, 1, 3], [20, 30, 40, 18])[0, 1])
    assert result.ci_low is not None
    assert result.ci_high is not None
    assert result.ci_low < result.correlation < result.ci_high

    gate_pass = world.run()
    with closing(db.connect(world.main_path, readonly=False)) as conn:
        research._record_independence(conn, gate_pass.run_id, "selection", data)
    assert world.query(
        "SELECT n_customers, correlation, ci_low, ci_high, threshold, status"
        " FROM independence_check WHERE run_id = ? AND split_id = 'selection'",
        gate_pass.run_id,
    )[0][:5] == pytest.approx((4, result.correlation, result.ci_low, result.ci_high, 0.3))


def test_t2_09_five_starts_are_deterministic_and_positive() -> None:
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


def test_t2_10_map_records_optimizer_status_and_keeps_highest_likelihood(monkeypatch) -> None:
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

    monkeypatch.setattr(research, "_build_model", lambda model, data: (None, ()))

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
    result = research.fit_research_map("bg_nbd", data, starts)

    assert result["params"] == starts[0]
    assert result["loglik"] == pytest.approx(scores[int(order[0])])
    assert result["starts"][0]["optimizer_success"] is False
    assert result["starts"][0]["status"] == 1


def test_t2_10_all_failed_starts_record_fallback(monkeypatch) -> None:
    data = _calibration()
    starts = [dict(research.DEFAULT_STARTS["bg_nbd"]) for _ in range(5)]
    monkeypatch.setattr(research, "_build_model", lambda model, data: (None, ()))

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


def test_t2_11_netcdf_and_fit_registry_point_to_each_other(world) -> None:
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
    assert len(artifact[2]) == 64
    assert artifact_path.is_file()
    with xr.open_datatree(artifact_path) as saved:
        assert saved["posterior"]["r"].values.reshape(-1)[0] == 1.0
    assert world.query("SELECT param, estimate FROM model_param WHERE fit_id = ?", fit_id) == [
        ("alpha", 8.0),
        ("r", 1.0),
    ]


def test_t2_11_run_records_every_enabled_model_and_window(world, make_cfg, monkeypatch) -> None:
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
        for index in range(6):
            x = max(0, index - 2)
            stage1.conn.execute(
                "INSERT INTO customer_calib (split_id, customer_key, x, t_x, t_cal, m_x_amt,"
                " v1_amt, recency_conv, frequency_conv, monetary_conv, run_id)"
                " VALUES ('selection', ?, ?, ?, 52.0, ?, 20.0, 5.0, ?, 15.0, ?)",
                (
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
            "fallback": None,
        }

    monkeypatch.setattr(research, "fit_research_map", fake_fit)
    result = research.run_research_fits(cfg, config_dir=world.config_dir, seed=10)

    assert result.gate_run_id == gate_pass.run_id
    assert len(result.fit_ids) == 4
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        assert conn.execute(
            "SELECT model, converged, gate_run_id FROM model_fit ORDER BY model"
        ).fetchall() == [
            ("bg_nbd", 1, gate_pass.run_id),
            ("gamma_gamma", 1, gate_pass.run_id),
            ("mbg_nbd", 1, gate_pass.run_id),
            ("pareto_nbd", 1, gate_pass.run_id),
        ]
        assert conn.execute(
            "SELECT share_x0, threshold, enabled FROM model_trigger WHERE run_id = ?",
            (result.run_id,),
        ).fetchone() == (0.5, 0.4, 1)
        assert conn.execute(
            "SELECT count(*) FROM independence_check WHERE run_id = ?",
            (result.run_id,),
        ).fetchone() == (1,)
        assert conn.execute(
            "SELECT count(*) FROM artifact WHERE run_id = ?",
            (result.run_id,),
        ).fetchone() == (4,)
        assert conn.execute(
            "SELECT status FROM run WHERE run_id = ?", (result.run_id,)
        ).fetchone() == ("succeeded",)
