"""Aggregate-only Stage 2 report for one reporting-origin run."""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from clvpipe.core import logs, paths, registry
from clvpipe.core.errors import IntegrityFailure

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

log = logging.getLogger(__name__)
REPORT_PREFIX = "stage2_run_"


def _dict_rows(
    conn: sqlite3.Connection, sql: str, params: tuple[object, ...] = ()
) -> list[dict[str, object]]:
    cursor = conn.execute(sql, params)
    columns = [column[0] for column in cursor.description]
    return [dict(zip(columns, row, strict=True)) for row in cursor.fetchall()]


def _read_freeze(conn: sqlite3.Connection) -> dict[str, object]:
    row = conn.execute(
        "SELECT dataset_id, tier, selected_on, selected_model, selected_fit_id,"
        " flagged_same_data, evidence, rule, git_commit, created_at, run_id FROM freeze"
    ).fetchone()
    if row is None:
        raise IntegrityFailure("freeze", "the Stage 2 report needs a freeze row")
    try:
        evidence = json.loads(row[6])
    except (json.JSONDecodeError, TypeError) as exc:
        raise IntegrityFailure("freeze", "the freeze evidence is invalid") from exc
    return {
        "dataset_id": row[0],
        "tier": row[1],
        "selected_on": row[2],
        "selected_model": row[3],
        "selected_fit_id": row[4],
        "flagged_same_data": bool(row[5]),
        "evidence": evidence,
        "rule": row[7],
        "git_commit": row[8],
        "created_at": row[9],
        "run_id": row[10],
    }


def build_report(
    conn: sqlite3.Connection,
    cfg: DatasetConfig,
    *,
    run_id: str,
    fit_run_id: str,
    gate_run_id: str,
    skipped_models: list[str],
    n_new_excluded: int,
) -> dict[str, object]:
    """Build the report using aggregate rows only; no customer-level query is made."""
    dataset = conn.execute("SELECT dataset_id, role, tier, currency FROM dataset").fetchone()
    if dataset is None or dataset[0] != cfg.dataset_id:
        raise IntegrityFailure("dataset", "the main file does not match the configured dataset")
    run = conn.execute(
        "SELECT git_commit, seed, started_at FROM run WHERE run_id = ? AND step = 'report'",
        (run_id,),
    ).fetchone()
    if run is None:
        raise IntegrityFailure("report_run", "the report run is missing")
    frozen = _read_freeze(conn)
    trigger = conn.execute(
        "SELECT share_x0, threshold, enabled FROM model_trigger"
        " WHERE run_id = ? AND model = 'mbg_nbd'",
        (fit_run_id,),
    ).fetchone()
    independence = conn.execute(
        "SELECT n_customers, pearson_r, ci_low, ci_high, passed, reason"
        " FROM independence_check WHERE run_id = ? AND split_id = 'reporting'",
        (fit_run_id,),
    ).fetchone()
    if trigger is None or independence is None:
        raise IntegrityFailure(
            "report_context", "the report's trigger or independence check is missing"
        )
    split = conn.execute(
        "SELECT calib_start, calib_end, holdout_end, n_customers_calib, n_new_in_holdout"
        " FROM split WHERE split_id = 'reporting'",
    ).fetchone()
    if split is None or split[4] != n_new_excluded:
        raise IntegrityFailure("reporting_split", "the reporting split count changed")

    fit_rows = conn.execute(
        "SELECT fit_id, model, converged FROM model_fit"
        " WHERE run_id = ? AND split_id = 'reporting' AND label = 'research'"
        " AND method = 'map' ORDER BY model",
        (fit_run_id,),
    ).fetchall()
    parameters = []
    for fit_id, model, converged in fit_rows:
        estimates = _dict_rows(
            conn,
            "SELECT param, estimate FROM model_param WHERE fit_id = ? ORDER BY param",
            (fit_id,),
        )
        parameters.append(
            {
                "model": model,
                "converged": bool(converged),
                "parameters": {row["param"]: row["estimate"] for row in estimates},
            }
        )

    gate_ids = {
        row[0]
        for row in conn.execute(
            "SELECT DISTINCT gate_run_id FROM model_fit WHERE run_id = ?"
            " AND split_id = 'reporting' AND label = 'research'",
            (fit_run_id,),
        )
    }
    if gate_ids != {gate_run_id}:
        raise IntegrityFailure("gate", "the report's research fits do not name the current gate")
    metric_run_id = frozen["evidence"].get("metric_run_id")
    if frozen["tier"] == "long" and not isinstance(metric_run_id, str):
        raise IntegrityFailure("freeze", "the long-tier freeze has no selection metric run")
    selection_metrics = (
        _dict_rows(
            conn,
            "SELECT predictor, fit_id, mae, rmse, spearman, n_scored, n_new_excluded"
            " FROM validation_metric WHERE run_id = ? AND split_id = 'selection'"
            " ORDER BY predictor",
            (metric_run_id,),
        )
        if isinstance(metric_run_id, str)
        else []
    )
    reporting_metrics = _dict_rows(
        conn,
        "SELECT predictor, fit_id, mae, rmse, spearman, n_scored, n_new_excluded"
        " FROM validation_metric WHERE run_id = ? AND split_id = 'reporting'"
        " ORDER BY predictor",
        (run_id,),
    )
    if not reporting_metrics or any(
        row["n_scored"] != split[3] or row["n_new_excluded"] != n_new_excluded
        for row in reporting_metrics
    ):
        raise IntegrityFailure(
            "reporting_metrics", "the reporting metrics do not match the split's customer counts"
        )
    classification_metrics = _dict_rows(
        conn,
        "SELECT predictor, fit_id, threshold, hiatus_months, tp, fp, tn, fn,"
        " n_scored, n_new_excluded FROM classification_metric"
        " WHERE run_id = ? AND split_id = 'reporting' ORDER BY predictor",
        (run_id,),
    )
    choice = conn.execute(
        "SELECT selected_model, selected_fit_id, metric_id, run_id FROM freeze_choice"
    ).fetchone()
    headline_model = (
        choice[0] if frozen["tier"] == "short" and choice is not None else frozen["selected_model"]
    )
    if frozen["tier"] == "short" and (choice is None or choice[3] != run_id):
        raise IntegrityFailure("freeze_choice", "the short-tier report needs the recorded choice")
    if headline_model is None:
        raise IntegrityFailure("freeze", "the freeze has no selected model for the report")
    scored_models = {row["model"] for row in parameters if row["model"] != "gamma_gamma"} - set(
        skipped_models
    )
    expected_metrics = scored_models | {"persistence"}
    if {row["predictor"] for row in reporting_metrics} != expected_metrics:
        raise IntegrityFailure(
            "reporting_metrics", "the reporting run is missing a model or baseline score"
        )
    if {row["predictor"] for row in classification_metrics} != scored_models | {"hiatus"}:
        raise IntegrityFailure(
            "classification_metrics", "the reporting run is missing a model or hiatus score"
        )
    if headline_model not in scored_models:
        raise IntegrityFailure(
            "reporting_metrics", "the frozen model has no reporting-origin score"
        )

    return {
        "dataset": {
            "dataset_id": dataset[0],
            "role": dataset[1],
            "tier": dataset[2],
            "currency": dataset[3],
        },
        "run": {"run_id": run_id, "git_commit": run[0], "seed": run[1], "started_at": run[2]},
        "gate": {"passed": True, "run_id_prefix": gate_run_id[:12]},
        "trigger": {
            "share_x0": trigger[0],
            "threshold": trigger[1],
            "enabled": bool(trigger[2]),
        },
        "parameters": parameters,
        "independence_check": {
            "n_customers": independence[0],
            "pearson_r": independence[1],
            "ci_low": independence[2],
            "ci_high": independence[3],
            "passed": None if independence[4] is None else bool(independence[4]),
            "reason": independence[5],
        },
        "selection_origin_metrics": selection_metrics,
        "freeze": frozen,
        "headline_model": headline_model,
        "reporting_origin_metrics": reporting_metrics,
        "classification_metrics": classification_metrics,
        "new_customers_excluded": n_new_excluded,
        "skipped_models": sorted(skipped_models),
        "selected_and_scored_on_same_twelve_months": frozen["tier"] == "short",
    }


def _cell(value: object) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value).replace("|", "/")


def _table(header: tuple[str, ...], rows: Iterable[Iterable[object]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines.extend("| " + " | ".join(_cell(value) for value in row) + " |" for row in rows)
    return lines


def to_markdown(data: Mapping[str, object]) -> str:
    """Render the aggregate Stage 2 report, with the short-tier limitation beside every score."""
    dataset = data["dataset"]
    run = data["run"]
    frozen = data["freeze"]
    lines = [
        f"# Stage 2 report: {dataset['dataset_id']}",
        "",
        f"Run {run['run_id']}, commit {run['git_commit']}, seed {run['seed']}.",
        "",
        f"Tier: {dataset['tier']}. Gate: {'passed' if data['gate']['passed'] else 'not passed'}.",
        f"MBG/NBD trigger: {'enabled' if data['trigger']['enabled'] else 'disabled'}"
        f" (share x=0 {data['trigger']['share_x0']:.4f}; threshold"
        f" {data['trigger']['threshold']:.4f}).",
        "",
        "No customer-level rows are included.",
        "",
        "## Model parameters",
        "",
    ]
    parameter_rows = [
        (model["model"], model["converged"], name, estimate)
        for model in data["parameters"]
        for name, estimate in model["parameters"].items()
    ]
    lines.extend(
        _table(
            ("Model", "Converged", "Parameter", "Estimate"),
            parameter_rows or [("n/a", "n/a", "n/a", "n/a")],
        )
    )
    lines += ["", "## Gamma-Gamma independence", ""]
    check = data["independence_check"]
    lines.extend(
        _table(
            ("Customers", "Pearson r", "95% CI", "Passed", "Reason"),
            [
                (
                    check["n_customers"],
                    check["pearson_r"],
                    f"{_cell(check['ci_low'])} to {_cell(check['ci_high'])}",
                    check["passed"],
                    check["reason"],
                )
            ],
        )
    )
    lines += ["", "## Selection-origin metrics", ""]
    selection_rows = [
        (
            row["predictor"],
            row["mae"],
            row["rmse"],
            row["spearman"],
            row["n_scored"],
            row["n_new_excluded"],
        )
        for row in data["selection_origin_metrics"]
    ]
    lines.extend(
        _table(
            ("Predictor", "MAE", "RMSE", "Spearman", "Scored", "New excluded"),
            selection_rows or [("n/a", "n/a", "n/a", "n/a", "n/a", "n/a")],
        )
    )
    lines += [
        "",
        "## Freeze",
        "",
        f"Selected model: {frozen['selected_model'] or data['headline_model']}."
        f" Same-data flag: {'yes' if frozen['flagged_same_data'] else 'no'}.",
        "",
        f"Rule: {frozen['rule']}",
        "",
        "## Reporting-origin metrics",
        "",
    ]
    reporting_rows = [
        (
            row["predictor"]
            + (" (headline)" if row["predictor"] == data["headline_model"] else ""),
            row["mae"],
            row["rmse"],
            row["spearman"],
            row["n_scored"],
            row["n_new_excluded"],
            data["selected_and_scored_on_same_twelve_months"],
        )
        for row in data["reporting_origin_metrics"]
    ]
    lines.extend(
        _table(
            (
                "Predictor",
                "MAE",
                "RMSE",
                "Spearman",
                "Scored",
                "New excluded",
                "Selected and scored on same 12 months",
            ),
            reporting_rows,
        )
    )
    lines += ["", "## Classification metrics", ""]
    classification_rows = [
        (
            row["predictor"],
            row["threshold"],
            row["hiatus_months"],
            row["tp"],
            row["fp"],
            row["tn"],
            row["fn"],
            row["n_scored"],
            row["n_new_excluded"],
        )
        for row in data["classification_metrics"]
    ]
    lines.extend(
        _table(
            (
                "Predictor",
                "Threshold",
                "Hiatus months",
                "TP",
                "FP",
                "TN",
                "FN",
                "Scored",
                "New excluded",
            ),
            classification_rows,
        )
    )
    if data["selected_and_scored_on_same_twelve_months"]:
        lines += [
            "",
            "**Same-data limitation:** the short-tier model was selected and scored on the same"
            " twelve months; treat these reporting-origin figures as descriptive.",
        ]
    if data["skipped_models"]:
        lines += [
            "",
            "Models without finite parameters and not scored: "
            + ", ".join(data["skipped_models"])
            + ".",
        ]
    return logs.redact("\n".join(lines) + "\n")


def write_report(
    conn: sqlite3.Connection,
    cfg: DatasetConfig,
    *,
    run_id: str,
    fit_run_id: str,
    gate_run_id: str,
    skipped_models: list[str],
    n_new_excluded: int,
) -> tuple[Path, Path]:
    """Write and register a per-run aggregate JSON and Markdown report."""
    data = build_report(
        conn,
        cfg,
        run_id=run_id,
        fit_run_id=fit_run_id,
        gate_run_id=gate_run_id,
        skipped_models=skipped_models,
        n_new_excluded=n_new_excluded,
    )
    json_text = logs.redact(
        json.dumps(data, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode("utf-8")
    markdown_text = to_markdown(data).encode("utf-8")
    folder = paths.reports_dir(cfg)
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / f"{REPORT_PREFIX}{run_id}.json"
    markdown_path = folder / f"{REPORT_PREFIX}{run_id}.md"
    json_path.write_bytes(json_text)
    markdown_path.write_bytes(markdown_text)
    base = paths.dataset_dir(cfg)
    registry.record_artifact(conn, run_id, json_path, "report_json", base)
    registry.record_artifact(conn, run_id, markdown_path, "report_md", base)
    log.info("%s: Stage 2 report written", cfg.dataset_id)
    return json_path, markdown_path
