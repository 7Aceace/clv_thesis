"""Selection-origin forecasts and validation metrics."""

from __future__ import annotations

import logging
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from clvpipe.core import db, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import baselines, gate, metrics
from clvpipe.stage2.forecast import ForecastSplit, InvalidForecast, forecast_split

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

log = logging.getLogger(__name__)

type TransactionFit = tuple[int, str, bool, dict[str, float]]
type MonetaryFit = tuple[int, dict[str, float]]


def monetary_fit(
    fit_id: int, converged: bool, params: dict[str, float]
) -> tuple[MonetaryFit | None, str | None]:
    """Select a usable Gamma-Gamma fit or explain the spend forecast fallback.

    Basis: Stage 2 SPEC 4.4; S2.3a Gamma-Gamma fallback.
    """
    if not params:
        return None, "no finite parameters"
    if not converged:
        return None, "fit did not converge"
    if (
        set(params) != {"p", "q", "gamma"}
        or not np.isfinite(list(params.values())).all()
        or any(value <= 0 for value in params.values())
    ):
        return None, "invalid parameters"
    if params["q"] <= 1:
        return None, "q is not greater than 1"
    return (fit_id, params), None


def save_forecasts(
    conn: sqlite3.Connection,
    run_id: str,
    split: ForecastSplit,
    fit_id: int,
    gamma: MonetaryFit | None,
    forecast: pd.DataFrame,
) -> None:
    """Persist forecasts, reusing existing rows only when their values agree.

    Basis: Stage 2 SPEC 4.4 and 9; T2.12.
    """
    horizon_weeks = (pd.Timestamp(split.holdout_end) - pd.Timestamp(split.calib_end)).days / 7
    for record in forecast.itertuples(index=False):
        spend = getattr(record, "expected_spend_amt", None)
        spend = None if spend is None or pd.isna(spend) else float(spend)
        values = (
            fit_id,
            gamma[0] if spend is not None and gamma is not None else None,
            split.split_id,
            record.customer_key,
            "validated_calibration",
            "holdout",
            horizon_weeks,
            float(record.expected_txn),
            float(record.p_alive),
            spend,
        )
        previous = conn.execute(
            "SELECT fit_id, monetary_fit_id, split_id, customer_key, label, horizon,"
            " horizon_weeks, expected_txn, p_alive, expected_spend_amt"
            " FROM forecast WHERE fit_id = ? AND customer_key = ? AND horizon = 'holdout'",
            (fit_id, record.customer_key),
        ).fetchone()
        if previous is not None:
            if previous != values:
                raise IntegrityFailure("forecast", "existing forecast disagrees with fit")
            continue
        conn.execute(
            "INSERT INTO forecast (fit_id, monetary_fit_id, split_id, customer_key,"
            " label, horizon, horizon_weeks, expected_txn, p_alive, expected_spend_amt,"
            " run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (*values, run_id),
        )


def _selection_inputs(
    conn: sqlite3.Connection,
) -> tuple[ForecastSplit, pd.DataFrame, pd.DataFrame, int]:
    row = conn.execute(
        "SELECT calib_start, calib_end, holdout_end, n_customers_calib, n_new_in_holdout"
        " FROM split WHERE split_id = 'selection' AND skipped = 0"
    ).fetchone()
    if row is None:
        raise IntegrityFailure(
            "selection_split",
            "no selection split; reporting-origin scoring requires the sealed reader",
        )
    start, end, holdout_end, n_customers, n_new = row
    if holdout_end is None or n_customers is None or n_new is None:
        raise IntegrityFailure("selection_split", "selection split statistics are incomplete")
    calibration = pd.read_sql_query(
        "SELECT customer_key, x, t_x, t_cal, m_x_amt FROM customer_calib"
        " WHERE split_id = 'selection' ORDER BY customer_key",
        conn,
    )
    actual = pd.read_sql_query(
        "SELECT customer_key, y FROM holdout_actual"
        " WHERE split_id = 'selection' ORDER BY customer_key",
        conn,
    )
    if len(calibration) != n_customers or calibration.empty:
        raise IntegrityFailure("selection_calibration", "calibration customer count does not match")
    if not calibration["customer_key"].equals(actual["customer_key"]):
        raise IntegrityFailure(
            "selection_actual", "holdout actuals must contain exactly the calibration customers"
        )
    occasions = pd.read_sql_query(
        "SELECT customer_key, occasion_date FROM orders WHERE occasion_date <= ?"
        " ORDER BY customer_key, occasion_date",
        conn,
        params=(end,),
    )
    return (
        ForecastSplit("selection", start, end, holdout_end, calibration),
        actual,
        occasions,
        n_new,
    )


def _research_fits(
    conn: sqlite3.Connection, fit_run_id: str
) -> tuple[list[TransactionFit], MonetaryFit | None, list[str], str | None]:
    run = conn.execute(
        "SELECT rowid, status FROM run WHERE run_id = ? AND stage = 2 AND step = 'fit'",
        (fit_run_id,),
    ).fetchone()
    if run is None or run[1] != "succeeded":
        raise IntegrityFailure("research_fits", "the research fit run must have succeeded")
    stage1 = conn.execute("SELECT max(rowid) FROM run WHERE stage = 1").fetchone()[0]
    if stage1 is None or stage1 > run[0]:
        raise IntegrityFailure("research_fits", "the research fit predates the latest Stage 1 run")
    if not gate.stage1_run_succeeded(conn, ("selection",)):
        raise IntegrityFailure("stage1_run", "the latest Stage 1 run or split builder failed")
    rows = conn.execute(
        "SELECT fit_id, model, converged FROM model_fit WHERE run_id = ? AND split_id = 'selection'"
        " AND label = 'research' AND method = 'map' ORDER BY model",
        (fit_run_id,),
    ).fetchall()
    trigger = conn.execute(
        "SELECT enabled FROM model_trigger WHERE run_id = ? AND model = 'mbg_nbd'",
        (fit_run_id,),
    ).fetchone()
    expected_models = {"pareto_nbd", "bg_nbd", "gamma_gamma"}
    if trigger is None:
        raise IntegrityFailure("research_fits", "the MBG/NBD trigger is missing")
    if trigger[0]:
        expected_models.add("mbg_nbd")
    if len(rows) != len(expected_models) or {row[1] for row in rows} != expected_models:
        raise IntegrityFailure("research_fits", "the selection research fits are incomplete")
    fits = []
    gamma = None
    skipped = []
    gamma_fallback = None
    for fit_id, model, converged in rows:
        params = dict(
            conn.execute(
                "SELECT param, estimate FROM model_param WHERE fit_id = ? ORDER BY param",
                (fit_id,),
            ).fetchall()
        )
        if model == "gamma_gamma":
            gamma, gamma_fallback = monetary_fit(fit_id, bool(converged), params)
        else:
            if not params:
                if converged:
                    raise IntegrityFailure("research_fits", f"{model} has no fit parameters")
                skipped.append(model)
                continue
            if not usable_parameters(params):
                if converged:
                    raise IntegrityFailure(
                        "research_fits",
                        f"the converged {model} fit has parameters that are not finite"
                        " and positive",
                    )
                skipped.append(model)
                continue
            fits.append((fit_id, model, bool(converged), params))
    if not fits:
        raise IntegrityFailure("research_fits", "no transaction fit has finite parameters")
    return fits, gamma, skipped, gamma_fallback


def usable_parameters(params: dict[str, float]) -> bool:
    """True when every parameter is finite and positive, as every model forecast needs.

    Basis: 3.1.4, 3.1.5 (shape and scale of the gamma and beta mixing distributions); D2.12.
    """
    values = np.asarray(list(params.values()), dtype=float)
    return bool(values.size) and bool(np.isfinite(values).all()) and bool(np.all(values > 0))


def transaction_forecast(
    model: str,
    converged: bool,
    params: dict[str, float],
    split: ForecastSplit,
    gamma_fit: dict[str, float] | None,
) -> pd.DataFrame | None:
    """Return a fit's forecast, or None when a fit that did not converge forecasts invalid values.

    A fit that did not converge is scored as evidence but never selected (D2.12, H-22), so an
    invalid forecast from it is skipped with a warning instead of stopping the run. The same
    failure from a converged fit still stops the run. Any other `ValueError`, such as one about
    the split's customer data or the Gamma-Gamma spend, does not depend on the fit and stops the
    run with its own message.

    Basis: Stage 2 SPEC 4.4; D2.12; H-22.
    """
    try:
        return forecast_split({"model": model, "params": params}, split, gamma_fit=gamma_fit)
    except InvalidForecast:
        if converged:
            raise
        return None


def score_selection(conn: sqlite3.Connection, run_id: str, fit_run_id: str) -> None:
    """Write all selection forecasts and both baseline scores atomically.

    Only Stage 1's unsealed selection actuals are used. Reporting remains the responsibility
    of the post-freeze sealed reader. A model predicts active when P(alive) is at least 0.5;
    the observed outcome is active when the holdout count is at least one.

    Basis: Stage 2 SPEC 4.4; D2.6; D2.10; T5.
    """
    with db.transaction(conn):
        _score_selection(conn, run_id, fit_run_id)


def _score_selection(conn: sqlite3.Connection, run_id: str, fit_run_id: str) -> None:
    latest = conn.execute(
        "SELECT run_id FROM run WHERE stage = 2 AND step = 'fit' ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if latest != (fit_run_id,):
        raise IntegrityFailure("research_fits", "the research fit is no longer the latest run")
    split, actual, occasions, n_new = _selection_inputs(conn)
    fits, gamma, skipped, gamma_fallback = _research_fits(conn, fit_run_id)
    for model in skipped:
        log.warning("Selection validation skipped %s: no usable fit parameters", model)
    if gamma_fallback is not None:
        log.warning("Gamma-Gamma spend forecasts unavailable: %s", gamma_fallback)
    truth = actual["y"].to_numpy(dtype=float)
    active_truth = truth >= 1
    persistence = baselines.persistence(occasions, split)
    hiatus_months = baselines.hiatus_h(occasions, split)
    hiatus = baselines.hiatus_active(occasions, split, hiatus_months)
    with db.transaction(conn):
        n_scored = 0
        for fit_id, model, converged, params in fits:
            forecast = transaction_forecast(
                model, converged, params, split, gamma[1] if gamma is not None else None
            )
            if forecast is None:
                log.warning(
                    "Selection validation skipped %s: the fit did not converge and its forecast"
                    " is invalid",
                    model,
                )
                continue
            n_scored += 1
            save_forecasts(conn, run_id, split, fit_id, gamma, forecast)
            save_error_metrics(
                conn,
                run_id,
                split.split_id,
                model,
                fit_id,
                truth,
                forecast["expected_txn"].to_numpy(),
                n_new,
            )
            save_classification_metrics(
                conn,
                run_id,
                split.split_id,
                model,
                fit_id,
                active_truth,
                forecast["p_alive"].to_numpy() >= 0.5,
                n_new,
                threshold=0.5,
            )
        if n_scored == 0:
            raise IntegrityFailure("research_fits", "no transaction fit could be scored")
        save_error_metrics(
            conn,
            run_id,
            split.split_id,
            "persistence",
            None,
            truth,
            persistence["expected_txn"].to_numpy(),
            n_new,
        )
        save_classification_metrics(
            conn,
            run_id,
            split.split_id,
            "hiatus",
            None,
            active_truth,
            hiatus["hiatus_active"].to_numpy(),
            n_new,
            hiatus_months=hiatus_months,
        )


def save_error_metrics(
    conn: sqlite3.Connection,
    run_id: str,
    split_id: str,
    predictor: str,
    fit_id: int | None,
    actual: np.ndarray,
    predicted: np.ndarray,
    n_new: int,
) -> None:
    """Store aggregate error metrics, including tied-rank Spearman when defined.

    Basis: Stage 2 SPEC 4.4, 4.6; T2.13, T2.19, T2.20.
    """
    rank = None
    if np.ptp(actual) != 0 and np.ptp(predicted) != 0:
        rank = metrics.spearman(actual, predicted)
    conn.execute(
        "INSERT INTO validation_metric (split_id, predictor, fit_id, mae, rmse, spearman,"
        " n_scored, n_new_excluded, run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            split_id,
            predictor,
            fit_id,
            metrics.mae(actual, predicted),
            metrics.rmse(actual, predicted),
            rank,
            len(actual),
            n_new,
            run_id,
        ),
    )


def save_classification_metrics(
    conn: sqlite3.Connection,
    run_id: str,
    split_id: str,
    predictor: str,
    fit_id: int | None,
    actual: np.ndarray,
    predicted: np.ndarray,
    n_new: int,
    *,
    threshold: float | None = None,
    hiatus_months: int | None = None,
) -> None:
    """Store aggregate classification counts for a model or the hiatus baseline.

    Basis: Stage 2 SPEC 4.4, 4.6; D2.6; T2.15, T2.19.
    """
    counts = metrics.confusion(actual, predicted)
    conn.execute(
        "INSERT INTO classification_metric (split_id, predictor, fit_id, threshold,"
        " hiatus_months, tp, fp, tn, fn, n_scored, n_new_excluded, run_id)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            split_id,
            predictor,
            fit_id,
            threshold,
            hiatus_months,
            counts["tp"],
            counts["fp"],
            counts["tn"],
            counts["fn"],
            len(actual),
            n_new,
            run_id,
        ),
    )


def run_selection_validation(
    cfg: DatasetConfig,
    *,
    seed: int = 0,
    config_dir: Path | None = None,
    allow_dirty: bool = False,
) -> str:
    """Score the newest research run using only unsealed selection data.

    Basis: Stage 2 SPEC 4.4; D2.10; T5.
    """
    gate_pass = gate.require_gate(config_dir=config_dir)
    with closing(db.open_main(cfg, readonly=True)) as conn:
        if (
            conn.execute(
                "SELECT 1 FROM split WHERE split_id = 'selection' AND skipped = 0"
            ).fetchone()
            is None
        ):
            raise IntegrityFailure(
                "selection_split", "no selection origin; reporting scoring needs the sealed reader"
            )
        newest = conn.execute(
            "SELECT run_id, status FROM run WHERE stage = 2 AND step = 'fit'"
            " ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        if newest is None or newest[1] != "succeeded":
            raise IntegrityFailure("research_fits", "the latest research fit run did not succeed")
        fit_run_id = newest[0]
        _, _, skipped, gamma_fallback = _research_fits(conn, fit_run_id)
        fit_gate_ids = {
            row[0]
            for row in conn.execute(
                "SELECT DISTINCT gate_run_id FROM model_fit WHERE run_id = ?",
                (fit_run_id,),
            )
        }
        if fit_gate_ids != {gate_pass.run_id}:
            raise IntegrityFailure("research_fits", "the fit does not use the current gate pass")
    with registry.run_context(
        cfg,
        stage=2,
        step="validate",
        increment="S2.3a",
        resolved_config={
            **cfg.model_dump(mode="json"),
            "fit_run_id": fit_run_id,
            "skipped_models": skipped,
            "gamma_fallback": gamma_fallback,
        },
        seed=seed,
        allow_dirty=allow_dirty,
    ) as run:
        with db.transaction(run.conn):
            _, _, current_skipped, current_gamma_fallback = _research_fits(run.conn, fit_run_id)
            if (current_skipped, current_gamma_fallback) != (skipped, gamma_fallback):
                raise IntegrityFailure("research_fits", "fit fallbacks changed during validation")
            score_selection(run.conn, run.run_id, fit_run_id)
        return run.run_id
