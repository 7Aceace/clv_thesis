"""What a trace may show.

`decide` is an allow list: a dataset role that is not on it gives counts only. Synthetic rows
are always shown. Rows of a public dataset dated after the reporting cutoff stay hidden until
Stage 2 has written its freeze row, because the raw export holds the reporting holdout too.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import pandas as pd

from clvpipe.core import db
from clvpipe.core.config import DatasetConfig
from clvpipe.trace.model import Cell, Table

KEY_PREFIX = 12
ROW_LIMIT = 50_000
REMOVED = "removed"
HOLDOUT = "Rows after the reporting cutoff, or with no date, stay hidden until the freeze"
COUNTS_ONLY = "Only counts are shown for this dataset"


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
    day: str | None,
    removed: Sequence[bool] | None = None,
) -> tuple[Table, int]:
    """Return the rows that may be shown, and how many the cutoff hides.

    `day` names the column that dates a row; a table that cannot be dated is refused while a
    cutoff applies. `removed` adds a first column that says `yes` on the rows the step removes.
    Customer keys are cut to their first characters, and rows past the limit are left out.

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
        inside = shown[day].str.slice(0, 10).le(rule.cutoff)
        shown = shown.loc[inside.where(shown[day].notna(), False).to_numpy(dtype=bool)]
        hidden = total - len(shown)
    shown = shown.head(ROW_LIMIT)
    columns = []
    for column in shown.columns:
        values = cells(shown[column])
        if column == "customer_key":
            values = [None if v is None else str(v)[:KEY_PREFIX] for v in values]
        columns.append(values)
    names = tuple(str(c) for c in shown.columns)
    return Table(name, names, total, tuple(zip(*columns, strict=True))), hidden
