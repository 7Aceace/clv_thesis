"""Cleaning rules R1 to R5 and the cleaning ledger.

`apply_rules` takes the canonical frame of a loader (FRAMES.md Section 1) and applies R1
unattributed, R2 status, R3 duplicate and R4 non_positive in that order. Each rule adds one
`LedgerEntry` to the ledger, a plain list whose entries unpack into the `cleaning_ledger`
insert of CORE_INTERFACE.md Section 4. After R4 every kept line gets its `line_no`. R5
outside_months needs the complete months, so S1.5 calls `apply_r5` once they are known.
`check_ledger` is the integrity check for the finished ledger. Log lines carry rule names and
counts only, never a row value.

Basis: Section 3.2.3 (Data Cleaning); Table 3.1; Stage 1 SPEC Section 4.5; H-09; SD-76; SD-77.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Iterable, Sequence
from typing import NamedTuple

import numpy as np
import pandas as pd

from clvpipe.core.errors import IntegrityFailure

log = logging.getLogger(__name__)

RULE_NAMES = (
    "R1_unattributed",
    "R2_status",
    "R3_duplicate",
    "R4_non_positive",
    "R5_outside_months",
)
SOURCE_ORDER = ["_src_file", "_src_sheet", "_src_row"]
CHECK = "cleaning_ledger"


class LedgerEntry(NamedTuple):
    """One `cleaning_ledger` row without its run ID; `rows_out` follows from the other two.

    Basis: Table 3.12 (`cleaning_ledger`, rows_out = rows_in - rows_removed); H-09; SD-70.
    """

    rule: str
    seq: int
    rows_in: int
    rows_removed: int

    @property
    def rows_out(self) -> int:
        return self.rows_in - self.rows_removed


def r1_unattributed(df: pd.DataFrame) -> pd.Series:
    """Rows with an empty order ID or an empty username (its key is None after hashing).

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R1); SD-52.
    """
    return df["order_id"].isna() | df["customer_key"].isna()


def r2_status(df: pd.DataFrame) -> pd.Series:
    """Rows whose mapped status is not `completed`.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R2); D1.2.
    """
    return df["order_status"].ne("completed")


def r3_duplicate(df: pd.DataFrame) -> pd.Series:
    """Exact duplicates of a canonical line; the first copy in source order is kept.

    The helper columns are left out of the comparison, so a line repeated inside one file
    and a line from two exports whose date ranges overlap are both duplicates.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R3); FRAMES.md rule 5; SD-16.
    """
    line = [c for c in df.columns if c not in SOURCE_ORDER and c != "line_no"]
    ordered = df.loc[_source_order(df), line]
    return ordered.duplicated(keep="first").reindex(df.index)


def r4_non_positive(df: pd.DataFrame) -> pd.Series:
    """Rows with a quantity at or below 0, or a line value at or below 0.

    This is the line part of R4. S1.5 removes whole orders at 0 or less after SD-4 under the
    same rule and ledger entry (`occasions.apply_r4_orders`, SD-71).

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R4); SD-71.
    """
    bad = (df["quantity"] <= 0) | (df["line_net_value"] <= 0)
    return bad.fillna(False).astype(bool)


RULES: tuple[tuple[str, Callable[[pd.DataFrame], pd.Series]], ...] = (
    ("R1_unattributed", r1_unattributed),
    ("R2_status", r2_status),
    ("R3_duplicate", r3_duplicate),
    ("R4_non_positive", r4_non_positive),
)


def apply_rules(df: pd.DataFrame, ledger: list[LedgerEntry]) -> pd.DataFrame:
    """Apply R1 to R4 in order, add one entry per rule to `ledger`, and number the lines.

    The input frame is not changed. The result has a fresh index and a `line_no` column, the
    1-based rank of each line within its order in source order (FRAMES.md rule 6). The ledger
    must be empty, so that no run records a rule twice. A row that reaches R4 with an empty
    quantity or line value is refused before any entry is added.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5; FRAMES.md rules 5 and 6; H-09;
    SD-69; SD-70; SD-76; SD-77.
    """
    if ledger:
        raise IntegrityFailure(CHECK, f"apply_rules needs an empty ledger, not {len(ledger)} rows")
    out = df.reset_index(drop=True)
    entries = []
    for seq, (rule, removes) in enumerate(RULES, start=1):
        if rule == "R4_non_positive":
            _refuse_empty_values(out)
        mask = removes(out).to_numpy(dtype=bool)
        entries.append(_record(rule, seq, len(out), int(mask.sum())))
        if rule == "R3_duplicate":
            _log_r3_split(out, mask)
        out = out.loc[~mask].reset_index(drop=True)
    out = _with_line_no(out)
    out.attrs = dict(df.attrs)
    ledger.extend(entries)
    return out


def apply_r5(
    df: pd.DataFrame, ledger: list[LedgerEntry], complete_months: Iterable[str]
) -> pd.DataFrame:
    """Remove rows dated outside the complete months (`YYYY-MM`) and add the R5 entry.

    S1.5 calls it with the frame and ledger that `apply_rules` returned, once the complete
    months are known. The month of a row is that of its local `order_timestamp`.

    Basis: Section 3.2.3; Section 3.2.5; Table 3.1; Stage 1 SPEC Section 4.5 (R5); D1.14.
    """
    names = [e.rule for e in ledger]
    if names != list(RULE_NAMES[:4]) or ledger[-1].rows_out != len(df):
        raise IntegrityFailure(
            CHECK, f"apply_r5 needs the four entries of apply_rules ending at {len(df)} rows"
        )
    months = set(complete_months)
    mask = ~df["order_timestamp"].str.slice(0, 7).isin(months).to_numpy(dtype=bool)
    entry = _record(RULE_NAMES[4], 5, len(df), int(mask.sum()))
    out = df.loc[~mask].reset_index(drop=True)
    out.attrs = dict(df.attrs)
    ledger.append(entry)
    return out


def check_ledger(ledger: Sequence[LedgerEntry], rows_written: int) -> None:
    """Refuse a ledger whose rows do not chain or whose last rows_out is not `rows_written`.

    `rows_written` is the number of line items written across the main and sealed files.

    Basis: Table 3.13; Stage 1 SPEC Section 7 (T1.15).
    """
    names = [e.rule for e in ledger]
    if names not in (list(RULE_NAMES[:4]), list(RULE_NAMES)):
        raise IntegrityFailure(CHECK, f"the ledger holds rules {names}")
    for seq, e in enumerate(ledger, start=1):
        if e.seq != seq or e.rows_removed < 0 or e.rows_out < 0:
            raise IntegrityFailure(CHECK, f"{e.rule} has seq {e.seq} and removes {e.rows_removed}")
    for before, after in zip(ledger, ledger[1:], strict=False):
        if after.rows_in != before.rows_out:
            left = f"{before.rule} left {before.rows_out}"
            raise IntegrityFailure(CHECK, f"{after.rule} reads {after.rows_in} rows, {left}")
    if ledger[-1].rows_out != rows_written:
        raise IntegrityFailure(
            CHECK, f"{ledger[-1].rule} left {ledger[-1].rows_out} rows, {rows_written} were written"
        )


def _record(rule: str, seq: int, rows_in: int, rows_removed: int) -> LedgerEntry:
    log.info("%s removed %d of %d rows", rule, rows_removed, rows_in)
    return LedgerEntry(rule, seq, rows_in, rows_removed)


def _refuse_empty_values(df: pd.DataFrame) -> None:
    """Refuse rows that reach R4 with an empty quantity or line value, by count only.

    Basis: FRAMES.md rule 3; SD-52; SD-76.
    """
    empty = int(df[["quantity", "line_net_value"]].isna().any(axis=1).sum())
    if empty:
        raise IntegrityFailure(
            "R4_non_positive", f"{empty} rows reach R4 with an empty quantity or line value"
        )


def _log_r3_split(df: pd.DataFrame, removed: np.ndarray) -> None:
    """Log how many R3 duplicates repeat a line of their own file and how many another's.

    A duplicate is within one file when the copy that R3 keeps has the same `_src_file`.

    Basis: FRAMES.md rule 5; SD-77.
    """
    line = [c for c in df.columns if c not in SOURCE_ORDER and c != "line_no"]
    ordered = df.loc[_source_order(df)]
    kept_file = ordered.groupby(line, dropna=False, sort=False)["_src_file"].transform("first")
    duplicate = pd.Series(removed, index=df.index).loc[ordered.index]
    within = int((duplicate & ordered["_src_file"].eq(kept_file)).sum())
    log.info(
        "R3_duplicate: %d within one file, %d across files", within, int(duplicate.sum()) - within
    )


def _source_order(df: pd.DataFrame) -> pd.Index:
    keys = df[SOURCE_ORDER].assign(_src_sheet=df["_src_sheet"].fillna(""))
    return keys.sort_values(SOURCE_ORDER, kind="mergesort").index


def _with_line_no(df: pd.DataFrame) -> pd.DataFrame:
    ordered = df.loc[_source_order(df)]
    rank = ordered.groupby("order_id", sort=False).cumcount() + 1
    return df.assign(line_no=rank.reindex(df.index).astype("int64"))
