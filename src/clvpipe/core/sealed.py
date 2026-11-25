"""The sealed holdout file: written once by the split builder, read only after a freeze.

Only `clvpipe.stage1.splits` (writer) and `clvpipe.stage2.holdout` (reader) import this
module; the import contracts enforce it. The reader itself checks the freeze row and the
file hash, so no second caller can skip them.
"""

from __future__ import annotations

import os
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from clvpipe.core import db, guard, hashing, paths
from clvpipe.core.errors import SealedReadRefused, SealedWriteRefused, StageFrozenError

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig


@dataclass
class SealedWrite:
    """The open connection to the partial sealed file, and its hash once it is in place."""

    conn: sqlite3.Connection
    sha256: str | None = None


def _belongs_to(cfg: DatasetConfig, main_conn: sqlite3.Connection) -> bool:
    row = main_conn.execute("SELECT dataset_id FROM dataset").fetchone()
    return row is not None and row[0] == cfg.dataset_id


def _remove(path: Path) -> None:
    path.unlink(missing_ok=True)
    Path(f"{path}-journal").unlink(missing_ok=True)


def _fsync_file(path: Path) -> None:
    descriptor = os.open(path, os.O_RDWR | getattr(os, "O_BINARY", 0))
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _fsync_folder(folder: Path) -> None:
    if os.name != "posix":
        return
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


@contextmanager
def open_sealed_writer(cfg: DatasetConfig, main_conn: sqlite3.Connection) -> Iterator[SealedWrite]:
    """Build the sealed file beside the main file and put it in place atomically.

    Writing goes to `<id>_holdout.sqlite.partial`. On a clean exit the file is committed,
    closed and flushed, replaces `<id>_holdout.sqlite`, the folder is flushed, and the hash is
    stored on the handle. On an exception the partial file is deleted and any earlier sealed
    file is left as it was.

    Basis: 3.2.5; 3.2.12; Table 3.13 (Integrity Rules Enforced by the Project Database);
    D1.15; SD-8; SD-34.
    """
    guard.ensure_custodian(cfg)
    if db.has_freeze(main_conn):
        raise StageFrozenError(cfg.dataset_id)
    if not _belongs_to(cfg, main_conn):
        raise SealedWriteRefused(cfg.dataset_id, "the main connection belongs to another dataset")
    final = paths.sealed_path(cfg)
    partial = paths.assert_outside_repo(final.with_name(final.name + ".partial"))
    final.parent.mkdir(parents=True, exist_ok=True)
    _remove(partial)
    conn = db.connect(partial, readonly=False)
    handle = SealedWrite(conn=conn)
    try:
        db.migrate(conn, [1])
        db.register_dataset(conn, cfg, "sealed")
        yield handle
        if conn.in_transaction:
            conn.execute("COMMIT")
        conn.close()
        _fsync_file(partial)
        os.replace(partial, final)
        _fsync_folder(final.parent)
    except BaseException:
        conn.close()
        _remove(partial)
        raise
    handle.sha256 = hashing.sha256_file(final)


def open_sealed_reader(cfg: DatasetConfig, main_conn: sqlite3.Connection) -> sqlite3.Connection:
    """Open the sealed file read-only, after a freeze and only if its hash matches.

    The expected hash is `sealed_sha256` on the main file's reporting split row, or on the
    gate row for a gate dataset.

    Basis: 3.2.5; Table 3.13 (Integrity Rules Enforced by the Project Database); SD-1.
    """
    guard.ensure_custodian(cfg)
    if not db.has_freeze(main_conn):
        raise SealedReadRefused(cfg.dataset_id, "the main file holds no freeze row")
    if not _belongs_to(cfg, main_conn):
        raise SealedReadRefused(cfg.dataset_id, "the main connection belongs to another dataset")
    split_id = "gate" if cfg.role == "gate" else "reporting"
    row = main_conn.execute(
        "SELECT sealed_sha256 FROM split WHERE split_id = ?", (split_id,)
    ).fetchone()
    if row is None or row[0] is None:
        raise SealedReadRefused(
            cfg.dataset_id, f"the main file records no sealed hash on the {split_id} split"
        )
    path = paths.sealed_path(cfg)
    if not path.is_file():
        raise SealedReadRefused(cfg.dataset_id, "the sealed file is missing")
    if hashing.sha256_file(path) != row[0]:
        raise SealedReadRefused(
            cfg.dataset_id, "the sealed file does not match the hash recorded in the main file"
        )
    return db.connect(path, readonly=True)
