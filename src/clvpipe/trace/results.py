"""The steps after the freeze: the reporting scores, the seasonality gap and the forecast.

Each step reads the main file and nothing else, as `trace.models` does. `deploy` also reads the
settings file of its run, after `stage2.deploy_report` has checked it. All three steps carry the
content code of `freeze`, because each of them starts from the frozen choice.

`stage2.reporting`, `stage2.seasonality` and `stage2.deploy` import the holdout reader, so this
module never imports them.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

import pandas as pd

from clvpipe.core import db
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import deploy_report
from clvpipe.stage2.deploy_report import HORIZONS, LABEL, NOT_AVAILABLE
from clvpipe.trace import models, policy
from clvpipe.trace.checks import frame_digest
from clvpipe.trace.model import Trace, Withheld

FORECAST = LABEL.replace(" ", "_")  # so each sheet and table carries the label
TOTALS = "unvalidated_totals"
FORECAST_COLUMNS = [
    "customer_key", "horizon", "expected_txn", "p_alive", "expected_spend_amt", "clv_amt",
]  # fmt: skip
# The status stands beside the model, because a narrow terminal leaves out the last columns.
SCORES = ["predictor", "status", *(c for c in models.METRICS if c not in ("predictor", "status"))]
NO_MONTHS = "SD-127 does not list the monthly counts of the holdout, so only their number is shown"
NO_FEATURES = "SD-127 does not list these features, so only their number is shown"


def report(cfg: DatasetConfig, config_dir: Path | None = None) -> Trace:
    """Show the recorded scores on the reporting holdout, with the chosen model marked.

    The long tier shows the newest report run, which must have succeeded. The short tier shows
    the run that chose its model.

    Basis: 3.2.6; Table 3.12 (`validation_metric`, `classification_metric`); H-23; T11; UI-18.
    """
    with closing(db.open_main(cfg, readonly=True)) as conn:
        tier, frozen = _after_freeze(conn, cfg, ("report",))
        if tier == "short":
            choice = _short_choice(conn)
            if choice is None:
                raise models.missing_run(
                    cfg, f"stage2 report has not chosen a model on {cfg.dataset_id}", "report"
                )
            chosen, run = choice[0], models.read_run(conn, choice[1])
        else:
            chosen = frozen.model
            run = models.newest_run(conn, cfg, "report", frozen.run.place, "the freeze", ())
        fitted = models.read_run(conn, str(frozen.evidence["fit_run_id"]))
        metrics = models.score_rows(conn, run, fitted, "reporting")
        classification = models.class_rows(conn, run, "reporting")
        following = "seasonality" if _has_peak_split(conn) else "deploy"
    pairs = zip(metrics["predictor"], metrics["status"], strict=True)
    metrics["status"] = [_mark(status, predictor == chosen) for predictor, status in pairs]
    notes = [
        "The actual count of each customer is in the sealed file only. This step does not open it,"
        " so it shows the scores and no customer.",
    ]
    if tier == "short":
        notes.append(
            "Limitation: the model was chosen and scored on the same months, because this dataset"
            " has no selection split (H-23)."
        )
    else:
        notes.append("The model was frozen on the selection split, before these scores were made.")
    code = models.freeze(cfg, config_dir).output_digest
    return models.make_trace(
        cfg,
        "report",
        "Report: the scores on the sealed holdout",
        run,
        functions=(
            "reporting.run_reporting_validation",
            "metrics.mae",
            "metrics.rmse",
            "metrics.spearman",
            "metrics.confusion",
            *(["selection.record_choice"] if tier == "short" else []),
        ),
        basis="Section 3.2.6; Equations 28 and 29; D2.5; D2.6"
        + ("; H-23; T11" if tier == "short" else ""),
        chain=("freeze", following),
        digests=(code, code),
        tables=[
            policy.make_score_table("metrics", metrics[SCORES]),
            policy.make_score_table("classification", classification),
        ],
        notes=notes,
    )


def seasonality(cfg: DatasetConfig, config_dir: Path | None = None) -> Trace:
    """Show the actual and expected occasions of each peak month, beside the whole holdout.

    A dataset with no adversarial split has no gap, so its trace is a note. A seller dataset
    gives the number of rows only.

    Basis: 3.2.5; Stage 2 SPEC 4.7; Table 3.12 (`seasonality_gap`); T8; SD-127.
    """
    with closing(db.open_main(cfg, readonly=True)) as conn:
        models.require_tier(conn, cfg)
        if not _has_peak_split(conn):
            return _no_peak_split(conn, cfg)
        _after_freeze(conn, cfg, ("seasonality",))
        run = _succeeded(conn, cfg, "seasonality", ("seasonality",))
        gap = models.read_frame(
            conn,
            "SELECT split_id, month, actual, expected, ratio, gap FROM seasonality_gap"
            " WHERE run_id = ? ORDER BY split_id, month",
            run.run_id,
        )
    if gap.empty:
        raise IntegrityFailure("seasonality_gap", "the seasonality run has no rows")
    local = cfg.role == "local"
    code = models.freeze(cfg, config_dir).output_digest
    return models.make_trace(
        cfg,
        "seasonality",
        "Seasonality: the peak months beside what the model expects",
        run,
        functions=(
            "seasonality.run_seasonality_gap",
            "seasonality.month_windows",
            "seasonality.expected_by_month",
            "seasonality.actual_by_month",
            "seasonality.gap_table",
        ),
        basis="Section 3.2.5; Stage 2 SPEC 4.7; T8",
        chain=("report", "deploy"),
        digests=(code, code),
        tables=[] if local else [policy.make_gap_table(gap)],
        withheld=Withheld(NO_MONTHS, None, {"gap": len(gap)}) if local else None,
        notes=[
            "ratio is actual / expected. The month all is the whole reporting holdout, and gap is"
            " the ratio of a month less the ratio of all.",
            "The gap is a diagnostic. It does not change the frozen model.",
        ],
    )


def deploy(cfg: DatasetConfig, config_dir: Path | None = None) -> Trace:
    """Show each customer's unvalidated forecast, spend and CLV, and the totals.

    `stage2.deploy_report` finds the run, checks its settings file and gives the totals, so the
    figures are those of its own report. The CLV rows of the reporting calibration, which the
    same run saves for Stage 3, are not shown.

    Basis: 3.2.6; Stage 2 SPEC 4.8; Table 3.12 (`forecast`, `customer_full_features`); T2.24 to
    T2.26; SD-126; SD-127; UI-10.
    """
    with closing(db.open_main(cfg, readonly=True)) as conn:
        run = deploy_run(conn, cfg)
        found = deploy_report._read_deploy(conn, cfg)
        horizons = deploy_report.horizon_rows(found.forecast)
        features = models.read_frame(
            conn,
            "SELECT customer_key, x, recency_conv, frequency_conv, monetary_conv"
            " FROM customer_full_features WHERE run_id = ? ORDER BY customer_key",
            run.run_id,
        )
        if len(features) != horizons[0].n_customers:
            raise IntegrityFailure(
                "customer_full_features",
                "the deployment rows and customer_full_features count different customers",
            )
        forecast = _by_customer(found.forecast)
        local = cfg.role == "local"
        tables = [
            models.customer_table(cfg, conn, FORECAST, forecast),
            policy.make_total_table(TOTALS, _totals(horizons)),
        ]
        if not local:
            tables.insert(0, models.customer_table(cfg, conn, "features", features))
        following = "seasonality" if _has_peak_split(conn) else "report"
    return models.make_trace(
        cfg,
        "deploy",
        f"Deploy: {LABEL}",
        run,
        functions=(
            "deploy.deploy",
            "forecast.forecast_horizon",
            "clv.clv",
            "deploy_report.horizon_rows",
        ),
        basis="Section 3.2.6; Stage 2 SPEC 4.8; D2.8; T2.26",
        chain=(following, None),
        digests=(models.freeze(cfg, config_dir).output_digest, frame_digest(forecast)),
        tables=tables,
        withheld=Withheld(NO_FEATURES, None, {"features": len(features)}) if local else None,
        notes=[
            f"Every figure is an {LABEL}: the model is fitted again on all the months, so no"
            " holdout is left to score it.",
            _settings_note(cfg, found.model, found.settings),
            _spend_note(horizons[-1], found.settings),
            "CLV is recorded for the 12-month horizon only.",
            "features is a partial copy of the customer rows that the model was fitted on. The"
            " others are in the sealed file.",
            *models.cut_notes(tables),
        ],
    )


# Which run is shown


def deploy_run(conn: sqlite3.Connection, cfg: DatasetConfig) -> models.Run:
    """Return the run that `trace deploy` shows, or refuse as it does.

    It is the newest deploy run that succeeded, as `stage2 deploy-report` picks it, once the
    dataset is frozen. A short-tier dataset also needs its reporting run, which makes its
    choice. The viewer finds the folder of the trace file by this run, so the two never name
    different runs.

    Basis: 3.2.11; T7; H-23; rule 1 of the deploy-report decision; UI-19.
    """
    short = models.require_tier(conn, cfg) == "short"
    _after_freeze(conn, cfg, ("report", "deploy") if short else ("deploy",))
    todo = ("report", "deploy") if short and _short_choice(conn) is None else ("deploy",)
    return _succeeded(conn, cfg, "deploy", todo)


def _after_freeze(
    conn: sqlite3.Connection, cfg: DatasetConfig, then: Sequence[str]
) -> tuple[str, models.Frozen]:
    """Return the tier and the freeze row, or refuse and name the commands up to `then`.

    Basis: T7; Stage 2 SPEC 4.5.
    """
    tier = models.require_tier(conn, cfg)
    frozen = models.read_freeze(conn)
    if frozen is None:
        raise models.no_freeze(conn, cfg, tier, then)
    return tier, frozen


def _short_choice(conn: sqlite3.Connection) -> tuple[str | None, str] | None:
    """Return the model that a short-tier dataset chose and the run that chose it.

    Basis: H-23; T11.
    """
    return conn.execute("SELECT selected_model, run_id FROM freeze_choice").fetchone()


def _succeeded(
    conn: sqlite3.Connection, cfg: DatasetConfig, step: str, todo: Sequence[str]
) -> models.Run:
    """Return the newest run of a step that succeeded, as `stage2 deploy-report` picks it.

    Basis: 3.2.11; rule 1 of the deploy-report decision.
    """
    row = conn.execute(
        "SELECT run_id FROM run WHERE stage = 2 AND step = ? AND status = 'succeeded'"
        " ORDER BY rowid DESC LIMIT 1",
        (step,),
    ).fetchone()
    if row is None:
        reason = f"stage2 {step} has no run that succeeded on {cfg.dataset_id}"
        raise models.missing_run(cfg, reason, *todo)
    return models.read_run(conn, row[0])


def _has_peak_split(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM split WHERE split_id = 'adversarial' AND skipped = 0"
    ).fetchone()
    return row is not None


def _no_peak_split(conn: sqlite3.Connection, cfg: DatasetConfig) -> Trace:
    """Return the note that stands for `seasonality` on a dataset with no adversarial split.

    Basis: 3.2.5; Stage 2 SPEC 4.7; T8.
    """
    (run_id,) = conn.execute("SELECT run_id FROM split WHERE split_id = 'reporting'").fetchone()
    return models.make_trace(
        cfg,
        "seasonality",
        "Seasonality: this dataset has no adversarial split",
        models.read_run(conn, run_id),
        functions=(),
        basis="Section 3.2.5; Stage 2 SPEC 4.7; T8",
        chain=("report", "deploy"),
        digests=("", ""),
        notes=[
            f"{cfg.dataset_id} has no adversarial split, so stage2 seasonality does not run on it"
            " and there is no gap to show."
        ],
    )


# What the tables and notes hold


def _mark(status: str, chosen: bool) -> str:
    """Return whether a scored model is the chosen one, with what its fit recorded.

    Basis: D2.9; D2.12.
    """
    if status == models.BASELINE:
        return status
    mark = "chosen" if chosen else "not chosen"
    if status == models.CANDIDATE:
        return mark
    return f"{mark}; {'did not converge' if status == models.EXCLUDED else status}"


def _by_customer(forecast: pd.DataFrame) -> pd.DataFrame:
    """Return the forecast sorted by customer key, then from the shortest horizon.

    Basis: UI-10.
    """
    place = forecast["horizon"].map(HORIZONS.index)
    ordered = forecast.assign(place=place).sort_values(["customer_key", "place"])
    return ordered[FORECAST_COLUMNS].reset_index(drop=True)


def _totals(horizons: Sequence[deploy_report.HorizonRow]) -> pd.DataFrame:
    """Return the totals, with `not available` for a mean or a CLV that no customer has.

    Only 12 months can have a CLV, so the other horizons keep it empty.

    Basis: T2.26; rule 3 of the deploy-report decision.
    """
    rows = []
    for horizon in horizons:
        row = asdict(horizon)
        expected = ["expected_spend_mean"]
        if horizon.horizon == "12_months":
            expected += ["clv_total", "clv_mean"]
        rows.append(row | {name: NOT_AVAILABLE for name in expected if row[name] is None})
    return pd.DataFrame(rows, columns=list(policy.TOTAL_COLUMNS), dtype=object)


def _settings_note(cfg: DatasetConfig, model: str, settings: Mapping[str, object]) -> str:
    annual, monthly = settings.get("annual_rate"), settings.get("monthly_discount_rate")
    rates = [f"{annual:.4%} a year"] if annual is not None else []
    rates += [f"{monthly:.4%} a month"] if monthly is not None else []
    return (
        f"Model: {model}. Discount rate: {', '.join(rates) or 'not recorded'}"
        f" ({settings.get('rate_status')}). Margin: {settings.get('margin')}. Currency:"
        f" {cfg.currency}."
    )


def _spend_note(year: deploy_report.HorizonRow, settings: Mapping[str, object]) -> str:
    """Say why spend and CLV are missing: for every customer, or for some of them.

    Basis: 3.2.6; T2.26; the Gamma-Gamma fallback of S2.6.
    """
    if not year.n_with_clv:
        reason = settings.get("deployment_monetary_fallback") or "no customer has a CLV value"
        what = "CLV is" if year.n_with_spend else "Spend and CLV are"
        return f"{what} {NOT_AVAILABLE}: {reason}."
    without = year.n_customers - year.n_with_clv
    return (
        f"{without:,} of {year.n_customers:,} customers have no CLV, and their cells are empty."
        " The spend model covers customers with a repeat purchase only."
    )
