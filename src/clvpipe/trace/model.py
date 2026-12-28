"""The trace file: what one step read, removed and passed on.

A `Trace` is one JSON file with a version number. The viewer reads it and never works anything
out again, so every value is checked when a `Trace` is built, whether by a step or from a file.
A count whose parts do not add up, a row of the wrong width or an unknown field is refused.
"""

from __future__ import annotations

import json
import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, field, fields
from typing import Any, Literal, get_args

from clvpipe.core.errors import ClvError

TRACE_VERSION = 1
Cell = str | int | float | bool | None
Change = Literal["removed", "merged", "none"]
_NAME = re.compile(r"[a-z][a-z0-9_]{0,30}")  # a step names a file and a table names a sheet
SUMMARY = "summary"  # the first sheet of the Excel file, so no table takes this name


class TraceFormatError(ClvError):
    """A trace, or a trace file, that does not follow the format.

    Basis: docs/redefense/RD-1_PLAN.md.
    """

    exit_code = 4

    def __init__(self, reason: str) -> None:
        super().__init__(f"Trace file not valid: {reason}")


class TraceRefused(ClvError):
    """A trace that cannot be made.

    Basis: docs/redefense/RD-1_PLAN.md.
    """

    exit_code = 3


def _need(condition: bool, reason: str) -> None:
    if not condition:
        raise TraceFormatError(reason)


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _is_cell(value: object) -> bool:
    if isinstance(value, float):
        return math.isfinite(value)
    return value is None or isinstance(value, str | int | bool)


@dataclass(frozen=True)
class Count:
    """How many of one thing a step read, changed and passed on.

    `recorded` is the same three numbers as the run stored them, or None when it stored none.

    Basis: Table 3.12 (`cleaning_ledger`, rows_out = rows_in - rows_removed).
    """

    name: str
    before: int
    removed: int
    after: int
    recorded: tuple[int, int, int] | None = None
    change: Change = "removed"

    def __post_init__(self) -> None:
        numbers = (self.before, self.removed, self.after)
        _need(isinstance(self.name, str) and bool(self.name), "a count has no name")
        _need(all(map(_is_count, numbers)), f"{self.name}: a count is not 0 or more")
        _need(self.before - self.removed == self.after, f"{self.name}: counts do not add up")
        _need(self.change in get_args(Change), f"{self.name}: unknown change")
        if self.recorded is not None:
            _need(
                len(self.recorded) == 3 and all(map(_is_count, self.recorded)),
                f"{self.name}: the recorded counts are not three numbers",
            )

    @property
    def match(self) -> bool | None:
        """Whether the run recorded the same numbers; None when it recorded none."""
        if self.recorded is None:
            return None
        return self.recorded == (self.before, self.removed, self.after)


@dataclass(frozen=True)
class Table:
    """The rows of one table that may be shown, and how many rows it has in all.

    Basis: docs/redefense/RD-1_PLAN.md.
    """

    name: str
    columns: tuple[str, ...]
    rows_total: int
    rows: tuple[tuple[Cell, ...], ...]

    def __post_init__(self) -> None:
        valid = isinstance(self.name, str) and _NAME.fullmatch(self.name) and self.name != SUMMARY
        _need(bool(valid), "a table name is not valid")
        _need(all(isinstance(c, str) for c in self.columns), f"{self.name}: a column has no name")
        _need(len(set(self.columns)) == len(self.columns), f"{self.name}: a column is repeated")
        _need(
            _is_count(self.rows_total) and self.rows_total >= len(self.rows),
            f"{self.name}: more rows shown than there are",
        )
        width = len(self.columns)
        _need(all(len(r) == width for r in self.rows), f"{self.name}: a row has the wrong width")
        _need(all(_is_cell(c) for r in self.rows for c in r), f"{self.name}: a cell is not valid")


@dataclass(frozen=True)
class Withheld:
    """Why rows are not shown, the last day shown, and how many rows each table hides.

    Basis: 3.2.5; C-25; SD-117.
    """

    reason: str
    cutoff: str | None
    rows: Mapping[str, int]

    def __post_init__(self) -> None:
        _need(isinstance(self.reason, str) and bool(self.reason), "withheld rows have no reason")
        _need(self.cutoff is None or isinstance(self.cutoff, str), "the cutoff is not a date")
        _need(all(map(_is_count, self.rows.values())), "a withheld count is not 0 or more")


@dataclass(frozen=True)
class Trace:
    """Everything one step shows.

    `source_commit` is the code of the recorded run and `trace_commit` the code that made this
    trace. `input_digest` and `output_digest` identify the full content of both frames, so
    `output_digest` of a step equals `input_digest` of the next one.

    Basis: 3.2.11; docs/redefense/RD-1_PLAN.md.
    """

    step: str
    title: str
    dataset: str
    role: str
    functions: tuple[str, ...]
    basis: str
    command: str
    previous_step: str | None
    next_step: str | None
    source_run_id: str
    source_commit: str
    trace_commit: str
    trace_dirty: bool
    input_digest: str
    output_digest: str
    counts: tuple[Count, ...]
    tables: tuple[Table, ...] = ()
    withheld: Withheld | None = None
    notes: tuple[str, ...] = field(default=())

    def __post_init__(self) -> None:
        for name in _TEXT_FIELDS:
            _need(isinstance(getattr(self, name), str), f"{name} is not text")
        for name in ("previous_step", "next_step"):
            value = getattr(self, name)
            _need(value is None or isinstance(value, str), f"{name} is not text")
        _need(bool(_NAME.fullmatch(self.step)), "the step name is not valid")
        _need(isinstance(self.trace_dirty, bool), "trace_dirty is not true or false")
        for name in ("functions", "notes"):
            _need(all(isinstance(v, str) for v in getattr(self, name)), f"{name} is not text")
        names = [t.name for t in self.tables]
        _need(len(set(names)) == len(names), "a table is repeated")

    def to_json(self) -> bytes:
        """Return the file's bytes: the same trace always gives the same bytes.

        Basis: 3.2.11.
        """
        out: dict[str, Any] = {"trace_version": TRACE_VERSION}
        out |= {f.name: getattr(self, f.name) for f in fields(self)}
        out["counts"] = [{**_plain(c), "match": c.match} for c in self.counts]
        out["tables"] = [{**_plain(t), "rows_shown": len(t.rows)} for t in self.tables]
        out["withheld"] = None if self.withheld is None else _plain(self.withheld)
        text = json.dumps(out, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
        return (text + "\n").encode("utf-8")

    @classmethod
    def from_json(cls, raw: bytes) -> Trace:
        """Read a trace file; refuse another version, an unknown field or a changed value.

        Basis: docs/redefense/RD-1_PLAN.md.
        """
        try:
            data = json.loads(raw)
        except ValueError as exc:  # also text that is not UTF-8
            raise TraceFormatError("it is not JSON") from exc
        _need(isinstance(data, dict), "it is not one JSON object")
        version = data.pop("trace_version", None)
        _need(version == TRACE_VERSION, f"version {version}, this code reads {TRACE_VERSION}")
        try:
            data["counts"] = tuple(_count(c) for c in data["counts"])
            data["tables"] = tuple(_table(t) for t in data["tables"])
            if data["withheld"] is not None:
                data["withheld"] = Withheld(**data["withheld"])
            for name in ("functions", "notes"):
                _need(isinstance(data[name], list), f"{name} is not a list")
                data[name] = tuple(data[name])
            return cls(**data)
        except (KeyError, TypeError, AttributeError) as exc:
            raise TraceFormatError("a field is missing, unknown or of the wrong type") from exc


_TEXT_FIELDS = (
    "step", "title", "dataset", "role", "basis", "command", "source_run_id", "source_commit",
    "trace_commit", "input_digest", "output_digest",
)  # fmt: skip


def _plain(value: Count | Table | Withheld) -> dict[str, Any]:
    return {f.name: getattr(value, f.name) for f in fields(value)}


def _count(data: dict[str, Any]) -> Count:
    match = data.pop("match")
    if data["recorded"] is not None:
        data["recorded"] = tuple(data["recorded"])
    count = Count(**data)
    _need(count.match is match, f"{count.name}: the match does not follow from the counts")
    return count


def _table(data: dict[str, Any]) -> Table:
    shown = data.pop("rows_shown")
    data["columns"] = tuple(data["columns"])
    data["rows"] = tuple(tuple(row) for row in data["rows"])
    table = Table(**data)
    _need(len(table.rows) == shown, f"{table.name}: rows_shown is not the number of rows")
    return table
