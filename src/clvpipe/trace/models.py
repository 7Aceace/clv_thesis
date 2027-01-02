"""The steps from the CDNOW gate to the freeze, as Stage 2 recorded them.

Each step reads the main file and nothing else: it fits nothing, scores nothing and never opens
the sealed file. Once a dataset is frozen, `fit` and `validate` show the runs that the freeze row
names. Before that they show the newest run, which must have succeeded on the current data.

The model libraries take seconds to load, so `stage2.gate` and `stage2.validation` are imported
only where they are used. `trace.results` shares the functions without an underscore.
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from clvpipe.core import db, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import GateRefused, IntegrityFailure
from clvpipe.trace import policy
from clvpipe.trace.checks import frame_digest
from clvpipe.trace.model import Table, Trace, TraceRefused, Withheld

CANDIDATE, BASELINE = "candidate", "baseline"
EXCLUDED = "excluded: did not converge"
NO_PARAMETERS = "skipped: no usable fit parameters"
INVALID_FORECAST = "skipped: its forecast was invalid"
HIDDEN = "The forecast of each customer beside the actual stays hidden until the freeze"
METRICS = ("predictor", "mae", "rmse", "spearman", "n_scored", "n_new_excluded", "status")


@dataclass(frozen=True)
class Run:
    """One recorded run: its ID, its commit and its place in the run ledger.

    Basis: Table 3.12 (`run`).
    """

    run_id: str
    commit: str
    place: int


@dataclass(frozen=True)
class Frozen:
    """The freeze row, with its evidence read from JSON.

    Basis: Table 3.12 (`freeze`); T7.
    """

    run: Run
    model: str | None
    fit_id: int | None
    rule: str
    evidence: dict[str, object]


def gate(cfg: DatasetConfig, config_dir: Path | None = None) -> Trace:
    """Show the 30 checks of the gate pass that every other fit relies on.

    `stage2.gate.require_gate` decides which pass that is, and refuses an outdated one.

    Basis: 3.2.1.3; Table 3.12 (`gate_check`); D2.1; decision 22 of S2.1c.
    """
    if cfg.role != "gate":
        raise TraceRefused(
            f"The gate runs on cdnow, not on {cfg.dataset_id}."
            f" Run {_command('trace gate', 'cdnow')}"
        )
    from clvpipe.stage2.gate import require_gate

    try:
        found = require_gate(config_dir=config_dir)
    except GateRefused as exc:
        raise TraceRefused(str(exc)) from exc
    with closing(db.open_main(cfg, readonly=True)) as conn:
        run = read_run(conn, found.run_id)
        checks = read_frame(
            conn,
            "SELECT f.model, f.method, c.param, c.published, c.estimate, c.difference,"
            " c.tolerance, c.tolerance_kind, c.passed"
            " FROM gate_check c JOIN model_fit f USING (fit_id)"
            " WHERE c.run_id = ? ORDER BY c.fit_id, c.rowid",
            run.run_id,
        )
        read = read_frame(
            conn,
            "SELECT x, t_x, t_cal FROM customer_calib WHERE split_id = 'gate'"
            " ORDER BY x, t_x, t_cal",
        )
    checks["passed"] = _truth(checks["passed"])
    return make_trace(
        cfg,
        "gate",
        "Gate: the group's estimates beside the published CDNOW values",
        run,
        functions=("gate.run_gate", "gate.compare", "gate.require_gate"),
        basis="Section 3.2.1.3; Table 3.12 (gate_check); D2.1",
        chain=(None, None),
        digests=(frame_digest(read), frame_digest(checks)),
        tables=[policy.make_score_table("checks", checks)],
        notes=["A parameter has a relative tolerance and a log-likelihood an absolute one."],
    )


def fit(cfg: DatasetConfig, config_dir: Path | None = None) -> Trace:
    """Show each research fit with its parameters and starts, the trigger and independence.

    A note names the gate run whose pass the fits used, as `model_fit.gate_run_id` records it.

    Basis: 3.2.1.3; 3.2.4; Table 3.6; Table 3.12 (`model_fit`, `model_param`); D2.3; D2.4; D2.12.
    """
    with closing(db.open_main(cfg, readonly=True)) as conn:
        tier = require_tier(conn, cfg)
        run = _fit_run(conn, cfg, read_freeze(conn))
        fits = read_frame(
            conn,
            "SELECT split_id, model, converged, loglik, n_customers, starts, gate_run_id"
            " FROM model_fit WHERE run_id = ? AND label = 'research' AND method = 'map'"
            " ORDER BY fit_id",
            run.run_id,
        )
        params = read_frame(
            conn,
            "SELECT f.split_id, f.model, p.param, p.estimate"
            " FROM model_param p JOIN model_fit f USING (fit_id)"
            " WHERE f.run_id = ? AND f.label = 'research' AND f.method = 'map'"
            " ORDER BY p.fit_id, p.rowid",
            run.run_id,
        )
        trigger = read_frame(
            conn,
            "SELECT model, share_x0, threshold, enabled FROM model_trigger WHERE run_id = ?",
            run.run_id,
        )
        independence = read_frame(
            conn,
            "SELECT split_id, n_customers, pearson_r, ci_low, ci_high, passed, reason"
            " FROM independence_check WHERE run_id = ? ORDER BY check_id",
            run.run_id,
        )
        read = read_frame(
            conn,
            "SELECT split_id, customer_key, x, t_x, t_cal, m_x_amt FROM customer_calib"
            " WHERE split_id IN ('selection', 'reporting') ORDER BY split_id, customer_key",
        )
        output = _fits_digest(conn, run)
    gate_runs = set(fits["gate_run_id"])
    if not gate_runs:
        raise IntegrityFailure("trace_fits", "the shown run has no research fits")
    if len(gate_runs) != 1:
        raise IntegrityFailure("trace_fits", "the shown fits do not name one gate run")
    starts = _starts(fits)
    fits["status"] = [_status(*row) for row in zip(fits["converged"], fits["starts"], strict=True)]
    fits["converged"] = _truth(fits["converged"])
    # The status stands beside the model, because a narrow terminal leaves out the last columns.
    fits = fits[["split_id", "model", "status", "converged", "loglik", "n_customers"]]
    trigger["enabled"] = _truth(trigger["enabled"])
    independence["passed"] = _truth(independence["passed"])
    notes = [
        f"The fits used the pass of gate run {gate_runs.pop()[:12]}. On the same data folder, this"
        " command shows the same run, unless the gate has run again since or no longer passes:"
        f" {_command('trace gate', 'cdnow')}",
        "The rule chooses among the transaction models only. Gamma-Gamma is the spend model.",
    ]
    finite = params["estimate"].map(math.isfinite).astype(bool)
    if not finite.all():
        params["estimate"] = params["estimate"].where(finite, None)
        notes.append(f"params: {int((~finite).sum())} estimates are empty: they are not finite.")
    return make_trace(
        cfg,
        "fit",
        "Fit: every model, with its parameters and its five starts",
        run,
        functions=(
            "research.run_research_fits",
            "research.mbgnbd_enabled",
            "research.gamma_gamma_independence",
            "research.fit_research_map",
        ),
        basis="Sections 3.2.1.3 and 3.2.4; Table 3.6; D2.3; D2.4; D2.12",
        chain=("rfmt", "validate" if tier == "long" else "freeze"),
        digests=(frame_digest(read), output),
        tables=[
            policy.make_score_table("fits", fits),
            policy.make_score_table("params", params),
            policy.make_score_table("starts", starts),
            policy.make_score_table("trigger", trigger),
            policy.make_score_table("independence", independence),
        ],
        notes=notes,
    )


def validate(cfg: DatasetConfig, config_dir: Path | None = None) -> Trace:
    """Show the selection-origin scores, and each customer's forecast beside the actual.

    The customer table of a public or seller dataset is withheld until its freeze. A short-tier
    dataset has no selection split, so its trace is a note.

    Basis: 3.2.6; Stage 2 SPEC 4.4; Table 3.12 (`validation_metric`); H-23; SD-126; SD-127; UI-19.
    """
    with closing(db.open_main(cfg, readonly=True)) as conn:
        run = validate_run(conn, cfg)
        if require_tier(conn, cfg) == "short":
            return _no_selection(cfg, run)
        frozen = read_freeze(conn)
        fitted = _fit_run(conn, cfg, frozen, then=("validate",))
        metrics = score_rows(conn, run, fitted, "selection")
        classification = class_rows(conn, run, "selection")
        tables = [
            policy.make_score_table("metrics", metrics),
            policy.make_score_table("classification", classification),
        ]
        forecast = _forecast(conn, fitted)
        withheld, notes = None, []
        if cfg.role == "synthetic" or frozen is not None:
            shown = customer_table(cfg, conn, "forecast", forecast)
            tables.append(shown)
            notes = cut_notes([shown])
        else:
            withheld = Withheld(HIDDEN, None, {"forecast": len(forecast)})
        digests = _fits_digest(conn, fitted), _scores_digest(conn, run)
    return make_trace(
        cfg,
        "validate",
        "Validate: the forecasts beside what the customers did",
        run,
        functions=(
            "validation.run_selection_validation",
            "metrics.mae",
            "metrics.rmse",
            "metrics.spearman",
            "metrics.confusion",
        ),
        basis="Section 3.2.6; Equations 28 and 29; D2.5; D2.6",
        chain=("fit", "freeze"),
        digests=digests,
        tables=tables,
        withheld=withheld,
        notes=notes,
    )


def freeze(cfg: DatasetConfig, config_dir: Path | None = None) -> Trace:
    """Show the candidates, who is excluded and why, the rule and the choice.

    A short-tier dataset freezes no model. Its choice and its scores come from the one reporting
    run that `freeze_choice` names.

    Basis: 3.2.5; 3.2.6; Table 3.12 (`freeze`, `freeze_choice`); D2.9; D2.12; H-23; T7; T11.
    """
    with closing(db.open_main(cfg, readonly=True)) as conn:
        tier = require_tier(conn, cfg)
        frozen = read_freeze(conn)
        if frozen is None:
            raise no_freeze(conn, cfg, tier)
        fitted = read_run(conn, str(frozen.evidence["fit_run_id"]))
        chosen, scores, notes = (frozen.model, frozen.fit_id), {}, [f"Rule: {frozen.rule}"]
        if tier == "short":
            chosen, scores, note = _short_choice(conn, cfg)
            notes.append(note)
            received = _fits_digest(conn, fitted)
        else:
            received = _scores_digest(conn, read_run(conn, str(frozen.evidence["metric_run_id"])))
        rows = []
        for entry in frozen.evidence["candidates"]:
            model, converged, starts = _one(
                conn,
                "SELECT model, converged, starts FROM model_fit WHERE fit_id = ?",
                entry["fit_id"],
                "a fit that the freeze names is not in the main file",
            )
            mae = entry.get("mae") if tier == "long" else scores.get(entry["fit_id"])
            status = _status(converged, starts)
            rows.append((model, entry["fit_id"], bool(converged), mae, status))
        share, threshold, enabled = _one(
            conn,
            "SELECT share_x0, threshold, enabled FROM model_trigger WHERE run_id = ?",
            fitted.run_id,
            "the MBG/NBD trigger of the frozen fits is not in the main file",
        )
    if not enabled:
        notes.append(
            f"MBG/NBD was not fitted: {share:.1%} of the customers have no repeat purchase, and"
            f" the trigger needs more than {threshold:.0%} (D2.3)."
        )
    candidates = _rows(("model", "fit_id", "converged", "mae", "status"), rows)
    choice = _rows(("selected_model", "selected_fit_id", "rule"), [(*chosen, frozen.rule)])
    # One code for both tables: the one row of the choice stands beside the first candidate, and
    # its columns are empty beside the others.
    output = frame_digest(pd.concat([candidates, choice], axis=1))
    return make_trace(
        cfg,
        "freeze",
        "Freeze: the candidates, the rule and the choice",
        frozen.run,
        functions=(
            "selection.select_and_freeze",
            "selection.choose",
            *(["selection.record_choice"] if tier == "short" else []),
        ),
        basis="Section 3.2.6; D2.9; D2.12" + ("; H-23; T11" if tier == "short" else ""),
        chain=("validate" if tier == "long" else "fit", "report"),
        digests=(received, output),
        tables=[
            policy.make_score_table("candidates", candidates),
            policy.make_score_table("choice", choice),
        ],
        notes=notes,
    )


# Which run is shown


def require_tier(conn: sqlite3.Connection, cfg: DatasetConfig) -> str:
    """Return the tier of a dataset that Stage 2 fits, or refuse.

    Basis: 3.2.5; Table 3.12 (`dataset.tier`); D1.6; SD-82.
    """
    (tier,) = conn.execute("SELECT tier FROM dataset").fetchone()
    if tier not in ("long", "short"):
        raise TraceRefused(
            f"{cfg.dataset_id} has tier {tier or 'unset'}, and Stage 2 fits, scores and freezes"
            " models for the tiers long and short only. There is nothing to show."
        )
    return str(tier)


def read_run(conn: sqlite3.Connection, run_id: str) -> Run:
    """Return a run that the main file names, or stop when its ledger does not hold it.

    Basis: Table 3.12 (`run`); 3.2.11.
    """
    row = conn.execute(
        "SELECT run_id, git_commit, rowid FROM run WHERE run_id = ?", (run_id,)
    ).fetchone()
    if row is None:
        raise IntegrityFailure("trace_run", "a run that the main file names is not in its ledger")
    return Run(*row)


def read_freeze(conn: sqlite3.Connection) -> Frozen | None:
    """Return the freeze row, or None before the freeze.

    Basis: Table 3.12 (`freeze`); T7.
    """
    if not db.has_freeze(conn):
        return None
    run_id, model, fit_id, rule, evidence = conn.execute(
        "SELECT run_id, selected_model, selected_fit_id, rule, evidence FROM freeze"
    ).fetchone()
    return Frozen(read_run(conn, run_id), model, fit_id, rule, json.loads(evidence))


def _fit_run(
    conn: sqlite3.Connection, cfg: DatasetConfig, frozen: Frozen | None, then: Sequence[str] = ()
) -> Run:
    """Return the fit run of the freeze, or the newest one; `then` names the later commands.

    Basis: T5; T7; decision 2 of S2.3b.
    """
    if frozen is not None:
        return read_run(conn, str(frozen.evidence["fit_run_id"]))
    (stage1,) = conn.execute("SELECT max(rowid) FROM run WHERE stage = 1").fetchone()
    return newest_run(conn, cfg, "fit", stage1 or 0, "its Stage 1 run", then)


def _metric_run(
    conn: sqlite3.Connection,
    cfg: DatasetConfig,
    frozen: Frozen | None,
    fitted: Run,
    then: Sequence[str] = (),
) -> Run:
    if frozen is not None:
        return read_run(conn, str(frozen.evidence["metric_run_id"]))
    return newest_run(conn, cfg, "validate", fitted.place, "the newest fits", then)


def validate_run(conn: sqlite3.Connection, cfg: DatasetConfig) -> Run:
    """Return the run that `trace validate` shows, or refuse as it does.

    After the freeze it is the validate run that the freeze names. Before it, it is the newest
    validate run, which must have succeeded and follow the newest fits. A short-tier dataset has
    no validate run, so its note shows the Stage 1 run that made the reporting split. The viewer
    finds the folder of the trace file by this run, so the two never name different runs.

    Basis: T5; T7; 3.2.5; H-23; decision 2 of S2.3b; UI-19.
    """
    if require_tier(conn, cfg) == "short":
        (run_id,) = conn.execute("SELECT run_id FROM split WHERE split_id = 'reporting'").fetchone()
        return read_run(conn, run_id)
    frozen = read_freeze(conn)
    fitted = _fit_run(conn, cfg, frozen, then=("validate",))
    return _metric_run(conn, cfg, frozen, fitted)


def newest_run(
    conn: sqlite3.Connection,
    cfg: DatasetConfig,
    step: str,
    after: int,
    earlier: str,
    then: Sequence[str],
) -> Run:
    """Return the newest run of a Stage 2 step, when it succeeded and follows `after`.

    Otherwise the refusal names the command that makes it, and the commands after that one.

    Basis: 3.2.11; T5; R3 of S2.1c.
    """
    row = conn.execute(
        "SELECT run_id, git_commit, rowid, status FROM run WHERE stage = 2 AND step = ?"
        " ORDER BY rowid DESC LIMIT 1",
        (step,),
    ).fetchone()
    if row is None:
        reason = f"stage2 {step} has not run on {cfg.dataset_id}"
    elif row[3] != "succeeded":
        reason = f"The newest run of stage2 {step} on {cfg.dataset_id} is {row[3]}"
    elif row[2] < after:
        reason = f"The newest run of stage2 {step} on {cfg.dataset_id} is older than {earlier}"
    else:
        return Run(*row[:3])
    raise missing_run(cfg, reason, step, *then)


def missing_run(cfg: DatasetConfig, reason: str, *steps: str) -> TraceRefused:
    """Return the refusal that gives a reason and the Stage 2 commands to run, in order.

    Basis: 3.2.11; docs/redefense/RD-1_PLAN.md.
    """
    todo = ", then ".join(_command(f"stage2 {step}", cfg.dataset_id) for step in steps)
    return TraceRefused(f"{reason}. Run {todo}")


def _command(words: str, dataset_id: str) -> str:
    return f"python -m clvpipe {words} --dataset {dataset_id}"


def no_freeze(
    conn: sqlite3.Connection, cfg: DatasetConfig, tier: str, then: Sequence[str] = ()
) -> TraceRefused:
    """Return the refusal of a dataset with no freeze, naming every command still missing.

    `then` names the commands that follow the freeze.

    Basis: Stage 2 SPEC 4.5; decision 2 of S2.3b.
    """
    later = ("validate", "freeze") if tier == "long" else ("freeze",)
    fitted = _fit_run(conn, cfg, None, then=(*later, *then))
    if tier == "long":
        _metric_run(conn, cfg, None, fitted, then=("freeze", *then))
    return missing_run(cfg, f"stage2 freeze has not run on {cfg.dataset_id}", "freeze", *then)


# What the tables hold


def _one(conn: sqlite3.Connection, sql: str, value: object, problem: str) -> tuple:
    """Return the one row that the freeze relies on, or stop with `problem` when it is gone.

    Basis: Table 3.13; T7.
    """
    row = conn.execute(sql, (value,)).fetchone()
    if row is None:
        raise IntegrityFailure("trace_freeze", problem)
    return row


def read_frame(conn: sqlite3.Connection, sql: str, *values: object) -> pd.DataFrame:
    """Return a query's rows as stored: a whole number beside a NULL stays a whole number.

    Basis: FRAMES.md rule 3.
    """
    found = conn.execute(sql, values)
    return _rows([column[0] for column in found.description], found.fetchall())


def _rows(columns: Sequence[str], rows: Sequence[Sequence[object]]) -> pd.DataFrame:
    return pd.DataFrame(rows, columns=list(columns), dtype=object)


def _truth(column: pd.Series) -> pd.Series:
    """Return a 0 or 1 column as false or true, with a NULL kept."""
    values = [None if value is None else bool(value) for value in column]
    return pd.Series(values, index=column.index, dtype=object)


def _status(converged: int, starts: str) -> str:
    """Return whether the rule may choose a fit, with the fallback that the run recorded.

    Only the fixed start of a fallback is kept, because the rest can be a library's own message.

    Basis: D2.12; T3.
    """
    if converged:
        return CANDIDATE
    fallback = json.loads(starts).get("fallback")
    return f"{EXCLUDED} ({fallback.split(':')[0]})" if fallback else EXCLUDED


def _starts(fits: pd.DataFrame) -> pd.DataFrame:
    """Return one row per fit, attempt and parameter: where the search began and what it gave.

    `core.hashing.canonical_json` stores every float as `float.hex`, which keeps each bit.

    Basis: D2.12; Table 3.12 (`model_fit.starts`).
    """
    rows = []
    for split_id, model, text in fits[["split_id", "model", "starts"]].itertuples(index=False):
        for number, attempt in enumerate(json.loads(text)["attempts"]):
            loglik = _number(attempt["loglik"])
            rows += [
                (split_id, model, number, param, _number(value), loglik, attempt["success"])
                for param, value in attempt["start"].items()
            ]
    return _rows(("split_id", "model", "attempt", "param", "start", "loglik", "success"), rows)


def _number(text: str | None) -> float | None:
    return None if text is None else float.fromhex(text)


def class_rows(conn: sqlite3.Connection, run: Run, split_id: str) -> pd.DataFrame:
    """Return the classification table that one run recorded for a split.

    Basis: 3.2.6; Table 3.12 (`classification_metric`); D2.6.
    """
    return read_frame(
        conn,
        "SELECT predictor, threshold, hiatus_months, tp, fp, tn, fn FROM classification_metric"
        " WHERE run_id = ? AND split_id = ? ORDER BY metric_id",
        run.run_id,
        split_id,
    )


def score_rows(conn: sqlite3.Connection, run: Run, fitted: Run, split_id: str) -> pd.DataFrame:
    """Return the scores that one run recorded for a split, with each fit it skipped and why.

    The database does not store the reason. `stage2.validation` skips a fit that did not
    converge when its parameters are unusable, or else when its forecast is invalid. Only
    persistence has no fit: `validation_metric` allows no other row without one, and one row of
    each predictor in a run, so no score replaces another here.

    Basis: Stage 2 SPEC 4.4; D2.12; H-22; T5.
    """
    scores = {
        row[0]: row[1:]
        for row in conn.execute(
            "SELECT fit_id, mae, rmse, spearman, n_scored, n_new_excluded FROM validation_metric"
            " WHERE run_id = ? AND split_id = ?",
            (run.run_id, split_id),
        )
    }
    fits = conn.execute(
        "SELECT fit_id, model, converged FROM model_fit WHERE run_id = ? AND label = 'research'"
        " AND method = 'map' AND split_id = ? AND model <> 'gamma_gamma'"
        " ORDER BY fit_id",
        (fitted.run_id, split_id),
    ).fetchall()
    if set(scores) - {None} - {fit_id for fit_id, _, _ in fits} or None not in scores:
        raise IntegrityFailure(
            "trace_scores", "the scores are not those of the shown fits and persistence"
        )
    rows = []
    for fit_id, model, converged in fits:
        if fit_id in scores:
            rows.append((model, *scores[fit_id], CANDIDATE if converged else EXCLUDED))
        elif converged:
            raise IntegrityFailure("trace_scores", f"the converged {model} fit has no score")
        else:
            rows.append((model, *[None] * 5, _skipped(conn, fit_id)))
    return _rows(METRICS, [*rows, ("persistence", *scores[None], BASELINE)])


def _skipped(conn: sqlite3.Connection, fit_id: int) -> str:
    from clvpipe.stage2.validation import usable_parameters

    params = dict(
        conn.execute("SELECT param, estimate FROM model_param WHERE fit_id = ?", (fit_id,))
    )
    return INVALID_FORECAST if usable_parameters(params) else NO_PARAMETERS


def _forecast(conn: sqlite3.Connection, fitted: Run) -> pd.DataFrame:
    """Return each selection forecast of the fits beside the customer's actual count.

    The rows are found by their fit: a second validation run of the same fits reuses the
    forecasts that an earlier run saved.

    Basis: Table 3.12 (`forecast`, `holdout_actual`); T4; T5; UI-10.
    """
    found = read_frame(
        conn,
        "SELECT m.model, f.customer_key, f.expected_txn, a.y AS actual"
        " FROM forecast f JOIN model_fit m ON m.fit_id = f.fit_id"
        " LEFT JOIN holdout_actual a"
        " ON a.split_id = f.split_id AND a.customer_key = f.customer_key"
        " WHERE m.run_id = ? AND f.split_id = 'selection' AND f.horizon = 'holdout'"
        " ORDER BY f.customer_key, f.fit_id",
        fitted.run_id,
    )
    if found["actual"].isna().any():
        raise IntegrityFailure("trace_scores", "a forecast has no actual beside it")
    return found


def customer_table(
    cfg: DatasetConfig, conn: sqlite3.Connection, name: str, frame: pd.DataFrame
) -> Table:
    """Return a table of one or more rows per customer, by the seller rules for a seller dataset.

    The caller decides first that the rows may be shown.

    Basis: SD-126; SD-127; UI-19.
    """
    if cfg.role == "local":
        return policy.make_local_table(name, frame, conn=conn)
    return policy.make_table(policy.Policy("all"), name, frame, day=None)[0]


def cut_notes(tables: Sequence[Table]) -> list[str]:
    """Return a note for each table that keeps fewer rows than it has.

    Basis: SD-126; docs/redefense/RD-1_PLAN.md.
    """
    return [
        f"{t.name}: the first {len(t.rows):,} rows are kept of {t.rows_total:,}."
        for t in tables
        if len(t.rows) < t.rows_total
    ]


def _short_choice(
    conn: sqlite3.Connection, cfg: DatasetConfig
) -> tuple[tuple[str | None, int | None], dict[int, float], str]:
    """Return the short tier's model and fit, the MAE of each fit in that run, and a note.

    Basis: H-23; T11.
    """
    row = conn.execute(
        "SELECT selected_model, selected_fit_id, run_id FROM freeze_choice"
    ).fetchone()
    if row is None:
        command = _command("stage2 report", cfg.dataset_id)
        return (None, None), {}, f"No model has been chosen yet. This command chooses it: {command}"
    scores = dict(
        conn.execute(
            "SELECT fit_id, mae FROM validation_metric"
            " WHERE run_id = ? AND split_id = 'reporting' AND fit_id IS NOT NULL",
            (row[2],),
        )
    )
    note = (
        f"stage2 report chose the model in run {row[2][:12]}. The scores are of that run, on the"
        " same months that the model was chosen on."
    )
    return (row[0], row[1]), scores, note


# The trace


def _fits_digest(conn: sqlite3.Connection, run: Run) -> str:
    """Identify what `fit` passes on: the fits of a run and their parameters."""
    return frame_digest(
        read_frame(
            conn,
            "SELECT f.fit_id, f.split_id, f.model, f.converged, f.loglik, f.n_customers, p.param,"
            " p.estimate FROM model_fit f LEFT JOIN model_param p USING (fit_id)"
            " WHERE f.run_id = ? AND f.label = 'research' AND f.method = 'map'"
            " ORDER BY f.fit_id, p.param",
            run.run_id,
        )
    )


def _scores_digest(conn: sqlite3.Connection, run: Run) -> str:
    """Identify what `validate` passes on: the selection-origin errors of a run."""
    return frame_digest(
        read_frame(
            conn,
            "SELECT predictor, fit_id, mae, rmse, spearman, n_scored, n_new_excluded"
            " FROM validation_metric WHERE run_id = ? AND split_id = 'selection'"
            " ORDER BY predictor",
            run.run_id,
        )
    )


def _no_selection(cfg: DatasetConfig, run: Run) -> Trace:
    """Return the note that stands for `validate` on a short-tier dataset.

    `run` is the Stage 1 run that made the reporting split (`validate_run`).

    Basis: 3.2.5; Stage 2 SPEC 4.4; D2.10; H-23.
    """
    return make_trace(
        cfg,
        "validate",
        "Validate: this dataset has no selection split",
        run,
        functions=(),
        basis="Section 3.2.5; Stage 2 SPEC 4.4; H-23",
        chain=("fit", "freeze"),
        digests=("", ""),
        notes=[
            f"{cfg.dataset_id} is in the short tier and has no selection split, so stage2 validate"
            " does not run on it. After the freeze, this command scores it:"
            f" {_command('stage2 report', cfg.dataset_id)}"
        ],
    )


def make_trace(
    cfg: DatasetConfig,
    step: str,
    title: str,
    run: Run,
    *,
    functions: Sequence[str],
    basis: str,
    chain: tuple[str | None, str | None],
    digests: tuple[str, str],
    tables: Sequence[Table] = (),
    withheld: Withheld | None = None,
    notes: Sequence[str] = (),
) -> Trace:
    """Return the trace of a step, with the run and the code it shows.

    It has no counts, because these steps remove no rows: each figure is in a table.

    Basis: 3.2.11; docs/redefense/RD-1_PLAN.md.
    """
    now = registry.git_state()
    return Trace(
        step=step,
        title=title,
        dataset=cfg.dataset_id,
        role=cfg.role,
        functions=tuple(f"clvpipe.stage2.{name}" for name in functions),
        basis=basis,
        command=_command(f"trace {step}", cfg.dataset_id),
        previous_step=chain[0],
        next_step=chain[1],
        source_run_id=run.run_id,
        source_commit=run.commit,
        trace_commit=now.commit,
        trace_dirty=now.dirty,
        input_digest=digests[0],
        output_digest=digests[1],
        counts=(),
        tables=tuple(tables),
        withheld=withheld,
        notes=tuple(notes),
    )
