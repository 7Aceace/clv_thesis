"""Post-freeze full-window refit and twelve-month CLV (S2.6)."""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from pymc_marketing.clv import BetaGeoModel, ModifiedBetaGeoModel, ParetoNBDModel

from clvpipe.core import db, hashing, paths, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import clv, gate, holdout, reporting, research
from clvpipe.stage2.forecast import forecast_horizon
from clvpipe.stage2.validation import monetary_fit

_CLASSES = {
    "pareto_nbd": ParetoNBDModel,
    "bg_nbd": BetaGeoModel,
    "mbg_nbd": ModifiedBetaGeoModel,
}
_HORIZONS = {"30_days": 30 / 7, "90_days": 90 / 7, "12_months": 12 * clv.MONTH_WEEKS}
D28_ANNUAL_RATE = 100 / 93.410 - 1
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class DeploymentResult:
    run_id: str
    transaction_fit_id: int
    monetary_fit_id: int


@contextmanager
def _cleanup_on_failure(files: list[Path]) -> Iterator[None]:
    try:
        yield
    except BaseException:
        for path in files:
            path.unlink(missing_ok=True)
        raise


def _selected(conn: sqlite3.Connection, frozen: reporting._Freeze) -> str:
    """Return the chosen family for either tier.

    Basis: Stage 2 SPEC 4.5; T7, T11.
    """
    if frozen.tier == "long":
        model = frozen.selected_model
    else:
        row = conn.execute(
            "SELECT c.selected_model FROM freeze_choice c JOIN run r ON r.run_id = c.run_id"
            " WHERE c.dataset_id = ? AND r.status = 'succeeded' AND r.step = 'report'",
            (frozen.dataset_id,),
        ).fetchone()
        model = row[0] if row else None
    if model not in _CLASSES:
        raise IntegrityFailure("freeze_choice", "the frozen transaction family has not been chosen")
    return model


def _reporting_model(
    conn: sqlite3.Connection, cfg: DatasetConfig, fit_id: int, family: str, params: dict[str, float]
) -> object:
    """Load the selected reporting fit only from its registered, unchanged artifact.

    Basis: Stage 2 SPEC 4.3, 4.8; T2.24.
    """
    row = conn.execute(
        "SELECT a.rel_path, a.sha256 FROM model_fit f JOIN artifact a"
        " ON a.artifact_id = f.artifact_id WHERE f.fit_id = ? AND a.kind = 'model_file'"
        " AND a.run_id = f.run_id",
        (fit_id,),
    ).fetchone()
    if row is None:
        raise IntegrityFailure("model_fit", "the reporting model artifact is missing")
    base = paths.dataset_dir(cfg).resolve()
    path = (base / row[0]).resolve()
    if not path.is_relative_to(base) or not path.is_file() or hashing.sha256_file(path) != row[1]:
        raise IntegrityFailure("model_fit", "the reporting model artifact is missing or changed")
    model = _CLASSES[family].load(str(path))
    for name, value in params.items():
        if not np.allclose(np.asarray(model.idata["posterior"][name]), value, rtol=1e-12, atol=0):
            raise IntegrityFailure("model_fit", "the reporting model parameters disagree")
    return model


def _write_forecast(
    conn: sqlite3.Connection,
    run_id: str,
    fit_id: int,
    gamma_id: int,
    frame: pd.DataFrame,
    horizon: str,
    weeks: float,
    values: np.ndarray | None = None,
) -> None:
    """Write deployment rows or refuse a conflicting row for the same fit.

    Basis: Stage 2 SPEC 4.8; T2.24 to T2.26; T4, T5.
    """
    for index, row in enumerate(frame.itertuples(index=False)):
        spend = getattr(row, "expected_spend_amt", None)
        spend = None if spend is None or pd.isna(spend) else float(spend)
        value = None if values is None or np.isnan(values[index]) else float(values[index])
        record = (
            fit_id,
            gamma_id if spend is not None or value is not None else None,
            row.split_id,
            row.customer_key,
            row.label,
            horizon,
            weeks,
            float(row.expected_txn),
            float(row.p_alive),
            spend,
            value,
        )
        prior = conn.execute(
            "SELECT fit_id, monetary_fit_id, split_id, customer_key, label, horizon,"
            " horizon_weeks, expected_txn, p_alive, expected_spend_amt, clv_amt FROM forecast"
            " WHERE fit_id = ? AND customer_key = ? AND horizon = ?",
            (fit_id, row.customer_key, horizon),
        ).fetchone()
        if prior is not None:
            if prior != record:
                raise IntegrityFailure("forecast", "existing forecast differs")
            continue
        conn.execute(
            "INSERT INTO forecast (fit_id, monetary_fit_id, split_id, customer_key, label,"
            " horizon, horizon_weeks, expected_txn, p_alive, expected_spend_amt, clv_amt, run_id)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*record, run_id),
        )


def _require_reporting_clv_unchanged(
    conn: sqlite3.Connection,
    fit_id: int,
    data: pd.DataFrame,
    values: np.ndarray,
) -> None:
    """Refuse a rate change before the full-window refit if reporting CLV was stored.

    Basis: Stage 2 SPEC 4.8; T2.25; T5.
    """
    existing = conn.execute(
        "SELECT customer_key, clv_amt FROM forecast WHERE fit_id = ?"
        " AND split_id = 'reporting' AND horizon = '12_months' ORDER BY customer_key",
        (fit_id,),
    ).fetchall()
    if not existing:
        return

    expected = dict(zip(data["customer_key"], values, strict=True))
    if len(existing) != len(expected) or [row[0] for row in existing] != sorted(expected):
        raise IntegrityFailure("forecast", "existing reporting CLV rows are incomplete")
    for customer_key, actual in existing:
        value = expected[customer_key]
        if (actual is None) != (not np.isfinite(value)) or (
            actual is not None and float(actual) != float(value)
        ):
            raise IntegrityFailure(
                "forecast", "existing reporting CLV differs from the requested discount rate"
            )


def deploy(
    cfg: DatasetConfig,
    *,
    annual_rate: float | None = None,
    monthly_rate: float | None = None,
    seed: int = 0,
    config_dir: Path | None = None,
    allow_dirty: bool = False,
) -> DeploymentResult:
    """Refit the frozen family, using D2.8 for non-synthetic datasets.

    The caller supplies one annual or monthly rate; synthetic runs may use a trial rate.
    An unusable monetary fit suppresses its monetary forecasts, not transaction forecasts.

    Basis: Stage 2 SPEC 4.5, 4.8; D1.16; D2.8; SD-82; T2.24 to T2.26.
    """
    d = clv.monthly_rate(annual_rate=annual_rate, monthly_rate=monthly_rate)
    if cfg.role in ("gate", "benchmark_cut"):
        raise IntegrityFailure("deployment", "this dataset has no eligible frozen model")
    d28_monthly = clv.monthly_rate(annual_rate=D28_ANNUAL_RATE)
    if cfg.role != "synthetic" and d != d28_monthly:
        raise IntegrityFailure(
            "deployment_rate",
            "non-synthetic deployment requires the D2.8 discount rate",
        )
    gate_pass = gate.require_gate(config_dir=config_dir)
    with closing(db.open_main(cfg, readonly=True)) as conn:
        frozen = reporting._read_freeze(conn, cfg)
        family = _selected(conn, frozen)
        fit_run = str(frozen.evidence["fit_run_id"])
        if not gate.stage1_run_succeeded(conn, ("reporting",)):
            raise IntegrityFailure("stage1_run", "the reporting split builder did not succeed")
        fit_row = conn.execute("SELECT rowid FROM run WHERE run_id = ?", (fit_run,)).fetchone()
        stage1_row = conn.execute("SELECT max(rowid) FROM run WHERE stage = 1").fetchone()
        if fit_row is None or stage1_row[0] is None or stage1_row[0] > fit_row[0]:
            raise IntegrityFailure(
                "research_fits", "the frozen fit predates the latest Stage 1 run"
            )
        fits = reporting._reporting_fits(conn, fit_run, gate_pass.run_id)
        selected = next((fit for fit in fits if fit.model == family and fit.converged), None)
        if selected is None:
            raise IntegrityFailure("model_fit", "the frozen family has no converged reporting fit")
        row = conn.execute(
            "SELECT fit_id, converged FROM model_fit WHERE run_id = ? AND split_id = 'reporting'"
            " AND model = 'gamma_gamma' AND label = 'research' AND method = 'map'"
            " ORDER BY fit_id",
            (fit_run,),
        ).fetchone()
        if row is None:
            raise IntegrityFailure("model_fit", "the reporting Gamma-Gamma fit is missing")
        gamma_params = dict(
            conn.execute("SELECT param, estimate FROM model_param WHERE fit_id = ?", (row[0],))
        )
        gamma, reporting_fallback = monetary_fit(row[0], bool(row[1]), gamma_params)
        report_data = pd.read_sql_query(
            "SELECT customer_key, x, t_x, t_cal, m_x_amt FROM customer_calib"
            " WHERE split_id = 'reporting' ORDER BY customer_key",
            conn,
        )
        report_model = _reporting_model(conn, cfg, selected.fit_id, family, selected.params)
    report_fit = {"model": family, "params": selected.params}
    report_values = None
    if gamma is not None:
        report_values = clv.clv(report_fit, gamma_params, report_data, 12, d)
        clv.verify_library(report_model, report_data, gamma_params, report_values, months=12, d=d)
        with closing(db.open_main(cfg, readonly=True)) as conn:
            _require_reporting_clv_unchanged(conn, selected.fit_id, report_data, report_values)
    else:
        log.warning(
            "Reporting Gamma-Gamma unavailable: %s; reporting CLV omitted", reporting_fallback
        )
    full = holdout.read_customer_full(cfg)
    resolved = {
        "dataset": cfg.model_dump(mode="json"),
        "monthly_discount_rate": d,
        "annual_rate": annual_rate,
        "input_monthly_rate": monthly_rate,
        "freeze_run_id": frozen.run_id,
        "gate_run_id": gate_pass.run_id,
        "reporting_fit_id": selected.fit_id,
    }
    with registry.run_context(
        cfg,
        stage=2,
        step="deploy",
        increment="S2.6",
        resolved_config=resolved,
        seed=seed,
        allow_dirty=allow_dirty,
    ) as run:
        db.migrate(run.conn, [2])
        rng = np.random.default_rng(seed)
        tx = research.fit_research_map(family, full, research._starts_for(family, rng))
        gg = research.fit_research_map(
            "gamma_gamma", full, research._starts_for("gamma_gamma", rng)
        )
        if not tx["converged"] or tx["inference_data"] is None:
            raise IntegrityFailure("model_fit", "deployment transaction fit did not converge")
        usable, deployment_fallback = monetary_fit(0, bool(gg["converged"]), gg["params"])
        if usable is not None and gg["inference_data"] is None:
            usable, deployment_fallback = None, "fitted model unavailable"
        full_fit = {"model": family, "params": tx["params"]}
        values = None
        if usable is not None:
            values = clv.clv(full_fit, gg["params"], full, 12, d)
            tx["fitted_model"].idata = tx["inference_data"]
            clv.verify_library(tx["fitted_model"], full, gg["params"], values, months=12, d=d)
        else:
            log.warning(
                "Deployment Gamma-Gamma unavailable: %s; spend and CLV are null",
                deployment_fallback,
            )
        artifact_dir = paths.artifacts_dir(cfg) / "deployment"
        files = [
            artifact_dir / f"{run.run_id}_full_{family}.nc",
            artifact_dir / f"{run.run_id}_full_gamma_gamma.nc",
            artifact_dir / f"{run.run_id}_settings.json",
        ]
        with _cleanup_on_failure(files), db.transaction(run.conn):
            tx_id = research._save_fit(
                run.conn,
                cfg,
                run.run_id,
                gate_pass.run_id,
                "full",
                family,
                tx,
                label="deployment_unvalidated",
            )
            gg_id = research._save_fit(
                run.conn,
                cfg,
                run.run_id,
                gate_pass.run_id,
                "full",
                "gamma_gamma",
                gg,
                label="deployment_unvalidated",
            )
            run.conn.execute("DELETE FROM customer_full_features")
            run.conn.executemany(
                "INSERT INTO customer_full_features (customer_key, x, recency_conv,"
                " frequency_conv, monetary_conv, run_id) VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        r.customer_key,
                        int(r.x),
                        float(r.recency_conv),
                        int(r.frequency_conv),
                        float(r.monetary_conv),
                        run.run_id,
                    )
                    for r in full.itertuples(index=False)
                ],
            )
            for horizon, weeks in _HORIZONS.items():
                frame = forecast_horizon(
                    full_fit,
                    full,
                    weeks,
                    split_id="full",
                    gamma_fit=gg["params"] if usable is not None else None,
                )
                _write_forecast(
                    run.conn,
                    run.run_id,
                    tx_id,
                    gg_id,
                    frame,
                    horizon,
                    weeks,
                    values if horizon == "12_months" else None,
                )
            if gamma is not None:
                frame = forecast_horizon(
                    report_fit,
                    report_data,
                    _HORIZONS["12_months"],
                    split_id="reporting",
                    gamma_fit=gamma_params,
                )
                _write_forecast(
                    run.conn,
                    run.run_id,
                    selected.fit_id,
                    gamma[0],
                    frame,
                    "12_months",
                    _HORIZONS["12_months"],
                    report_values,
                )
            metadata = files[2]
            metadata.write_text(
                json.dumps(
                    {
                        "annual_rate": annual_rate,
                        "monthly_rate_input": monthly_rate,
                        "monthly_discount_rate": d,
                        "rate_status": ("D2.8" if d == d28_monthly else "synthetic trial rate"),
                        "margin": 1.0,
                        "reporting_fit_id": selected.fit_id,
                        "deployment_fit_id": tx_id,
                        "deployment_monetary_fit_id": gg_id,
                        "reporting_monetary_fallback": reporting_fallback,
                        "deployment_monetary_fallback": deployment_fallback,
                        "label": "unvalidated deployment forecast",
                    },
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
            registry.record_artifact(
                run.conn, run.run_id, metadata, "report_json", paths.dataset_dir(cfg)
            )
        return DeploymentResult(run.run_id, tx_id, gg_id)
