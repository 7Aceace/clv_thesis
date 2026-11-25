"""T1.01: every connection enforces foreign keys and uses a single-file journal."""

from __future__ import annotations

import sqlite3

import pytest

from clvpipe.core import db, hashing, paths, sealed


def test_t1_01_main_connection_has_foreign_keys_on(synthetic_cfg):
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    finally:
        conn.close()


def test_t1_01_main_connection_journal_mode_delete(synthetic_cfg, tmp_path):
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        assert conn.isolation_level is None
    finally:
        conn.close()

    # A new file starts in DELETE mode anyway, so also start from a file left in WAL mode.
    wal_file = tmp_path / "wal.sqlite"
    raw = sqlite3.connect(wal_file)
    assert raw.execute("PRAGMA journal_mode = WAL").fetchone()[0] == "wal"
    raw.close()
    conn = db.connect(wal_file, readonly=False)
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
    finally:
        conn.close()


def test_t1_01_sealed_writer_has_same_pragmas(synthetic_cfg):
    main = db.open_main(synthetic_cfg, create=True)
    try:
        with sealed.open_sealed_writer(synthetic_cfg, main) as write:
            assert write.conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
            assert write.conn.execute("PRAGMA journal_mode").fetchone()[0] == "delete"
        assert write.sha256 == hashing.sha256_file(paths.sealed_path(synthetic_cfg))
    finally:
        main.close()


def test_t1_01_readonly_connection_cannot_write(synthetic_cfg):
    db.open_main(synthetic_cfg, create=True).close()
    conn = db.open_main(synthetic_cfg, readonly=True)
    try:
        assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            conn.execute("UPDATE dataset SET source = 'changed'")
    finally:
        conn.close()
