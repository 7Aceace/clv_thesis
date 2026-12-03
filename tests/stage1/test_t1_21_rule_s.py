"""T1.21: Rule S. Nothing after the reporting cutoff reaches the main file before a freeze."""

from __future__ import annotations

import hashlib
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest
from helpers.frames import build_orders, freeze, key_of, long_orders, opened

from clvpipe.core import db, paths
from clvpipe.core.errors import RuleSViolation, StageFrozenError
from clvpipe.core.sealed import open_sealed_writer

CUTOFF = "2021-12-31"
LINES = ("line_item", "substr(order_timestamp, 1, 10)")
HEADERS = ("order_header", "order_date")
OCCASIONS = ("orders", "occasion_date")
HOLDOUT = ("holdout_orders", "occasion_date")


def _count(conn: sqlite3.Connection, table: str, where: str = "1") -> int:
    return conn.execute(f"SELECT count(*) FROM {table} WHERE {where}").fetchone()[0]  # noqa: S608


def _split_ids(conn: sqlite3.Connection, table: str) -> set[str]:
    return {row[0] for row in conn.execute(f"SELECT DISTINCT split_id FROM {table}")}  # noqa: S608


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def built(synthetic_cfg, fake_git):
    result, run_id = build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    return synthetic_cfg, result, run_id


def test_t1_21_main_dated_rows_on_or_before_cutoff(built) -> None:
    """Every dated row of the main file is on or before the cutoff, and the rest is sealed.

    Basis: 3.2.5; Table 3.13; D1.6.
    """
    cfg, result, _ = built
    with opened(cfg) as (main, sealed):
        for table, day in (LINES, HEADERS, OCCASIONS):
            assert _count(main, table) > 0, table
            assert _count(main, table, f"{day} > '{CUTOFF}'") == 0, table
        assert _count(sealed, "orders") == 0
        for table, day in (LINES, HEADERS, HOLDOUT):
            assert _count(sealed, table) > 0, table
            assert _count(sealed, table, f"{day} <= '{CUTOFF}'") == 0, table
            assert result.sealed.rows[table] == _count(sealed, table), table
        total = _count(main, "line_item") + _count(sealed, "line_item")
    assert total == len(long_orders())
    assert result.sealed.max_dates_ok is True


def test_t1_21_holdout_orders_and_customer_full_empty_in_main(built) -> None:
    """The main file holds no holdout occasion, no full window and no sealed split's rows.

    Basis: 3.2.5; Table 3.13; D1.6.
    """
    cfg, _, _ = built
    with opened(cfg) as (main, sealed):
        assert _count(main, "holdout_orders") == _count(main, "customer_full") == 0
        assert _count(sealed, "customer_full") == 9
        assert _split_ids(main, "customer_calib") == {"selection", "reporting"}
        assert _split_ids(main, "holdout_actual") == {"selection"}
        assert _split_ids(sealed, "customer_calib") == {"adversarial"}
        assert _split_ids(sealed, "holdout_actual") == {"reporting", "adversarial"}


def test_t1_21_sealed_hash_matches_split_row(built) -> None:
    """The reporting row alone stores the SHA-256 of the sealed file's bytes.

    Basis: 3.2.5; Table 3.13.
    """
    cfg, result, _ = built
    digest = _sha(paths.sealed_path(cfg))
    with opened(cfg) as (main, sealed):
        stored = dict(main.execute("SELECT split_id, sealed_sha256 FROM split"))
        copies = dict(sealed.execute("SELECT split_id, sealed_sha256 FROM split"))
    assert stored == {"selection": None, "reporting": digest, "adversarial": None}
    assert copies == dict.fromkeys(stored)
    assert result.sealed_sha256 == digest


def test_t1_21_sealed_writer_refuses_after_freeze(built) -> None:
    """The sealed writer refuses once a freeze row exists and leaves the file as it was.

    Basis: 3.2.5; SD-8.
    """
    cfg, _, _ = built
    before = _sha(paths.sealed_path(cfg))
    freeze(cfg)
    with (
        closing(db.open_main(cfg)) as conn,
        pytest.raises(StageFrozenError),
        open_sealed_writer(cfg, conn),
    ):
        pass
    assert _sha(paths.sealed_path(cfg)) == before


def test_t1_21_rerun_refused_after_freeze(built) -> None:
    """A Stage 1 rerun is refused after a freeze and changes neither file.

    Basis: 3.2.5; SD-8.
    """
    cfg, _, run_id = built
    before = _sha(paths.sealed_path(cfg))
    freeze(cfg)
    with pytest.raises(StageFrozenError):
        build_orders(cfg, long_orders(), "2020-01", "2022-12")
    assert _sha(paths.sealed_path(cfg)) == before
    with opened(cfg) as (main, _):
        assert main.execute("SELECT DISTINCT run_id FROM orders").fetchall() == [(run_id,)]


def test_t1_21_planted_post_cutoff_row_rolls_back_main(built) -> None:
    """A post-cutoff row in the main transaction raises and leaves the earlier build in place.

    A trigger plants the row, so the test does not depend on how the builder divides frames.

    Basis: 3.2.5; D1.6; SD-7.
    """
    cfg, _, run_id = built
    plant = (
        "CREATE TRIGGER plant AFTER INSERT ON split WHEN NEW.split_id = 'reporting' BEGIN"
        " INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor, n_orders,"
        " n_orders_discounted, run_id) VALUES (999999, '{key}', '2022-01-01', 100, 1, 0,"
        " NEW.run_id); END"
    )
    with closing(db.connect(paths.main_path(cfg), readonly=False)) as conn:
        conn.execute(plant.format(key=key_of("planted")))
    with pytest.raises(RuleSViolation, match="orders: 1 rows dated after 2021-12-31"):
        build_orders(cfg, long_orders(), "2020-01", "2022-12")
    with opened(cfg) as (main, _):
        assert _count(main, "orders", "occasion_id = 999999") == 0
        assert main.execute("SELECT DISTINCT run_id FROM orders").fetchall() == [(run_id,)]
        sql = "SELECT sealed_sha256 FROM split WHERE split_id = 'reporting'"
        stored = main.execute(sql).fetchone()[0]
        failed = main.execute("SELECT error_class FROM run WHERE status = 'failed'").fetchall()
    assert failed == [("RuleSViolation",)]
    # The sealed file was rebuilt first, so its hash no longer matches and Stage 2 refuses it.
    assert stored != _sha(paths.sealed_path(cfg))


def test_t1_21_too_short_keeps_customer_full_in_main(synthetic_cfg, fake_git) -> None:
    """A too-short dataset has no split and no sealed file; its full window is in main.

    Basis: 3.2.5; Table 3.13; D1.6.
    """
    orders = [("a", "2024-01-05T08:00:00", 100), ("a", "2024-06-05T08:00:00", 100)]
    orders += [("b", "2025-07-31T23:30:00", 100)]
    result, _ = build_orders(synthetic_cfg, orders, "2024-01", "2025-07")

    assert (result.sealed, result.sealed_sha256, result.plan.windows) == (None, None, ())
    assert not paths.sealed_path(synthetic_cfg).exists()
    with opened(synthetic_cfg) as (main, _):
        rows = main.execute("SELECT x, frequency_conv FROM customer_full ORDER BY x").fetchall()
        assert rows == [(0, 1), (1, 2)]
        assert _count(main, "split") == _count(main, "customer_calib") == 0
        assert _count(main, "orders") == 3


def test_t1_21_main_holds_no_holdout_purchase_totals(built) -> None:
    """No split or dataset value equals a holdout purchase count or a holdout sales total.

    Basis: 3.2.5; D1.6; SD-7; SD-100.
    """
    cfg, _, _ = built
    reporting = "split_id = 'reporting'"
    with opened(cfg) as (main, sealed):
        totals = {
            _count(sealed, "holdout_orders"),
            sealed.execute("SELECT sum(value_minor) FROM holdout_orders").fetchone()[0],
            sealed.execute(f"SELECT sum(y) FROM holdout_actual WHERE {reporting}").fetchone()[0],  # noqa: S608
        }
        rows = main.execute("SELECT * FROM split").fetchall()
        rows += main.execute("SELECT * FROM dataset").fetchall()
    assert totals == {19, 17300, 16}
    assert not totals & {cell for row in rows for cell in row}
