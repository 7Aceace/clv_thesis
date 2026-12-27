"""Stage 2 rows written straight into a finished Stage 1 run, for the RD-4 trace tests.

No fit runs. The rows follow tests/stage2/test_s2_4b_reporting.py and pass the CHECK
constraints of src/clvpipe/core/schema/stage2.sql. Every value is made up.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Collection, Mapping
from contextlib import closing

from clvpipe.core import db, hashing, paths, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.stage2 import selection

GATE_RUN = "a" * 32
MODELS = {
    "pareto_nbd": {"r": 0.8, "alpha": 6.0, "s": 1.5, "beta": 3.0},
    "bg_nbd": {"r": 0.8, "alpha": 6.0, "a": 2.2, "b": 3.1},
    "gamma_gamma": {"p": 2.0, "q": 3.0, "gamma": 10.0},
}
# Values with no short decimal form, so a start that is rounded on the way fails.
ODD = (0.1 + 0.2, 1 / 3, 2 / 7, 10 / 7)
LOGLIK = -1234.5678901234567
SELECTION = {"pareto_nbd": (1.9563, 2.4012), "bg_nbd": (2.0302, 2.5503)}
PERSISTENCE = (1.2797, 1.9108)
REPORTING = {"pareto_nbd": (1.2331, 1.9012), "bg_nbd": (1.1902, 1.8503)}  # bg_nbd wins here
NOT_CONVERGED = "selected start did not pass the optimizer and MAP gradient convergence checks"
NO_START = "all five optimizer starts failed to produce a finite likelihood"
# threshold, hiatus_months, tp, fp, tn, fn. The hiatus baseline has months and no threshold.
CLASSIFICATION = {
    "pareto_nbd": (0.5, None, 40, 12, 50, 16),
    "bg_nbd": (0.5, None, 39, 13, 49, 17),
    "hiatus": (None, 6, 38, 10, 52, 18),
}
N_FORECAST = 5


def attempts(model: str, *, failed: bool = False) -> list[dict[str, object]]:
    """Five MAP attempts shaped as `research.fit_research_map` records them.

    With `failed`, no attempt has a finite likelihood, so none has a log-likelihood.
    """
    names = list(MODELS[model])
    found = []
    for index in range(5):
        start = {name: ODD[(index + n) % len(ODD)] for n, name in enumerate(names)}
        found.append(
            {
                "start": start,
                "params": dict(MODELS[model]),
                "loglik": None if failed else LOGLIK - index,
                "success": not failed and index != 4,
                "optimizer_success": True,
                "status": 0,
                "message": "Optimization terminated successfully.",
                "max_log_gradient": 1e-7 * (index + 1),
            }
        )
    return found


def _run(cfg: DatasetConfig, step: str, increment: str):
    return registry.run_context(
        cfg, stage=2, step=step, increment=increment, resolved_config={}, seed=0
    )


def main(cfg: DatasetConfig) -> closing[sqlite3.Connection]:
    """The main file, read-only, for a test to compare against."""
    return closing(db.connect(paths.main_path(cfg), readonly=True))


def customers(cfg: DatasetConfig, n: int = N_FORECAST) -> list[str]:
    """The `n` selection customers who bought most in the holdout, so their y is not all 0."""
    with main(cfg) as conn:
        rows = conn.execute(
            "SELECT customer_key FROM holdout_actual WHERE split_id = 'selection'"
            " ORDER BY y DESC, customer_key LIMIT ?",
            (n,),
        ).fetchall()
    return [key for (key,) in rows]


def write_fits(
    cfg: DatasetConfig,
    *,
    not_converged: frozenset[tuple[str, str]] = frozenset(),
    independence: bool = True,
    splits: Collection[str] = ("selection", "reporting"),
    params: Mapping[tuple[str, str], Mapping[str, float]] | None = None,
) -> dict[tuple[str, str], int]:
    """Research fits for each split and all three models, the trigger and independence.

    `not_converged` names the (split, model) fits saved with converged = 0. The table is
    append-only (T5), so a test chooses this here and never updates a row afterwards. `params`
    gives a fit other parameters and saves it as not converged; an empty mapping is a fit whose
    five starts failed.
    """
    ids: dict[tuple[str, str], int] = {}
    other = dict(params or {})
    with _run(cfg, "fit", "S2.2") as run:
        db.migrate(run.conn, [2])
        run.conn.execute(
            "INSERT INTO model_trigger VALUES (?, ?, 'mbg_nbd', 0.254, 0.4, 0)",
            (run.run_id, cfg.dataset_id),
        )
        for split_id in splits:
            for model, usual in MODELS.items():
                found = other.get((split_id, model), usual)
                converged = (split_id, model) not in {*not_converged, *other}
                fallback = None if converged else NOT_CONVERGED if found else NO_START
                starts = hashing.canonical_json(
                    {"attempts": attempts(model, failed=not found), "fallback": fallback}
                ).decode("utf-8")
                fit_id = run.conn.execute(
                    "INSERT INTO model_fit (split_id, model, method, label, converged, loglik,"
                    " n_customers, starts, gate_run_id, run_id)"
                    " VALUES (?, ?, 'map', 'research', ?, ?, 195, ?, ?, ?)",
                    (
                        split_id,
                        model,
                        int(converged),
                        LOGLIK if found else None,
                        starts,
                        GATE_RUN,
                        run.run_id,
                    ),
                ).lastrowid
                run.conn.executemany(
                    "INSERT INTO model_param (fit_id, param, estimate, run_id) VALUES (?,?,?,?)",
                    [(fit_id, name, value, run.run_id) for name, value in found.items()],
                )
                ids[split_id, model] = int(fit_id)
            if independence:
                run.conn.execute(
                    "INSERT INTO independence_check (split_id, n_customers, pearson_r, ci_low,"
                    " ci_high, passed, run_id) VALUES (?, 195, -0.0683, -0.21, 0.07, 1, ?)",
                    (split_id, run.run_id),
                )
            else:
                run.conn.execute(
                    "INSERT INTO independence_check (split_id, n_customers, reason, run_id)"
                    " VALUES (?, 1, 'fewer than three repeat buyers', ?)",
                    (split_id, run.run_id),
                )
    return ids


def write_validation(
    cfg: DatasetConfig,
    ids: dict[tuple[str, str], int],
    *,
    also: Collection[str] = (),
    shift: float = 0.0,
    forecasts: bool = True,
) -> str:
    """Selection-origin scores, both baselines, and the forecasts of each converged model.

    `also` names models that are scored although their fit did not converge. `shift` is added to
    each model's errors. A second run of the same fits reuses their forecasts, as the pipeline
    does, so it passes `forecasts=False`. Returns the run ID.
    """
    keys = customers(cfg)
    with main(cfg) as conn:
        converged = {
            fit_id for (fit_id,) in conn.execute("SELECT fit_id FROM model_fit WHERE converged = 1")
        }
    scored = {
        m: ids["selection", m] for m in SELECTION if ids["selection", m] in converged or m in also
    }
    with _run(cfg, "validate", "S2.3a") as run:
        for model, fit_id in scored.items():
            run.conn.execute(
                "INSERT INTO validation_metric (split_id, predictor, fit_id, mae, rmse, spearman,"
                " n_scored, n_new_excluded, run_id)"
                " VALUES ('selection', ?, ?, ?, ?, 0.41, 118, 3, ?)",
                (model, fit_id, *(v + shift for v in SELECTION[model]), run.run_id),
            )
        run.conn.execute(
            "INSERT INTO validation_metric (split_id, predictor, mae, rmse, n_scored,"
            " n_new_excluded, run_id) VALUES ('selection', 'persistence', ?, ?, 118, 3, ?)",
            (*PERSISTENCE, run.run_id),
        )
        for predictor, values in CLASSIFICATION.items():
            if predictor == "hiatus" or predictor in scored:
                run.conn.execute(
                    "INSERT INTO classification_metric (split_id, predictor, fit_id, threshold,"
                    " hiatus_months, tp, fp, tn, fn, n_scored, n_new_excluded, run_id)"
                    " VALUES ('selection', ?, ?, ?, ?, ?, ?, ?, ?, 118, 3, ?)",
                    (predictor, scored.get(predictor), *values, run.run_id),
                )
        for place, fit_id in enumerate(scored.values() if forecasts else ()):
            for index, key in enumerate(keys):
                run.conn.execute(
                    "INSERT INTO forecast (fit_id, split_id, customer_key, label, horizon,"
                    " horizon_weeks, expected_txn, p_alive, run_id) VALUES"
                    " (?, 'selection', ?, 'validated_calibration', 'holdout', 52.0, ?, 0.9, ?)",
                    (fit_id, key, 0.25 + place / 7 + index / 3, run.run_id),
                )
        return run.run_id


def write_reporting(
    cfg: DatasetConfig, ids: dict[tuple[str, str], int], *, shift: float = 0.0, choose: bool = True
) -> str:
    """Reporting-origin scores, both baselines and, with `choose`, the short tier's choice."""
    with _run(cfg, "report", "S2.4b") as run:
        for model, errors in REPORTING.items():
            run.conn.execute(
                "INSERT INTO validation_metric (split_id, predictor, fit_id, mae, rmse, n_scored,"
                " n_new_excluded, run_id) VALUES ('reporting', ?, ?, ?, ?, 84, 69, ?)",
                (model, ids["reporting", model], *(v + shift for v in errors), run.run_id),
            )
        run.conn.execute(
            "INSERT INTO validation_metric (split_id, predictor, mae, rmse, n_scored,"
            " n_new_excluded, run_id) VALUES ('reporting', 'persistence', 1.0, 1.5, 84, 69, ?)",
            (run.run_id,),
        )
        run.conn.execute(
            "INSERT INTO classification_metric (split_id, predictor, hiatus_months, tp, fp, tn, fn,"
            " n_scored, n_new_excluded, run_id)"
            " VALUES ('reporting', 'hiatus', 6, 30, 10, 34, 10, 84, 69, ?)",
            (run.run_id,),
        )
        if choose:
            selection.record_choice(run.conn, run.run_id)
        return run.run_id
