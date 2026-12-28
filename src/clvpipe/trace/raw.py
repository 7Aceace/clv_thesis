"""The export of a recorded run as its files hold it, joined to the canonical frame.

`read_raw` reads each file again with `stage1.formats.read_export`, which keeps the mapped
columns only. `joined` sets each row beside the row that the loader made from it. The username
and the status label are read by the loader's own field reader, so no rule is written twice.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime, time
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from clvpipe.core import config, paths
from clvpipe.core.config import ColumnMap
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import canonical, formats
from clvpipe.stage1.clean import SOURCE_ORDER
from clvpipe.trace.source import Source

RAW = "raw "  # before the name of an export column that stands beside canonical fields
NAME, LABEL = "read_as", "raw_status"  # the username and the status label as the loader reads them


@dataclass(frozen=True)
class RawRows:
    """Every row under the header of each file, and which rows are blank.

    `frame` holds the source position, the export's own columns, `NAME` and `LABEL`. `sheets`
    holds the file number, the rows and the blank rows of each sheet, one without rows included.
    `inputs` maps a canonical field to the export columns it is read from.

    Basis: Table 3.3; Table 3.4; SD-51.
    """

    frame: pd.DataFrame
    blank: np.ndarray
    sheets: tuple[tuple[int, int, int], ...]
    headers: tuple[str, ...]
    inputs: Mapping[str, tuple[str, ...]]
    column_map: ColumnMap


def read_raw(source: Source) -> RawRows:
    """Read the export files again, in the order and with the numbers of the loader.

    A file whose bytes are not the ones the loader read is refused.

    Basis: Table 3.3; Section 4.3; 3.2.11; SD-25; SD-50; SD-104; SD-126.
    """
    if "raw" in source.memo:
        return source.memo["raw"]  # type: ignore[return-value]
    cfg, map_name = source.cfg, str(source.cfg.column_map)
    column_map = config.load_column_map(map_name, source.config_dir)
    inputs = canonical.field_inputs(column_map, map_name)
    tables: list[formats.RawTable] = []
    for path in paths.raw_paths(cfg):
        number = tables[-1].src_file + 1 if tables else 0
        tables += formats.read_export(path, number, cfg, column_map)
    if {table.rel_path: table.file_sha256 for table in tables} != source.files:
        raise IntegrityFailure("source_files", "the export changed while this command ran")
    present = {h for table in tables for h in table.columns}
    headers = tuple(dict.fromkeys(h for hs in inputs.values() for h in hs if h in present))
    zone = ZoneInfo(cfg.timezone)
    names = (*SOURCE_ORDER, *headers, NAME, LABEL)
    values: dict[str, list[object]] = {name: [] for name in names}
    blank: list[bool] = []
    sheets: list[tuple[int, int, int]] = []
    for table in tables:
        size, at = len(table.rows), {h: i for i, h in enumerate(table.columns)}
        values["_src_file"] += [table.src_file] * size
        values["_src_sheet"] += [table.src_sheet] * size
        values["_src_row"] += range(table.first_row, table.first_row + size)
        for h in headers:
            values[h] += [_plain(row[at[h]]) for row in table.rows] if h in at else [None] * size
        for name, field in ((NAME, "username"), (LABEL, "order_status")):
            read = canonical._FieldReader(
                field, column_map.fields[field], tuple(at[h] for h in inputs[field]),
                cfg.minor_unit_exp, zone,
            )  # fmt: skip
            values[name] += [None if v is canonical._EMPTY else v for v in map(read, table.rows)]
        blanks = [all(map(canonical._is_blank, row)) for row in table.rows]
        blank += blanks
        sheets.append((table.src_file, size, sum(blanks)))
    frame = pd.DataFrame(
        {n: pd.Series(v, dtype="int64" if n in ("_src_file", "_src_row") else object)
         for n, v in values.items()}
    )  # fmt: skip
    raw = RawRows(frame, np.array(blank, dtype=bool), tuple(sheets), headers, inputs, column_map)
    source.memo["raw"] = raw
    return raw


def joined(source: Source) -> pd.DataFrame:
    """Return each canonical row with its raw cells, in the order of the canonical frame.

    The export's columns get the prefix `RAW`. A canonical row without a raw row is refused, and
    so is a raw row without a canonical one, unless a benchmark cut leaves it out.

    Basis: SD-126 point 5; D1.16.
    """
    if "joined" in source.memo:
        return source.memo["joined"]  # type: ignore[return-value]
    raw = read_raw(source)
    rows = raw.frame.loc[~raw.blank].rename(columns={h: RAW + h for h in raw.headers})
    out = source.frame.merge(rows, on=SOURCE_ORDER, how="inner", validate="one_to_one")
    cut = source.cfg.benchmark_cut is not None
    if len(out) != len(source.frame) or (len(rows) != len(out) and not cut):
        raise IntegrityFailure(
            "trace_rows",
            f"{len(rows)} rows of the export, {len(source.frame)} rows from the loader and"
            f" {len(out)} rows in both",
        )
    source.memo["joined"] = out
    return out


def _plain(cell: object) -> object:
    """Return a cell as a trace can hold it: a date or a time becomes text."""
    if isinstance(cell, datetime):
        return cell.isoformat(sep=" ")
    if isinstance(cell, date | time):
        return cell.isoformat()
    return cell if cell is None or isinstance(cell, str | int | float) else str(cell)
