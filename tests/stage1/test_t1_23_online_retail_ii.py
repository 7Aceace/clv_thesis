"""T1.23: Online Retail II intake reads 1,067,371 raw rows; the orii_bench cut (D1.16) and the
non-product count (D1.11).

Most tests write a small workbook with the two sheet names of the UCI file into a temporary
data folder, so CI covers the loader without the public file. The last tests read the
downloaded file (marker `public_data`) through the `orii_real_file` fixture of
`tests/stage1/conftest.py`, which links or copies it into a temporary data folder, so the
dataset key is written there and never beside the real file, and skips with a message when
the file is absent.
"""

from __future__ import annotations

import logging
from datetime import date, datetime
from pathlib import Path

import pytest
from helpers import files

from clvpipe.core import hashing
from clvpipe.core.config import DatasetConfig, load_dataset_config
from clvpipe.stage1 import clean, commands, months, occasions
from clvpipe.stage1.loaders import _MODULES, CanonicalBatch, get_loader
from clvpipe.stage1.loaders import online_retail_ii as orii

HEADER = [
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country",
]
SHEET_A, SHEET_B = "Year 2009-2010", "Year 2010-2011"
SOURCE = "public/online_retail_ii/raw/online_retail_II.xlsx"


def _line(invoice: str, code: str, when: datetime, customer: float | None = 13085.0) -> list:
    return [invoice, code, "a product", 2, when, 1.25, customer, "United Kingdom"]


def _with_file(dataset_id: str, path: Path) -> DatasetConfig:
    """The shipped config of `dataset_id`, with the hash of the workbook written at `path`."""
    data = load_dataset_config(dataset_id).model_dump()
    data["files"] = [{**data["files"][0], "sha256": hashing.sha256_file(path)}]
    return DatasetConfig.model_validate(data)


def _write(data_dirs, sheets: dict[str, list[list]]) -> Path:
    book = {name: [HEADER, *rows] for name, rows in sheets.items()}
    return files.write_xlsx(data_dirs.data / SOURCE, sheets=book)


# -- configs and registration ----------------------------------------------------------------


def test_t1_23_both_configs_load_and_name_the_loader() -> None:
    full, cut = load_dataset_config("online_retail_ii"), load_dataset_config("orii_bench")
    assert _MODULES["online_retail_ii"] == "clvpipe.stage1.loaders.online_retail_ii"
    assert get_loader(full) is orii.load and get_loader(cut) is orii.load
    assert full.files[0].sheets == (SHEET_A, SHEET_B)
    # orii_bench reads the same file, its second sheet only, and has its own dataset ID (D1.16).
    assert (cut.role, cut.split, cut.r5) == ("benchmark_cut", False, False)
    assert (cut.files[0].path, cut.files[0].sha256) == (full.files[0].path, full.files[0].sha256)
    assert cut.files[0].sheets == (SHEET_B,)
    assert (cut.benchmark_cut.start, cut.benchmark_cut.end) == (
        date(2010, 12, 1),
        date(2011, 12, 9),
    )
    assert (cut.timezone, cut.coverage_basis, cut.column_map) == (
        "Europe/London",
        "observed",
        "online_retail_ii",
    )


# -- the loader on a small workbook ----------------------------------------------------------


def test_t1_23_both_sheets_are_read_and_c_invoices_are_cancelled(data_dirs) -> None:
    path = _write(
        data_dirs,
        {
            SHEET_A: [
                _line("489434", "85048", datetime(2009, 12, 1, 7, 45)),
                _line("C489449", "22087", datetime(2009, 12, 1, 10, 33)),
            ],
            SHEET_B: [_line("536365", "85123A", datetime(2010, 12, 1, 8, 26))],
        },
    )
    batch = orii.load(_with_file("online_retail_ii", path))
    assert isinstance(batch, CanonicalBatch)
    assert len(batch.frame) == 3
    assert batch.frame["order_status"].tolist() == ["completed", "removed", "completed"]
    assert batch.rows_outside_cut == 0


def test_t1_23_non_product_lines_are_counted_and_kept(data_dirs) -> None:
    when = datetime(2010, 3, 1, 12, 0)
    codes = ["POST", "C2", "gift_0001_20", "BANK CHARGES", "m", "85123A", "DCGS0058", "SP1002"]
    path = _write(data_dirs, {SHEET_A: [_line("500000", c, when) for c in codes], SHEET_B: []})
    batch = orii.load(_with_file("online_retail_ii", path))
    # D1.11 keeps the lines in Stage 1; SD-81 lists the fee, carriage, adjustment, test and
    # voucher codes, and counts the DCGS gift sets and SP1002 as products.
    assert len(batch.frame) == len(codes)
    assert batch.non_product_lines == 5


def test_t1_23_orii_bench_keeps_only_the_cut_and_counts_the_rest(data_dirs) -> None:
    path = _write(
        data_dirs,
        {
            SHEET_A: [_line("489434", "85048", datetime(2009, 12, 1, 7, 45))],
            SHEET_B: [
                _line("536364", "85048", datetime(2010, 11, 30, 23, 59)),
                _line("536365", "85123A", datetime(2010, 12, 1, 0, 0)),
                _line("581587", "22138", datetime(2011, 12, 9, 23, 59)),
                _line("581588", "22138", datetime(2011, 12, 10, 0, 0)),
            ],
        },
    )
    batch = orii.load(_with_file("orii_bench", path))
    # The first sheet is never read; the cut keeps both end days whole (SD-79).
    assert sorted(batch.frame["order_id"]) == ["536365", "581587"]
    assert batch.rows_outside_cut == 2
    assert batch.frame.index.tolist() == [0, 1]
    assert batch.frame.attrs["money_levels"] == {"line_net_value": "line"}


def test_t1_23_the_log_holds_counts_only(data_dirs, caplog: pytest.LogCaptureFixture) -> None:
    path = _write(
        data_dirs,
        {SHEET_A: [_line("500001", "POST", datetime(2010, 3, 1, 12, 0), 17850.0)], SHEET_B: []},
    )
    with caplog.at_level(logging.INFO, logger="clvpipe.stage1.loaders.online_retail_ii"):
        orii.load(_with_file("online_retail_ii", path))
    assert "1 lines with a non-product stock code" in caplog.text
    for value in ("POST", "17850", "500001"):
        assert value not in caplog.text


def test_t1_23_stage1_intake_prints_the_report_of_the_batch(data_dirs) -> None:
    path = _write(
        data_dirs, {SHEET_A: [_line("489434", "85048", datetime(2009, 12, 1))], SHEET_B: []}
    )
    batch = get_loader(load_dataset_config("online_retail_ii"))(
        _with_file("online_retail_ii", path)
    )
    text = commands.report_text("online_retail_ii", batch.report)
    assert "Files read: 2" in text


# -- the downloaded file (public_data, fixture `orii_real_file` in conftest.py) --------------


@pytest.mark.public_data
@pytest.mark.slow
def test_t1_23_intake_reads_1067371_raw_rows(orii_real_file) -> None:
    cfg = load_dataset_config("online_retail_ii")
    batch = orii.load(cfg)
    assert len(batch.frame) == 1_067_371
    assert sum(f["rows_read"] for f in batch.report.files) == 1_067_371
    assert batch.rows_outside_cut == 0
    assert batch.non_product_lines == 5_932
    # Observed coverage from every parsed date (SD-78): 2009-12-01 to 2011-12-09, so L = 24
    # and the short tier, with complete months December 2009 to November 2011.
    cov = months.coverage(cfg, months.observed_dates(batch.frame))
    info = months.months_info(cov, cfg.timezone, role=cfg.role)
    assert (cov.start, cov.end) == (date(2009, 12, 1), date(2011, 12, 9))
    assert (info.L, info.tier) == (24, "short")
    assert (info.first_complete_month, info.last_complete_month) == ("2009-12", "2011-11")


@pytest.mark.public_data
@pytest.mark.slow
def test_t1_23_every_invoice_becomes_one_order(orii_real_file, caplog) -> None:
    # The loader, R1 to R4 and the order header on the downloaded file. 64 invoices stamp
    # their lines up to two minutes apart on one day; each is one order at its earliest time
    # (SD-73, revised 2 December 2026).
    cfg = load_dataset_config("online_retail_ii")
    batch = orii.load(cfg)
    li = clean.apply_rules(batch.frame, [])
    with caplog.at_level(logging.INFO, logger="clvpipe.stage1.occasions"):
        oh = occasions.build_order_header(li, batch.frame.attrs["money_levels"])
    assert len(oh) == li["order_id"].nunique() == 36_969
    assert "64 orders hold more than one time on one day; largest gap 120 s" in caplog.text
    assert (oh["order_date"] == oh["order_ts"].str.slice(0, 10)).all()
