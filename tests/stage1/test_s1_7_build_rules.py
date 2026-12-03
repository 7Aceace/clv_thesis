"""S1.7 rule tests: the edges of the split builder beyond T1.19, T1.21 and T1.22."""

from __future__ import annotations

import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import date

import pandas as pd
import pytest
from helpers import files
from helpers.frames import (
    build,
    build_orders,
    freeze,
    gate_batch,
    gate_cfg,
    key_of,
    long_orders,
    months_info,
    opened,
    stage_one,
)
from synthetic import shopee_like

from clvpipe.core import config, db, paths
from clvpipe.core.errors import (
    IntegrityFailure,
    RuleSViolation,
    SealedWriteRefused,
    StageFrozenError,
)
from clvpipe.stage1 import clean, loaders, occasions, splits
from clvpipe.stage1 import months as stage1_months
from clvpipe.stage1.splits import StageOneFrames

SPLITS = (
    "SELECT split_id, calib_start, calib_end, holdout_start, holdout_end, calib_months,"
    " holdout_months, calib_ref, skipped, skipped_reason FROM split ORDER BY split_id"
)


def _rows(cfg, sql: str, *, sealed: bool = False) -> list[tuple]:
    with opened(cfg) as (main, sealed_conn):
        return (sealed_conn if sealed else main).execute(sql).fetchall()


def test_adversarial_counts_stay_out_of_main(synthetic_cfg, fake_git) -> None:
    """The adversarial row's counts come from post-cutoff data, so only the sealed copy has them.

    Basis: 3.2.5; D1.6; SD-100.
    """
    build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    sql = (
        "SELECT n_customers_calib, n_new_in_holdout, share_x0 FROM split"
        " WHERE split_id = 'adversarial'"
    )
    assert _rows(synthetic_cfg, sql) == [(None, None, None)]
    assert _rows(synthetic_cfg, sql, sealed=True) == [(7, 1, None)]


def test_adversarial_that_opens_the_holdout_seals_only_y(synthetic_cfg, fake_git) -> None:
    """P of (Jan, Feb) opens the 2022 holdout, so the reporting calibration is reused.

    Basis: 3.2.5; Table 3.7.
    """
    extra = [
        ("winter", f"{year}-{month}-{day}T08:00:00", 100)
        for year in (2020, 2021, 2022)
        for month in ("01", "02")
        for day in ("03", "13", "23")
    ]
    result, _ = build_orders(synthetic_cfg, long_orders() + extra, "2020-01", "2022-12")
    assert result.peak.pair == (1, 2)
    assert ("adversarial", "2020-01-01", "2021-12-31", "2022-01-01", "2022-02-28", 24, 2,
            "reporting", 0, None) in _rows(synthetic_cfg, SPLITS)  # fmt: skip
    calib = "SELECT count(*) FROM customer_calib"
    assert _rows(synthetic_cfg, calib, sealed=True) == [(0,)]
    y = "SELECT customer_key, y FROM holdout_actual WHERE split_id = 'adversarial'"
    assert dict(_rows(synthetic_cfg, y, sealed=True))[key_of("winter")] == 6


def test_skipped_adversarial_row_is_stored(synthetic_cfg, fake_git) -> None:
    """P of (Dec, Jan) starts in the last holdout month, so the row is stored as skipped.

    Basis: 3.2.5; SD-96.
    """
    extra = [
        ("winter", f"{year}-{month}-{day:02d}T08:00:00", 100)
        for year in (2020, 2021)
        for month in ("12", "01")
        for day in range(1, 29)
        if (year, month) != (2020, "01")
    ]
    result, _ = build_orders(synthetic_cfg, long_orders() + extra, "2020-01", "2022-12")
    assert result.peak.pair == (12, 1)
    assert ("adversarial", "2020-01-01", "2021-12-31", None, None, 24, None, None, 1,
            "peak_crosses_holdout_boundary") in _rows(synthetic_cfg, SPLITS)  # fmt: skip
    actual = "SELECT DISTINCT split_id FROM holdout_actual"
    assert _rows(synthetic_cfg, actual, sealed=True) == [("reporting",)]


def test_peak_window_and_dataset_row_are_stored(synthetic_cfg, fake_git) -> None:
    """P sits on the reporting row with every average, and the dataset row is filled.

    Basis: 3.2.5; Table 3.12; SD-6; SD-37.
    """
    result, _ = build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    rows = _rows(
        synthetic_cfg,
        "SELECT split_id, peak_window, peak_window_basis FROM split WHERE peak_window IS NOT NULL",
    )
    assert [row[:2] for row in rows] == [("reporting", "06-07")]
    assert '"06-07":"5"' in rows[0][2].replace(" ", "")
    assert result.peak.pair == (6, 7)
    dataset = "SELECT n_complete_months, tier, last_complete_month, features_disabled FROM dataset"
    assert _rows(synthetic_cfg, dataset) == [(36, "long", "2022-12", '["regional_reading"]')]


def test_undefined_peak_is_stored_as_empty(synthetic_cfg, fake_git) -> None:
    """A short dataset without a complete calendar year stores no P and no average.

    Basis: 3.2.5; SD-6; SD-98.
    """
    orders = [(f"c{n}", f"{2010 + n // 12}-{n % 12 + 1:02d}-05T08:00:00", 100) for n in range(23)]
    orders.append(("first", "2009-12-05T08:00:00", 100))
    result, _ = build_orders(synthetic_cfg, orders, "2009-12", "2011-11")
    assert (result.plan.tier, result.peak.pair) == ("short", None)
    sql = "SELECT split_id, peak_window, peak_window_basis FROM split"
    assert _rows(synthetic_cfg, sql) == [("reporting", None, "{}")]


def test_rerun_replaces_data_and_keeps_ledger_history(synthetic_cfg, fake_git) -> None:
    """A rerun replaces the data rows and keeps the ledger rows of the earlier run.

    Basis: 3.2.11; Table 3.12 (`cleaning_ledger`, key `run_id`, `rule`); SD-8.
    """
    _, first = build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    _, second = build_orders(synthetic_cfg, long_orders()[:-1], "2020-01", "2022-12")
    for table in ("line_item", "order_header", "orders", "split", "customer_calib"):
        runs = _rows(synthetic_cfg, f"SELECT DISTINCT run_id FROM {table}")  # noqa: S608
        assert runs == [(second,)], table
    ledger = _rows(synthetic_cfg, "SELECT run_id, count(*) FROM cleaning_ledger GROUP BY run_id")
    assert dict(ledger) == {first: 5, second: 5}


def test_rerun_without_a_sealed_file_is_refused_after_freeze(synthetic_cfg, fake_git) -> None:
    """A dataset without a split writes no sealed file, and its rerun is still refused.

    Basis: 3.2.5; SD-8.
    """
    orders = [("a", "2024-01-05T08:00:00", 100)]
    _, run_id = build_orders(synthetic_cfg, orders, "2024-01", "2025-07")
    freeze(synthetic_cfg)
    with pytest.raises(StageFrozenError):
        build_orders(synthetic_cfg, orders, "2024-01", "2025-07")
    assert _rows(synthetic_cfg, "SELECT run_id FROM orders") == [(run_id,)]


def test_benchmark_cut_full_window_ends_on_the_cut(data_dirs, make_cfg, fake_git) -> None:
    """A benchmark cut has no split, and its full window ends on the last day of the cut.

    Basis: 3.2.5; D1.16; SD-82; SD-101.
    """
    cfg = make_cfg(
        "bench_t1",
        "benchmark_cut",
        loader="online_retail_ii",
        coverage_basis="observed",
        files=[{"path": "public/bench_t1/raw/x.xlsx", "sha256": "0" * 64}],
        split=False,
        r5=False,
        benchmark_cut={"start": "2010-12-01", "end": "2011-12-09"},
    )
    coverage = stage1_months.Coverage(date(2010, 12, 1), date(2011, 12, 9), "observed")
    months = stage1_months.months_info(coverage, "Europe/London", role="benchmark_cut")
    orders = [("a", "2010-12-01T08:00:00", 100), ("a", "2011-12-09T18:00:00", 300)]
    orders += [("late", "2011-12-05T08:00:00", 100)]
    frames, ledger = stage_one(orders, months, r5=False)
    result, _ = build(cfg, months, frames, ledger)

    assert (result.plan.tier, result.sealed) == ("none", None)
    assert not paths.sealed_path(cfg).exists()
    full = "SELECT customer_key, x, recency_conv FROM customer_full ORDER BY x"
    assert _rows(cfg, full) == [(key_of("late"), 0, 4 / 7), (key_of("a"), 1, 0.0)]


def test_no_complete_month_writes_no_full_window(synthetic_cfg, fake_git) -> None:
    """Without a complete month there is no window end, so no customer row is written.

    Basis: 3.2.5; SD-102.
    """
    coverage = stage1_months.Coverage(date(2024, 1, 5), date(2024, 2, 10), "declared")
    months = stage1_months.months_info(coverage, "Asia/Manila")
    frames, ledger = stage_one([("a", "2024-01-06T08:00:00", 100)], months)
    result, _ = build(synthetic_cfg, months, frames, ledger)

    assert (months.L, result.plan.tier) == (0, "too_short")
    for table in ("customer_full", "orders", "line_item"):
        assert _rows(synthetic_cfg, f"SELECT count(*) FROM {table}") == [(0,)]  # noqa: S608
    assert _rows(synthetic_cfg, "SELECT count(*) FROM cleaning_ledger") == [(5,)]


def test_gate_zero_value_occasions_are_written(data_dirs, make_cfg, fake_git) -> None:
    """CDNOW's zero-value first purchases reach both files; another role never holds one.

    Basis: 3.2.1.3; SD-66; SD-99.
    """
    batch = gate_batch([("a", "1997-01-01", 0), ("b", "1997-02-01", 0), ("b", "1997-12-01", 5)])
    cfg = gate_cfg(make_cfg)
    build(cfg, batch.months, StageOneFrames(None, None, batch.occasions), [])
    assert _rows(cfg, "SELECT sum(value_minor), count(*) FROM orders") == [(0, 2)]
    assert _rows(cfg, "SELECT x, v1_amt, monetary_conv FROM customer_calib") == [(0, 0.0, 0.0)] * 2


def test_frames_that_disagree_are_refused(synthetic_cfg, fake_git) -> None:
    """Frames from different steps, a broken ledger or a row outside the months is refused.

    Basis: 3.2.5; Table 3.13; SD-71; H-09; H-11.
    """
    months = replace(months_info("2020-01", "2022-12"), coverage_basis="declared")
    frames, ledger = stage_one(long_orders(), months)
    header = replace(frames, order_header=frames.order_header.iloc[1:])
    with pytest.raises(IntegrityFailure, match="the line items name"):
        build(synthetic_cfg, months, header, ledger)
    occasion = replace(frames, occasions=frames.occasions.iloc[1:])
    with pytest.raises(IntegrityFailure, match="the occasions hold"):
        build(synthetic_cfg, months, occasion, ledger)
    with pytest.raises(IntegrityFailure, match="cleaning_ledger"):
        build(synthetic_cfg, months, frames, ledger[:3])
    shorter = replace(months_info("2020-01", "2022-11", tier="short"), coverage_basis="declared")
    with pytest.raises(IntegrityFailure, match="outside the complete months"):
        build(synthetic_cfg, shorter, frames, ledger)
    with pytest.raises(IntegrityFailure, match="line items"):
        build(synthetic_cfg, months, StageOneFrames(None, None, frames.occasions), [])
    assert _rows(synthetic_cfg, "SELECT count(*) FROM orders") == [(0,)]
    assert not paths.sealed_path(synthetic_cfg).exists()


PLANTS = {
    "holdout_orders": "INSERT INTO holdout_orders (occasion_id, customer_key, occasion_date,"
    " value_minor, n_orders, n_orders_discounted, run_id)"
    " VALUES (1, :key, '2021-01-01', 1, 1, 0, :run)",
    "holdout_actual": "INSERT INTO holdout_actual VALUES ('reporting', :key, 1, :run)",
    "customer_full": "INSERT INTO customer_full"
    " VALUES (:key, 0, 0.0, 1.0, 0.0, 1.0, 1.0, 1, 1.0, :run)",
    "customer_calib": "INSERT INTO customer_calib"
    " VALUES ('adversarial', :key, 0, 0.0, 1.0, 0.0, 1.0, 1.0, 1, 1.0, :run)",
    "split": "UPDATE split SET n_customers_calib = 7 WHERE split_id = 'adversarial'",
    "orders": "INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor,"
    " n_orders, n_orders_discounted, run_id) VALUES (99999, :key, '2022-01-01', 1, 1, 0, :run)",
    "order_header": "UPDATE order_header SET order_ts = '2022-01-01T00:00:00',"
    " order_date = '2022-01-01' WHERE order_id = 'o00000'",
    "line_item": "UPDATE line_item SET order_timestamp = '2022-01-01T00:00:00'"
    " WHERE order_id = 'o00000'",
}


@pytest.mark.parametrize("table", PLANTS)
def test_rule_s_refuses_each_kind_of_row(synthetic_cfg, fake_git, table) -> None:
    """One planted row of each forbidden kind is refused, and the clean file passes.

    Basis: 3.2.5; Table 3.13; D1.6; SD-7; SD-100.
    """
    _, run_id = build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    with closing(db.connect(paths.main_path(synthetic_cfg), readonly=False)) as conn:
        splits.assert_rule_s(conn)
        conn.execute(PLANTS[table], {"key": key_of("planted"), "run": run_id})
        with pytest.raises(RuleSViolation, match=f"in {table}: 1 rows"):
            splits.assert_rule_s(conn)


def test_rule_s_needs_the_row_that_holds_the_cutoff(synthetic_cfg, fake_git) -> None:
    """A long dataset without its reporting row cannot be checked, so it is refused.

    Basis: 3.2.5; D1.6.
    """
    build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    with closing(db.connect(paths.main_path(synthetic_cfg), readonly=False)) as conn:
        conn.execute("PRAGMA foreign_keys = OFF")
        conn.execute("DELETE FROM split WHERE split_id = 'reporting'")
        with pytest.raises(IntegrityFailure, match="rule_s"):
            splits.assert_rule_s(conn)


def test_sealed_self_check_refuses_an_early_row(synthetic_cfg, fake_git, monkeypatch) -> None:
    """A row dated on the cutoff never reaches the sealed file, and no file is left behind.

    Basis: 3.2.5; Table 3.13.
    """
    divide = splits._divide

    def leaky(frames, cutoff):
        main_part, sealed_part = divide(frames, cutoff)
        sealed_part["holdout_orders"] = frames.occasions
        return main_part, sealed_part

    monkeypatch.setattr(splits, "_divide", leaky)
    with pytest.raises(SealedWriteRefused, match="holdout_orders holds"):
        build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    assert not paths.sealed_path(synthetic_cfg).exists()
    assert _rows(synthetic_cfg, "SELECT count(*) FROM orders") == [(0,)]


def test_selection_never_sees_a_post_cutoff_row(synthetic_cfg, fake_git, monkeypatch) -> None:
    """The selection statistics are given occasions up to the reporting cutoff only.

    Basis: 3.2.5; D1.6.
    """
    seen = {}

    def recorded(occ, calib_end, holdout_end=None, *, minor_unit_exp):
        seen[calib_end] = occ["occasion_date"].max()
        return splits_rfm_t(occ, calib_end, holdout_end, minor_unit_exp=minor_unit_exp)

    splits_rfm_t = splits.rfm_t
    monkeypatch.setattr(splits, "rfm_t", recorded)
    build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    assert seen[date(2020, 12, 31)] == pd.Timestamp("2021-12-31")


def test_gate_takes_occasions_only(data_dirs, make_cfg, fake_git) -> None:
    """The gate dataset has no line items, order headers or ledger; any of them is refused.

    Basis: H-13; Stage 1 SPEC 4.8.
    """
    batch = gate_batch([("a", "1997-01-01", 100)])
    cfg = gate_cfg(make_cfg)
    entry = clean.LedgerEntry("R1_unattributed", 1, 1, 0)
    with pytest.raises(IntegrityFailure, match="gate"):
        build(cfg, batch.months, StageOneFrames(None, None, batch.occasions), [entry])
    stray = StageOneFrames(pd.DataFrame(), None, batch.occasions)
    with pytest.raises(IntegrityFailure, match="gate"):
        build(cfg, batch.months, stray, [])


def test_wrong_gate_months_write_no_sealed_file(data_dirs, make_cfg, fake_git) -> None:
    """A gate dataset of other months is refused before a sealed file or a main row is written.

    Its occasions lie inside the months it names, so only the months themselves show the error.

    Basis: 3.2.1.3; 3.2.5; SD-97.
    """
    batch = gate_batch([("a", "2020-01-05", 100), ("b", "2020-03-01", 200), ("b", "2020-11-01", 5)])
    cfg = gate_cfg(make_cfg)
    months = replace(
        months_info("2020-01", "2020-12", tier="gate"), coverage_basis=cfg.coverage_basis
    )
    with pytest.raises(ValueError, match="1997-01 to 1998-06"):
        build(cfg, months, StageOneFrames(None, None, batch.occasions), [])
    assert not paths.sealed_path(cfg).exists()
    assert _rows(cfg, "SELECT count(*) FROM split") == [(0,)]
    assert _rows(cfg, "SELECT count(*) FROM orders") == [(0,)]


def test_run_row_is_copied_by_column_name() -> None:
    """The copied run row keeps each value under its own column, whatever the column order.

    Basis: 3.2.11; Table 3.12 (Tables of the Project Database); SD-102.
    """
    with closing(sqlite3.connect(":memory:")) as source, closing(sqlite3.connect(":memory:")) as to:
        source.execute("CREATE TABLE run (run_id TEXT, seed INTEGER, step TEXT, finished_at TEXT)")
        source.execute("INSERT INTO run (run_id, seed, step) VALUES ('r1', 42, 'run')")
        source.execute("INSERT INTO run (run_id, seed, step) VALUES ('r2', 43, 'other')")
        to.execute("CREATE TABLE run (step TEXT, finished_at TEXT, run_id TEXT, seed INTEGER)")
        splits._copy_run(source, to, "r1")
        copied = to.execute("SELECT run_id, seed, step, finished_at FROM run").fetchall()
    assert copied == [("r1", 42, "run", None)]


def test_synthetic_export_splits_match_its_coverage(synthetic_cfg, fake_git) -> None:
    """The S1.2 export through the real chain gives the windows of its 42 complete months.

    Basis: 3.2.5; Table 3.7; Stage 1 SPEC Section 8; SD-71.
    """
    cfg = synthetic_cfg.model_copy(update={"coverage_basis": "observed"})
    manifest = shopee_like.build(7, files.raw_folder(cfg))
    batch = loaders.intake(
        cfg, config.load_column_map(cfg.column_map), config.load_status_map(cfg.status_map)
    )
    coverage = stage1_months.coverage(cfg, stage1_months.observed_dates(batch.frame))
    months = stage1_months.months_info(coverage, cfg.timezone, role=cfg.role)
    ledger: list = []
    li = clean.apply_rules(batch.frame, ledger)
    oh = occasions.build_order_header(li, li.attrs["money_levels"])
    li, oh = occasions.apply_r4_orders(li, oh, ledger)
    li = clean.apply_r5(li, ledger, manifest["complete_months"])
    oh = oh[oh["order_id"].isin(set(li["order_id"]))].reset_index(drop=True)
    frames = StageOneFrames(li, oh, occasions.build_occasions(oh))
    result, _ = build(cfg, months, frames, ledger, batch.report)

    assert (months.L, months.tier) == (42, "long")
    rows = {row[0]: row[1:7] for row in _rows(cfg, SPLITS)}
    assert rows["selection"] == ("2021-07-01", "2022-12-31", "2023-01-01", "2023-12-31", 18, 12)
    assert rows["reporting"] == ("2021-07-01", "2023-12-31", "2024-01-01", "2024-12-31", 30, 12)
    assert result.peak.pair == (11, 12)
    assert rows["adversarial"] == ("2021-07-01", "2024-10-31", "2024-11-01", "2024-12-31", 40, 2)
    written = _rows(cfg, "SELECT count(*) FROM line_item")[0][0]
    assert written + result.sealed.rows["line_item"] == len(li) == ledger[-1].rows_out
