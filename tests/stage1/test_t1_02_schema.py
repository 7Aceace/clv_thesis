"""T1.02: the Stage 1 schema refuses bad rows, and its two copies cannot drift apart."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

import pytest

from clvpipe.core import db
from clvpipe.core.errors import SchemaDriftError

REPO = Path(__file__).resolve().parents[2]
RUN_ID = "f" * 32
CUSTOMER = "a" * 64


def _insert_run(conn: sqlite3.Connection, dataset_id: str) -> None:
    conn.execute(
        "INSERT INTO run (run_id, dataset_id, stage, step, increment, status, git_commit,"
        " git_dirty, allow_dirty, config_sha256, seed, lib_versions, started_at)"
        " VALUES (?, ?, 1, 'test', 'S1.1', 'running', ?, 0, 0, ?, 0, '{}',"
        " '2026-11-24T00:00:00Z')",
        (RUN_ID, dataset_id, "0" * 40, "0" * 64),
    )


def _insert_order(conn: sqlite3.Connection, **overrides: object) -> None:
    row: dict[str, object] = {
        "order_id": "O1",
        "customer_key": CUSTOMER,
        "order_ts": "2024-03-01T10:00:00",
        "order_date": "2024-03-01",
        "n_lines": 1,
        "value_minor": 1000,
        "is_discounted": 0,
        "run_id": RUN_ID,
    }
    row.update(overrides)
    columns = ", ".join(row)
    marks = ", ".join("?" for _ in row)
    sql = f"INSERT INTO order_header ({columns}) VALUES ({marks})"  # noqa: S608
    conn.execute(sql, tuple(row.values()))


def _insert_line(conn: sqlite3.Connection, **overrides: object) -> None:
    row: dict[str, object] = {
        "order_id": "O1",
        "line_no": 1,
        "customer_key": CUSTOMER,
        "order_timestamp": "2024-03-01T10:00:00",
        "order_status": "completed",
        "quantity": 1,
        "line_net_value": 1000,
        "run_id": RUN_ID,
    }
    row.update(overrides)
    columns = ", ".join(row)
    marks = ", ".join("?" for _ in row)
    sql = f"INSERT INTO line_item ({columns}) VALUES ({marks})"  # noqa: S608
    conn.execute(sql, tuple(row.values()))


@pytest.fixture
def main(synthetic_cfg):
    conn = db.open_main(synthetic_cfg, create=True)
    _insert_run(conn, synthetic_cfg.dataset_id)
    _insert_order(conn)
    yield conn
    conn.close()


@pytest.fixture
def gate_main(data_dirs, make_cfg):
    """The main file of a gate dataset, the one role that may hold a zero value (SD-99)."""
    cfg = make_cfg(
        "gate_t1",
        "gate",
        loader="cdnow",
        coverage_basis="published",
        files=[{"path": "public/gate_t1/raw/sample.txt", "sha256": "0" * 64}],
        column_map=None,
        status_map=None,
    )
    conn = db.open_main(cfg, create=True)
    _insert_run(conn, cfg.dataset_id)
    yield conn
    conn.close()


def test_t1_02_strict_rejects_text_in_integer_column(main):
    with pytest.raises(sqlite3.IntegrityError, match="cannot store TEXT value in INTEGER column"):
        _insert_order(main, order_id="O2", n_lines="three")


def test_t1_02_duplicate_line_key_rejected(main):
    _insert_line(main)
    with pytest.raises(sqlite3.IntegrityError, match="UNIQUE constraint failed"):
        _insert_line(main)


def test_t1_02_non_positive_line_value_rejected(main):
    for value in (0, -5):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            _insert_line(main, line_net_value=value)


def test_t1_02_zero_first_purchase_features_are_allowed(gate_main):
    gate_main.execute(
        "INSERT INTO split (split_id, tier, calib_start, calib_end, skipped,"
        " skipped_reason, run_id)"
        " VALUES ('selection', 'long', '2024-01-01', '2024-12-31', 1, 'test', ?)",
        (RUN_ID,),
    )
    gate_main.execute(
        "INSERT INTO customer_calib (split_id, customer_key, x, t_x, t_cal, m_x_amt, v1_amt,"
        " recency_conv, frequency_conv, monetary_conv, run_id)"
        " VALUES ('selection', ?, 0, 0.0, 1.0, 0.0, 0.0, 0.0, 1, 0.0, ?)",
        (CUSTOMER, RUN_ID),
    )
    gate_main.execute(
        "INSERT INTO customer_full (customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv,"
        " frequency_conv, monetary_conv, run_id)"
        " VALUES (?, 0, 0.0, 1.0, 0.0, 0.0, 0.0, 1, 0.0, ?)",
        (CUSTOMER, RUN_ID),
    )

    for customer, v1_amt, monetary_conv in (("b" * 64, -1.0, 0.0), ("c" * 64, 0.0, -1.0)):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            gate_main.execute(
                "INSERT INTO customer_full (customer_key, x, t_x, t_cal, m_x_amt, v1_amt,"
                " recency_conv, frequency_conv, monetary_conv, run_id)"
                " VALUES (?, 0, 0.0, 1.0, 0.0, ?, 0.0, 1, ?, ?)",
                (customer, v1_amt, monetary_conv, RUN_ID),
            )


OCCASION_SQL = (
    "INSERT INTO {} (occasion_id, customer_key, occasion_date, value_minor, n_orders,"
    " n_orders_discounted, run_id) VALUES (?, ?, '2024-03-01', ?, 1, 0, ?)"
)
FULL_SQL = (
    "INSERT INTO customer_full (customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv,"
    " frequency_conv, monetary_conv, run_id) VALUES (?, 0, 0.0, 1.0, 0.0, ?, 0.0, 1, ?, ?)"
)
CALIB_SQL = (
    "INSERT INTO customer_calib (split_id, customer_key, x, t_x, t_cal, m_x_amt, v1_amt,"
    " recency_conv, frequency_conv, monetary_conv, run_id)"
    " VALUES (?, ?, 0, 0.0, 1.0, 0.0, ?, 0.0, 1, ?, ?)"
)


def _insert_gate_or_selection_split(conn: sqlite3.Connection, split_id: str, tier: str) -> None:
    conn.execute(
        "INSERT INTO split (split_id, tier, calib_start, calib_end, skipped, skipped_reason,"
        " run_id) VALUES (?, ?, '2024-01-01', '2024-12-31', 1, 'test', ?)",
        (split_id, tier, RUN_ID),
    )


def test_t1_02_zero_value_only_for_gate(main, gate_main):
    """A zero value is refused in every dataset except the gate one, by insert and by update.

    Basis: 3.2.1.3; 3.2.3; SD-66; SD-99.
    """
    refused = "allowed only for role gate"
    _insert_gate_or_selection_split(main, "selection", "long")
    for table in ("orders", "holdout_orders"):
        with pytest.raises(sqlite3.IntegrityError, match=refused):
            main.execute(OCCASION_SQL.format(table), (1, CUSTOMER, 0, RUN_ID))
        main.execute(OCCASION_SQL.format(table), (1, CUSTOMER, 100, RUN_ID))
        with pytest.raises(sqlite3.IntegrityError, match=refused):
            main.execute(f"UPDATE {table} SET value_minor = 0")  # noqa: S608
    for v1_amt, monetary in ((0.0, 1.0), (1.0, 0.0)):
        with pytest.raises(sqlite3.IntegrityError, match=refused):
            main.execute(FULL_SQL, (CUSTOMER, v1_amt, monetary, RUN_ID))
        with pytest.raises(sqlite3.IntegrityError, match=refused):
            main.execute(CALIB_SQL, ("selection", CUSTOMER, v1_amt, monetary, RUN_ID))
    main.execute(FULL_SQL, (CUSTOMER, 1.0, 1.0, RUN_ID))
    main.execute(CALIB_SQL, ("selection", CUSTOMER, 1.0, 1.0, RUN_ID))
    for table in ("customer_full", "customer_calib"):
        for column in ("v1_amt", "monetary_conv"):
            with pytest.raises(sqlite3.IntegrityError, match=refused):
                main.execute(f"UPDATE {table} SET {column} = 0.0")  # noqa: S608

    _insert_gate_or_selection_split(gate_main, "gate", "gate")
    for table in ("orders", "holdout_orders"):
        gate_main.execute(OCCASION_SQL.format(table), (1, CUSTOMER, 0, RUN_ID))
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            gate_main.execute(OCCASION_SQL.format(table), (2, "b" * 64, -1, RUN_ID))
    gate_main.execute(FULL_SQL, (CUSTOMER, 0.0, 0.0, RUN_ID))
    gate_main.execute(CALIB_SQL, ("gate", CUSTOMER, 0.0, 0.0, RUN_ID))


def test_t1_02_zero_value_update_is_allowed_for_gate(gate_main):
    """An update to zero is accepted in the gate dataset, in all four tables.

    Basis: 3.2.1.3; SD-66; SD-99.
    """
    _insert_gate_or_selection_split(gate_main, "gate", "gate")
    for table in ("orders", "holdout_orders"):
        gate_main.execute(OCCASION_SQL.format(table), (1, CUSTOMER, 100, RUN_ID))
    gate_main.execute(FULL_SQL, (CUSTOMER, 1.0, 1.0, RUN_ID))
    gate_main.execute(CALIB_SQL, ("gate", CUSTOMER, 1.0, 1.0, RUN_ID))

    for table, columns in (
        ("orders", ("value_minor",)),
        ("holdout_orders", ("value_minor",)),
        ("customer_full", ("v1_amt", "monetary_conv")),
        ("customer_calib", ("v1_amt", "monetary_conv")),
    ):
        for column in columns:
            gate_main.execute(f"UPDATE {table} SET {column} = 0")  # noqa: S608
            stored = gate_main.execute(f"SELECT {column} FROM {table}").fetchall()  # noqa: S608
            assert stored == [(0,)], (table, column)


def test_t1_02_artifact_accepts_its_five_kinds_and_no_other(main):
    """A saved model file is one of the five kinds of artifact, and no other kind is accepted.

    Basis: 3.2.12; Table 3.12 (Tables of the Project Database); SD-103.
    """
    sql = "INSERT INTO artifact (run_id, kind, rel_path, size_bytes, sha256) VALUES (?, ?, ?, 1, ?)"
    kinds = ("source_file", "sealed_file", "report_json", "report_md", "model_file")
    for kind in kinds:
        main.execute(sql, (RUN_ID, kind, f"{kind}.bin", "0" * 64))
    stored = main.execute("SELECT kind FROM artifact ORDER BY artifact_id").fetchall()
    assert stored == [(kind,) for kind in kinds]

    for kind in ("model_files", "MODEL_FILE", "model", ""):
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            main.execute(sql, (RUN_ID, kind, f"other_{kind}.bin", "0" * 64))

    # Refused words alone cannot show that no other kind is accepted, so the whole rule of the
    # column in the built table is compared.
    built = main.execute("SELECT sql FROM sqlite_master WHERE name = 'artifact'").fetchone()[0]
    listed = ", ".join(f"'{kind}'" for kind in kinds)
    rule = f"kind TEXT NOT NULL CHECK (kind IN ({listed})), rel_path TEXT"
    assert rule in " ".join(built.split())


def test_t1_02_non_completed_status_rejected(main):
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        _insert_line(main, order_status="cancelled")


def test_t1_02_raw_username_rejected_as_customer_key(main):
    with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
        _insert_line(main, customer_key="juan_dela_cruz88")


def test_t1_02_core_schema_matches_docs_schema_byte_for_byte():
    core = REPO / "src" / "clvpipe" / "core" / "schema" / "stage1.sql"
    docs = REPO / "docs" / "stages" / "stage1" / "schema.sql"
    core_hash = hashlib.sha256(core.read_bytes()).hexdigest()
    docs_hash = hashlib.sha256(docs.read_bytes()).hexdigest()
    assert core_hash == docs_hash


def test_t1_02_migrate_refuses_changed_schema(synthetic_cfg, fake_repo, tmp_path):
    # A file whose recorded Stage 1 script differs was built with another schema.
    conn = db.open_main(synthetic_cfg, create=True)
    conn.execute("UPDATE schema_version SET sha256 = ? WHERE stage = 1", ("0" * 64,))
    with pytest.raises(SchemaDriftError):
        db.migrate(conn, [1])
    conn.close()
    with pytest.raises(SchemaDriftError):
        db.open_main(synthetic_cfg)

    # A core script that differs from the documented contract is refused before it applies.
    docs = fake_repo / "docs" / "stages" / "stage1"
    docs.mkdir(parents=True)
    (docs / "schema.sql").write_bytes(b"-- another schema\n")
    fresh = db.connect(tmp_path / "fresh.sqlite", readonly=False)
    try:
        with pytest.raises(SchemaDriftError):
            db.migrate(fresh, [1])
        assert fresh.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] == 0
    finally:
        fresh.close()
