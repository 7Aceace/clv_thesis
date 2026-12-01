"""T1.17: partial first and last months are dropped, L follows the complete months, and the
tier boundaries sit at 23, 24, 35 and 36. `MonthsInfo` carries the result to S1.6, S1.7 and
the `dataset` row (H-11, SD-37).

The two coverage ranges of the Stage 1 SPEC test catalogue give L = 76 and L = 24. The last
test reads the S1.2 export's order dates and checks that observed coverage gives the complete
months the builder planted.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime

import pandas as pd
import pytest
from helpers import files
from openpyxl import load_workbook
from synthetic import shopee_like

from clvpipe.core import db
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import months


def _cov(start: date, end: date, basis: str = "observed") -> months.Coverage:
    return months.Coverage(start, end, basis)


def test_t1_17_coverage_2020_07_01_to_2026_11_20_gives_76() -> None:
    got = months.complete_months(_cov(date(2020, 7, 1), date(2026, 11, 20)), "Asia/Manila")
    assert len(got) == 76
    assert (got[0], got[-1]) == ("2020-07", "2026-10")


def test_t1_17_coverage_2009_12_01_to_2011_12_09_gives_24() -> None:
    got = months.complete_months(_cov(date(2009, 12, 1), date(2011, 12, 9)), "Europe/London")
    assert len(got) == 24
    assert (got[0], got[-1]) == ("2009-12", "2011-11")


def test_t1_17_partial_first_and_last_months_are_dropped() -> None:
    got = months.complete_months(_cov(date(2021, 6, 15), date(2025, 1, 9)), "Asia/Manila")
    assert (got[0], got[-1]) == ("2021-07", "2024-12")
    assert "2021-06" not in got and "2025-01" not in got


def test_t1_17_a_month_needs_its_first_and_last_day() -> None:
    one = months.complete_months(_cov(date(2025, 1, 1), date(2025, 1, 31)), "Asia/Manila")
    assert one == ["2025-01"]
    assert months.complete_months(_cov(date(2025, 1, 2), date(2025, 1, 31)), "Asia/Manila") == []
    assert months.complete_months(_cov(date(2025, 1, 1), date(2025, 1, 30)), "Asia/Manila") == []
    assert months.complete_months(_cov(date(2025, 1, 1), date(2025, 1, 1)), "Asia/Manila") == []


def test_t1_17_february_ends_on_its_own_last_day() -> None:
    leap = months.complete_months(_cov(date(2024, 2, 1), date(2024, 2, 29)), "Asia/Manila")
    assert leap == ["2024-02"]
    short = months.complete_months(_cov(date(2024, 2, 1), date(2024, 2, 28)), "Asia/Manila")
    assert short == []
    common = months.complete_months(_cov(date(2023, 2, 1), date(2023, 2, 28)), "Asia/Manila")
    assert common == ["2023-02"]


def test_t1_17_months_are_counted_in_the_source_local_time() -> None:
    # 2024-11-30 17:00 UTC is 1 Dec 01:00 in Manila, and 2024-12-30 17:00 UTC is 31 Dec 01:00
    # there, so Manila's coverage holds all of December. In London the same instant is still
    # 30 Dec, so December is not complete there (D1.14).
    start = datetime(2024, 11, 30, 17, 0, tzinfo=UTC)
    end = datetime(2024, 12, 30, 17, 0, tzinfo=UTC)
    assert months.complete_months(_cov(start, end), "Asia/Manila") == ["2024-12"]
    assert months.complete_months(_cov(start, end), "Europe/London") == []


def test_t1_17_unknown_zone_and_backward_coverage_are_refused() -> None:
    with pytest.raises(ValueError, match="time zone"):
        months.complete_months(_cov(date(2025, 1, 1), date(2025, 3, 31)), "Mars/Olympus")
    with pytest.raises(ValueError, match="after"):
        months.complete_months(_cov(date(2025, 3, 31), date(2025, 1, 1)), "Asia/Manila")


@pytest.mark.parametrize(
    ("n", "expected"),
    [(0, "too_short"), (23, "too_short"), (24, "short"), (35, "short"), (36, "long"), (76, "long")],
)
def test_t1_17_tier_boundaries(n: int, expected: str) -> None:
    assert months.tier(n) == expected


def test_t1_17_cdnow_is_the_gate_tier_whatever_its_length() -> None:
    assert months.tier(18, role="gate") == "gate"
    assert months.tier(40, role="gate") == "gate"


def test_t1_17_a_benchmark_cut_has_no_tier_whatever_its_length() -> None:
    # orii_bench has no split and no models, so no tier applies (SD-82, D1.16).
    assert months.tier(12, role="benchmark_cut") == "none"
    assert months.tier(40, role="benchmark_cut") == "none"
    info = months.months_info(
        months.Coverage(date(2010, 12, 1), date(2011, 12, 9), "observed"),
        "Europe/London",
        role="benchmark_cut",
    )
    assert (info.L, info.tier) == (12, "none")


def test_t1_17_a_negative_month_count_is_refused() -> None:
    with pytest.raises(ValueError, match="0 or more"):
        months.tier(-1)


def test_t1_17_declared_coverage_spans_every_file(make_cfg) -> None:
    cfg = make_cfg(
        "local_t17",
        "local",
        files=[
            {"path": "a/", "declared_start": date(2022, 1, 1), "declared_end": date(2023, 6, 30)},
            {"path": "b/", "declared_start": date(2023, 6, 1), "declared_end": date(2025, 2, 14)},
        ],
    )
    got = months.coverage(cfg, [date(2022, 3, 5), date(2024, 12, 1)])
    assert got == months.Coverage(date(2022, 1, 1), date(2025, 2, 14), "declared")


def test_t1_17_observed_coverage_is_the_first_and_last_order_date(make_cfg) -> None:
    cfg = make_cfg("synthetic_t17", "synthetic", coverage_basis="observed")
    dates = [date(2023, 5, 9), date(2025, 1, 9), date(2021, 6, 15), date(2024, 2, 1)]
    got = months.coverage(cfg, dates)
    assert got == months.Coverage(date(2021, 6, 15), date(2025, 1, 9), "observed")
    with pytest.raises(IntegrityFailure, match="coverage"):
        months.coverage(cfg, [])


def test_t1_17_published_coverage_comes_from_the_caller(make_cfg) -> None:
    cfg = make_cfg("synthetic_t17", "synthetic", coverage_basis="published")
    span = (date(1997, 1, 1), date(1998, 6, 30))
    got = months.coverage(cfg, [], published=span)
    assert got == months.Coverage(*span, "published")
    # A refusal from the error table, not an unexpected error (SD-78).
    with pytest.raises(IntegrityFailure, match="published"):
        months.coverage(cfg, [])


def test_t1_17_a_published_range_for_another_basis_is_refused(make_cfg) -> None:
    cfg = make_cfg("synthetic_t17", "synthetic", coverage_basis="observed")
    with pytest.raises(IntegrityFailure, match="published"):
        months.coverage(cfg, [date(2024, 1, 1)], published=(date(1997, 1, 1), date(1998, 6, 30)))


def test_t1_17_observed_dates_read_every_parsed_order_time() -> None:
    # Every parsed timestamp counts, a removed status on the first day included; an empty
    # timestamp, which only a row for R1 holds, is passed over (SD-78, SD-52).
    frame = pd.DataFrame(
        {
            "order_timestamp": [
                "2024-03-31T23:59:00",
                None,
                "2024-01-01T00:05:00",
                "2024-02-10T12:00:00",
            ],
            "order_status": ["completed", None, "removed", "completed"],
        }
    )
    assert months.observed_dates(frame) == [date(2024, 1, 1), date(2024, 2, 10), date(2024, 3, 31)]


def test_t1_17_months_info_holds_coverage_months_and_tier() -> None:
    info = months.months_info(_cov(date(2020, 7, 1), date(2026, 11, 20), "declared"), "Asia/Manila")
    assert info == months.MonthsInfo(
        first_complete_month="2020-07",
        last_complete_month="2026-10",
        n_complete_months=76,
        tier="long",
        coverage_basis="declared",
        coverage_start=date(2020, 7, 1),
        coverage_end=date(2026, 11, 20),
    )
    assert info.L == 76


def test_t1_17_months_info_without_a_complete_month() -> None:
    info = months.months_info(_cov(date(2025, 1, 2), date(2025, 1, 30)), "Asia/Manila")
    assert (info.first_complete_month, info.last_complete_month) == (None, None)
    assert (info.n_complete_months, info.tier) == (0, "too_short")


def test_t1_17_months_info_of_cdnow_is_the_gate_tier() -> None:
    span = months.Coverage(date(1997, 1, 1), date(1998, 6, 30), "published")
    info = months.months_info(span, "UTC", role="gate")
    assert (info.first_complete_month, info.last_complete_month) == ("1997-01", "1998-06")
    assert (info.L, info.tier) == (18, "gate")


def test_t1_17_months_info_fields_are_the_dataset_columns() -> None:
    # The same names as the `dataset` table and the CDNOW loader's MonthsInfo (H-11, H-13).
    cols = {r[1] for r in _dataset_columns()}
    assert set(months.MonthsInfo.__dataclass_fields__) <= cols


def _dataset_columns() -> list:
    conn = sqlite3.connect(":memory:")
    try:
        db.migrate(conn, [1])
        return conn.execute("PRAGMA table_info(dataset)").fetchall()
    finally:
        conn.close()


def test_t1_17_record_months_writes_the_dataset_row(synthetic_cfg) -> None:
    info = months.months_info(_cov(date(2021, 6, 15), date(2025, 1, 9), "declared"), "Asia/Manila")
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        months.record_months(conn, info)
        row = conn.execute(
            "SELECT coverage_basis, coverage_start, coverage_end, first_complete_month,"
            " last_complete_month, n_complete_months, tier FROM dataset"
        ).fetchone()
    finally:
        conn.close()
    assert tuple(row) == ("declared", "2021-06-15", "2025-01-09", "2021-07", "2024-12", 42, "long")


def test_t1_17_record_months_refuses_another_basis(synthetic_cfg) -> None:
    info = months.months_info(_cov(date(2021, 6, 15), date(2025, 1, 9), "observed"), "Asia/Manila")
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        with pytest.raises(IntegrityFailure, match="basis"):
            months.record_months(conn, info)
        row = conn.execute("SELECT coverage_start, tier FROM dataset").fetchone()
    finally:
        conn.close()
    assert tuple(row) == (None, None)


def test_t1_17_observed_coverage_of_the_s1_2_export_gives_its_complete_months(
    synthetic_cfg, make_cfg
) -> None:
    folder = files.raw_folder(synthetic_cfg)
    manifest = shopee_like.build(7, folder)
    days = []
    for name in ("shopee_like_a.xlsx", "shopee_like_b.xlsx"):
        wb = load_workbook(folder / name, read_only=True)
        try:
            rows = list(wb.active.iter_rows(values_only=True))
        finally:
            wb.close()
        at = list(rows[len(shopee_like.TITLE_ROWS)]).index("Order Creation Date")
        body = rows[len(shopee_like.TITLE_ROWS) + 1 :]
        days += [datetime.strptime(str(r[at]), "%Y-%m-%d %H:%M").date() for r in body]
    cfg = make_cfg("synthetic_obs", "synthetic", coverage_basis="observed")
    got = months.complete_months(months.coverage(cfg, days), cfg.timezone)
    assert got == manifest["complete_months"]
    assert months.tier(len(got)) == "long"
