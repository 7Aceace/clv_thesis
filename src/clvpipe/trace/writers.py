"""Writes one trace three ways: terminal text, a JSON file and an Excel file.

All three read the same `Trace`, so they cannot hold different numbers. A step with a chart adds
a PNG file. The files are built beside their final names and moved into place together: when one
cannot be moved, the others go back to what they were. Text that the terminal masks is refused in
the files.
"""

from __future__ import annotations

import os
import re
import shutil
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell import WriteOnlyCell
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from clvpipe.core.errors import IntegrityFailure
from clvpipe.core.logs import redact
from clvpipe.trace.model import SUMMARY, Cell, Table, Trace, TraceRefused
from clvpipe.trace.policy import REMOVED

HEX64 = re.compile(r"[0-9A-Fa-f]{64}")
# What the trace makes itself: hashes, commits and run IDs. About 1 customer key in 21,700 looks
# like a mobile number once it is cut to 12 characters, so these are not searched for one.
MADE_KEYS = frozenset({"customer_key"})
MADE_FIELDS = frozenset(
    {"source_run_id", "source_commit", "trace_commit", "input_digest", "output_digest"}
)
MADE_TEXT = re.compile(r"sha256:[0-9a-f]{12}(?![0-9a-f])")  # the cut hash of a file, in a note
# Columns that stay on screen when they are empty in the rows shown.
_ALWAYS_SHOWN = (REMOVED, "customer_key", "order_id", "expected_spend_amt", "clv_amt")
# The decimals of a number are no mobile number, although an average can look like one. They pass
# the mask of the terminal as other characters, which `_printable` lets no source text hold.
_DECIMALS = {ord(str(d)): chr(0xE000 + d) for d in range(10)}
_DIGITS = {0xE000 + d: str(d) for d in range(10)}
TERMINAL_ROWS = 5
WHOLE_TABLES = frozenset({"windows", "months", "pairs", "picked", "five"})  # printed in full
CELL_WIDTH = 24
WIDTH_SAMPLE, MAX_WIDTH = 200, 40
_ROWS = ("before", "after")  # the two tables that a preview shows at the same place
_MARK = PatternFill("solid", fgColor="FFFFE699")
_BOLD = Font(bold=True)


@dataclass(frozen=True)
class Files:
    """The files of one trace; `png` is the chart of a step that has one."""

    json: Path
    xlsx: Path
    png: Path | None = None


def terminal_text(trace: Trace, width: int = 120) -> str:
    """Return the trace as text for a terminal `width` characters wide.

    Basis: 3.3.1; SD-63.
    """
    first = trace.counts[0] if trace.counts else None
    came_from, goes_to = trace.previous_step or "the start", trace.next_step or "the end"
    lines = [
        trace.title,
        "",
        f"  Dataset    {trace.dataset} ({trace.role})",
        f"  Command    {trace.command}",
        *(f"  Function   {name}" for name in trace.functions),
        f"  Basis      {trace.basis}",
        f"  Run shown  {trace.source_run_id[:12]}, made by commit {trace.source_commit[:7]}",
        f"  Shown by   commit {trace.trace_commit[:7]}{_dirty(trace)}",
    ]
    if first is not None:
        lines += [
            f"  Input      {first.before:,} {first.name} from {came_from},"
            f" content {trace.input_digest}",
            f"  Output     {first.after:,} {first.name} to {goes_to},"
            f" content {trace.output_digest}",
        ]
        change = "removed" if all(c.change == "removed" for c in trace.counts) else "changed"
        wide = max([12, *(len(c.name) + 1 for c in trace.counts)])
        lines += ["", f"{'':<{wide}}{'before':>12}{change:>12}{'after':>12}  recorded by the run"]
    elif trace.input_digest:  # a step that removes no rows still shows what links it to the next
        lines += [
            f"  Input      from {came_from}, content {trace.input_digest}",
            f"  Output     to {goes_to}, content {trace.output_digest}",
        ]
    for c in trace.counts:
        numbers = f"{c.before:>12,}{c.removed:>12,}{c.after:>12,}"
        lines.append(f"{c.name:<{wide}}{numbers}  {_match(c.match)}")
    start = _first_removed(trace.tables)
    for table in sorted(trace.tables, key=lambda t: t.name != "removed"):
        lines += ["", *_table_text(table, width, start if table.name in _ROWS else 0)]
    if trace.withheld is not None:
        limit = f" ({trace.withheld.cutoff})" if trace.withheld.cutoff else ""
        rows = ", ".join(f"{name} {n:,}" for name, n in trace.withheld.rows.items())
        lines += ["", f"{trace.withheld.reason}{limit}. Rows not shown: {rows}."]
    if trace.notes:
        lines += ["", *trace.notes]
    return redact("\n".join(lines) + "\n").translate(_DIGITS)


def write_files(trace: Trace, folder: Path, *, chart: bytes | None = None) -> Files:
    """Write `<step>.json`, `<step>.xlsx` and any chart into `folder` and return their paths.

    A 64-character hash, or text that the terminal masks, is refused before the folder is made.
    On any failure every file stays as it was, and a folder made here is removed.

    Basis: 3.2.12; 3.3.1; Table 3.13; SD-33; SD-89.
    """
    data = trace.to_json()
    if HEX64.search(data.decode("utf-8")):
        raise IntegrityFailure("trace_output", f"{trace.step} holds a 64-character hash")
    _refuse_private_text(trace)
    png = None if chart is None else folder / f"{trace.step}.png"
    files = Files(folder / f"{trace.step}.json", folder / f"{trace.step}.xlsx", png)
    written = [f for f in (files.xlsx, files.json, png) if f is not None]
    parts = {f: f.with_name(f".{f.name}.part") for f in written}
    made = [f for f in (folder, *folder.parents) if not f.exists()]
    try:
        folder.mkdir(parents=True, exist_ok=True)
        try:
            _workbook(trace).save(parts[files.xlsx])
            parts[files.json].write_bytes(data)
            if png is not None:
                parts[png].write_bytes(chart)
            _move_together(parts)
        finally:
            for part in parts.values():
                part.unlink(missing_ok=True)
    except BaseException as exc:
        _remove_empty(made)
        if isinstance(exc, PermissionError):
            raise TraceRefused(
                f"{' or '.join(f.name for f in written)} cannot be replaced."
                " Close the file, then run the command again."
            ) from exc
        raise
    return files


def _move_together(parts: dict[Path, Path]) -> None:
    """Move every part onto its file, or put back the files already moved.

    Basis: docs/redefense/RD-1_PLAN.md.
    """
    old = {file: file.with_name(f".{file.name}.old") for file in parts if file.exists()}
    moved: list[Path] = []
    try:
        for file, copy in old.items():
            shutil.copy2(file, copy)
        for file, part in parts.items():
            os.replace(part, file)
            moved.append(file)
    except BaseException as exc:
        try:
            for file in moved:
                if file in old:
                    os.replace(old[file], file)
                else:
                    file.unlink()
        except OSError:
            names = " and ".join(file.name for file in parts)
            raise TraceRefused(
                f"{names} may now show different runs. Close them, then run the command again."
            ) from exc
        raise
    finally:
        for copy in old.values():
            with suppress(OSError):  # a copy left behind changes no file
                copy.unlink(missing_ok=True)


def _remove_empty(folders: list[Path]) -> None:
    """Remove the folders this command made, the deepest first, as long as they are empty."""
    for folder in folders:
        try:
            folder.rmdir()
        except OSError:
            return


def _refuse_private_text(trace: Trace) -> None:
    """Refuse text that `core.logs.redact` masks in the terminal, and say where it is.

    The values are searched before they become JSON, because JSON doubles the backslashes of a
    Windows path and the pattern then misses it. A number is searched without its decimals, so a
    cell of 12 digits that starts with 639 is refused like a mobile number.

    Basis: 3.3.1; SD-33; SD-63; SD-68.
    """
    for place, texts in _places(trace):
        text = "\0".join(texts)  # keeps two values from reading as one number
        if redact(text) != text:
            raise IntegrityFailure(
                "trace_output",
                f"{trace.step}: {place} holds an email address, a mobile number or the name of"
                " a home folder",
            )


def _places(trace: Trace) -> Iterator[tuple[str, list[str]]]:
    """Yield each part of the trace with its text."""
    for name, value in asdict(replace(trace, tables=())).items():
        if name not in MADE_FIELDS:
            yield name, [MADE_TEXT.sub("", text) for text in _strings(value)]
    for table in trace.tables:
        yield f"a column name of {table.name}", list(table.columns)
        for i, column in enumerate(table.columns):
            if column not in MADE_KEYS:
                cells = (row[i] for row in table.rows)
                yield f"{table.name}.{column}", [_searched(v) for v in cells if v is not None]


def _searched(value: Cell) -> str:
    return str(value).partition(".")[0] if isinstance(value, float) else str(value)


def _strings(value: object) -> list[str]:
    """Return every text inside a value, the names in a mapping included."""
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [text for pair in value.items() for part in pair for text in _strings(part)]
    if isinstance(value, list | tuple):
        return [text for part in value for text in _strings(part)]
    return []


def _dirty(trace: Trace) -> str:
    return " with uncommitted changes" if trace.trace_dirty else ""


def _match(match: bool | None) -> str:
    return {True: "match", False: "DIFFERENT", None: "not recorded"}[match]


def _printable(value: Cell) -> str:
    text = "" if value is None else str(value)
    text = "".join(ch if ch.isprintable() else "?" for ch in text)
    if isinstance(value, float):
        whole, point, decimals = text.partition(".")
        text = whole + point + decimals.translate(_DECIMALS)
    return text if len(text) <= CELL_WIDTH else text[: CELL_WIDTH - 1] + "~"


def _first_removed(tables: tuple[Table, ...]) -> int:
    """Return where the preview starts, so that the first removed row is in the middle of it.

    The table after the step starts at the same place, so the row is seen to be gone.

    Basis: docs/redefense/RD-1_PLAN.md.
    """
    for table in tables:
        if REMOVED in table.columns:
            marks = [row[table.columns.index(REMOVED)] for row in table.rows]
            return max(0, marks.index("yes") - TERMINAL_ROWS // 2) if "yes" in marks else 0
    return 0


def _table_text(table: Table, width: int, start: int) -> list[str]:
    """Return a few rows of a table, or all of a short one, with the columns that fit.

    A column that is empty in the rows shown is left out of the terminal only. The columns of
    `_ALWAYS_SHOWN` stay, so that a spend or a CLV that is missing is seen to be missing.

    Basis: docs/redefense/RD-1_PLAN.md.
    """
    whole = table.name in WHOLE_TABLES
    rows = table.rows if whole else table.rows[start : start + TERMINAL_ROWS]
    place = f", from row {start + 1:,}" if start and rows else ""
    lines = [f"{table.name}: {len(rows):,} of {table.rows_total:,} rows{place}"]
    if not rows:
        return lines
    line, body, left_out = "", ["" for _ in rows], 0
    for i, name in enumerate(table.columns):
        texts = [_printable(row[i]) for row in rows]
        size = max(len(t) for t in (name, *texts)) + 2
        if not any(texts) and name not in _ALWAYS_SHOWN:
            continue
        if len(line) + size > width:
            left_out += 1
            continue
        line += f"{name:<{size}}"
        body = [b + f"{t:<{size}}" for b, t in zip(body, texts, strict=True)]
    lines += [line.rstrip(), *(b.rstrip() for b in body)]
    if left_out:
        lines.append(f"({left_out} more columns are in the Excel file)")
    return lines


def _workbook(trace: Trace) -> Workbook:
    book = Workbook(write_only=True)
    sheet = book.create_sheet(SUMMARY)
    sheet.column_dimensions["A"].width = 20
    for row in _summary(trace):
        sheet.append([_cell(sheet, value) for value in row])
    for table in trace.tables:
        sheet = book.create_sheet(table.name)
        sheet.freeze_panes = "A2"
        for i, name in enumerate(table.columns):
            longest = max((len(str(row[i])) for row in table.rows[:WIDTH_SAMPLE]), default=0)
            size = min(max(len(name), longest) + 2, MAX_WIDTH)
            sheet.column_dimensions[get_column_letter(i + 1)].width = size
        sheet.append([_cell(sheet, name, bold=True) for name in table.columns])
        flagged = REMOVED in table.columns
        for row in table.rows:
            marked = flagged and row[table.columns.index(REMOVED)] == "yes"
            sheet.append([_cell(sheet, value, mark=marked) for value in row])
    return book


def _summary(trace: Trace) -> list[list[Cell]]:
    rows: list[list[Cell]] = [
        ["step", trace.step],
        ["title", trace.title],
        ["dataset", trace.dataset],
        ["role", trace.role],
        ["command", trace.command],
        *(["function", name] for name in trace.functions),
        ["basis", trace.basis],
        ["previous step", trace.previous_step],
        ["next step", trace.next_step],
        ["run shown", trace.source_run_id],
        ["run commit", trace.source_commit],
        ["trace commit", trace.trace_commit + _dirty(trace)],
        ["input content", trace.input_digest],
        ["output content", trace.output_digest],
    ]
    if trace.counts:
        rows += [[], ["count", "before", "changed", "after", "change", "recorded by the run"]]
        rows += [
            [c.name, c.before, c.removed, c.after, c.change, _match(c.match)] for c in trace.counts
        ]
    if trace.tables:
        rows += [[], ["table", "rows in all", "rows in this file"]]
        rows += [[t.name, t.rows_total, len(t.rows)] for t in trace.tables]
    if trace.withheld is not None:
        rows += [[], ["not shown", trace.withheld.reason]]
        rows += [["last day shown", trace.withheld.cutoff], ["table", "rows not shown"]]
        rows += [[name, n] for name, n in trace.withheld.rows.items()]
    return rows + [[], *(["note", note] for note in trace.notes)]


def _cell(sheet: object, value: Cell, *, bold: bool = False, mark: bool = False) -> object:
    """Return a cell that Excel reads as the text or number it is, never as a formula.

    Basis: docs/redefense/RD-1_PLAN.md.
    """
    if not isinstance(value, str) and not (bold or mark):
        return value
    if isinstance(value, str):
        value = ILLEGAL_CHARACTERS_RE.sub("\ufffd", value)
        if not (bold or mark or value.startswith(("=", "#"))):
            return value
    cell = WriteOnlyCell(sheet, value=value)
    if isinstance(value, str):
        cell.data_type = "s"  # openpyxl reads a leading "=" as a formula and "#N/A" as an error
    if bold:
        cell.font = _BOLD
    if mark:
        cell.fill = _MARK
    return cell
