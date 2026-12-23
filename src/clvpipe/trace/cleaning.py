"""The cleaning rules, one step at a time.

`replay` applies the pipeline's own rules, `stage1.clean.RULES`, one by one and keeps the rows
before and after each. It then runs `stage1.clean.apply_rules`, the function that a Stage 1 run
calls, and refuses when the two do not end at the same rows.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

import numpy as np
import pandas as pd

from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import clean
from clvpipe.trace import policy
from clvpipe.trace.checks import frame_digest, require_recorded, require_same_rows
from clvpipe.trace.model import Count, Table, Trace, Withheld
from clvpipe.trace.source import Source

DAY = "order_timestamp"


@dataclass(frozen=True)
class RuleStep:
    """The rows one rule read and which of them it removes.

    Basis: Section 3.2.3; Table 3.1.
    """

    before: pd.DataFrame
    mask: np.ndarray

    @property
    def removed(self) -> pd.DataFrame:
        return self.before.loc[self.mask]

    @property
    def after(self) -> pd.DataFrame:
        return self.before.loc[~self.mask].reset_index(drop=True)


def replay(source: Source) -> Mapping[str, RuleStep]:
    """Return what R1 to R4 each read and removed, by rule name.

    The counts of R1 to R3 must equal the run's ledger. The ledger entry of R4 also counts the
    lines of orders worth 0 or less, which `occasions.apply_r4_orders` removes later, so only
    the rows R4 reads are compared here.

    Basis: Section 3.2.3; Table 3.1; Table 3.12 (`cleaning_ledger`); SD-71.
    """
    if "replay" in source.memo:
        return source.memo["replay"]  # type: ignore[return-value]
    entries: list[clean.LedgerEntry] = []
    applied = clean.apply_rules(source.frame, entries)
    steps: dict[str, RuleStep] = {}
    rows = source.frame.reset_index(drop=True)
    for rule, removes in clean.RULES:
        steps[rule] = RuleStep(rows, removes(rows).to_numpy(dtype=bool))
        rows = steps[rule].after
    require_same_rows("the replay", rows, "apply_rules", applied.drop(columns="line_no"))
    for entry in entries:
        recorded = source.ledger.get(entry.rule)
        if recorded is None:
            raise IntegrityFailure("trace_counts", f"the run's ledger has no entry {entry.rule}")
        count = _count(steps[entry.rule], recorded)
        if entry.rule != "R4_non_positive":
            require_recorded(entry.rule, count)
        elif recorded[0] != count.before or recorded[1] < count.removed:
            raise IntegrityFailure("trace_counts", f"{entry.rule} does not agree with the ledger")
    source.memo["replay"] = steps
    return steps


def r1(source: Source) -> Trace:
    """Show rule R1: rows with no order ID or no buyer.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R1); SD-52.
    """
    rule = "R1_unattributed"
    step = replay(source)[rule]
    count = _count(step, source.ledger[rule])
    tables, withheld, notes = _tables(source, step)
    return Trace(
        step="r1",
        title="R1: remove rows with no order ID or no buyer",
        dataset=source.cfg.dataset_id,
        role=source.cfg.role,
        functions=("clvpipe.stage1.clean.apply_rules", "clvpipe.stage1.clean.r1_unattributed"),
        basis="Section 3.2.3; Table 3.1 (R1)",
        command=f"python -m clvpipe trace r1 --dataset {source.cfg.dataset_id}",
        previous_step="canonical",
        next_step="r2",
        source_run_id=source.run_id,
        source_commit=source.run_commit,
        trace_commit=source.trace_git.commit,
        trace_dirty=source.trace_git.dirty,
        input_digest=frame_digest(step.before),
        output_digest=frame_digest(step.after),
        counts=(count,),
        tables=tables,
        withheld=withheld,
        notes=notes,
    )


def _count(step: RuleStep, recorded: tuple[int, int, int]) -> Count:
    before, removed = len(step.before), int(step.mask.sum())
    return Count("rows", before, removed, before - removed, recorded)


def _tables(
    source: Source, step: RuleStep
) -> tuple[tuple[Table, ...], Withheld | None, tuple[str, ...]]:
    """Return the tables before, removed and after, what is withheld, and the notes.

    Basis: 3.2.5; C-25; SD-117.
    """
    rule = source.policy
    frames = {"before": step.before, "removed": step.removed, "after": step.after}
    if rule.kind == "counts_only":
        rows = {name: len(frame) for name, frame in frames.items()}
        return (), Withheld(rule.reason, None, rows), ()
    tables, hidden = [], {}
    for name, frame in frames.items():
        marks = step.mask if name == "before" else None
        table, hidden[name] = policy.make_table(
            rule, name, _source_first(frame), day=DAY, removed=marks
        )
        tables.append(table)
    withheld = None
    if rule.kind == "until_cutoff":
        withheld = Withheld(rule.reason, rule.cutoff, hidden)
    exp = source.cfg.minor_unit_exp
    notes = [f"Money is in minor units: {10**exp} is {source.cfg.currency} 1."]
    notes += [f"_src_file {i} is {name}." for i, name in enumerate(source.files)]
    notes += [
        f"{t.name}: the first {len(t.rows):,} rows are kept of {t.rows_total - hidden[t.name]:,}."
        for t in tables
        if len(t.rows) < t.rows_total - hidden[t.name]
    ]
    return tuple(tables), withheld, tuple(notes)


def _source_first(frame: pd.DataFrame) -> pd.DataFrame:
    """Put the file, sheet and row number first, so a row can be found in the export.

    Basis: FRAMES.md Section 1.
    """
    rest = [c for c in frame.columns if c not in clean.SOURCE_ORDER]
    return frame[[*clean.SOURCE_ORDER, *rest]]
