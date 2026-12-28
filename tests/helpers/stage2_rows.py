"""Stage 2 rows written straight into a finished Stage 1 run, for the RD-4 and RD-5 trace tests.

No fit runs. The rows follow tests/stage2/test_s2_4b_reporting.py and pass the CHECK
constraints of src/clvpipe/core/schema/stage2.sql. Every value is made up.
"""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Collection, Mapping
from contextlib import closing, suppress
from pathlib import Path

from clvpipe.core import db, hashing, paths, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.stage2 import deploy_report, selection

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
# tp, fp, tn, fn of each model at the reporting origin, for the 84 customers scored there.
REPORTING_COUNTS = {"pareto_nbd": (31, 9, 35, 9), "bg_nbd": (32, 11, 33, 8)}
GAP = {"2024-11": (46, 16.43), "2024-12": (52, 15.94), "all": (305, 247.1)}  # actual, expected
WEEKS = {"30_days": 30 / 7, "90_days": 90 / 7, "12_months": 365.25 / 7}
NO_SPEND = "fit did not converge"
STAGE3_CLV = 987654.25  # the CLV of the reporting calibration, which only Stage 3 reads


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
    cfg: DatasetConfig,
    ids: dict[tuple[str, str], int],
    *,
    shift: float = 0.0,
    choose: bool = True,
    skip: Collection[str] = (),
) -> str:
    """Reporting-origin scores, both baselines and, with `choose`, the short tier's choice.

    `skip` names models that get no score, as the pipeline does for an unusable fit.
    """
    with _run(cfg, "report", "S2.4b") as run:
        for model, errors in REPORTING.items():
            if model in skip:
                continue
            run.conn.execute(
                "INSERT INTO classification_metric (split_id, predictor, fit_id, threshold, tp, fp,"
                " tn, fn, n_scored, n_new_excluded, run_id)"
                " VALUES ('reporting', ?, ?, 0.5, ?, ?, ?, ?, 84, 69, ?)",
                (model, ids["reporting", model], *REPORTING_COUNTS[model], run.run_id),
            )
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


def write_seasonality(
    cfg: DatasetConfig, ids: dict[tuple[str, str], int], *, shift: int = 0
) -> str:
    """The gap rows of two peak months and of the whole reporting holdout. Returns the run ID.

    `shift` is added to each actual, so two runs differ.
    """
    with _run(cfg, "seasonality", "S2.5") as run:
        actual, expected = GAP["all"]
        whole = (actual + shift) / expected
        for month, (actual, expected) in GAP.items():
            ratio = (actual + shift) / expected
            run.conn.execute(
                "INSERT INTO seasonality_gap (split_id, month, fit_id, actual, expected, ratio,"
                " gap, run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    "reporting" if month == "all" else "adversarial",
                    month,
                    ids["reporting", "pareto_nbd"],
                    actual + shift,
                    expected,
                    ratio,
                    None if month == "all" else ratio - whole,
                    run.run_id,
                ),
            )
        return run.run_id


def _buyers(cfg: DatasetConfig) -> list[tuple[str, int]]:
    """Five reporting customers and their x: four who bought again and one who did not."""
    sql = (
        "SELECT customer_key, x FROM customer_calib WHERE split_id = 'reporting' AND x {} 0"
        " ORDER BY customer_key LIMIT ?"
    )
    with main(cfg) as conn:
        found = [*conn.execute(sql.format(">"), (4,)), *conn.execute(sql.format("="), (1,))]
    assert len(found) == N_FORECAST
    return found


def _deployment_fit(run: registry.RunHandle, model: str, converged: bool) -> int:
    fit_id = run.conn.execute(
        "INSERT INTO model_fit (split_id, model, method, label, converged, loglik, n_customers,"
        " starts, gate_run_id, run_id)"
        " VALUES ('full', ?, 'map', 'deployment_unvalidated', ?, ?, ?, '{}', ?, ?)",
        (model, int(converged), LOGLIK, N_FORECAST, GATE_RUN, run.run_id),
    ).lastrowid
    return int(fit_id)


def write_deploy(
    cfg: DatasetConfig,
    ids: dict[tuple[str, str], int],
    *,
    model: str = "pareto_nbd",
    spend: bool = True,
    shift: float = 0.0,
    features: int = N_FORECAST,
) -> str:
    """The full-data fits, features, forecasts and settings file of `stage2 deploy`.

    The customer with no repeat purchase has no spend and no CLV. Without `spend` the
    Gamma-Gamma fit did not converge, so nobody has one. `shift` is added to each expected
    purchase, and `features` is how many customers get a feature row. Returns the run ID.
    """
    buyers = _buyers(cfg)
    with _run(cfg, "deploy", "S2.6") as run:
        fit_id = _deployment_fit(run, model, True)
        gamma_id = _deployment_fit(run, "gamma_gamma", spend)
        run.conn.execute("DELETE FROM customer_full_features")
        run.conn.executemany(
            "INSERT INTO customer_full_features VALUES (?, ?, ?, ?, ?, ?)",
            [
                (key, x, 10 / 7 * (i + 1), x + 1, 100 / 3 * (i + 1), run.run_id)
                for i, (key, x) in enumerate(buyers[:features])
            ],
        )
        rows = []
        for h, (horizon, weeks) in enumerate(WEEKS.items()):
            for i, (key, x) in enumerate(buyers):
                amount = 100 / 7 * (i + 1) if spend and x else None
                value = amount * 2 / 3 if amount and horizon == "12_months" else None
                txn = shift + (h + 1) * (i + 1) / 9
                rows.append(
                    (fit_id, gamma_id if amount else None, "full", key, "deployment_unvalidated",
                     horizon, weeks, txn, 0.9 - i / 7, amount, value, run.run_id)
                )  # fmt: skip
        stored = run.conn.execute(
            "SELECT 1 FROM forecast WHERE split_id = 'reporting' AND horizon = '12_months'"
        ).fetchone()
        if stored is None:
            gamma = ids["reporting", "gamma_gamma"]
            rows += [
                (ids["reporting", model], gamma, "reporting", key, "validated_calibration",
                 "12_months", WEEKS["12_months"], 1.0, 0.5, 10.0, STAGE3_CLV, run.run_id)
                for key, _ in buyers
            ]  # fmt: skip
        run.conn.executemany(
            "INSERT INTO forecast (fit_id, monetary_fit_id, split_id, customer_key, label, horizon,"
            " horizon_weeks, expected_txn, p_alive, expected_spend_amt, clv_amt, run_id)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            rows,
        )
        settings = {
            "annual_rate": 100 / 93.410 - 1,
            "monthly_rate_input": None,
            "monthly_discount_rate": 0.0056978,
            "rate_status": "D2.8",
            "margin": 1.0,
            "reporting_fit_id": ids["reporting", model],
            "deployment_fit_id": fit_id,
            "deployment_monetary_fit_id": gamma_id,
            "reporting_monetary_fallback": None,
            "deployment_monetary_fallback": None if spend else NO_SPEND,
            "label": deploy_report.LABEL,
        }
        path = settings_file(cfg, run.run_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
        registry.record_artifact(run.conn, run.run_id, path, "report_json", paths.dataset_dir(cfg))
        return run.run_id


def settings_file(cfg: DatasetConfig, run_id: str) -> Path:
    """Where `stage2.deploy` writes the settings of a run."""
    return paths.artifacts_dir(cfg) / "deployment" / f"{run_id}_settings.json"


def fail_run(cfg: DatasetConfig, step: str) -> None:
    """A run of a Stage 2 step that stops before it writes a row."""
    with suppress(RuntimeError), _run(cfg, step, "S2.9"):
        raise RuntimeError("stopped by the test")
