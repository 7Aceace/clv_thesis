"""Model selection by the rule of Section 3.2.6, and the freeze record.

A long export selects at the selection origin and freezes the selected fit before the
reporting holdout opens. A short export freezes its candidates and the rule; once the sealed
file is open, the rule picks the model from the reporting-origin scores and `record_choice`
writes that choice (H-23). The rows of `freeze` and `freeze_choice` are written once and
never change (T7, T11).
"""

from __future__ import annotations

import json
import math
import sqlite3
from collections.abc import Sequence
from contextlib import closing
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from clvpipe.core import db, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage2 import gate

if TYPE_CHECKING:
    from pathlib import Path

    from clvpipe.core.config import DatasetConfig

# D2.9: the order of a full tie. The evidence lists its candidates in the same order.
TRANSACTION_MODELS = ("pareto_nbd", "bg_nbd", "mbg_nbd")
TIE = 1e-9
SELECTED_ON = {"long": "selection", "short": "reporting"}
RULES = {
    "long": (
        "Manuscript 3.2.6: the lowest MAE at the selection origin among the converged"
        " transaction models; an MAE tie within 1e-9 goes to the lower RMSE; a remaining tie"
        " follows D2.9: Pareto/NBD, then BG/NBD, then MBG/NBD."
    ),
    "short": (
        "Manuscript 3.2.6: the lowest MAE at the reporting origin among the converged"
        " candidates of this row; an MAE tie within 1e-9 goes to the lower RMSE; a remaining"
        " tie follows D2.9: Pareto/NBD, then BG/NBD, then MBG/NBD. The rule picks the model"
        " once the sealed reporting holdout opens, and freeze_choice records it (H-23); the"
        " model is selected and scored on the same data."
    ),
}
SCORE_SQL = (
    "SELECT metric_id, mae, rmse, n_scored, n_new_excluded FROM validation_metric"
    " WHERE run_id = ? AND split_id = ? AND fit_id = ?"
)


@dataclass(frozen=True)
class Candidate:
    """One transaction-model research fit, with its score when it has one."""

    model: str
    fit_id: int
    converged: bool
    metric_id: int | None = None
    mae: float | None = None
    rmse: float | None = None
    n_scored: int | None = None
    n_new_excluded: int | None = None

    def as_evidence(self) -> dict[str, object]:
        """Return the candidate's entry in the freeze evidence; scores only when it has one.

        Basis: Stage 2 SPEC 4.5; T7.
        """
        entry: dict[str, object] = {
            "model": self.model,
            "fit_id": self.fit_id,
            "converged": int(self.converged),
        }
        if self.metric_id is not None:
            entry.update(
                metric_id=self.metric_id,
                mae=self.mae,
                rmse=self.rmse,
                n_scored=self.n_scored,
                n_new_excluded=self.n_new_excluded,
            )
        return entry


@dataclass(frozen=True)
class FreezeRecord:
    """The freeze row as written; `selected` is None for the short tier (H-23)."""

    dataset_id: str
    tier: str
    selected_on: str
    selected: Candidate | None
    flagged_same_data: bool
    candidates: tuple[Candidate, ...]
    run_id: str


@dataclass(frozen=True)
class Choice:
    """The short tier's choice as written to `freeze_choice` (T11)."""

    dataset_id: str
    selected: Candidate
    run_id: str


def _converged(candidates: Sequence[Candidate]) -> list[Candidate]:
    """Return the candidates that compete; refuse when none converged.

    Basis: D2.12; Stage 2 SPEC 4.5; decision 4 of S2.3b.
    """
    eligible = [candidate for candidate in candidates if candidate.converged]
    if not eligible:
        raise IntegrityFailure(
            "selection",
            "no converged transaction model; a model with no converged start is excluded"
            " from selection (D2.12), so nothing is frozen (decision 4 of S2.3b)",
        )
    return eligible


def _has_finite_score(candidate: Candidate) -> bool:
    """True when the candidate has its metric row and a finite MAE and RMSE.

    Basis: manuscript 3.2.6, Equations (28) and (29); Stage 2 SPEC 4.5.
    """
    if candidate.metric_id is None:
        return False
    return all(
        value is not None and math.isfinite(value) for value in (candidate.mae, candidate.rmse)
    )


def choose(candidates: Sequence[Candidate]) -> Candidate:
    """Return the candidate that the rule of Section 3.2.6 selects.

    Only converged candidates compete, and each needs its MAE and RMSE, both finite; a
    candidate without them is refused, never ranked. The lowest MAE wins. An MAE within 1e-9
    of the lowest is a tie, which goes to the lower RMSE, again to 1e-9; a remaining tie
    follows the order of D2.9.

    Basis: manuscript 3.2.6, Equations (28) and (29); Stage 2 SPEC 4.5; D2.9; D2.12; T2.16.
    """
    eligible = _converged(candidates)
    unscored = [candidate.model for candidate in eligible if not _has_finite_score(candidate)]
    if unscored:
        raise IntegrityFailure("selection", "no finite MAE and RMSE for " + ", ".join(unscored))
    best_mae = min(candidate.mae for candidate in eligible)
    tied = [candidate for candidate in eligible if candidate.mae - best_mae <= TIE]
    best_rmse = min(candidate.rmse for candidate in tied)
    tied = [candidate for candidate in tied if candidate.rmse - best_rmse <= TIE]
    return min(tied, key=lambda candidate: TRANSACTION_MODELS.index(candidate.model))


def _tier(conn: sqlite3.Connection) -> tuple[str, str]:
    """Return the dataset and its tier; only a long or short tier is validated and frozen.

    Basis: Stage 2 SPEC 4.5 (a too-short export is not validated and has no freeze); T7.
    """
    dataset_id, tier = conn.execute("SELECT dataset_id, tier FROM dataset").fetchone()
    if tier not in SELECTED_ON:
        raise IntegrityFailure(
            "freeze_tier",
            f"{dataset_id} has tier {tier or 'unset'}, which is not validated, so it has no"
            " freeze (Stage 2 SPEC 4.5)",
        )
    return dataset_id, tier


def _refuse_second(conn: sqlite3.Connection, dataset_id: str) -> None:
    """Refuse a second freeze of the same file.

    Basis: Stage 2 SPEC 4.5; C-25; T2.16; T7.
    """
    if db.has_freeze(conn):
        raise IntegrityFailure(
            "freeze", f"{dataset_id} has its freeze row already; it is written once (T2.16)"
        )


def _research_run(conn: sqlite3.Connection, split_id: str, gate_run_id: str) -> str:
    """Return the newest `stage2 fit` run, once it, Stage 1 and the gate pass are current.

    The newest Stage 1 run succeeded and is older than the newest fit run, which succeeded;
    the split that decides was built by a run that succeeded; every fit of the run names the
    current gate pass. S2.3a scores the same run. After the freeze, Stage 1 refuses to rerun
    (SD-8), so no older fit can be frozen by mistake.

    Basis: 3.2.5; 3.2.11; Stage 2 SPEC 4.2, 4.3, 4.5; T5; SD-8; R3 and decision 22 of S2.1c;
    decision 2 of S2.3b.
    """
    stage1 = conn.execute(
        "SELECT rowid, status FROM run WHERE stage = 1 ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if stage1 is None or stage1[1] != "succeeded":
        raise IntegrityFailure("stage1_run", "the newest Stage 1 run did not succeed")
    found = conn.execute(
        "SELECT run_id, status, rowid FROM run WHERE stage = 2 AND step = 'fit'"
        " ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if found is None:
        raise IntegrityFailure("research_fits", "no research fits; run stage2 fit first")
    run_id, status, rowid = found
    if status != "succeeded":
        raise IntegrityFailure("research_fits", "the newest research fit run did not succeed")
    if rowid < stage1[0]:
        raise IntegrityFailure(
            "research_fits",
            "the research fits are older than the newest Stage 1 run; run stage2 fit and"
            " stage2 validate again",
        )
    if not gate.stage1_run_succeeded(conn, (split_id,)):
        raise IntegrityFailure(
            "stage1_run",
            f"the {split_id} split is missing, or the run that built it did not succeed",
        )
    named = conn.execute(
        "SELECT DISTINCT gate_run_id FROM model_fit WHERE run_id = ?", (run_id,)
    ).fetchall()
    if {row[0] for row in named} - {gate_run_id}:
        raise IntegrityFailure(
            "research_fits",
            "the research fits do not use the current gate pass; run stage2 fit again, and"
            " stage2 validate for a long-tier dataset",
        )
    return str(run_id)


def _candidates(conn: sqlite3.Connection, fit_run_id: str, split_id: str) -> list[Candidate]:
    """Return the transaction-model research fits of one run and split, in the D2.9 order.

    Basis: 3.2.4; Stage 2 SPEC 4.3, 4.5; D2.2; D2.9; T7.
    """
    rows = conn.execute(
        "SELECT model, fit_id, converged FROM model_fit"
        " WHERE run_id = ? AND split_id = ? AND label = 'research' AND method = 'map'"
        " AND model IN ('pareto_nbd', 'bg_nbd', 'mbg_nbd')",
        (fit_run_id, split_id),
    ).fetchall()
    if not rows:
        raise IntegrityFailure(
            "research_fits",
            f"the newest research run has no transaction-model fit on the {split_id} split",
        )
    candidates = [
        Candidate(model, int(fit_id), converged == 1) for model, fit_id, converged in rows
    ]
    return sorted(candidates, key=lambda candidate: TRANSACTION_MODELS.index(candidate.model))


def _scored(candidate: Candidate, row: tuple | None) -> Candidate:
    """Attach one `validation_metric` row to its candidate."""
    if row is None:
        return candidate
    metric_id, mae, rmse, n_scored, n_new_excluded = row
    return replace(
        candidate,
        metric_id=int(metric_id),
        mae=float(mae),
        rmse=float(rmse),
        n_scored=int(n_scored),
        n_new_excluded=int(n_new_excluded),
    )


def _require_scores(candidates: Sequence[Candidate], check: str, origin: str, where: str) -> None:
    """Refuse when a converged candidate has no score at the origin that decides.

    Basis: Stage 2 SPEC 4.4, 4.5; D2.10; T7; T11.
    """
    for candidate in candidates:
        if candidate.converged and candidate.metric_id is None:
            raise IntegrityFailure(check, f"no {origin} score for {candidate.model} in {where}")


def _selection_scores(
    conn: sqlite3.Connection, candidates: Sequence[Candidate]
) -> tuple[str, list[Candidate]]:
    """Attach the newest selection-origin scores to the long tier's candidates.

    The newest `stage2 validate` run succeeded, scores these fits and no others, and scores
    every converged one; a run adds rows and never replaces them, so the newest run decides
    (T5). A fit with no finite parameters has no score and stays out (D2.12).

    Basis: manuscript 3.2.6, Equations (28) and (29); Stage 2 SPEC 4.4, 4.5; D2.10; D2.12;
    T5; T7; decision 2 of S2.3b.
    """
    found = conn.execute(
        "SELECT run_id, status FROM run WHERE stage = 2 AND step = 'validate'"
        " ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if found is None:
        raise IntegrityFailure(
            "selection_metrics", "no selection-origin scores; run stage2 validate first"
        )
    metric_run_id, status = found
    if status != "succeeded":
        raise IntegrityFailure(
            "selection_metrics", "the newest selection-origin validation run did not succeed"
        )
    named = {
        row[0]
        for row in conn.execute(
            "SELECT fit_id FROM validation_metric"
            " WHERE run_id = ? AND split_id = 'selection' AND fit_id IS NOT NULL",
            (metric_run_id,),
        )
    }
    if not named <= {candidate.fit_id for candidate in candidates}:
        raise IntegrityFailure(
            "selection_metrics",
            "the newest selection-origin scores belong to an older research run;"
            " run stage2 validate again",
        )
    scored = [
        _scored(c, conn.execute(SCORE_SQL, (metric_run_id, "selection", c.fit_id)).fetchone())
        for c in candidates
    ]
    _require_scores(scored, "selection_metrics", "selection-origin", "the newest validation run")
    return str(metric_run_id), scored


def _write_freeze(conn: sqlite3.Connection, run_id: str, gate_run_id: str) -> FreezeRecord:
    """Read the evidence, apply the rule and write the freeze row in one transaction.

    Basis: manuscript 3.2.5, 3.2.6; Stage 2 SPEC 4.5; C-25; H-23; T7.
    """
    with db.transaction(conn):
        dataset_id, tier = _tier(conn)
        _refuse_second(conn, dataset_id)
        selected_on = SELECTED_ON[tier]
        fit_run_id = _research_run(conn, selected_on, gate_run_id)
        candidates = _candidates(conn, fit_run_id, selected_on)
        evidence: dict[str, object] = {"fit_run_id": fit_run_id}
        selected: Candidate | None = None
        if tier == "long":
            evidence["metric_run_id"], candidates = _selection_scores(conn, candidates)
            selected = choose(candidates)
        else:
            _converged(candidates)
        evidence["candidates"] = [candidate.as_evidence() for candidate in candidates]
        (git_commit,) = conn.execute(
            "SELECT git_commit FROM run WHERE run_id = ?", (run_id,)
        ).fetchone()
        conn.execute(
            "INSERT INTO freeze (dataset_id, tier, selected_on, selected_model, selected_fit_id,"
            " flagged_same_data, evidence, rule, git_commit, created_at, run_id)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                dataset_id,
                tier,
                selected_on,
                None if selected is None else selected.model,
                None if selected is None else selected.fit_id,
                int(tier == "short"),
                json.dumps(evidence, sort_keys=True),
                RULES[tier],
                git_commit,
                db.utc_now(),
                run_id,
            ),
        )
        # The freeze row is written once: it and its run's success commit together, so a
        # failure between two commits cannot leave a freeze whose run never succeeded.
        registry.mark_succeeded(conn, run_id)
    return FreezeRecord(
        dataset_id, tier, selected_on, selected, tier == "short", tuple(candidates), run_id
    )


def select_and_freeze(cfg: DatasetConfig, *, config_dir: Path | None = None) -> FreezeRecord:
    """Choose the model by the rule of Section 3.2.6 and write the freeze row, once.

    The long tier selects among the newest selection-origin scores of the newest research
    fits. The short tier freezes the candidates and the rule, with no score and no model,
    and `record_choice` writes its model after the sealed file opens (H-23). The fits must
    name the current gate pass. The row is written in one transaction of its own Stage 2
    run, which needs committed code, so a dirty tree is refused. A frozen file, a tier that
    is not validated, or a gate with no current pass is refused before any run starts.

    Basis: manuscript 3.2.5, 3.2.6, Equations (28) and (29); Stage 2 SPEC 4.2, 4.5; D2.9;
    D2.12; C-25; H-23; T7; decision 22 of S2.1c; decisions 1 to 4 of S2.3b.
    """
    with closing(db.open_main(cfg, readonly=True)) as source:
        dataset_id, _ = _tier(source)
        _refuse_second(source, dataset_id)
    gate_pass = gate.require_gate(config_dir=config_dir)
    resolved_config = cfg.model_dump(mode="json")
    resolved_config["selection"] = {"order": list(TRANSACTION_MODELS), "tie": TIE, "rules": RULES}
    with registry.run_context(
        cfg,
        stage=2,
        step="freeze",
        increment="S2.3b",
        resolved_config=resolved_config,
        seed=0,
    ) as run:
        db.migrate(run.conn, [2])
        return _write_freeze(run.conn, run.run_id, gate_pass.run_id)


def _baselines_scored(conn: sqlite3.Connection, run_id: str) -> bool:
    """Return True when the run scored persistence and hiatus at the reporting origin.

    Basis: Stage 2 SPEC 4.4, 4.6; D2.5; D2.6; H-23; T11.
    """
    persistence = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM validation_metric"
        " WHERE run_id = ? AND split_id = 'reporting' AND predictor = 'persistence')",
        (run_id,),
    ).fetchone()[0]
    hiatus = conn.execute(
        "SELECT EXISTS (SELECT 1 FROM classification_metric"
        " WHERE run_id = ? AND split_id = 'reporting' AND predictor = 'hiatus')",
        (run_id,),
    ).fetchone()[0]
    return bool(persistence and hiatus)


def record_choice(conn: sqlite3.Connection, run_id: str) -> Choice:
    """Apply the frozen rule to this run's reporting-origin scores and write the choice.

    Short tier only (H-23). The caller is the running Stage 2 run of the freeze row's commit
    that opened the sealed file and wrote, in this run, the reporting-origin score of every
    converged candidate of the freeze row and both baselines. The choice is written once.

    Basis: manuscript 3.2.5, 3.2.6, Equations (28) and (29); Stage 2 SPEC 4.5, 4.6; D2.9;
    D2.12; H-23; T11; decision 3 of S2.3b.
    """
    with db.transaction(conn):
        frozen = (
            conn.execute("SELECT dataset_id, tier, git_commit, evidence FROM freeze").fetchone()
            if db.has_freeze(conn)
            else None
        )
        if frozen is None or frozen[1] != "short":
            raise IntegrityFailure(
                "freeze_choice", "the choice needs the short-tier freeze row of this dataset (H-23)"
            )
        dataset_id, _, frozen_commit, evidence = frozen
        if conn.execute("SELECT EXISTS (SELECT 1 FROM freeze_choice)").fetchone()[0]:
            raise IntegrityFailure(
                "freeze_choice", f"{dataset_id} has its choice already; it is written once (T11)"
            )
        running = conn.execute(
            "SELECT git_commit FROM run WHERE run_id = ? AND stage = 2 AND status = 'running'",
            (run_id,),
        ).fetchone()
        if running is None or running[0] != frozen_commit:
            raise IntegrityFailure(
                "freeze_choice",
                "the choice runs in a running Stage 2 run on the commit of the freeze row;"
                " a change in between is a group decision (T11, H-29, N5)",
            )
        if not _baselines_scored(conn, run_id):
            raise IntegrityFailure(
                "freeze_choice",
                "the run has not scored both baselines at the reporting origin (H-23)",
            )
        candidates = []
        for entry in json.loads(evidence)["candidates"]:
            fit_id = int(entry["fit_id"])
            model, converged = conn.execute(
                "SELECT model, converged FROM model_fit WHERE fit_id = ?", (fit_id,)
            ).fetchone()
            row = conn.execute(SCORE_SQL, (run_id, "reporting", fit_id)).fetchone()
            candidates.append(_scored(Candidate(model, fit_id, converged == 1), row))
        candidates.sort(key=lambda candidate: TRANSACTION_MODELS.index(candidate.model))
        _require_scores(candidates, "freeze_choice", "reporting-origin", "this run")
        selected = choose(candidates)
        conn.execute(
            "INSERT INTO freeze_choice (dataset_id, selected_model, selected_fit_id, metric_id,"
            " created_at, run_id) VALUES (?, ?, ?, ?, ?, ?)",
            (
                dataset_id,
                selected.model,
                selected.fit_id,
                selected.metric_id,
                db.utc_now(),
                run_id,
            ),
        )
    return Choice(dataset_id, selected, run_id)
