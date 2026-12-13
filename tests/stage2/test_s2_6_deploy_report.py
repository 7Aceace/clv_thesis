"""S2.6 deployment report: aggregate figures of the newest deploy run, labelled unvalidated.

T2.24 to T2.26 cover deploy itself; the catalogue has no report test, so most tests here are
rule tests of the deploy-report decision.
"""

import json
import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pandas as pd
import pytest
from test_s2_4b_reporting import CUSTOMERS, GATE_RUN, MODELS, _prepare
from test_s2_6_deployment import _FakeModel

from clvpipe.core import cli, config, db, paths, sealed
from clvpipe.core.errors import DirtyTreeError, IntegrityFailure
from clvpipe.stage2 import clv, deploy, deploy_report, gate, holdout, research
from clvpipe.stage2.commands import COMMANDS

LABEL = "unvalidated deployment forecast"
HORIZONS = ("30_days", "90_days", "12_months")


def _deployed(cfg, monkeypatch, *, gamma_converged: bool = True) -> str:
    """Prepare a frozen long-tier synthetic dataset, deploy it once, return the run ID."""
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))
    _prepare(cfg, "long")
    with closing(db.open_main(cfg, readonly=True)) as conn:
        full = pd.read_sql_query(
            "SELECT customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv,"
            " frequency_conv, monetary_conv FROM customer_calib WHERE split_id = 'reporting'"
            " ORDER BY customer_key",
            conn,
        )
    monkeypatch.setattr(holdout, "read_customer_full", lambda dataset: full)
    monkeypatch.setattr(deploy, "_reporting_model", lambda *args: object())
    monkeypatch.setattr(clv, "verify_library", lambda *args, **kwargs: None)

    def fake_fit(model, data, starts):
        converged = gamma_converged or model != "gamma_gamma"
        return {
            "params": MODELS[model],
            "loglik": -10.0,
            "converged": converged,
            "n_customers": len(data),
            "starts": [],
            "fallback": None,
            "inference_data": {},
            "fitted_model": _FakeModel(),
        }

    monkeypatch.setattr(research, "fit_research_map", fake_fit)
    return deploy.deploy(cfg, monthly_rate=0.01).run_id


def _files(result) -> tuple[dict, str]:
    data = json.loads(result.report_json.read_text(encoding="utf-8"))
    return data, result.report_markdown.read_text(encoding="utf-8")


def _saved(cfg, run_id: str) -> pd.DataFrame:
    with closing(db.open_main(cfg, readonly=True)) as conn:
        return pd.read_sql_query(
            "SELECT horizon, customer_key, expected_txn, p_alive, expected_spend_amt, clv_amt"
            " FROM forecast WHERE run_id = ? AND split_id = 'full'"
            " AND label = 'deployment_unvalidated'",
            conn,
            params=(run_id,),
        )


def test_t2_26_report_has_the_three_horizons(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch)
    result = deploy_report.write_deploy_report(synthetic_cfg)
    assert [row.horizon for row in result.rows] == list(HORIZONS)
    data, _ = _files(result)
    assert [row["horizon"] for row in data["rows"]] == list(HORIZONS)
    assert all(row.n_customers == 10 for row in result.rows)


def test_s2_6_report_totals_match_the_saved_rows(synthetic_cfg, fake_git, monkeypatch):
    run_id = _deployed(synthetic_cfg, monkeypatch)
    result = deploy_report.write_deploy_report(synthetic_cfg)
    saved = _saved(synthetic_cfg, run_id)
    for row in result.rows:
        part = saved[saved["horizon"] == row.horizon]
        assert row.expected_txn_total == pytest.approx(part["expected_txn"].sum())
        assert row.expected_txn_mean == pytest.approx(part["expected_txn"].mean())
        assert row.p_alive_mean == pytest.approx(part["p_alive"].mean())
        assert row.n_with_spend == part["expected_spend_amt"].notna().sum()
    twelve = result.rows[-1]
    clv_values = saved.loc[saved["horizon"] == "12_months", "clv_amt"].dropna()
    assert twelve.n_with_clv == len(clv_values) == 5
    assert twelve.clv_total == pytest.approx(clv_values.sum())
    assert twelve.clv_mean == pytest.approx(clv_values.mean())
    assert all(row.clv_total is None for row in result.rows[:2])


def test_s2_6_report_labels_every_figure_unvalidated(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch)
    data, markdown = _files(deploy_report.write_deploy_report(synthetic_cfg))
    assert data["label"] == LABEL
    assert all(row["label"] == LABEL for row in data["rows"])
    first_line = markdown.splitlines()[0]
    assert "Unvalidated deployment forecast" in first_line
    table = [line for line in markdown.splitlines() if line.startswith("| ")][1:]
    assert len(table) == 3
    assert all(LABEL in line for line in table)


def test_s2_6_report_is_aggregate_only_and_recorded(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch)
    result = deploy_report.write_deploy_report(synthetic_cfg)
    for path in (result.report_json, result.report_markdown):
        text = path.read_text(encoding="utf-8")
        assert not any(key in text for key in CUSTOMERS)
        assert "customer_key" not in text
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        run = conn.execute(
            "SELECT stage, step, increment, status FROM run WHERE run_id = ?", (result.run_id,)
        ).fetchone()
        kinds = conn.execute(
            "SELECT kind, rel_path FROM artifact WHERE run_id = ? ORDER BY kind",
            (result.run_id,),
        ).fetchall()
    assert run == (2, "deploy_report", "S2.6", "succeeded")
    base = paths.dataset_dir(synthetic_cfg).resolve()
    assert kinds == [
        ("report_json", result.report_json.resolve().relative_to(base).as_posix()),
        ("report_md", result.report_markdown.resolve().relative_to(base).as_posix()),
    ]


def test_s2_6_report_shows_missing_clv_as_not_available(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch, gamma_converged=False)
    result = deploy_report.write_deploy_report(synthetic_cfg)
    twelve = result.rows[-1]
    assert twelve.n_with_clv == 0
    assert twelve.clv_total is None
    assert twelve.clv_mean is None
    data, markdown = _files(result)
    assert data["clv_unavailable_reason"] == "fit did not converge"
    assert data["rows"][-1]["clv_total"] is None
    assert "not available" in markdown
    assert "fit did not converge" in markdown
    table_row = next(line for line in markdown.splitlines() if line.startswith("| 12_months"))
    assert "| 0.00 |" not in table_row


def test_s2_6_report_excludes_the_reporting_calibration_rows(synthetic_cfg, fake_git, monkeypatch):
    run_id = _deployed(synthetic_cfg, monkeypatch)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        reporting_total = conn.execute(
            "SELECT count(*), total(clv_amt) FROM forecast WHERE run_id = ?"
            " AND split_id = 'reporting' AND horizon = '12_months'",
            (run_id,),
        ).fetchone()
    assert reporting_total[0] == 10
    assert reporting_total[1] > 0
    twelve = deploy_report.write_deploy_report(synthetic_cfg).rows[-1]
    full = _saved(synthetic_cfg, run_id)
    assert twelve.n_customers == 10
    assert twelve.clv_total == pytest.approx(
        full.loc[full["horizon"] == "12_months", "clv_amt"].sum()
    )


def test_s2_6_report_uses_the_newest_succeeded_deploy(synthetic_cfg, fake_git, monkeypatch):
    first = _deployed(synthetic_cfg, monkeypatch)
    second = deploy.deploy(synthetic_cfg, monthly_rate=0.01).run_id
    assert second != first
    result = deploy_report.write_deploy_report(synthetic_cfg)
    assert result.deploy_run_id == second
    assert all(row.n_customers == 10 for row in result.rows)
    saved = _saved(synthetic_cfg, second)
    assert result.rows[0].expected_txn_total == pytest.approx(
        saved.loc[saved["horizon"] == "30_days", "expected_txn"].sum()
    )


def test_s2_6_report_refuses_without_a_deploy(synthetic_cfg, fake_git, monkeypatch):
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))
    _prepare(synthetic_cfg, "long")
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        runs_before = conn.execute("SELECT count(*) FROM run").fetchone()[0]
    with pytest.raises(IntegrityFailure, match="stage2 deploy"):
        deploy_report.write_deploy_report(synthetic_cfg)
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        assert conn.execute("SELECT count(*) FROM run").fetchone()[0] == runs_before
        assert (
            conn.execute("SELECT count(*) FROM run WHERE step = 'deploy_report'").fetchone()[0] == 0
        )


def _frame(counts: dict[str, int]) -> pd.DataFrame:
    weeks = {"30_days": 30 / 7, "90_days": 90 / 7, "12_months": 12 * clv.MONTH_WEEKS}
    rows = [
        {
            "horizon": horizon,
            "horizon_weeks": weeks[horizon],
            "customer_key": CUSTOMERS[index],
            "expected_txn": 1.0,
            "p_alive": 0.5,
            "expected_spend_amt": None,
            "clv_amt": None,
        }
        for horizon, count in counts.items()
        for index in range(count)
    ]
    return pd.DataFrame(rows)


@pytest.mark.parametrize(
    "counts",
    [
        {"30_days": 3, "90_days": 3},
        {"30_days": 3, "90_days": 3, "12_months": 2},
        {},
    ],
)
def test_s2_6_report_refuses_incomplete_rows(counts):
    with pytest.raises(IntegrityFailure, match="forecast"):
        deploy_report.horizon_rows(_frame(counts))


def test_s2_6_report_refuses_a_duplicate_customer_row():
    forecast = _frame({"30_days": 3, "90_days": 3, "12_months": 3})
    forecast = pd.concat([forecast, forecast.iloc[[0]]], ignore_index=True)
    with pytest.raises(IntegrityFailure, match="two rows for one horizon"):
        deploy_report.horizon_rows(forecast)


def test_s2_6_report_refuses_a_horizon_with_two_lengths():
    forecast = _frame({"30_days": 3, "90_days": 3, "12_months": 3})
    forecast.loc[0, "horizon_weeks"] = 5.0
    with pytest.raises(IntegrityFailure, match="more than one length"):
        deploy_report.horizon_rows(forecast)


def _minimal_main(decoy_split: str, decoy_label: str) -> sqlite3.Connection:
    """An in-memory main file with one deploy run, its three fit-1 rows and one decoy row.

    The decoy belongs to the same run under fit 2, so a missing filter shows as a refusal
    (two fits) or as a fourth row.
    """
    conn = sqlite3.connect(":memory:")
    conn.executescript(
        "CREATE TABLE run (run_id TEXT, git_commit TEXT, dataset_id TEXT, stage INTEGER,"
        " step TEXT, status TEXT);"
        "CREATE TABLE forecast (run_id TEXT, split_id TEXT, label TEXT, fit_id INTEGER,"
        " horizon TEXT, horizon_weeks REAL, customer_key TEXT, expected_txn REAL,"
        " p_alive REAL, expected_spend_amt REAL, clv_amt REAL);"
        "CREATE TABLE model_fit (fit_id INTEGER, run_id TEXT, model TEXT);"
    )
    conn.execute("INSERT INTO run VALUES ('d1', 'abc', 'synthetic', 2, 'deploy', 'succeeded')")
    conn.execute("INSERT INTO model_fit VALUES (1, 'd1', 'bg_nbd')")
    rows = [
        ("d1", "full", "deployment_unvalidated", 1, horizon, 1.0, "c1", 1.0, 0.5, None, None)
        for horizon in HORIZONS
    ]
    rows.append(("d1", decoy_split, decoy_label, 2, "30_days", 1.0, "c2", 1.0, 0.5, None, None))
    conn.executemany("INSERT INTO forecast VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", rows)
    return conn


@pytest.mark.parametrize(
    ("decoy_split", "decoy_label"),
    [("reporting", "deployment_unvalidated"), ("full", "research")],
    ids=["split_filter", "label_filter"],
)
def test_s2_6_report_reads_only_full_split_deployment_rows(decoy_split, decoy_label, monkeypatch):
    monkeypatch.setattr(deploy_report, "_settings", lambda conn, cfg, run_id: {})
    with closing(_minimal_main(decoy_split, decoy_label)) as conn:
        source = deploy_report._read_deploy(conn, SimpleNamespace(dataset_id="synthetic"))
    assert source.run_id == "d1"
    assert set(source.forecast["customer_key"]) == {"c1"}
    assert len(source.forecast) == len(HORIZONS)


def test_s2_6_report_refuses_a_count_unlike_the_full_features(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch)
    monkeypatch.setattr(deploy_report, "_full_feature_count", lambda conn, run_id: 9)
    with pytest.raises(IntegrityFailure, match="customer_full_features"):
        deploy_report.write_deploy_report(synthetic_cfg)


def test_s2_6_report_refuses_a_changed_settings_file(synthetic_cfg, fake_git, monkeypatch):
    run_id = _deployed(synthetic_cfg, monkeypatch)
    settings = paths.artifacts_dir(synthetic_cfg) / "deployment" / f"{run_id}_settings.json"
    settings.write_text(settings.read_text(encoding="utf-8") + " ", encoding="utf-8")
    with pytest.raises(IntegrityFailure, match="settings"):
        deploy_report.write_deploy_report(synthetic_cfg)


def test_s2_6_report_never_opens_the_sealed_file(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch)

    def opened(*args, **kwargs):
        pytest.fail("opened the sealed file")

    monkeypatch.setattr(sealed, "open_sealed_reader", opened)
    monkeypatch.setattr(holdout, "open_reporting", opened)
    monkeypatch.setattr(holdout, "read_customer_full", opened)
    deploy_report.write_deploy_report(synthetic_cfg)


def test_s2_6_report_changes_no_forecast_row(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch)

    def snapshot():
        with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
            return (
                conn.execute("SELECT * FROM forecast ORDER BY rowid").fetchall(),
                conn.execute("SELECT * FROM model_fit ORDER BY fit_id").fetchall(),
            )

    before = snapshot()
    deploy_report.write_deploy_report(synthetic_cfg)
    assert snapshot() == before


def test_s2_6_report_failed_write_leaves_no_file(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch)

    def no_space(data):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(deploy_report, "_markdown", no_space)
    with pytest.raises(IntegrityFailure, match="could not be written"):
        deploy_report.write_deploy_report(synthetic_cfg)
    folder = paths.reports_dir(synthetic_cfg)
    assert not list(folder.glob(f"{deploy_report.REPORT_PREFIX}*"))
    with closing(db.open_main(synthetic_cfg, readonly=True)) as conn:
        assert conn.execute("SELECT status FROM run WHERE step = 'deploy_report'").fetchall() == [
            ("failed",)
        ]
        assert (
            conn.execute(
                "SELECT count(*) FROM artifact a JOIN run r ON r.run_id = a.run_id"
                " WHERE r.step = 'deploy_report'"
            ).fetchone()[0]
            == 0
        )


def test_s2_6_deploy_report_command_prints_no_figures(synthetic_cfg, tmp_path, monkeypatch, capsys):
    seen = {}
    row = deploy_report.HorizonRow(
        "12_months", 52.0, 10, 123.456, 12.3456, 0.789, 5, 45.678, 5, 9876.54, 1975.31
    )

    def load_config(dataset, config_dir):
        assert dataset == synthetic_cfg.dataset_id
        return synthetic_cfg

    def run_report(cfg, **kwargs):
        seen.update(cfg=cfg, **kwargs)
        return deploy_report.DeployReportResult(
            "b" * 32, "c" * 32, (row,), tmp_path / "r.json", tmp_path / "r.md"
        )

    monkeypatch.setattr(config, "load_dataset_config", load_config)
    monkeypatch.setattr(deploy_report, "write_deploy_report", run_report)
    arguments = ["stage2", "deploy-report", "--dataset", synthetic_cfg.dataset_id, "--seed", "3"]
    assert cli.main(arguments, COMMANDS) == 0
    assert seen == {"cfg": synthetic_cfg, "seed": 3}
    output = capsys.readouterr().out
    assert "b" * 32 in output
    assert "r.md" in output
    for figure in ("123", "12.3", "0.789", "45.6", "9876", "1975"):
        assert figure not in output


def test_s2_6_deploy_report_refuses_a_dirty_tree(synthetic_cfg, fake_git, monkeypatch):
    _deployed(synthetic_cfg, monkeypatch)
    fake_git(dirty=True)
    with pytest.raises(DirtyTreeError):
        deploy_report.write_deploy_report(synthetic_cfg)
    assert not list(paths.reports_dir(synthetic_cfg).glob(f"{deploy_report.REPORT_PREFIX}*"))
