"""T1.06: one dataset per file; its identity never changes once registered."""

from __future__ import annotations

import sqlite3

import pytest

from clvpipe.core import db
from clvpipe.core.errors import IntegrityFailure


def test_t1_06_second_dataset_insert_aborts(synthetic_cfg):
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        with pytest.raises(sqlite3.IntegrityError, match="exactly one row per file"):
            conn.execute(
                "INSERT INTO dataset (dataset_id, file_kind, role, loader, source, currency,"
                " minor_unit_exp, timezone, coverage_basis, created_at)"
                " VALUES ('other_t1', 'main', 'synthetic', 'shopee', 'synthetic', 'PHP', 2,"
                " 'Asia/Manila', 'declared', '2026-11-24T00:00:00Z')"
            )
        assert conn.execute("SELECT count(*) FROM dataset").fetchone()[0] == 1
    finally:
        conn.close()


def test_t1_06_identity_update_aborts(synthetic_cfg):
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        for change in ("dataset_id = 'other_t1'", "role = 'local'", "file_kind = 'sealed'"):
            with pytest.raises(sqlite3.IntegrityError, match="identity is fixed"):
                conn.execute(f"UPDATE dataset SET {change}")  # noqa: S608
        row = conn.execute("SELECT dataset_id, role, file_kind FROM dataset").fetchone()
        assert row == ("synthetic_t1", "synthetic", "main")
    finally:
        conn.close()


def test_t1_06_register_refuses_other_dataset_on_existing_file(synthetic_cfg, make_cfg):
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        db.register_dataset(conn, synthetic_cfg, "main")
        other = make_cfg("other_t1", "synthetic")
        with pytest.raises(IntegrityFailure) as refusal:
            db.register_dataset(conn, other, "main")
        assert str(refusal.value) == (
            "Integrity check failed: dataset_identity: file holds synthetic_t1 (synthetic, main),"
            " expected other_t1 (synthetic, main)"
        )
        with pytest.raises(IntegrityFailure):
            db.register_dataset(conn, synthetic_cfg, "sealed")
        assert conn.execute("SELECT count(*) FROM dataset").fetchone()[0] == 1
    finally:
        conn.close()
