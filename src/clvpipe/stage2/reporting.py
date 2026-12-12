"""Reporting-origin scores after the dataset's freeze (S2.4b)."""

from __future__ import annotations

import json
import logging
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from clvpipe.core import db, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import baselines, gate, holdout, selection
from clvpipe.stage2.forecast import ForecastSplit
from clvpipe.stage2.validation import (
    monetary_fit,
    save_classification_metrics,
    save_error_metrics,
    save_forecasts,
    transaction_forecast,
    usable_parameters,
)

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

log = logging.getLogger(__name__)

PARAMETERS = {
    "pareto_nbd": ("r", "alpha", "s", "beta"),
    "bg_nbd": ("r", "alpha", "a", "b"),
    "mbg_nbd": ("r", "alpha", "a", "b"),
}
GAMMA_GAMMA_PARAMETERS = ("p", "q", "gamma")


@dataclass(frozen=True)
class ReportingResult:
    """The reporting run and its aggregate report files."""

    run_id: str
    report_json: Path
    report_markdown: Path


@dataclass(frozen=True)
class _Freeze:
    dataset_id: str
    tier: str
    selected_on: str
    selected_model: str | None
    selected_fit_id: int | None
    flagged_same_data: bool
    evidence: dict[str, object]
    git_commit: str
    run_id: str


@dataclass(frozen=True)
class _Fit:
    fit_id: int
    model: str
    converged: bool
    params: dict[str, float]


def _read_freeze(conn: sqlite3.Connection, cfg: DatasetConfig) -> _Freeze:
    dataset = conn.execute("SELECT dataset_id, tier FROM dataset").fetchone()
    if dataset is None or dataset[0] != cfg.dataset_id:
        raise IntegrityFailure("dataset", "the main file does not match the configured dataset")
    row = conn.execute(
        "SELECT dataset_id, tier, selected_on, selected_model, selected_fit_id,"
        " flagged_same_data, evidence, git_commit, run_id FROM freeze"
    ).fetchone()
    if row is None:
        raise IntegrityFailure("freeze", "reporting-origin scoring needs a freeze row")
    try:
        evidence = json.loads(row[6])
        fit_run_id = evidence["fit_run_id"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise IntegrityFailure("freeze", "the freeze evidence has no research fit run") from exc
    if not isinstance(fit_run_id, str):
        raise IntegrityFailure("freeze", "the freeze evidence has no research fit run")
    expected = {"long": ("selection", False), "short": ("reporting", True)}
    if row[1] != dataset[1] or row[1] not in expected or (row[2], bool(row[5])) != expected[row[1]]:
        raise IntegrityFailure("freeze", "the freeze row has an invalid tier or origin")
    run = conn.execute("SELECT status, step FROM run WHERE run_id = ?", (row[8],)).fetchone()
    if run != ("succeeded", "freeze"):
        raise IntegrityFailure("freeze", "the freeze run did not succeed")
    fit_run = conn.execute(
        "SELECT status, step FROM run WHERE run_id = ?", (fit_run_id,)
    ).fetchone()
    if fit_run != ("succeeded", "fit"):
        raise IntegrityFailure("research_fits", "the frozen research fit run did not succeed")
    return _Freeze(
        dataset_id=row[0],
        tier=row[1],
        selected_on=row[2],
        selected_model=row[3],
        selected_fit_id=row[4],
        flagged_same_data=bool(row[5]),
        evidence=evidence,
        git_commit=row[7],
        run_id=row[8],
    )


def _reporting_fits(conn: sqlite3.Connection, fit_run_id: str, gate_run_id: str) -> list[_Fit]:
    trigger = conn.execute(
        "SELECT share_x0, threshold, enabled FROM model_trigger"
        " WHERE run_id = ? AND model = 'mbg_nbd'",
        (fit_run_id,),
    ).fetchone()
    if trigger is None:
        raise IntegrityFailure("model_trigger", "the research fit run has no MBG/NBD decision")
    expected = set(selection.TRANSACTION_MODELS) - {"mbg_nbd"}
    if trigger[2]:
        expected.add("mbg_nbd")
    rows = conn.execute(
        "SELECT fit_id, model, converged, gate_run_id FROM model_fit"
        " WHERE run_id = ? AND split_id = 'reporting' AND label = 'research'"
        " AND method = 'map' AND model IN ('pareto_nbd', 'bg_nbd', 'mbg_nbd')"
        " ORDER BY model",
        (fit_run_id,),
    ).fetchall()
    if len(rows) != len(expected) or {row[1] for row in rows} != expected:
        raise IntegrityFailure("research_fits", "the reporting transaction fits are incomplete")
    if {row[3] for row in rows} != {gate_run_id}:
        raise IntegrityFailure("research_fits", "the reporting fits do not use the current gate")

    fits = []
    for fit_id, model, converged, _ in rows:
        params = dict(
            conn.execute(
                "SELECT param, estimate FROM model_param WHERE fit_id = ? ORDER BY param",
                (fit_id,),
            ).fetchall()
        )
        if converged and (
            set(params) != set(PARAMETERS[model]) or not np.isfinite(list(params.values())).all()
        ):
            raise IntegrityFailure("research_fits", f"the converged {model} fit is incomplete")
        fits.append(_Fit(int(fit_id), model, converged == 1, params))

    gamma_rows = conn.execute(
        "SELECT fit_id, converged FROM model_fit WHERE run_id = ?"
        " AND split_id = 'reporting' AND label = 'research' AND method = 'map'"
        " AND model = 'gamma_gamma'",
        (fit_run_id,),
    ).fetchall()
    if len(gamma_rows) != 1:
        raise IntegrityFailure("research_fits", "the reporting Gamma-Gamma fit is missing")
    gamma_params = dict(
        conn.execute(
            "SELECT param, estimate FROM model_param WHERE fit_id = ? ORDER BY param",
            (gamma_rows[0][0],),
        ).fetchall()
    )
    if gamma_rows[0][1] == 1 and set(gamma_params) != set(GAMMA_GAMMA_PARAMETERS):
        raise IntegrityFailure("research_fits", "the converged Gamma-Gamma fit is incomplete")
    independence = conn.execute(
        "SELECT n_customers, pearson_r, ci_low, ci_high, passed, reason"
        " FROM independence_check WHERE run_id = ? AND split_id = 'reporting'",
        (fit_run_id,),
    ).fetchone()
    if independence is None:
        raise IntegrityFailure("independence_check", "the reporting independence check is missing")
    gamma_gate_ids = {
        row[0]
        for row in conn.execute(
            "SELECT DISTINCT gate_run_id FROM model_fit WHERE run_id = ?"
            " AND split_id = 'reporting' AND label = 'research' AND model = 'gamma_gamma'",
            (fit_run_id,),
        )
    }
    if gamma_gate_ids != {gate_run_id}:
        raise IntegrityFailure("research_fits", "the reporting Gamma-Gamma fit uses another gate")
    return fits


def _reporting_inputs(
    conn: sqlite3.Connection, cfg: DatasetConfig
) -> tuple[ForecastSplit, pd.DataFrame, pd.DataFrame, int]:
    row = conn.execute(
        "SELECT calib_start, calib_end, holdout_end, n_customers_calib, n_new_in_holdout,"
        " skipped FROM split WHERE split_id = 'reporting'"
    ).fetchone()
    if row is None or row[5] == 1:
        raise IntegrityFailure("reporting_split", f"{cfg.dataset_id} has no reporting split")
    start, end, holdout_end, n_customers, n_new = row[:5]
    if any(value is None for value in (start, end, holdout_end, n_customers, n_new)):
        raise IntegrityFailure("reporting_split", "the reporting split statistics are incomplete")

    calibration = pd.read_sql_query(
        "SELECT customer_key, x, t_x, t_cal, m_x_amt FROM customer_calib"
        " WHERE split_id = 'reporting' ORDER BY customer_key",
        conn,
    )
    if calibration.empty or len(calibration) != n_customers:
        raise IntegrityFailure(
            "reporting_calibration", "reporting calibration count does not match"
        )
    actual = holdout.read_holdout_actual(cfg, "reporting")
    if not calibration["customer_key"].equals(actual["customer_key"]):
        raise IntegrityFailure(
            "reporting_actual", "reporting holdout actuals must match the calibration customers"
        )
    if len(actual) != n_customers:
        raise IntegrityFailure("reporting_actual", "reporting holdout count does not match")
    # The persistence and hiatus baselines are calculated from calibration occasions held in
    # the main file, not from the sealed reporting occasions.
    calibration_occasions = pd.read_sql_query(
        "SELECT o.customer_key, o.occasion_date FROM orders AS o"
        " JOIN customer_calib AS c ON c.customer_key = o.customer_key"
        " WHERE c.split_id = 'reporting' AND o.occasion_date <= ?"
        " ORDER BY o.customer_key, o.occasion_date",
        conn,
        params=(end,),
    )
    split = ForecastSplit("reporting", start, end, holdout_end, calibration)
    return split, actual, calibration_occasions, int(n_new)


def _require_converged_headline(frozen: _Freeze, scored: list[_Fit]) -> None:
    """Refuse a long-tier headline whose frozen model has no converged reporting fit.

    The headline is the frozen model's score at the reporting origin. A fit that did not
    converge is evidence only (D2.12), so it cannot carry the headline, and S2.5 refuses the
    same fit for the seasonality gap.

    Basis: 3.2.6; Stage 2 SPEC 4.6; D2.12; H-22.
    """
    frozen_fits = [fit for fit in scored if fit.model == frozen.selected_model]
    if not frozen_fits:
        raise IntegrityFailure(
            "reporting_metrics", "the frozen model has no reporting-origin score"
        )
    if not all(fit.converged for fit in frozen_fits):
        raise IntegrityFailure(
            "reporting_metrics",
            "the frozen model's reporting-origin fit did not converge (D2.12)",
        )


def _score_reporting(
    conn: sqlite3.Connection,
    run_id: str,
    fit_run_id: str,
    gate_run_id: str,
    cfg: DatasetConfig,
) -> tuple[_Freeze, list[_Fit], list[str], int]:
    frozen = _read_freeze(conn, cfg)
    fits = _reporting_fits(conn, fit_run_id, gate_run_id)
    gamma_id, gamma_converged = conn.execute(
        "SELECT fit_id, converged FROM model_fit WHERE run_id = ? AND split_id = 'reporting'"
        " AND label = 'research' AND method = 'map' AND model = 'gamma_gamma'",
        (fit_run_id,),
    ).fetchone()
    gamma_params = dict(
        conn.execute(
            "SELECT param, estimate FROM model_param WHERE fit_id = ? ORDER BY param", (gamma_id,)
        ).fetchall()
    )
    gamma, fallback = monetary_fit(gamma_id, bool(gamma_converged), gamma_params)
    if fallback is not None:
        log.warning("Gamma-Gamma spend forecasts unavailable: %s", fallback)
    split, actual, occasions, n_new = _reporting_inputs(conn, cfg)
    truth = actual["y"].to_numpy(dtype=float)
    if not np.isfinite(truth).all() or np.any(truth < 0):
        raise IntegrityFailure("reporting_actual", "reporting holdout counts are invalid")
    active_truth = truth >= 1
    scored: list[_Fit] = []
    skipped: list[str] = []
    for fit in fits:
        if set(fit.params) != set(PARAMETERS[fit.model]) or not usable_parameters(fit.params):
            if fit.converged:
                raise IntegrityFailure(
                    "research_fits", f"the converged {fit.model} fit has incomplete parameters"
                )
            skipped.append(fit.model)
            log.warning(
                "Reporting validation skipped %s: incomplete, non-finite or non-positive"
                " parameters",
                fit.model,
            )
            continue
        forecast = transaction_forecast(
            fit.model,
            fit.converged,
            fit.params,
            split,
            gamma[1] if gamma is not None else None,
        )
        if forecast is None:
            skipped.append(fit.model)
            log.warning(
                "Reporting validation skipped %s: the fit did not converge and its forecast is"
                " invalid",
                fit.model,
            )
            continue
        save_forecasts(conn, run_id, split, fit.fit_id, gamma, forecast)
        expected = forecast["expected_txn"].to_numpy(dtype=float)
        alive = forecast["p_alive"].to_numpy(dtype=float)
        save_error_metrics(
            conn,
            run_id,
            "reporting",
            fit.model,
            fit.fit_id,
            truth,
            expected,
            n_new,
        )
        save_classification_metrics(
            conn,
            run_id,
            "reporting",
            fit.model,
            fit.fit_id,
            active_truth,
            alive >= 0.5,
            n_new,
            threshold=0.5,
        )
        scored.append(fit)

    persistence = baselines.persistence(occasions, split)
    hiatus_months = baselines.hiatus_h(occasions, split)
    hiatus = baselines.hiatus_active(occasions, split, hiatus_months)
    save_error_metrics(
        conn,
        run_id,
        "reporting",
        "persistence",
        None,
        truth,
        persistence["expected_txn"].to_numpy(dtype=float),
        n_new,
    )
    save_classification_metrics(
        conn,
        run_id,
        "reporting",
        "hiatus",
        None,
        active_truth,
        hiatus["hiatus_active"].to_numpy(dtype=bool),
        n_new,
        hiatus_months=hiatus_months,
    )
    return frozen, scored, skipped, n_new


def _require_unrecorded_choice(conn: sqlite3.Connection, frozen: _Freeze) -> None:
    if frozen.tier == "short" and conn.execute("SELECT 1 FROM freeze_choice").fetchone():
        raise IntegrityFailure("freeze_choice", "the short-tier choice is already recorded (T11)")


def run_reporting_validation(
    cfg: DatasetConfig,
    *,
    seed: int = 0,
    config_dir: Path | None = None,
) -> ReportingResult:
    """Score the reporting holdout after the freeze and write aggregate Stage 2 reports.

    A short-tier run also records its choice after all candidate and baseline scores have been
    written. The sealed file is opened only through `stage2.holdout`, after a freeze exists.

    Basis: manuscript 3.2.5, 3.2.6; Stage 2 SPEC 4.6; D2.11; T2.17, T2.19 to T2.21; H-23.
    """
    gate_pass = gate.require_gate(config_dir=config_dir)
    with closing(db.open_main(cfg, readonly=True)) as source:
        frozen = _read_freeze(source, cfg)
        _require_unrecorded_choice(source, frozen)
        current_commit = registry.git_state().commit
        if frozen.git_commit != current_commit:
            raise IntegrityFailure(
                "freeze",
                "the reporting run must use the commit recorded in the freeze row"
                " (T11; S2.4b reporting commit decision)",
            )
        fit_run_id = str(frozen.evidence["fit_run_id"])
        _reporting_fits(source, fit_run_id, gate_pass.run_id)
    resolved_config = {
        "dataset": cfg.model_dump(mode="json"),
        "freeze_run_id": frozen.run_id,
        "fit_run_id": fit_run_id,
        "gate_run_id": gate_pass.run_id,
        "spearman_policy": "average ranks for ties (T2.20); null for a constant input",
    }
    with registry.run_context(
        cfg,
        stage=2,
        step="report",
        increment="S2.4b",
        resolved_config=resolved_config,
        seed=seed,
    ) as run:
        db.migrate(run.conn, [2])
        report_commit = run.conn.execute(
            "SELECT git_commit FROM run WHERE run_id = ?", (run.run_id,)
        ).fetchone()[0]
        if report_commit != frozen.git_commit:
            raise IntegrityFailure(
                "freeze",
                "the reporting run must use the commit recorded in the freeze row"
                " (T11; S2.4b reporting commit decision)",
            )
        with db.transaction(run.conn):
            _require_unrecorded_choice(run.conn, _read_freeze(run.conn, cfg))
            frozen, scored, skipped, n_new = _score_reporting(
                run.conn, run.run_id, fit_run_id, gate_pass.run_id, cfg
            )
            if frozen.tier == "long":
                _require_converged_headline(frozen, scored)
            if frozen.tier == "short":
                selection.record_choice(run.conn, run.run_id)
            from clvpipe.stage2 import report

            report_json, report_markdown = report.write_report(
                run.conn,
                cfg,
                run_id=run.run_id,
                fit_run_id=fit_run_id,
                gate_run_id=gate_pass.run_id,
                skipped_models=skipped,
                n_new_excluded=n_new,
            )
            # The reporting-origin scores, and on the short tier the choice, are written once:
            # they and the run's success commit together (T11).
            registry.mark_succeeded(run.conn, run.run_id)
        log.info(
            "%s: reporting-origin scores recorded for %d transaction models",
            cfg.dataset_id,
            len(scored),
        )
        return ReportingResult(run.run_id, report_json, report_markdown)
