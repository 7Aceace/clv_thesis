"""SHA-256 of files, configurations and table contents.

Hashes tie a run row to the exact configuration and files it used, and let a rerun show that
it rebuilt the same tables. Canonical JSON fixes key order, separators, text encoding and the
spelling of floats, so equal content always gives equal bytes.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Collection, Mapping
from pathlib import Path

DEFAULT_EXCLUDE = ("run_id", "created_at", "started_at", "finished_at", "applied_at")


def sha256_file(path: Path, chunk: int = 1 << 20) -> str:
    """Return the lower-case hexadecimal SHA-256 of a file's bytes, read in chunks.

    Basis: 3.2.11; Table 3.12 (Tables of the Project Database).
    """
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while block := handle.read(chunk):
            digest.update(block)
    return digest.hexdigest()


def _canonical(value: object) -> object:
    if value is None or isinstance(value, bool | str):
        return value
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        return value.hex()
    if isinstance(value, Mapping):
        out = {}
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"canonical JSON keys must be text, not {type(key).__name__}")
            out[key] = _canonical(item)
        return out
    if isinstance(value, list | tuple):
        return [_canonical(item) for item in value]
    raise TypeError(f"canonical JSON cannot encode {type(value).__name__}")


def canonical_json(obj: object) -> bytes:
    """Return `obj` as canonical JSON bytes.

    Keys are sorted, separators are `,` and `:`, text is UTF-8 and floats are written with
    `float.hex`, so the bytes never depend on dictionary order or float printing.

    Basis: 3.2.11; Section 4.7 (determinism).
    """
    return json.dumps(
        _canonical(obj),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def config_sha256(resolved: Mapping) -> str:
    """Return the SHA-256 of a resolved configuration's canonical JSON.

    Basis: 3.2.11; SD-23.
    """
    return hashlib.sha256(canonical_json(resolved)).hexdigest()


def _quoted(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def table_content_sha256(
    conn: sqlite3.Connection,
    table: str,
    exclude: Collection[str] = DEFAULT_EXCLUDE,
) -> str:
    """Return the SHA-256 of a table's rows without its run and time columns.

    Rows are read in primary-key order; when a primary-key column is excluded, the remaining
    columns order the rows instead, so the result depends on content only. Each row is hashed
    as canonical JSON. The caller passes the connection; this function opens no file.

    Basis: 3.2.11; Section 4.7 (determinism); T1.27.
    """
    known = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)
    ).fetchone()
    if known is None:
        raise ValueError(f"no table named {table}")
    info = conn.execute(f"PRAGMA table_info({_quoted(table)})").fetchall()
    columns = [row[1] for row in info if row[1] not in exclude]
    primary = [row[1] for row in sorted(info, key=lambda row: row[5]) if row[5] > 0]
    if any(column in exclude for column in primary) or not primary:
        order = columns
    else:
        order = primary + [column for column in columns if column not in primary]
    select = ", ".join(_quoted(column) for column in columns)
    order_by = ", ".join(_quoted(column) for column in order)
    sql = f"SELECT {select} FROM {_quoted(table)} ORDER BY {order_by}"  # noqa: S608
    digest = hashlib.sha256()
    for row in conn.execute(sql):
        digest.update(canonical_json(dict(zip(columns, row, strict=True))))
        digest.update(b"\n")
    return digest.hexdigest()
