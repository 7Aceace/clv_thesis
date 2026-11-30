"""File intake under Table 3.3: accepted formats, the header row and the column allowlist.

An export is an `.xlsx` workbook, a UTF-8 `.csv` file, or a `.zip` archive of either kind.
The type comes from the extension and is confirmed by the first bytes. Each file is read once,
and its SHA-256 is taken over the bytes that are parsed. The header row is the first row,
within the first 20, whose cells resolve every required field of the column map. From then on
only the positions of mapped columns are kept from each row: the cells of other columns exist
only inside the parser while it reads that one row, and are never stored, returned, logged or
put in a frame.
"""

from __future__ import annotations

import csv
import hashlib
import io
import itertools
import os
import zipfile
import zlib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from clvpipe.core import guard, paths
from clvpipe.core.config import REQUIRED_FIELDS, ColumnMap, DatasetConfig, FileSpec
from clvpipe.core.errors import ConfigError, FileContentRefused, FileFormatRefused
from clvpipe.stage1 import canonical

HEADER_SEARCH_ROWS = 20
ARCHIVE_MAX_MEMBERS = 200
ARCHIVE_MAX_BYTES = 1_000_000_000
SNIFF_CHARACTERS = 64 * 1024
TEXT_CHECK_BYTES = 8 * 1024
DELIMITERS = (",", ";", "\t")
ZIP_SIGNATURE = b"PK\x03\x04"
LEGACY_SIGNATURE = bytes.fromhex("d0cf11e0a1b11ae1")
UTF8_BOM = b"\xef\xbb\xbf"
_READ_CHUNK = 1 << 20
_MEMBER_READ_ERRORS = (zipfile.BadZipFile, zlib.error, NotImplementedError, EOFError)


@dataclass(frozen=True)
class RawTable:
    """The mapped columns of one sheet or one text file, as read.

    Basis: Table 3.3; stage SPEC 4.3 (allowlist); Section 7.1.
    """

    rel_path: str  # relative to CLV_DATA_DIR
    file_sha256: str
    src_file: int  # index in sorted order across the dataset's files
    src_sheet: str | None
    columns: tuple[str, ...]  # resolved source headers, column-map order
    rows: list[tuple[object, ...]]  # only the mapped columns
    first_row: int  # 1-based source row of rows[0]


@dataclass(frozen=True)
class _Plan:
    wanted: tuple[str, ...]  # every mapped source header once, column-map order
    required: frozenset[str]  # the headers that the required fields read


def _plan(column_map: ColumnMap, map_name: str) -> _Plan:
    """Return the headers to keep and the headers a header row must hold.

    Basis: Table 3.4 (Required Fields); stage SPEC 4.3 (allowlist); SD-45.
    """
    inputs = canonical.field_inputs(column_map, map_name)
    wanted = tuple(dict.fromkeys(h for headers in inputs.values() for h in headers))
    required = frozenset(h for name in REQUIRED_FIELDS for h in inputs[name])
    return _Plan(wanted, required)


def _relative(path: Path) -> str:
    """Return the name that refusals and the field report give a source file.

    It is the path relative to `CLV_DATA_DIR`, in forward-slash form. A file outside that
    folder gives its bare file name, so no folder above the data folder, such as a home folder
    that names the member who runs the command, reaches a message.

    Basis: Section 4.5 (`<file>`); SD-53; SD-63; SD-68.
    """
    try:
        return path.resolve().relative_to(paths.data_dir().resolve()).as_posix()
    except ValueError:
        return path.name


def _spec_for(path: Path, cfg: DatasetConfig) -> tuple[int, FileSpec, bool] | None:
    """Return the FileSpec that names `path`, and whether it names the file itself.

    A FileSpec names a file directly, or names the folder that holds it (SD-25).

    Basis: Section 4.1 (FileSpec); SD-25; SD-56.
    """
    base = paths.data_dir()
    target = path.resolve()
    for index, spec in enumerate(cfg.files):
        joined = Path(os.path.normpath(base / spec.path)).resolve()
        if target == joined:
            return index, spec, True
        if target.parent == joined:
            return index, spec, False
    return None


def _header_row(rows: Iterable[Sequence[object]], plan: _Plan) -> tuple[int, list[str]] | None:
    """Return the number and compared cells of the first row, within the first 20, that holds
    every header the required fields read.

    Basis: Table 3.3; stage SPEC 4.2; SD-2; SD-48.
    """
    for number, row in enumerate(itertools.islice(rows, HEADER_SEARCH_ROWS), start=1):
        cells = [canonical.header_text(cell) for cell in row]
        if plan.required <= set(cells):
            return number, cells
    return None


def _misaligned(row: Sequence[object], width: int) -> bool:
    """A non-blank text row is misaligned when it holds fewer cells than the header, or more
    cells with something in the extra ones.

    Basis: SD-62.
    """
    if not any(str(cell).strip() for cell in row):
        return False
    return len(row) < width or any(str(cell).strip() for cell in row[width:])


def _table(
    rows: Iterable[Sequence[object]],
    *,
    plan: _Plan,
    rel_path: str,
    file_sha256: str,
    src_file: int,
    sheet: str | None,
    missing_header: str,
    text: bool,
) -> RawTable:
    """Find the header row, then keep only the mapped positions of every later row.

    In a text file every non-blank row must hold as many cells as the header row (more only
    when the extra cells are empty); otherwise an unquoted delimiter inside a cell would shift
    later cells into mapped positions.

    Basis: Table 3.3; stage SPEC 4.3 (allowlist); SD-2; SD-48; SD-51; SD-60; SD-62.
    """
    shown = canonical.source_name(rel_path, sheet)
    iterator = iter(rows)
    found = _header_row(iterator, plan)
    if found is None:
        raise FileContentRefused(missing_header.format(file=shown))
    header_row, cells = found
    columns = tuple(h for h in plan.wanted if h in cells)
    for header in columns:
        if cells.count(header) > 1:
            raise FileContentRefused(
                FileContentRefused.DUPLICATE_HEADER.format(file=shown, header=header)
            )
    positions = [cells.index(h) for h in columns]
    width = len(cells)
    del cells
    kept: list[tuple[object, ...]] = []
    ragged: list[int] = []
    for number, row in enumerate(iterator, start=header_row + 1):
        if text and len(row) != width and _misaligned(row, width):
            ragged.append(number)
        kept.append(tuple(row[i] if i < len(row) else None for i in positions))
    if ragged:
        raise FileContentRefused(
            FileContentRefused.RAGGED_ROWS.format(
                n=len(ragged), file=shown, rows=", ".join(str(r) for r in ragged[:5])
            )
        )
    return RawTable(rel_path, file_sha256, src_file, sheet, columns, kept, header_row + 1)


def _read_workbook(
    data: bytes,
    *,
    plan: _Plan,
    rel_path: str,
    file_sha256: str,
    src_file: int,
    cfg: DatasetConfig,
    spec: tuple[int, FileSpec, bool] | None,
) -> list[RawTable]:
    """Read the listed sheets, or the first sheet, in read-only mode with cached values.

    Basis: Table 3.3; stage SPEC 4.2; SD-56.
    """
    try:
        book = openpyxl.load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (zipfile.BadZipFile, InvalidFileException, KeyError):
        raise FileFormatRefused(FileFormatRefused.NOT_AN_EXPORT) from None
    try:
        if not book.worksheets:
            raise FileFormatRefused(FileFormatRefused.NOT_AN_EXPORT)
        listed = spec[1].sheets if spec is not None else None
        names = listed or (book.worksheets[0].title,)
        tables = []
        for name in names:
            if name not in book.sheetnames:
                spec_index = spec[0] if spec is not None else 0
                raise ConfigError(
                    f"config/datasets/{cfg.dataset_id}.yaml",
                    f"files.{spec_index}.sheets",
                    f"{rel_path} has no sheet named {name}",
                )
            sheet = book[name]
            sheet.reset_dimensions()  # some exporters write a wrong sheet size
            tables.append(
                _table(
                    sheet.iter_rows(values_only=True),
                    plan=plan,
                    rel_path=rel_path,
                    file_sha256=file_sha256,
                    src_file=src_file,
                    sheet=name,
                    missing_header=FileContentRefused.NO_HEADER,
                    text=False,
                )
            )
        return tables
    finally:
        book.close()


def _choose_delimiter(text: str, plan: _Plan) -> str:
    """Return the delimiter that splits a header row into cells that resolve the required fields.

    The sniffed delimiter is tried first. When sniffing fails, or its delimiter finds no such
    header row, each of comma, semicolon and tab is tried, and exactly one must find it; title
    rows above the header can mislead the sniffer.

    Basis: Table 3.3; stage SPEC 4.2; SD-2; SD-48.
    """

    def resolves(delimiter: str) -> bool:
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=delimiter)
        return _header_row(reader, plan) is not None

    try:
        sniffed = csv.Sniffer().sniff(text[:SNIFF_CHARACTERS], delimiters="".join(DELIMITERS))
    except csv.Error:
        sniffed = None
    if sniffed is not None and resolves(sniffed.delimiter):
        return sniffed.delimiter
    found = [d for d in DELIMITERS if resolves(d)]
    if len(found) != 1:
        raise FileContentRefused(FileContentRefused.NO_DELIMITER)
    return found[0]


def _read_text(
    data: bytes, *, plan: _Plan, rel_path: str, file_sha256: str, src_file: int
) -> RawTable:
    """Decode strict UTF-8 after an optional byte-order mark, then read with one delimiter.

    NUL bytes mark UTF-16 or binary content, which is refused as text that is not UTF-8.

    Basis: Table 3.3; stage SPEC 4.2; SD-2; SD-48; SD-49; SD-62.
    """
    if b"\x00" in data[:TEXT_CHECK_BYTES]:
        raise FileContentRefused(FileContentRefused.NOT_UTF8)
    data = data.removeprefix(UTF8_BOM)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        raise FileContentRefused(FileContentRefused.NOT_UTF8) from None
    try:
        delimiter = _choose_delimiter(text, plan)
        return _table(
            csv.reader(io.StringIO(text, newline=""), delimiter=delimiter),
            plan=plan,
            rel_path=rel_path,
            file_sha256=file_sha256,
            src_file=src_file,
            sheet=None,
            missing_header=FileContentRefused.NO_DELIMITER,
            text=True,
        )
    except csv.Error:
        raise FileFormatRefused(FileFormatRefused.NOT_AN_EXPORT) from None


def _member_bytes(archive: zipfile.ZipFile, info: zipfile.ZipInfo, budget: int) -> bytes:
    """Read one member in memory, counting the bytes actually read against the size budget.

    Basis: Table 3.3 (archives); SD-3; SD-50.
    """
    chunks = []
    read = 0
    with archive.open(info) as handle:
        while chunk := handle.read(_READ_CHUNK):
            read += len(chunk)
            if read > budget:
                raise FileContentRefused(FileContentRefused.ARCHIVE_TOO_LARGE)
            chunks.append(chunk)
    return b"".join(chunks)


def _skipped_member(name: str) -> bool:
    """Operating-system files in an archive are skipped, as in an export folder.

    Basis: SD-25; SD-50.
    """
    member = PurePosixPath(name)
    return member.name.startswith(paths.SKIPPED_PREFIXES) or "__MACOSX" in member.parts


def _read_archive(
    data: bytes,
    *,
    plan: _Plan,
    rel_path: str,
    src_file: int,
    cfg: DatasetConfig,
    spec: tuple[int, FileSpec, bool] | None,
) -> list[RawTable]:
    """Read every member of an archive in memory, in name order, as its own source file.

    Basis: Table 3.3 (archives); SD-3; SD-50.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(data))
    except zipfile.BadZipFile:
        raise FileFormatRefused(FileFormatRefused.NOT_AN_EXPORT) from None
    with archive:
        listed = [info for info in archive.infolist() if not info.is_dir()]
        if len(listed) > ARCHIVE_MAX_MEMBERS:
            raise FileContentRefused(FileContentRefused.ARCHIVE_TOO_LARGE)
        if sum(info.file_size for info in listed) > ARCHIVE_MAX_BYTES:
            raise FileContentRefused(FileContentRefused.ARCHIVE_TOO_LARGE)
        members = sorted(
            (info for info in listed if not _skipped_member(info.filename)),
            key=lambda info: info.filename,
        )
        if not members:
            raise FileFormatRefused(FileFormatRefused.NOT_AN_EXPORT)
        kind = PurePosixPath(members[0].filename).suffix.lower()
        for info in members:
            suffix = PurePosixPath(info.filename).suffix.lower()
            if info.flag_bits & 0x1 or suffix not in (".xlsx", ".csv") or suffix != kind:
                raise FileContentRefused(
                    FileContentRefused.ARCHIVE_MEMBER.format(member=info.filename)
                )
        tables: list[RawTable] = []
        budget = ARCHIVE_MAX_BYTES
        for offset, info in enumerate(members):
            refused = FileContentRefused(
                FileContentRefused.ARCHIVE_MEMBER.format(member=info.filename)
            )
            try:
                content = _member_bytes(archive, info, budget)
            except _MEMBER_READ_ERRORS:
                raise refused from None
            budget -= len(content)
            if content.startswith(LEGACY_SIGNATURE):
                raise refused
            if (kind == ".xlsx") != content.startswith(ZIP_SIGNATURE):
                raise refused
            member = {
                "plan": plan,
                "rel_path": f"{rel_path}/{info.filename}",
                "file_sha256": hashlib.sha256(content).hexdigest(),
                "src_file": src_file + offset,
            }
            try:
                if kind == ".xlsx":
                    tables.extend(_read_workbook(content, cfg=cfg, spec=spec, **member))
                else:
                    tables.append(_read_text(content, **member))
            except FileFormatRefused:
                raise refused from None
        return tables


def read_export(
    path: Path, src_file: int, cfg: DatasetConfig, column_map: ColumnMap
) -> list[RawTable]:
    """Read one export file into raw tables of its mapped columns, or refuse it.

    `.xls` refuses with the legacy message, and so does any accepted extension whose bytes
    start with the legacy Excel signature. Another extension, or bytes that do not match the
    extension, refuses with `Upload an .xlsx or .csv export.` A workbook gives one table per
    listed sheet (or its first sheet) under one `src_file`; an archive gives one table per
    member, numbered from `src_file` up. The file is read once; a FileSpec `sha256` must match
    those bytes.

    Basis: Table 3.3 (Accepted Formats); 3.2.1.1; stage SPEC 4.2 and 4.3; SD-2; SD-3; SD-49;
    SD-50; SD-56.
    """
    guard.ensure_custodian(cfg)
    path = Path(path)
    plan = _plan(column_map, cfg.column_map or "")
    rel_path = _relative(path)
    suffix = path.suffix.lower()
    if suffix == ".xls":
        raise FileFormatRefused(FileFormatRefused.LEGACY_XLS)
    if suffix not in (".xlsx", ".csv", ".zip"):
        raise FileFormatRefused(FileFormatRefused.NOT_AN_EXPORT)
    data = path.read_bytes()
    if data.startswith(LEGACY_SIGNATURE):
        raise FileFormatRefused(FileFormatRefused.LEGACY_XLS)
    is_zip_container = data.startswith(ZIP_SIGNATURE)  # .xlsx and .zip are both zip files
    if is_zip_container != (suffix in (".xlsx", ".zip")):
        raise FileFormatRefused(FileFormatRefused.NOT_AN_EXPORT)
    spec = _spec_for(path, cfg)
    file_sha256 = hashlib.sha256(data).hexdigest()
    if spec is not None and spec[2] and spec[1].sha256 not in (None, file_sha256):
        raise ConfigError(
            f"config/datasets/{cfg.dataset_id}.yaml",
            f"files.{spec[0]}.sha256",
            f"does not match the bytes of {rel_path}",
        )
    if suffix == ".zip":
        return _read_archive(
            data, plan=plan, rel_path=rel_path, src_file=src_file, cfg=cfg, spec=spec
        )
    if suffix == ".xlsx":
        return _read_workbook(
            data,
            plan=plan,
            rel_path=rel_path,
            file_sha256=file_sha256,
            src_file=src_file,
            cfg=cfg,
            spec=spec,
        )
    return [
        _read_text(data, plan=plan, rel_path=rel_path, file_sha256=file_sha256, src_file=src_file)
    ]
