"""UI-16: the before-and-after rows after a public upload.

`public.streamed_window` reads a small made-up workbook with the sheets of the Online Retail II
config. The page is read through `streamlit.testing.v1.AppTest` with `public.public_view` and
`public.sample_rows` replaced, so no workbook or run is needed. The real rows of the downloaded
workbook are checked in the slow Online Retail II test of `test_ui_15_public_upload.py`.

Basis: UI-16; UI-13; UI-11; UI-7.
"""

from __future__ import annotations

import dataclasses
import random
import sys
from datetime import datetime
from pathlib import Path

import openpyxl
import pytest
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.demo import local, public, source

APP = str(Path(source.__file__).with_name("app.py"))
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
COLUMNS = public.PUBLIC_SAMPLES["online_retail_ii"]
# The published header order, with the two columns the card never shows.
HEADER = (
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
)
ROWS = 40


def _rng(seed: int) -> random.Random:
    return random.Random(seed)  # noqa: S311  # chooses rows, not a secret


@pytest.fixture
def workbook(tmp_path) -> Path:
    cfg = public.dataset_config("online_retail_ii")
    book = openpyxl.Workbook()
    book.remove(book.active)
    for s, name in enumerate(public.pinned_file(cfg).sheets or ()):
        sheet = book.create_sheet(name)
        sheet.append(HEADER)
        for i in range(ROWS):
            invoice = 500000 + 100 * s + i // 4
            sheet.append(
                (
                    invoice,
                    f"SKU{i}",
                    "a description",
                    i + 1,
                    datetime(2010, 1, 1 + i % 20),
                    1.25,
                    12000 + i,
                    "United Kingdom",
                )
            )
    path = tmp_path / "online_retail_II.xlsx"
    book.save(path)
    return path


def _window(
    path: Path, seed: int, columns: source.SampleColumns = COLUMNS
) -> tuple[str | None, int, list[tuple[object, ...]]]:
    cfg = public.dataset_config("online_retail_ii")
    return public.streamed_window(path, path.name, cfg, columns, _rng(seed), 5)


def test_ui_16_the_window_is_five_consecutive_rows_of_the_shown_columns(workbook) -> None:
    book = openpyxl.load_workbook(workbook, read_only=True)
    try:
        for seed in range(30):
            sheet, first, rows = _window(workbook, seed)
            assert sheet in book.sheetnames
            assert 2 <= first <= ROWS + 1 - 4
            expected = list(
                book[sheet].iter_rows(min_row=first, max_row=first + 4, values_only=True)
            )
            index = [HEADER.index(name) for name in COLUMNS.raw]
            assert rows == [tuple(row[i] for i in index) for row in expected]
            assert not any("a description" in map(str, row) for row in rows)
            assert _window(workbook, seed) == (sheet, first, rows)
    finally:
        book.close()


def test_ui_16_without_a_sheet_list_the_window_reaches_both_sheets_and_the_last_row(
    workbook,
) -> None:
    every_sheet = dataclasses.replace(COLUMNS, sheets=None)
    seen = {_window(workbook, seed, every_sheet)[0] for seed in range(30)}
    assert len(seen) == 2
    assert max(_window(workbook, seed, every_sheet)[1] for seed in range(400)) == ROWS + 1 - 4


def test_ui_16_online_retail_ii_rows_come_from_the_sheet_of_the_main_file(workbook) -> None:
    assert COLUMNS.sheets == ("Year 2009-2010",) and COLUMNS.before_cutoff
    assert {_window(workbook, seed)[0] for seed in range(30)} == {"Year 2009-2010"}


def test_ui_16_a_sheet_the_config_does_not_list_is_refused(workbook) -> None:
    other = dataclasses.replace(COLUMNS, sheets=("Sheet9",))
    with pytest.raises(source.DemoRefused, match="does not list sheet Sheet9"):
        _window(workbook, 1, other)


def _windows(*days: str):
    """A fake `read` that gives one window per day, five rows each, and counts its calls."""
    calls: list[int] = []

    def read(path, rel_path, cfg, columns, rng, size):
        calls.append(1)
        day = days[min(len(calls), len(days)) - 1]
        return "Year 2009-2010", len(calls), [("1", "1", day, "1", "1", "1")] * size

    return read, calls


@pytest.mark.parametrize(
    ("days", "before_cutoff", "expected_calls", "expected_day"),
    [
        (("2011-05-01", "2010-06-01"), True, 2, "2010-06-01"),
        (("2010-11-30",), True, 1, "2010-11-30"),
        (("2011-05-01", "2010-06-01"), False, 1, "2011-05-01"),
        (("2011-05-01",), True, source.SAMPLE_TRIES, "2011-05-01"),
    ],
)
def test_ui_16_a_window_after_the_cutoff_is_picked_again(
    days, before_cutoff, expected_calls, expected_day
) -> None:
    read, calls = _windows(*days)
    columns = dataclasses.replace(COLUMNS, before_cutoff=before_cutoff)
    cfg = public.dataset_config("online_retail_ii")
    _sheet, _first, _rows, shown = source.pick_window(
        read, Path("x.xlsx"), "x.xlsx", cfg, columns, _rng(1), 5, "2010-11-30"
    )
    assert len(calls) == expected_calls
    assert set(shown) == {expected_day}


def test_ui_16_the_sealed_label_says_a_rule_may_have_removed_the_row() -> None:
    assert "unless removed by R1 to R5" in source.SEALED


def test_ui_16_a_missing_column_or_a_csv_is_refused(workbook, tmp_path) -> None:
    cfg = public.dataset_config("online_retail_ii")
    other = source.SampleColumns(raw=("Invoice", "Postcode"), order="Invoice", day="Invoice")
    with pytest.raises(source.DemoRefused, match="has no column Postcode"):
        public.streamed_window(workbook, "x.xlsx", cfg, other, _rng(1), 5)
    csv = tmp_path / "online_retail_II.csv"
    csv.write_text("Invoice\n1\n")
    with pytest.raises(source.DemoRefused, match=r"\.xlsx"):
        public.streamed_window(csv, "x.csv", cfg, COLUMNS, _rng(1), 5)


def test_ui_16_a_dataset_without_sample_columns_has_no_sample() -> None:
    assert public.sample_rows("pakistan", 1) is None


SAMPLE = source.Sample(
    file="public/online_retail_ii/raw/online_retail_II.xlsx",
    first_row=1000,
    raw=[
        {**dict.fromkeys(COLUMNS.raw, "1"), source.AFTER_COLUMN: source.IN_MAIN} for _ in range(5)
    ],
    clean=[{"order_id": "1", "customer_key": "ab" * 6, "line_net_value": "504", "sku_id": "1"}],
    cutoff="2010-11-30",
    run_id="r" * 32,
    clean_total=89,
    currency="GBP",
    sheet="Year 2009-2010",
)


def _page(monkeypatch, tmp_path, *, public_upload: bool, calls: list[int]) -> AppTest:
    (tmp_path / "demo-data").mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(tmp_path / "demo-data"))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
    monkeypatch.delenv("CLV_CUSTODIAN", raising=False)
    view = {"report": {"run": {"run_id": "r" * 32}}}
    monkeypatch.setattr(public, "public_view", lambda dataset_id: view)
    monkeypatch.setattr(local, "seller_view", lambda dataset_id: view)

    def sample_rows(dataset_id, pick):
        calls.append(pick)
        return SAMPLE

    monkeypatch.setattr(public, "sample_rows", sample_rows)
    at = AppTest.from_file(APP, default_timeout=60)
    at.session_state["step"] = 5
    at.session_state["mode"] = "upload"
    at.session_state["upload_public"] = public_upload
    at.session_state["uploaded"] = "online_retail_ii" if public_upload else "ato"
    return at.run()


@pytest.fixture
def local_options():
    """The server options the page requires, for the whole test, reruns included."""
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    yield
    for name, value in saved:
        st_config.set_option(name, value)


def test_ui_16_a_public_upload_shows_the_card_read_once(
    monkeypatch, tmp_path, local_options
) -> None:
    calls: list[int] = []
    at = _page(monkeypatch, tmp_path, public_upload=True, calls=calls)
    assert not at.exception
    text = " ".join(str(e.value) for e in [*at.markdown, *at.caption])
    assert "Five rows in a row of the published file, picked at random" in text
    assert "sheet Year 2009-2010, rows 1000 to 1004" in text
    assert "89 lines of these invoices in all" in text
    assert "line_net_value (pence)" in at.table[1].value.columns
    assert list(at.table[0].value.columns) == [*COLUMNS.raw, source.AFTER_COLUMN]
    at.run()  # a rerun keeps the sample: the workbook is not read again
    assert len(calls) == 1
    at.button(key="sample_again").click().run()
    assert len(calls) == 2 and calls[0] != calls[1]


def test_ui_16_an_empty_after_side_says_why(monkeypatch, tmp_path, local_options) -> None:
    monkeypatch.setattr(sys.modules[__name__], "SAMPLE", dataclasses.replace(SAMPLE, clean=[]))
    calls: list[int] = []
    at = _page(monkeypatch, tmp_path, public_upload=True, calls=calls)
    assert not at.exception
    text = " ".join(str(e.value) for e in at.markdown)
    assert "It holds the lines dated up to 2010-11-30" in text
    assert "unless R1 to R5 removed it" in text


def test_ui_16_a_seller_upload_still_shows_no_raw_row(monkeypatch, tmp_path, local_options) -> None:
    calls: list[int] = []
    at = _page(monkeypatch, tmp_path, public_upload=False, calls=calls)
    assert not at.exception
    assert calls == []
    assert not [m for m in at.markdown if source.AFTER_COLUMN in m.value]
    assert len(at.table) == 0
