"""Aggregate report of the newest S2.6 deployment run (S2.6 deploy report).

The report reads the rows `stage2 deploy` saved and fits nothing. It holds totals and means
per horizon only, never a customer row, minimum or maximum, and labels every figure as an
unvalidated deployment forecast. The reporting-calibration CLV rows that `deploy` also saves
are input for Stage 3 and stay out of it.

Basis: 3.2.6 (the unvalidated label), 3.2.11, 3.2.12, 3.3.1; Stage 2 SPEC 4.8; T2.24 to
T2.26; deploy-report decision of S2.6.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing, suppress
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from clvpipe.core import db, hashing, paths, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1.report import _redacted

REPORT_PREFIX = "stage2_deploy_run_"
LABEL = "unvalidated deployment forecast"
HORIZONS = ("30_days", "90_days", "12_months")
NOT_AVAILABLE = "not available"
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class HorizonRow:
    horizon: str
    horizon_weeks: float
    n_customers: int
    expected_txn_total: float
    expected_txn_mean: float
    p_alive_mean: float
    n_with_spend: int
    expected_spend_mean: float | None
    n_with_clv: int | None
    clv_total: float | None
    clv_mean: float | None


@dataclass(frozen=True)
class DeployReportResult:
    run_id: str
    deploy_run_id: str
    rows: tuple[HorizonRow, ...]
    report_json: Path
    report_markdown: Path


@dataclass(frozen=True)
class _Deploy:
    run_id: str
    git_commit: str
    model: str
    forecast: pd.DataFrame
    settings: dict[str, object]


def _mean(values: pd.Series) -> float | None:
    values = values.dropna()
    return float(values.mean()) if len(values) else None


def horizon_rows(forecast: pd.DataFrame) -> tuple[HorizonRow, ...]:
    """Total the saved deployment rows per horizon, refusing an incomplete set.

    Each of the three horizons must be present with one row per customer, the same customers
    and one horizon length. CLV is totalled for 12 months only; a horizon whose customers have
    no CLV gets None, never 0.

    Basis: Stage 2 SPEC 4.8; T2.26; rules 2 and 3 of the deploy-report decision.
    """
    present = set(forecast["horizon"]) if len(forecast) else set()
    if present != set(HORIZONS):
        raise IntegrityFailure("forecast", "the deployment run lacks one of the three horizons")
    customers = None
    rows = []
    for horizon in HORIZONS:
        part = forecast[forecast["horizon"] == horizon]
        keys = set(part["customer_key"])
        if len(keys) != len(part):
            raise IntegrityFailure("forecast", "a customer has two rows for one horizon")
        if customers is not None and keys != customers:
            raise IntegrityFailure("forecast", "the horizons cover different customers")
        customers = keys
        weeks = part["horizon_weeks"].unique()
        if len(weeks) != 1:
            raise IntegrityFailure("forecast", "a horizon has more than one length")
        n_with_clv = clv_total = clv_mean = None
        if horizon == "12_months":
            values = part["clv_amt"].dropna()
            n_with_clv = len(values)
            clv_total = float(values.sum()) if n_with_clv else None
            clv_mean = _mean(part["clv_amt"])
        rows.append(
            HorizonRow(
                horizon=horizon,
                horizon_weeks=float(weeks[0]),
                n_customers=len(part),
                expected_txn_total=float(part["expected_txn"].sum()),
                expected_txn_mean=float(part["expected_txn"].mean()),
                p_alive_mean=float(part["p_alive"].mean()),
                n_with_spend=int(part["expected_spend_amt"].notna().sum()),
                expected_spend_mean=_mean(part["expected_spend_amt"]),
                n_with_clv=n_with_clv,
                clv_total=clv_total,
                clv_mean=clv_mean,
            )
        )
    return tuple(rows)


def _full_feature_count(conn: sqlite3.Connection, run_id: str) -> int:
    return conn.execute(
        "SELECT count(*) FROM customer_full_features WHERE run_id = ?", (run_id,)
    ).fetchone()[0]


def _settings(conn: sqlite3.Connection, cfg: DatasetConfig, run_id: str) -> dict[str, object]:
    """Read the deploy run's settings file only if it matches its artifact row.

    Basis: 3.2.11; rule 4 of the deploy-report decision.
    """
    row = conn.execute(
        "SELECT rel_path, sha256 FROM artifact WHERE run_id = ? AND kind = 'report_json'"
        " AND rel_path LIKE '%\\_settings.json' ESCAPE '\\'",
        (run_id,),
    ).fetchone()
    if row is None:
        raise IntegrityFailure("deployment_settings", "the deploy run has no settings file")
    base = paths.dataset_dir(cfg).resolve()
    path = (base / row[0]).resolve()
    if not path.is_relative_to(base) or not path.is_file() or hashing.sha256_file(path) != row[1]:
        raise IntegrityFailure(
            "deployment_settings", "the deploy run's settings file is missing or changed"
        )
    return json.loads(path.read_text(encoding="utf-8"))


def _read_deploy(conn: sqlite3.Connection, cfg: DatasetConfig) -> _Deploy:
    """Read the newest succeeded deploy run, its rows and its settings, or refuse.

    Basis: rules 1 to 4 of the deploy-report decision.
    """
    run = conn.execute(
        "SELECT run_id, git_commit FROM run WHERE dataset_id = ? AND stage = 2"
        " AND step = 'deploy' AND status = 'succeeded' ORDER BY rowid DESC LIMIT 1",
        (cfg.dataset_id,),
    ).fetchone()
    if run is None:
        raise IntegrityFailure(
            "deployment",
            f"no succeeded deploy run; run `python -m clvpipe stage2 deploy --dataset"
            f" {cfg.dataset_id} --seed 0` first",
        )
    run_id, commit = run
    forecast = pd.read_sql_query(
        "SELECT fit_id, horizon, horizon_weeks, customer_key, expected_txn, p_alive,"
        " expected_spend_amt, clv_amt FROM forecast WHERE run_id = ? AND split_id = 'full'"
        " AND label = 'deployment_unvalidated'",
        conn,
        params=(run_id,),
    )
    fit_ids = forecast["fit_id"].unique()
    if len(fit_ids) != 1:
        raise IntegrityFailure("forecast", "the deploy run's rows do not name one fit")
    model = conn.execute(
        "SELECT model FROM model_fit WHERE fit_id = ? AND run_id = ?", (int(fit_ids[0]), run_id)
    ).fetchone()
    if model is None:
        raise IntegrityFailure("model_fit", "the deployment fit is missing")
    return _Deploy(run_id, commit, model[0], forecast, _settings(conn, cfg, run_id))


def _report_data(
    cfg: DatasetConfig,
    run_id: str,
    run_commit: str,
    source: _Deploy,
    rows: Sequence[HorizonRow],
) -> dict[str, object]:
    """Gather the report's aggregate figures, both commits, the rate and the label.

    A CLV that no customer has carries the deploy run's fallback reason, never 0.

    Basis: 3.2.6; Stage 2 SPEC 4.8; S2.6 Gamma-Gamma fallback; rule 7 of the deploy-report
    decision.
    """
    settings = source.settings
    twelve = rows[-1]
    reason = None
    if not twelve.n_with_clv:
        reason = settings.get("deployment_monetary_fallback") or "no customer has a CLV value"
    return {
        "label": LABEL,
        "increment": "S2.6",
        "dataset_id": cfg.dataset_id,
        "currency": cfg.currency,
        "run_id": run_id,
        "git_commit": run_commit,
        "deploy_run_id": source.run_id,
        "deploy_git_commit": source.git_commit,
        "model": source.model,
        "annual_rate": settings.get("annual_rate"),
        "monthly_discount_rate": settings.get("monthly_discount_rate"),
        "rate_status": settings.get("rate_status"),
        "margin": settings.get("margin"),
        "customers_without_clv": twelve.n_customers - (twelve.n_with_clv or 0),
        "clv_unavailable_reason": reason,
        "rows": [{"label": LABEL, **asdict(row)} for row in rows],
    }


def _figure(value: float | int | None, digits: int = 2) -> str:
    if value is None:
        return NOT_AVAILABLE
    if isinstance(value, int):
        return str(value)
    return f"{value:,.{digits}f}"


def _markdown(data: Mapping[str, object]) -> str:
    """Render the report as Markdown, with the label in the title and in every table row.

    Basis: 3.2.6; 3.3.1; Stage 2 SPEC 4.8; rule 7 of the deploy-report decision.
    """
    annual = data["annual_rate"]
    monthly = data["monthly_discount_rate"]
    lines = [
        f"# Unvalidated deployment forecast: {data['dataset_id']}",
        "",
        "Every figure below is an unvalidated deployment forecast: the full-window refit has"
        " no holdout to score it against.",
        "",
        f"- Report run: {data['run_id']} (commit {data['git_commit']})",
        f"- Deploy run: {data['deploy_run_id']} (commit {data['deploy_git_commit']})",
        f"- Model: {data['model']}; currency {data['currency']}; margin {data['margin']}",
        "- Discount rate: "
        + (f"{annual:.4%} a year, " if annual is not None else "")
        + (f"{monthly:.4%} a month" if monthly is not None else NOT_AVAILABLE)
        + f" ({data['rate_status']})",
        f"- Customers without a 12-month CLV: {data['customers_without_clv']}",
    ]
    if data["clv_unavailable_reason"] is not None:
        lines.append(f"- CLV {NOT_AVAILABLE}: {data['clv_unavailable_reason']}")
    lines += [
        "",
        "| Horizon | Weeks | Customers | Expected transactions | Mean per customer"
        " | Mean P(alive) | With spend | Mean expected spend | With CLV | CLV total | CLV mean"
        " | Label |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in data["rows"]:
        with_clv = "" if row["horizon"] != "12_months" else _figure(row["n_with_clv"])
        clv_total = "" if row["horizon"] != "12_months" else _figure(row["clv_total"])
        clv_mean = "" if row["horizon"] != "12_months" else _figure(row["clv_mean"])
        lines.append(
            f"| {row['horizon']} | {row['horizon_weeks']:.2f} | {row['n_customers']}"
            f" | {_figure(row['expected_txn_total'])} | {_figure(row['expected_txn_mean'], 4)}"
            f" | {_figure(row['p_alive_mean'], 4)} | {row['n_with_spend']}"
            f" | {_figure(row['expected_spend_mean'])} | {with_clv} | {clv_total}"
            f" | {clv_mean} | {row['label']} |"
        )
    return "\n".join(lines) + "\n"


def _write_report(
    conn: sqlite3.Connection, cfg: DatasetConfig, data: dict[str, object], written: list[Path]
) -> tuple[Path, Path]:
    """Write and record the JSON and Markdown report; each path joins `written` first.

    Basis: 3.2.11, 3.3.1; rule 5 of the deploy-report decision.
    """
    run_id = str(data["run_id"])
    folder = paths.reports_dir(cfg)
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / f"{REPORT_PREFIX}{run_id}.json"
    markdown_path = folder / f"{REPORT_PREFIX}{run_id}.md"
    written.append(json_path)
    json_path.write_bytes(
        (
            json.dumps(
                _redacted(data), sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False
            )
            + "\n"
        ).encode("utf-8")
    )
    written.append(markdown_path)
    markdown_path.write_bytes(_markdown(_redacted(data)).encode("utf-8"))
    base = paths.dataset_dir(cfg)
    registry.record_artifact(conn, run_id, json_path, "report_json", base)
    registry.record_artifact(conn, run_id, markdown_path, "report_md", base)
    return json_path, markdown_path


def _write_failure(exc: OSError) -> IntegrityFailure:
    """Name a failed write without its path, which can hold the account folder.

    Basis: 3.3.1; SD-63; SD-68.
    """
    reason = f"{type(exc).__name__}, errno {exc.errno}" if exc.errno else type(exc).__name__
    return IntegrityFailure(
        "deploy_report_files", f"a file of the deploy report could not be written ({reason})"
    )


def write_deploy_report(cfg: DatasetConfig, *, seed: int = 0) -> DeployReportResult:
    """Write the aggregate report of the newest succeeded deploy run and record it.

    Every check runs before the run row, so a refusal leaves no run behind. The report may
    run on a later commit than the deploy run, because it fits nothing; it names both.
    It never opens the sealed file or the full-window customer rows. It needs a clean tree:
    there is no `allow_dirty`, as for `stage2 report` and `stage2 seasonality`, so the
    `--allow-dirty` help that SD-122 pins in `core/cli.py` stays as it is.

    Basis: Stage 2 SPEC 4.8; 3.2.11, 3.2.12, 3.3.1; T2.26; deploy-report decision of S2.6.
    """
    with closing(db.open_main(cfg, readonly=True)) as conn:
        source = _read_deploy(conn, cfg)
        rows = horizon_rows(source.forecast)
        expected = _full_feature_count(conn, source.run_id)
    if rows[0].n_customers != expected:
        raise IntegrityFailure(
            "customer_full_features",
            "the deployment rows and customer_full_features count different customers",
        )
    resolved = {"dataset": cfg.model_dump(mode="json"), "deploy_run_id": source.run_id}
    with registry.run_context(
        cfg,
        stage=2,
        step="deploy_report",
        increment="S2.6",
        resolved_config=resolved,
        seed=seed,
    ) as run:
        (commit,) = run.conn.execute(
            "SELECT git_commit FROM run WHERE run_id = ?", (run.run_id,)
        ).fetchone()
        data = _report_data(cfg, run.run_id, commit, source, rows)
        written: list[Path] = []
        try:
            with db.transaction(run.conn):
                report_json, report_markdown = _write_report(run.conn, cfg, data, written)
        except BaseException as exc:
            for path in written:
                with suppress(OSError):
                    path.unlink(missing_ok=True)
            if isinstance(exc, OSError):
                raise _write_failure(exc) from None
            raise
        log.info("%s: deploy report written for run %s", cfg.dataset_id, source.run_id)
        return DeployReportResult(run.run_id, source.run_id, rows, report_json, report_markdown)
