"""S2.6 forecasts, rate policy and library CLV agreement."""

import json
from contextlib import closing
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest
import xarray as xr
from pymc_extras.prior import Prior
from test_s2_4b_reporting import GATE_RUN, MODELS, _mock_holdout, _prepare, _research, _stage1

from clvpipe.core import cli, config, db, paths
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import clv, deploy, fit, gate, holdout, reporting, research, selection
from clvpipe.stage2.commands import COMMANDS

GG = MODELS["gamma_gamma"]
PARAMS = {
    **{k: v for k, v in MODELS.items() if k != "gamma_gamma"},
    "mbg_nbd": {"r": 0.8, "alpha": 6.0, "a": 2.2, "b": 3.1},
}


@pytest.mark.parametrize("rate", [-1, float("inf"), float("nan")])
def test_invalid_rates(rate):
    with pytest.raises(ValueError):
        clv.monthly_rate(monthly_rate=rate)


def test_rate_must_be_explicit():
    with pytest.raises(ValueError):
        clv.monthly_rate()
    with pytest.raises(ValueError):
        clv.monthly_rate(annual_rate=0.1, monthly_rate=0.01)
    assert clv.monthly_rate(annual_rate=0.12) == pytest.approx((1.12 ** (1 / 12)) - 1)


def test_d28_rate_conversion():
    assert pytest.approx(0.07054919173536023) == deploy.D28_ANNUAL_RATE
    assert clv.monthly_rate(annual_rate=deploy.D28_ANNUAL_RATE) == pytest.approx(
        0.00569715, abs=1e-8
    )


@pytest.mark.parametrize("rate", [{"annual_rate": 0.12}, {"monthly_rate": 0.01}])
def test_t2_24_non_synthetic_rejects_other_rates(synthetic_cfg, monkeypatch, rate):
    cfg = synthetic_cfg.model_copy(update={"role": "benchmark"})
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: pytest.fail("checked gate early"))

    with pytest.raises(IntegrityFailure, match="D2.8"):
        deploy.deploy(cfg, **rate)


@pytest.mark.parametrize("rate_kind", ["annual_rate", "monthly_rate"])
def test_t2_24_non_synthetic_accepts_d28_before_gate(synthetic_cfg, monkeypatch, rate_kind):
    cfg = synthetic_cfg.model_copy(update={"role": "benchmark"})
    value = deploy.D28_ANNUAL_RATE
    if rate_kind == "monthly_rate":
        value = clv.monthly_rate(annual_rate=value)

    def reached_gate(**kwargs):
        raise RuntimeError("reached gate")

    monkeypatch.setattr(gate, "require_gate", reached_gate)
    with pytest.raises(RuntimeError, match="reached gate"):
        deploy.deploy(cfg, **{rate_kind: value})


@pytest.mark.parametrize("role", ["gate", "benchmark_cut"])
def test_t2_24_d28_does_not_make_ineligible_roles_deployable(synthetic_cfg, monkeypatch, role):
    cfg = synthetic_cfg.model_copy(update={"role": role})
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: pytest.fail("checked gate early"))
    with pytest.raises(IntegrityFailure, match="no eligible frozen model"):
        deploy.deploy(cfg, annual_rate=deploy.D28_ANNUAL_RATE)


@pytest.mark.parametrize("allow_dirty", [False, True])
def test_t2_24_deploy_command_passes_options(
    synthetic_cfg, tmp_path, monkeypatch, capsys, allow_dirty
):
    seen = {}

    def load_config(dataset, config_dir):
        assert dataset == synthetic_cfg.dataset_id
        assert config_dir == tmp_path
        return synthetic_cfg

    def run_deploy(cfg, **kwargs):
        seen.update(cfg=cfg, **kwargs)
        return SimpleNamespace(run_id="synthetic-run")

    monkeypatch.setattr(config, "load_dataset_config", load_config)
    monkeypatch.setattr(deploy, "deploy", run_deploy)
    arguments = [
        "stage2",
        "deploy",
        "--dataset",
        synthetic_cfg.dataset_id,
        "--seed",
        "42",
        "--config-dir",
        str(tmp_path),
    ]
    if allow_dirty:
        arguments.append("--allow-dirty")

    assert cli.main(arguments, COMMANDS) == 0
    assert seen == {
        "cfg": synthetic_cfg,
        "annual_rate": deploy.D28_ANNUAL_RATE,
        "seed": 42,
        "config_dir": tmp_path,
        "allow_dirty": allow_dirty,
    }
    output = capsys.readouterr().out
    assert "D2.8" in output
    assert "synthetic-run" in output


@pytest.mark.parametrize("family", list(PARAMS))
@pytest.mark.parametrize("rate", [0.0, 0.01])
def test_t2_25_clv_matches_actual_pymc_marketing(family, rate):
    data = pd.DataFrame(
        {
            "customer_key": ["a", "b", "c"],
            "x": [1, 3, 0],
            "t_x": [3.0, 10.0, 0.0],
            "t_cal": [20.0, 30.0, 15.0],
            "m_x_amt": [10.0, 20.0, 0.0],
        }
    )
    params = PARAMS[family]
    model = fit.build(family, data, {name: Prior("HalfFlat") for name in params})
    model.idata = xr.DataTree.from_dict(
        {"posterior": xr.Dataset({n: (("chain", "draw"), [[v]]) for n, v in params.items()})}
    )
    values = clv.clv({"model": family, "params": params}, GG, data, 12, rate)
    assert np.isnan(values[2])
    assert (values[:2] > 0).all()
    clv.verify_library(model, data, GG, values, months=12, d=rate)
    with pytest.raises(ValueError, match="disagrees"):
        clv.verify_library(model, data, GG, values * 1.01, months=12, d=rate)


class _FakeModel:
    def create_fit_data_group(self):
        return {}

    def set_idata_attrs(self, data):
        pass

    def save(self, path):
        with open(path, "wb") as file:
            file.write(b"synthetic model")


@pytest.mark.parametrize(
    ("bad_fit", "failure", "reason"),
    [
        ("reporting", "nonconverged", "fit did not converge"),
        ("reporting", "q", "q is not greater than 1"),
        ("full", "nonconverged", "fit did not converge"),
        ("full", "q", "q is not greater than 1"),
        ("full", "no_parameters", "no finite parameters"),
        ("full", "no_artifact", "fitted model unavailable"),
        ("both", "nonconverged", "fit did not converge"),
    ],
)
def test_deploy_falls_back_when_monetary_fit_is_unusable(
    synthetic_cfg, fake_git, monkeypatch, caplog, bad_fit, failure, reason
):
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))
    _stage1(synthetic_cfg, "long")
    with monkeypatch.context() as patch:
        if bad_fit == "reporting" and failure == "q":
            patch.setitem(MODELS, "gamma_gamma", {**GG, "q": 1.0})
        _research(
            synthetic_cfg,
            "long",
            nonconverged_gamma=bad_fit in ("reporting", "both") and failure == "nonconverged",
        )
    selection.select_and_freeze(synthetic_cfg)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        full = pd.read_sql_query(
            "SELECT customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv,"
            " frequency_conv, monetary_conv FROM customer_calib WHERE split_id = 'reporting'"
            " ORDER BY customer_key",
            conn,
        )
    monkeypatch.setattr(holdout, "read_customer_full", lambda cfg: full)
    monkeypatch.setattr(deploy, "_reporting_model", lambda *args: object())
    monkeypatch.setattr(clv, "verify_library", lambda *args, **kwargs: None)

    def fake_fit(model, data, starts):
        bad = model == "gamma_gamma" and bad_fit in ("full", "both")
        return {
            "params": (
                {}
                if bad and failure == "no_parameters"
                else {**MODELS[model], "q": 1.0}
                if bad and failure == "q"
                else MODELS[model]
            ),
            "loglik": None if bad and failure == "no_parameters" else -10.0,
            "converged": not (bad and failure in ("nonconverged", "no_parameters")),
            "n_customers": len(data),
            "starts": [],
            "fallback": None,
            "inference_data": None if bad and failure in ("no_artifact", "no_parameters") else {},
            "fitted_model": _FakeModel(),
        }

    monkeypatch.setattr(research, "fit_research_map", fake_fit)
    result = deploy.deploy(synthetic_cfg, monthly_rate=0.01)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        rows = conn.execute(
            "SELECT horizon, count(*), count(expected_txn), count(p_alive),"
            " count(expected_spend_amt), count(clv_amt), count(monetary_fit_id)"
            " FROM forecast WHERE fit_id = ? GROUP BY horizon ORDER BY horizon",
            (result.transaction_fit_id,),
        ).fetchall()
        assert [row[:4] for row in rows] == [
            ("12_months", 10, 10, 10),
            ("30_days", 10, 10, 10),
            ("90_days", 10, 10, 10),
        ]
        if bad_fit in ("full", "both"):
            assert all(row[4:] == (0, 0, 0) for row in rows)
        else:
            assert rows[0][4:] == (5, 5, 5)
        report_rows = conn.execute(
            "SELECT count(*), count(expected_txn), count(p_alive),"
            " count(expected_spend_amt), count(clv_amt), count(monetary_fit_id)"
            " FROM forecast WHERE run_id = ? AND split_id = 'reporting'"
            " AND horizon = '12_months'",
            (result.run_id,),
        ).fetchone()
        assert report_rows[:3] == (10, 10, 10)
        if bad_fit in ("reporting", "both"):
            assert report_rows[3:] == (0, 0, 0)
        else:
            assert report_rows[3:] == (5, 5, 5)
        metadata_path = conn.execute(
            "SELECT rel_path FROM artifact WHERE run_id = ? AND kind = 'report_json'",
            (result.run_id,),
        ).fetchone()[0]
    metadata = json.loads(
        (paths.dataset_dir(synthetic_cfg) / metadata_path).read_text(encoding="utf-8")
    )
    assert metadata["reporting_monetary_fallback"] == (
        reason if bad_fit in ("reporting", "both") else None
    )
    assert metadata["deployment_monetary_fallback"] == (
        reason if bad_fit in ("full", "both") else None
    )
    assert reason in caplog.text
    deploy.deploy(synthetic_cfg, monthly_rate=0.01)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        assert (
            conn.execute(
                "SELECT count(*) FROM forecast WHERE split_id = 'reporting'"
                " AND horizon = '12_months'",
            ).fetchone()[0]
            == 10
        )


@pytest.mark.parametrize(
    ("tier", "role"), [("long", "synthetic"), ("short", "synthetic"), ("long", "benchmark")]
)
def test_t2_24_t2_26_deploy_saves_frozen_forecasts_and_features(
    synthetic_cfg, fake_git, monkeypatch, tier, role
):
    synthetic_cfg = synthetic_cfg.model_copy(update={"role": role})
    rate = (
        {"annual_rate": deploy.D28_ANNUAL_RATE} if role == "benchmark" else {"monthly_rate": 0.01}
    )
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))
    _prepare(synthetic_cfg, tier)
    if tier == "short":
        _mock_holdout(monkeypatch)
        reporting.run_reporting_validation(synthetic_cfg)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        family = deploy._selected(conn, reporting._read_freeze(conn, synthetic_cfg))
        full = pd.read_sql_query(
            "SELECT customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv,"
            " frequency_conv, monetary_conv FROM customer_calib WHERE split_id = 'reporting'"
            " ORDER BY customer_key",
            conn,
        )
    monkeypatch.setattr(holdout, "read_customer_full", lambda cfg: full)
    monkeypatch.setattr(deploy, "_reporting_model", lambda *args: object())
    monkeypatch.setattr(clv, "verify_library", lambda *args, **kwargs: None)

    def fake_fit(model, data, starts):
        return {
            "params": MODELS[model],
            "loglik": -10.0,
            "converged": True,
            "n_customers": len(data),
            "starts": [],
            "fallback": None,
            "inference_data": {},
            "fitted_model": _FakeModel(),
        }

    monkeypatch.setattr(research, "fit_research_map", fake_fit)
    result = deploy.deploy(synthetic_cfg, **rate)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        assert conn.execute(
            "SELECT model, split_id, label FROM model_fit WHERE fit_id = ?",
            (result.transaction_fit_id,),
        ).fetchone() == (family, "full", "deployment_unvalidated")
        assert conn.execute(
            "SELECT horizon, count(*) FROM forecast WHERE fit_id = ? GROUP BY horizon",
            (result.transaction_fit_id,),
        ).fetchall() == [("12_months", 10), ("30_days", 10), ("90_days", 10)]
        assert conn.execute("SELECT count(*) FROM customer_full_features").fetchone()[0] == 10
        assert (
            conn.execute(
                "SELECT count(*) FROM forecast WHERE split_id = 'reporting'"
                " AND horizon = '12_months' AND clv_amt IS NOT NULL"
            ).fetchone()[0]
            == 5
        )
        assert (
            conn.execute(
                "SELECT count(*) FROM artifact WHERE run_id = ?", (result.run_id,)
            ).fetchone()[0]
            == 3
        )
        metadata_path = conn.execute(
            "SELECT rel_path FROM artifact WHERE run_id = ? AND kind = 'report_json'",
            (result.run_id,),
        ).fetchone()[0]
    metadata = json.loads(
        (paths.dataset_dir(synthetic_cfg) / metadata_path).read_text(encoding="utf-8")
    )
    assert metadata["rate_status"] == ("D2.8" if role == "benchmark" else "synthetic trial rate")
    assert metadata["monthly_discount_rate"] == pytest.approx(clv.monthly_rate(**rate))
    rerun = deploy.deploy(synthetic_cfg, **rate)
    assert rerun.transaction_fit_id != result.transaction_fit_id
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        fit_count_before = conn.execute(
            "SELECT count(*) FROM model_fit WHERE label = 'deployment_unvalidated'"
        ).fetchone()[0]
    monkeypatch.setattr(
        research,
        "fit_research_map",
        lambda *args, **kwargs: pytest.fail("refitted before checking the reporting CLV rate"),
    )
    monkeypatch.setattr(
        holdout,
        "read_customer_full",
        lambda cfg: pytest.fail("read the full window before checking the reporting CLV rate"),
    )
    with pytest.raises(IntegrityFailure, match="differs" if role == "synthetic" else "D2.8"):
        deploy.deploy(synthetic_cfg, monthly_rate=0.02)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        assert (
            conn.execute(
                "SELECT count(*) FROM model_fit WHERE label = 'deployment_unvalidated'"
            ).fetchone()[0]
            == fit_count_before
        )
    assert len(list((paths.artifacts_dir(synthetic_cfg) / "deployment").iterdir())) == 6


def test_t2_24_deployment_requires_freeze_before_full_read(synthetic_cfg, fake_git, monkeypatch):
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))
    monkeypatch.setattr(holdout, "read_customer_full", lambda cfg: pytest.fail("opened full"))
    _stage1(synthetic_cfg, "long")
    with closing(db.open_main(synthetic_cfg)) as conn:
        db.migrate(conn, [2])
    with pytest.raises(IntegrityFailure, match="freeze"):
        deploy.deploy(synthetic_cfg, monthly_rate=0.01)


def test_short_tier_requires_recorded_choice(synthetic_cfg, fake_git, monkeypatch):
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))
    _prepare(synthetic_cfg, "short")
    monkeypatch.setattr(holdout, "read_customer_full", lambda cfg: pytest.fail("opened full"))
    with pytest.raises(IntegrityFailure, match="chosen"):
        deploy.deploy(synthetic_cfg, monthly_rate=0.01)


@pytest.mark.parametrize("role,tier", [("synthetic", "too_short"), ("benchmark_cut", "none")])
def test_full_reader_uses_main_for_d1_6_exceptions(
    synthetic_cfg, fake_git, monkeypatch, role, tier
):
    cfg = synthetic_cfg.model_copy(update={"role": role})
    _stage1(cfg, "short")
    with closing(db.open_main(cfg)) as conn:
        conn.execute("UPDATE dataset SET tier = ?", (tier,))
        conn.execute(
            "INSERT INTO customer_full SELECT customer_key, x, t_x, t_cal, m_x_amt, v1_amt,"
            " recency_conv, frequency_conv, monetary_conv, run_id FROM customer_calib"
            " WHERE split_id = 'reporting'"
        )
    monkeypatch.setattr(holdout, "open_reporting", lambda cfg: pytest.fail("opened sealed"))
    assert len(holdout.read_customer_full(cfg)) == 10
