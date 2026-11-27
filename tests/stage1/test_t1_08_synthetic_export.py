"""T1.08: the synthetic builder gives byte-identical output for the same seed and contains
every Stage 1 SPEC Section 8 edge case.

The edge cases are checked by reading the written files back, not by trusting the manifest
the builder returns, so a case that the manifest names but the files lack fails here.
"""

from __future__ import annotations

import csv
import io
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook
from synthetic import shopee_like

SEED = 7
DATE_FMT = "%Y-%m-%d %H:%M"


def _csv_rows(folder: Path) -> list[dict[str, str]]:
    raw = (folder / "fixtures" / "shopee_like.csv").read_bytes()
    text = raw.removeprefix(b"\xef\xbb\xbf").decode("utf-8")
    return list(csv.DictReader(io.StringIO(text), delimiter=";"))


def _xlsx_rows(path: Path) -> list[tuple]:
    wb = load_workbook(path, read_only=True)
    try:
        return list(wb.active.iter_rows(values_only=True))
    finally:
        wb.close()


def _xlsx_records(path: Path, title_rows: int) -> list[dict[str, object]]:
    rows = _xlsx_rows(path)
    header = list(rows[title_rows])
    return [dict(zip(header, r, strict=True)) for r in rows[title_rows + 1 :]]


def _created(row: dict) -> datetime:
    return datetime.strptime(str(row["Order Creation Date"]), DATE_FMT)


def _add_months(first: date, n: int) -> date:
    k = first.year * 12 + first.month - 1 + n
    return date(k // 12, k % 12 + 1, 1)


def _complete_months_in_files(rows: list[dict[str, str]]) -> list[str]:
    """Months whose first and last day both lie between the first and last order dates."""
    days = sorted(_created(r).date() for r in rows)
    first, last = days[0], days[-1]
    months = []
    m = date(first.year, first.month, 1)
    while m <= last:
        nxt = _add_months(m, 1)
        if first <= m and date.fromordinal(nxt.toordinal() - 1) <= last:
            months.append(m.strftime("%Y-%m"))
        m = nxt
    return months


def _first_orders(orders: dict, completed_only: bool) -> dict[str, tuple[datetime, str]]:
    first: dict[str, tuple[datetime, str]] = {}
    done = shopee_like.STATUS["completed"]
    for order_id, lines in orders.items():
        user = lines[0]["Username (Buyer)"].strip()
        if not user or (completed_only and lines[0]["Order Status"] != done):
            continue
        key = (datetime.strptime(lines[0]["Order Creation Date"], DATE_FMT), order_id)
        if user not in first or key < first[user]:
            first[user] = key
    return first


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, dict]:
    folder = tmp_path_factory.mktemp("shopee_like")
    return folder, shopee_like.build(SEED, folder)


@pytest.fixture(scope="module")
def rows(built: tuple[Path, dict]) -> list[dict[str, str]]:
    return _csv_rows(built[0])


@pytest.fixture(scope="module")
def orders(rows: list[dict[str, str]]) -> dict[str, list[dict[str, str]]]:
    grouped: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in rows:
        grouped[r["Order ID"]].append(r)
    return grouped


def test_t1_08_same_seed_gives_identical_bytes(tmp_path: Path) -> None:
    shopee_like.build(SEED, tmp_path / "one")
    shopee_like.build(SEED, tmp_path / "two")
    one, two = tmp_path / "one", tmp_path / "two"
    names = sorted(p.relative_to(one).as_posix() for p in one.rglob("*") if p.is_file())
    assert names == sorted(shopee_like.FILES)
    for name in names:
        assert (one / name).read_bytes() == (two / name).read_bytes(), name


def test_t1_08_another_seed_gives_another_export(built: tuple[Path, dict], tmp_path: Path) -> None:
    shopee_like.build(SEED + 1, tmp_path)
    assert (tmp_path / "fixtures" / "shopee_like.csv").read_bytes() != (
        built[0] / "fixtures" / "shopee_like.csv"
    ).read_bytes()


def test_t1_08_every_edge_case_is_listed_and_planted(built: tuple[Path, dict]) -> None:
    _, manifest = built
    assert set(manifest["edge_cases"]) == set(shopee_like.EDGE_CASES)
    for case in shopee_like.EDGE_CASES:
        assert case in shopee_like.__doc__, case
        assert manifest["edge_cases"][case], case


def test_t1_08_headers_title_rows_bom_and_semicolons(built: tuple[Path, dict]) -> None:
    folder, _ = built
    for name in ("shopee_like_a.xlsx", "shopee_like_b.xlsx"):
        rows = _xlsx_rows(folder / name)
        assert [c for c in rows[0] if c is not None] == [shopee_like.TITLE_ROWS[0][0]]
        assert list(rows[2]) == shopee_like.HEADERS
    raw = (folder / "fixtures" / "shopee_like.csv").read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")
    first_line = raw[3:].split(b"\r\n", 1)[0].decode("utf-8")
    assert first_line.split(";") == shopee_like.HEADERS
    assert len(shopee_like.HEADERS) == 60


def test_t1_08_multi_line_orders_and_repeated_order_level_voucher(orders: dict) -> None:
    assert any(len(lines) >= 2 for lines in orders.values())
    repeated = [
        lines
        for lines in orders.values()
        if len(lines) >= 3
        and float(lines[0]["Shopee Voucher(PHP)"]) > 0
        and len({ln["Shopee Voucher(PHP)"] for ln in lines}) == 1
    ]
    assert repeated


def test_t1_08_same_buyer_twice_on_one_day(built: tuple[Path, dict], orders: dict) -> None:
    _, manifest = built
    planted = manifest["edge_cases"]["same_day_repeat"]
    assert len(planted) == 2
    assert all(order_id in orders for order_id in planted)
    assert len({orders[o][0]["Username (Buyer)"] for o in planted}) == 1
    assert len({_created(orders[o][0]).date() for o in planted}) == 1


def test_t1_08_order_at_2330_on_each_split_cutoff(built: tuple[Path, dict], rows: list) -> None:
    _, manifest = built
    months = [date.fromisoformat(m + "-01") for m in manifest["complete_months"]]
    n = len(months)
    stamps = {r["Order Creation Date"] for r in rows}
    # Each cutoff is the last day of m_(L-12) (reporting) or m_(L-24) (selection), the day
    # before the first holdout month (Stage 1 SPEC Section 4.8).
    for first_holdout_month in (months[n - 12], months[n - 24]):
        last_day = date.fromordinal(first_holdout_month.toordinal() - 1)
        assert f"{last_day:%Y-%m-%d} 23:30" in stamps


def test_t1_08_every_removed_status_and_the_unknown_one(built: tuple[Path, dict], rows) -> None:
    folder, _ = built
    seen = {r["Order Status"] for r in rows}
    for key in ("completed", "cancelled", "returned", "refunded", "unpaid", "in_transit"):
        assert shopee_like.STATUS[key] in seen, key
    assert shopee_like.UNKNOWN_STATUS not in seen
    unknown = _xlsx_records(folder / "fixtures" / "shopee_like_unknown_status.xlsx", 0)
    assert sum(r["Order Status"] == shopee_like.UNKNOWN_STATUS for r in unknown) >= 1


def test_t1_08_overlapping_windows_and_a_duplicate_line(built: tuple[Path, dict]) -> None:
    folder, manifest = built
    a = _xlsx_records(folder / "shopee_like_a.xlsx", 2)
    b = _xlsx_records(folder / "shopee_like_b.xlsx", 2)
    ids_a = {r["Order ID"] for r in a}
    ids_b = {r["Order ID"] for r in b}
    assert ids_a & ids_b
    assert set(manifest["edge_cases"]["overlap_window"]) == ids_a & ids_b
    lines_a = Counter(tuple(r.values()) for r in a)
    assert max(lines_a.values()) == 2


def test_t1_08_zero_value_line_and_missing_username(rows: list) -> None:
    assert any(float(r["Deal Price"]) == 0 for r in rows)
    assert any(r["Username (Buyer)"] == "" for r in rows)


def test_t1_08_usernames_are_synthetic_with_case_and_space_variants(rows: list) -> None:
    users = {r["Username (Buyer)"] for r in rows} - {""}
    assert all(u.startswith("syn_") for u in users)
    stripped = Counter(u.strip() for u in users)
    assert any(n >= 2 for n in stripped.values())
    folded = Counter(u.strip().casefold() for u in users)
    assert sum(n >= 2 for n in folded.values()) > sum(n >= 2 for n in stripped.values())


def test_t1_08_peaks_at_11_11_12_12_and_a_smaller_june_peak(rows: list, orders: dict) -> None:
    per_month = Counter(_created(lines[0]).strftime("%Y-%m") for lines in orders.values())
    for year in (2022, 2023):
        quiet = sum(per_month[f"{year}-{m:02d}"] for m in (3, 4, 5, 8, 9)) / 5
        june = per_month[f"{year}-06"]
        assert per_month[f"{year}-11"] > june > quiet
        assert per_month[f"{year}-12"] > june


def test_t1_08_partial_first_and_last_month_and_36_complete(built, rows: list) -> None:
    _, manifest = built
    stamps = sorted(_created(r) for r in rows)
    assert stamps[0].day > 1
    last = stamps[-1].date()
    assert date.fromordinal(last.toordinal() + 1).month == last.month
    complete = _complete_months_in_files(rows)
    assert len(complete) >= 36
    assert complete == manifest["complete_months"]


def test_t1_08_first_time_buyers_inside_each_holdout(built, orders: dict) -> None:
    _, manifest = built
    months = [date.fromisoformat(m + "-01") for m in manifest["complete_months"]]
    n = len(months)
    first: dict[str, date] = {}
    for lines in orders.values():
        user, day = lines[0]["Username (Buyer)"], _created(lines[0]).date()
        if user and (user not in first or day < first[user]):
            first[user] = day
    holdouts = {
        "selection": (months[n - 24], months[n - 12]),
        "reporting": (months[n - 12], _add_months(months[-1], 1)),
        "adversarial_nov_dec": (months[-2], _add_months(months[-1], 1)),
    }
    for name, (lo, hi) in holdouts.items():
        assert any(lo <= d < hi for d in first.values()), name


def test_t1_08_missing_recommended_column_fixture(built: tuple[Path, dict]) -> None:
    folder, _ = built
    header = _xlsx_rows(folder / "fixtures" / "shopee_like_missing_sku.xlsx")[0]
    assert "SKU Reference No." not in header
    assert len(header) == 59


def test_t1_08_personal_columns_hold_planted_fake_values(rows: list) -> None:
    for column in ("Receiver Name", "Phone Number", "Delivery Address"):
        assert all(r[column].startswith(shopee_like.PLANTED_PREFIXES[column]) for r in rows)


def test_t1_08_marked_first_orders_are_each_buyers_first_order(built, orders) -> None:
    _, manifest = built
    first = _first_orders(orders, completed_only=False)
    wrong = [
        order_id
        for order_id in manifest["edge_cases"]["new_buyers_every_month"]
        if first[orders[order_id][0]["Username (Buyer)"].strip()][1] != order_id
    ]
    assert not wrong, f"{len(wrong)} marked first orders are not the buyer's first order"


def test_t1_08_first_completed_purchase_in_every_complete_month(built, orders) -> None:
    _, manifest = built
    months = {day.strftime("%Y-%m") for day, _ in _first_orders(orders, True).values()}
    missing = [m for m in manifest["complete_months"] if m not in months]
    assert not missing, f"complete months without a first completed purchase: {missing}"


def test_t1_08_only_the_two_export_workbooks_sit_at_the_top(built: tuple[Path, dict]) -> None:
    folder, _ = built
    top = sorted(p.name for p in folder.iterdir() if p.is_file())
    assert top == ["shopee_like_a.xlsx", "shopee_like_b.xlsx"]
