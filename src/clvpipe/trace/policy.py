"""What a trace may show.

`decide` is an allow list: a dataset role that is not on it gives counts only. Synthetic rows
are always shown. Rows of a public dataset dated after the reporting cutoff stay hidden until
Stage 2 has written its freeze row, because the raw export holds the reporting holdout too.
"""

from __future__ import annotations

import math
import re
import sqlite3
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from clvpipe.core import db
from clvpipe.core.config import DatasetConfig
from clvpipe.stage2.deploy_report import HORIZONS, NOT_AVAILABLE
from clvpipe.trace.model import Cell, Table

KEY_PREFIX = 12
ROW_LIMIT = 50_000
REMOVED = "removed"
HOLDOUT = "Rows after the reporting cutoff, or with no date, stay hidden until the freeze"
COUNTS_ONLY = "Only counts are shown for this dataset"
LOCAL_COLUMNS = frozenset(
    {
        "customer_key", "split_id", "model", "horizon", "x", "t_x", "t_cal", "m_x_amt", "actual",
        "expected_txn", "p_alive", "expected_spend_amt", "clv_amt", "clv_hdi_low_amt",
        "clv_hdi_high_amt",
    }
)  # fmt: skip
LOCAL_LABELS = {  # the only text a seller table may hold beside the key
    "split_id": frozenset({"selection", "reporting", "adversarial", "full"}),
    "model": frozenset({"pareto_nbd", "bg_nbd", "mbg_nbd", "gamma_gamma"}),
    "horizon": frozenset({"holdout", "30_days", "90_days", "12_months"}),
}
MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip
YEAR = re.compile(r"y[0-9]{4}")  # the column of one year in the table of months
_PAIR = re.compile(r"(0[1-9]|1[0-2])-(0[1-9]|1[0-2])")
_AVERAGE = re.compile(r"[0-9]+(/[0-9]+)?")
SCORE_LABELS = {  # the only text these columns of a score table may hold
    "model": LOCAL_LABELS["model"],
    "selected_model": LOCAL_LABELS["model"],
    "predictor": LOCAL_LABELS["model"] | {"persistence", "hiatus"},
    "split_id": LOCAL_LABELS["split_id"],
    "method": frozenset({"map", "mle", "mcmc", "btydplus"}),
    "param": frozenset({"r", "alpha", "s", "beta", "a", "b", "p", "q", "gamma", "log_lik"}),
    "tolerance_kind": frozenset({"relative", "absolute"}),
}
SCORE_SENTENCES = frozenset({"status", "reason", "rule"})
SCORE_COLUMNS = (
    frozenset(SCORE_LABELS)
    | SCORE_SENTENCES
    | {
        "attempt", "ci_high", "ci_low", "converged", "difference", "enabled", "estimate", "fit_id",
        "fn", "fp", "hiatus_months", "loglik", "mae", "n_customers", "n_new_excluded", "n_scored",
        "passed", "pearson_r", "published", "rmse", "selected_fit_id", "share_x0", "spearman",
        "start", "success", "threshold", "tn", "tolerance", "tp",
    }
)  # fmt: skip
GAP_COLUMNS = ("split_id", "month", "actual", "expected", "ratio", "gap")
TOTAL_COLUMNS = (  # of `stage2.deploy_report.HorizonRow`, in an order whose CLV fits a terminal
    "horizon", "n_customers", "expected_txn_total", "n_with_spend", "expected_spend_mean",
    "n_with_clv", "clv_total", "clv_mean", "expected_txn_mean", "p_alive_mean", "horizon_weeks",
)  # fmt: skip
MAY_BE_MISSING = frozenset({"expected_spend_mean", "clv_total", "clv_mean"})
_MONTH = re.compile(r"[0-9]{4}-(0[1-9]|1[0-2])")
_KEY = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Policy:
    """Which rows may be shown, why the others may not, and the last day shown.

    Basis: 3.2.5; 3.3.3; C-25; SD-117; SD-126.
    """

    kind: Literal["all", "until_cutoff", "counts_only"]
    reason: str = ""
    cutoff: str | None = None


def decide(cfg: DatasetConfig, conn: sqlite3.Connection) -> Policy:
    """Return what may be shown for a dataset, given its main file.

    A public dataset with no reporting split has no cutoff to hide rows by, so it gives counts
    only. The benchmark cut does too: it reads the file of `online_retail_ii`, so its rows can
    lie in that dataset's holdout.

    Basis: 3.2.5; 3.3.3; C-25; SD-10; SD-117; SD-126.
    """
    if cfg.role == "synthetic":
        return Policy("all")
    if cfg.role in ("benchmark", "comparison"):
        if db.has_freeze(conn):
            return Policy("all")
        row = conn.execute("SELECT calib_end FROM split WHERE split_id = 'reporting'").fetchone()
        if row is not None and row[0]:
            return Policy("until_cutoff", HOLDOUT, str(row[0])[:10])
    return Policy("counts_only", COUNTS_ONLY)


def step_applies(step: str, cfg: DatasetConfig, policy: Policy) -> bool:
    """Whether the trace can show `step` for this dataset at all, whatever its run.

    `export` needs the manifest that only the builder of the synthetic export writes. `journey`
    shows rows of the export, which a dataset that gives counts only never shows. `r5` needs a
    dataset with rule R5. Every other step applies. `policy` is what `decide` gives for the
    dataset's main file. The trace refuses a step for which this is False, and the viewer
    leaves it out of the path row, so the rule stands here once.

    Basis: Stage 1 SPEC Section 8; Table 3.1 (R5); SD-126; SD-127; issue 94.
    """
    if step == "export":
        return cfg.role == "synthetic"
    if step == "journey":
        return policy.kind != "counts_only"
    if step == "r5":
        return bool(cfg.r5)
    return True


def cells(column: pd.Series) -> list[Cell]:
    """Return a column as plain Python values, with None for every missing value.

    Basis: FRAMES.md rule 3.
    """
    values = column.astype(object)
    plain = values.where(column.notna(), None).tolist()
    return [v.item() if hasattr(v, "item") else v for v in plain]


def make_table(
    rule: Policy,
    name: str,
    frame: pd.DataFrame,
    *,
    day: str | pd.Series | None,
    removed: Sequence[bool] | None = None,
) -> tuple[Table, int]:
    """Return the rows that may be shown, and how many the cutoff hides.

    `day` names the column that dates a row, or holds one date for each row when the table has
    no such column; a table that cannot be dated is refused while a cutoff applies. `removed`
    adds a first column that says `yes` on the rows the step removes. Customer keys are cut to
    their first characters, and rows past the limit are left out.

    Basis: 3.2.5; 3.2.12; C-25; SD-89; SD-126.
    """
    if rule.kind == "counts_only":
        raise ValueError("this dataset gives counts only, so it has no table")
    total, hidden = len(frame), 0
    shown = frame
    if removed is not None:
        marks = ["yes" if mark else None for mark in removed]
        shown = frame.assign(**{REMOVED: pd.Series(marks, index=frame.index, dtype=object)})
        shown = shown[[REMOVED, *frame.columns]]
    if rule.kind == "until_cutoff":
        if day is None or rule.cutoff is None:
            raise ValueError("a table needs a day column while a cutoff applies")
        days = shown[day] if isinstance(day, str) else day
        inside = days.str.slice(0, 10).le(rule.cutoff)
        shown = shown.loc[inside.where(days.notna(), False).to_numpy(dtype=bool)]
        hidden = total - len(shown)
    return _table(name, shown, total), hidden


def make_local_table(name: str, frame: pd.DataFrame, *, conn: sqlite3.Connection) -> Table:
    """Return the one kind of table a seller dataset may give: one row per customer, by prefix.

    A column that is not in `LOCAL_COLUMNS` is refused, and so is `actual` while the main file
    `conn` has no freeze row. So is a value that is not a full key, a label of `LOCAL_LABELS` or
    a number, because it could be a name or an order ID. An error names an allowed column,
    never another one and never a value. The rows are sorted by the key and never by an amount.

    Basis: SD-127; SD-117; UI-10; Table 3.12.
    """
    other = set(frame.columns) - LOCAL_COLUMNS
    if other:  # not named: a column of a pivoted frame is a key or a username
        raise ValueError(
            f"SD-127 does not allow {len(other)} columns of this table; it allows"
            f" {', '.join(sorted(LOCAL_COLUMNS))}"
        )
    if "customer_key" not in frame.columns:
        raise ValueError("a seller table needs customer_key, which its rows are sorted by")
    if "actual" in frame.columns and not db.has_freeze(conn):
        raise ValueError("the actual is shown only after the freeze")
    for column in frame.columns:
        if not all(_is_allowed(str(column), value) for value in cells(frame[column])):
            raise ValueError(f"{column} holds a value that SD-127 does not allow")
    return _table(name, frame.sort_values("customer_key", kind="mergesort"), len(frame))


def make_peak_table(name: str, frame: pd.DataFrame) -> Table:
    """Return the orders per month, or the average of each pair of months, for any dataset.

    A seller dataset may give both: they hold counts of the reporting calibration and no row of
    the export. Only the tables `months` and `pairs` with their own columns are made, and a value
    that is not a month, a pair, a count or an average is refused. An error names neither.

    Basis: 3.2.5; SD-127; docs/redefense/RD-3_PLAN.md Section 10.
    """
    if name not in ("months", "pairs"):
        raise ValueError("this is not a peak table")
    for column in frame.columns:
        if not all(_is_peak_value(name, str(column), value) for value in cells(frame[column])):
            raise ValueError(f"the peak table {name} holds a column or a value that is not allowed")
    return _table(name, frame, len(frame))


def _is_peak_value(name: str, column: str, value: Cell) -> bool:
    text = value if isinstance(value, str) else ""
    number = isinstance(value, int | float) and not isinstance(value, bool)
    if name == "months":
        if column == "month":
            return text in MONTH_NAMES
        whole = isinstance(value, int) and number and value >= 0
        return YEAR.fullmatch(column) is not None and (value is None or whole)
    if column == "pair":
        return _PAIR.fullmatch(text) is not None
    if column == "average":
        return _AVERAGE.fullmatch(text) is not None
    if column == "average_decimal":
        return number and math.isfinite(value)
    return column == "chosen" and value in (None, "yes")


def make_score_table(name: str, frame: pd.DataFrame) -> Table:
    """Return a table that names no customer: fits, scores, gate checks or the choice.

    Every dataset may show it, before and after its freeze. A column that is not in
    `SCORE_COLUMNS` is refused, and so is text that is not a label of `SCORE_LABELS` or a
    sentence without a customer key. An error names an allowed column, never another one and
    never a value. The rows keep their order.

    Basis: SD-116; SD-126; SD-127; Table 3.12.
    """
    other = set(frame.columns) - SCORE_COLUMNS
    if other:
        raise ValueError(
            f"a score table does not allow {len(other)} columns of this table; it allows"
            f" {', '.join(sorted(SCORE_COLUMNS))}"
        )
    for column in frame.columns:
        if not all(_is_score(str(column), value) for value in cells(frame[column])):
            raise ValueError(f"{column} holds a value that a score table does not allow")
    return _table(name, frame, len(frame))


def _is_score(column: str, value: Cell) -> bool:
    if value is None:
        return True
    if column in SCORE_LABELS:
        return value in SCORE_LABELS[column]
    if column in SCORE_SENTENCES:
        return isinstance(value, str) and _KEY.search(value) is None
    return isinstance(value, int | float)


def make_gap_table(frame: pd.DataFrame) -> Table:
    """Return the actual and expected occasions of each peak month and of the whole holdout.

    `make_score_table` refuses the column `actual`, so this table has a function of its own. Only
    `GAP_COLUMNS` are allowed, and a value that is not a split, a month or a number is refused. An
    error names neither. A seller dataset does not get this table (`results.seasonality`).

    Basis: 3.2.5; Table 3.12 (`seasonality_gap`); T8; SD-126; SD-127.
    """
    return _figures("gap", frame, GAP_COLUMNS, _is_gap)


def make_total_table(name: str, frame: pd.DataFrame) -> Table:
    """Return the totals and means of the deployment forecast, one row for each horizon.

    A mean or a CLV that no customer has is the text `not available`, never 0. An error names no
    column and no value.

    Basis: Stage 2 SPEC 4.8; T2.26; SD-126; SD-127.
    """
    return _figures(name, frame, TOTAL_COLUMNS, _is_total)


def _figures(
    name: str,
    frame: pd.DataFrame,
    columns: Sequence[str],
    allowed: Callable[[str, Cell], bool],
) -> Table:
    if tuple(frame.columns) != tuple(columns):
        raise ValueError(f"this table allows these columns only: {', '.join(columns)}")
    for column in columns:
        if not all(allowed(column, value) for value in cells(frame[column])):
            raise ValueError(f"{column} holds a value that this table does not allow")
    return _table(name, frame, len(frame))


def _is_number(value: Cell) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _is_whole(value: Cell) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_gap(column: str, value: Cell) -> bool:
    if column == "split_id":
        return value in ("adversarial", "reporting")
    if column == "month":
        return isinstance(value, str) and (value == "all" or bool(_MONTH.fullmatch(value)))
    if column == "actual":
        return _is_whole(value)
    return _is_number(value) or (column == "gap" and value is None)


def _is_total(column: str, value: Cell) -> bool:
    if column == "horizon":
        return value in HORIZONS
    if column in ("n_customers", "n_with_spend"):
        return _is_whole(value)
    if column == "n_with_clv":
        return value is None or _is_whole(value)
    if column in MAY_BE_MISSING and (value is None or value == NOT_AVAILABLE):
        return True
    return _is_number(value)


def _is_allowed(column: str, value: Cell) -> bool:
    if column == "customer_key":
        return isinstance(value, str) and _KEY.fullmatch(value) is not None
    if column in LOCAL_LABELS:
        return value in LOCAL_LABELS[column]
    return value is None or isinstance(value, int | float)


def _table(name: str, shown: pd.DataFrame, total: int) -> Table:
    """Return the first rows of a frame with its customer keys cut."""
    shown = shown.head(ROW_LIMIT)
    columns = []
    for column in shown.columns:
        values = cells(shown[column])
        if column == "customer_key":
            values = [None if v is None else str(v)[:KEY_PREFIX] for v in values]
        columns.append(values)
    names = tuple(str(c) for c in shown.columns)
    return Table(name, names, total, tuple(zip(*columns, strict=True)))
