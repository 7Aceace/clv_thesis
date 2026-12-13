"""The canonical frame: export rows mapped to the fields of Table 3.4, parsed and hashed.

`to_canonical` turns the raw tables of one dataset into the frame that S1.4 cleans. Each cell
is parsed by the rule of its field: identifiers and text are trimmed, timestamps need a
datetime cell or an explicit format, counts are integers, and money is read with `Decimal`
and stored as an integer number of minor units. Usernames are hashed into `customer_key`
while the columns are built, so no frame ever holds a username. Nothing is dropped silently:
an unparseable cell refuses the file with its row numbers, and an unmapped status refuses
the load with every unmapped value.
"""

from __future__ import annotations

import logging
import math
import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import ROUND_HALF_EVEN, Decimal, InvalidOperation
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

import pandas as pd

from clvpipe.core.config import (
    CANONICAL_FIELDS,
    MONEY_FIELDS,
    RECOMMENDED_FIELDS,
    REQUIRED_FIELDS,
    ColumnMap,
    DatasetConfig,
    FieldSpec,
    StatusMap,
)
from clvpipe.core.errors import ParseFailure, RequiredFieldMissing, UnmappedStatus
from clvpipe.stage1 import derive, pseudonymize

if TYPE_CHECKING:
    from clvpipe.stage1.formats import RawTable

log = logging.getLogger(__name__)

FRAME_COLUMNS = (
    "order_id",
    "customer_key",
    *CANONICAL_FIELDS[2:],
    "_src_file",
    "_src_sheet",
    "_src_row",
)
INTEGER_FIELDS = frozenset({"quantity", "returned_quantity"}) | MONEY_FIELDS
TIMESTAMP_FIELDS = frozenset({"order_timestamp", "order_completed_timestamp"})
R1_FIELDS = frozenset({"order_id", "username"})  # an empty cell here is left for rule R1
ORDER_ID_MAX_LENGTH = 64
FLOAT_EXACT_LIMIT = 2**53
INT64_LIMIT = 2**63
_DIGITS = re.compile(r"[+-]?[0-9]+")
_MONEY_TEXT = re.compile(r"[0-9]+(?:\.[0-9]+)?|\.[0-9]+")


class _Unparseable:
    """Marks a cell that could not be parsed; never stored."""


class _EmptyRequired:
    """Marks an empty required cell; a failure unless rule R1 removes the row anyway."""


_FAIL = _Unparseable()
_EMPTY = _EmptyRequired()


@dataclass
class FieldReport:
    """What intake found, in counts and labels only; no cell value of a person.

    Basis: Table 3.4; Section 4.3; SD-11; D1.3.
    """

    files: list[dict] = field(default_factory=list)
    present: list[str] = field(default_factory=list)
    features_disabled: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    money_cells_rounded: int = 0
    case_fold_collisions: int = 0
    status_counts: dict[str, int] = field(default_factory=dict)


def header_text(value: object) -> str:
    """Return a header cell or a column-map header as compared: NFKC form, trimmed.

    Basis: Section 4.2 (`source` option).
    """
    if value is None:
        return ""
    return unicodedata.normalize("NFKC", str(value)).strip()


def field_inputs(column_map: ColumnMap, map_name: str) -> dict[str, tuple[str, ...]]:
    """Return the compared source headers of every mapped field, in column-map order.

    A map that lacks a required field refuses with `RequiredFieldMissing`, before any file
    is read; a file that lacks a mapped header is refused by the header search instead.

    Basis: Table 3.4 (Required Fields); Section 4.2; SD-2; SD-45; SD-47.
    """
    for name in REQUIRED_FIELDS:
        if name not in column_map.fields:
            raise RequiredFieldMissing(name, map_name)
    return {
        name: tuple(header_text(h) for h in derive.inputs(name, spec, map_name))
        for name, spec in column_map.fields.items()
    }


def _text(cell: object) -> object:
    """Identifier and label rule: text is trimmed; an integral number becomes integer text.

    Basis: SD-12.
    """
    if cell is None:
        return None
    if isinstance(cell, str):
        return cell.strip() or None
    if isinstance(cell, bool):
        return _FAIL
    if isinstance(cell, int):
        return str(cell) if abs(cell) < FLOAT_EXACT_LIMIT else _FAIL
    if isinstance(cell, float | Decimal):
        if not math.isfinite(cell) or cell != int(cell) or abs(cell) >= FLOAT_EXACT_LIMIT:
            return _FAIL
        return str(int(cell))
    return _FAIL


def _timestamp(cell: object, text_format: str | None, zone: ZoneInfo) -> object:
    """Timestamp rule: a datetime cell as is, text only through the map's `format`.

    A value with a time zone converts to the dataset's zone and then drops the zone. A
    fraction of a second is cut off, never rounded up, so a time never moves to the next day.

    Basis: Section 4.3; D1.14; SD-12; SD-54.
    """
    if cell is None:
        return None
    if isinstance(cell, datetime):
        value = cell
    elif isinstance(cell, str):
        text = cell.strip()
        if not text:
            return None
        if text_format is None:
            return _FAIL
        try:
            value = datetime.strptime(text, text_format)
        except ValueError:
            return _FAIL
    else:
        return _FAIL
    if value.tzinfo is not None and value.utcoffset() is not None:
        value = value.astimezone(zone)
    return value.replace(tzinfo=None, microsecond=0).isoformat(timespec="seconds")


def _integer(cell: object) -> object:
    """Count rule: an integral number or digit text.

    Basis: Section 4.3; SD-17.
    """
    if cell is None:
        return None
    if isinstance(cell, bool):
        return _FAIL
    if isinstance(cell, int):
        value = cell
    elif isinstance(cell, float | Decimal):
        if not math.isfinite(cell) or cell != int(cell):
            return _FAIL
        value = int(cell)
    elif isinstance(cell, str):
        text = cell.strip()
        if not text:
            return None
        if not _DIGITS.fullmatch(text):
            return _FAIL
        value = int(text)
    else:
        return _FAIL
    return value if abs(value) < INT64_LIMIT else _FAIL


def _decimal(cell: object, thousands: str | None) -> object:
    """Money rule, before rounding: an exact `Decimal` from the cell, never through a float.

    A number cell becomes `Decimal(str(cell))`, which keeps 2.55 as 2.55. Text is trimmed and
    loses one leading currency sign, before or after a leading plus or minus. It loses the
    thousands separator only when the map names one and the digits before the decimal point
    are grouped in threes by it, so `12,50` is refused rather than read as 1250.

    Basis: Section 4.3; SD-11; SD-54.
    """
    if cell is None:
        return None
    if isinstance(cell, bool):
        return _FAIL
    if isinstance(cell, int):
        return Decimal(cell)
    if isinstance(cell, float):
        return Decimal(str(cell)) if math.isfinite(cell) else _FAIL
    if isinstance(cell, Decimal):
        return cell if cell.is_finite() else _FAIL
    if not isinstance(cell, str):
        return _FAIL
    text = cell.strip()
    if not text:
        return None
    sign = ""
    if text[:1] in ("+", "-"):
        sign, text = text[0], text[1:].lstrip()
    if text and unicodedata.category(text[0]) == "Sc":
        text = text[1:].lstrip()
    if not sign and text[:1] in ("+", "-"):
        sign, text = text[0], text[1:]
    if thousands and thousands in text:
        grouped = rf"[0-9]{{1,3}}(?:{re.escape(thousands)}[0-9]{{3}})+(?:\.[0-9]+)?"
        if not re.fullmatch(grouped, text):
            return _FAIL
        text = text.replace(thousands, "")
    if not _MONEY_TEXT.fullmatch(text):
        return _FAIL
    return Decimal(sign + text)


@dataclass
class _FieldReader:
    """Reads one canonical field from the mapped cells of a row."""

    name: str
    spec: FieldSpec
    positions: tuple[int, ...]
    minor_unit_exp: int
    zone: ZoneInfo
    rounded: int = 0

    def __call__(self, row: Sequence[object]) -> object:
        """Return the parsed value, None for an empty cell, `_FAIL` for an unparseable one.

        A cell that holds one of the field's `empty` markers reads as empty. An empty required
        cell other than `order_id` and the username gives `_EMPTY`, which `to_canonical` counts
        as a failure unless R1 removes the row or, for the status, the status map lists `""`.

        Basis: Table 3.4; Section 4.3; SD-17; SD-52; SD-86; SD-104.
        """
        cells = [row[i] for i in self.positions]
        raw = cells[0] if self.spec.derive is None else self._derived(cells)
        if raw is _FAIL:
            return _FAIL
        value = self._parsed(raw)
        if self.spec.empty is not None and value in self.spec.empty:
            value = None  # a listed marker such as `#N/A` names no customer (SD-104)
        if value is None and self.name in REQUIRED_FIELDS and self.name not in R1_FIELDS:
            return _EMPTY
        return value

    def _derived(self, cells: list[object]) -> object:
        """Apply the derivation; an empty input makes the field empty.

        Basis: Section 4.2; SD-5; SD-54.
        """
        if self.spec.derive in derive.DECIMAL_DERIVATIONS:
            values = [_decimal(cell, self.spec.thousands) for cell in cells]
        elif self.spec.derive == "invoice_prefix_status":
            values = [_text(cell) for cell in cells]
        else:
            values = []
        if any(v is _FAIL for v in values):
            return _FAIL
        if any(v is None for v in values):
            return None
        try:
            return derive.compute(self.spec, values)
        except InvalidOperation:
            return _FAIL

    def _parsed(self, raw: object) -> object:
        """Parse by the field's rule.

        Basis: Section 4.3; SD-11; SD-12; SD-17; SD-52.
        """
        if self.name in MONEY_FIELDS:
            return self._money(raw)
        if self.name in INTEGER_FIELDS:
            value = _integer(raw)
            if self.name == "returned_quantity" and isinstance(value, int) and value < 0:
                return _FAIL
            return value
        if self.name in TIMESTAMP_FIELDS:
            return _timestamp(raw, self.spec.format, self.zone)
        value = _text(raw)
        too_long = isinstance(value, str) and len(value) > ORDER_ID_MAX_LENGTH
        return _FAIL if self.name == "order_id" and too_long else value

    def _money(self, raw: object) -> object:
        """Round half-even once to the minor unit and store an integer; discounts are 0 or more.

        Basis: Section 4.3; D1.7; SD-11; SD-54.
        """
        value = _decimal(raw, self.spec.thousands)
        if value is None or value is _FAIL:
            return value
        if self.spec.negate:
            value = -value
        if self.name != "line_net_value" and value < 0:
            return _FAIL  # checked before rounding, so -0.004 is not read as 0
        try:
            quantized = value.quantize(
                Decimal(1).scaleb(-self.minor_unit_exp), rounding=ROUND_HALF_EVEN
            )
        except InvalidOperation:
            return _FAIL
        minor = int(quantized.scaleb(self.minor_unit_exp))
        if abs(minor) >= INT64_LIMIT:
            return _FAIL
        if quantized != value:
            self.rounded += 1
        return minor


def _is_blank(cell: object) -> bool:
    """A cell is blank when it is empty or holds only whitespace; a row of blanks is skipped.

    Basis: SD-51.
    """
    return cell is None or (isinstance(cell, str) and not cell.strip())


def source_name(rel_path: str, sheet: str | None) -> str:
    """Return how a refusal names a source: its path, then `, sheet <name>` for a sheet.

    Basis: Section 4.5; SD-53.
    """
    return rel_path if sheet is None else f"{rel_path}, sheet {sheet}"


def status_label(value: str) -> str:
    """Return how a report or a printout shows a raw status: the empty status as `""`.

    A blank label would leave an empty cell in the report table, so the empty status is shown
    as the status map writes it.

    Basis: SD-86; SD-90.
    """
    return '""' if value == "" else value


def _status_lookup(status_map: StatusMap) -> dict[str, str]:
    """Map each trimmed raw status to `completed` or `removed`; case is kept.

    Basis: D1.2; Section 4.2 (status maps); SD-19.
    """
    lookup = {value.strip(): "completed" for value in status_map.completed}
    lookup.update({value.strip(): "removed" for value in status_map.removed})
    return lookup


def _series(name: str, values: list[object]) -> pd.Series:
    """Build one frame column with the type of the frame contract.

    Basis: Section 4.4; D1.7; SD-55.
    """
    if name in ("_src_file", "_src_row"):
        return pd.Series(values, dtype="int64")
    if name in INTEGER_FIELDS:
        return pd.Series(values, dtype="Int64")
    return pd.Series(values, dtype=object)


def to_canonical(
    tables: list[RawTable],
    column_map: ColumnMap,
    status_map: StatusMap,
    cfg: DatasetConfig,
    key: bytes,
) -> tuple[pd.DataFrame, FieldReport]:
    """Build the canonical frame of Section 4.4 and its field report.

    A recommended field counts as present only when it resolves in every table; otherwise
    its column is all null, one warning names it and its dependent joins
    `features_disabled`. Every canonical column is in the frame, with `customer_key` in place
    of `username`, plus `_src_file`, `_src_sheet` and `_src_row`. Rows whose mapped cells are
    all empty are skipped. In a row with an empty `order_id` or username, which R1 removes,
    other empty required cells stay empty instead of failing. An empty status cell is the
    status `""` when the status map lists it under removed, in every row, so the status counts
    add up to the rows read and R2 removes the row; otherwise it fails as any empty required
    cell does. Parse failures are checked table by table, fields in Section 4.3 order; statuses
    are checked afterwards over all tables. `frame.attrs["money_levels"]` holds the `level` of
    each present money field.

    Basis: Table 3.4; 3.2.1.2 (pseudonymization at load); 3.2.12 (no username column);
    3.3.1; Section 4.3; Section 4.4; D1.2; D1.3; D1.13; SD-4; SD-17; SD-52; SD-53; SD-55;
    SD-86; SD-104.
    """
    map_name = cfg.column_map or ""
    inputs = field_inputs(column_map, map_name)
    present = [
        name
        for name in CANONICAL_FIELDS
        if name in inputs and all(set(inputs[name]) <= set(t.columns) for t in tables)
    ]
    zone = ZoneInfo(cfg.timezone)
    empty_status_listed = "" in status_map.removed  # SD-86: an empty status goes to R2
    values: dict[str, list[object]] = {name: [] for name in present}
    src_file: list[int] = []
    src_sheet: list[str | None] = []
    src_row: list[int] = []
    report = FieldReport(present=list(present))
    rounded = 0

    for table in tables:
        index = {header: i for i, header in enumerate(table.columns)}
        readers = {
            name: _FieldReader(
                name,
                column_map.fields[name],
                tuple(index[h] for h in inputs[name]),
                cfg.minor_unit_exp,
                zone,
            )
            for name in present
        }
        failures: dict[str, list[int]] = {}
        rows_read = 0
        for offset, row in enumerate(table.rows):
            if all(_is_blank(cell) for cell in row):
                continue
            number = table.first_row + offset
            rows_read += 1
            parsed = {name: read(row) for name, read in readers.items()}
            username = parsed["username"]
            r1_row = parsed["order_id"] is None or (
                username is None
                or (isinstance(username, str) and not pseudonymize.normalize(username))
            )
            for name, value in parsed.items():
                if value is _EMPTY and name == "order_status" and empty_status_listed:
                    value = ""  # counted and mapped as the empty status (SD-86)
                if value is _EMPTY and r1_row:
                    value = None  # R1 removes the row, so an empty required cell is no failure
                if value is _FAIL or value is _EMPTY:
                    failures.setdefault(name, []).append(number)
                    value = None
                values[name].append(value)
            src_file.append(table.src_file)
            src_sheet.append(table.src_sheet)
            src_row.append(number)
        shown = source_name(table.rel_path, table.src_sheet)
        for name in present:
            if name in failures:
                rows = failures[name]
                raise ParseFailure(name, len(rows), shown, rows[:5])
        rounded += sum(reader.rounded for reader in readers.values())
        report.files.append(
            {
                "rel_path": table.rel_path,
                "file_sha256": table.file_sha256,
                "sheet": table.src_sheet,
                "rows_read": rows_read,
            }
        )
        log.info("read %d rows from file %d", rows_read, table.src_file)  # indices only (SD-63)

    labels = values["order_status"]
    counts = Counter(str(label) for label in labels if label is not None)
    lookup = _status_lookup(status_map)
    unmapped = sorted(
        ((value, n) for value, n in counts.items() if value not in lookup),
        key=lambda item: (-item[1], item[0]),
    )
    if unmapped:
        raise UnmappedStatus(unmapped, cfg.status_map or "")
    values["order_status"] = [None if label is None else lookup[str(label)] for label in labels]

    usernames = values.pop("username")
    customer_keys = pseudonymize.hash_usernames(usernames, key)
    report.case_fold_collisions = pseudonymize.case_fold_collisions(usernames)
    del usernames

    n_rows = len(src_row)
    columns: dict[str, list[object]] = {
        "customer_key": list(customer_keys),
        "_src_file": list(src_file),
        "_src_sheet": list(src_sheet),
        "_src_row": list(src_row),
    }
    for name in FRAME_COLUMNS:
        if name not in columns:
            columns[name] = values.get(name, [None] * n_rows)
    frame = pd.DataFrame({name: _series(name, columns[name]) for name in FRAME_COLUMNS})
    frame.attrs["money_levels"] = {
        name: str(column_map.fields[name].level)
        for name in CANONICAL_FIELDS
        if name in MONEY_FIELDS and name in present
    }

    missing = [name for name in RECOMMENDED_FIELDS if name not in present]
    report.features_disabled = sorted(RECOMMENDED_FIELDS[name] for name in missing)
    report.warnings = [
        f"Recommended field {name} is missing, so {RECOMMENDED_FIELDS[name]} is disabled."
        for name in missing
    ]
    report.money_cells_rounded = rounded
    report.status_counts = dict(sorted(counts.items()))
    log.info("canonical frame: %d rows, %d fields present", n_rows, len(present))
    return frame, report
