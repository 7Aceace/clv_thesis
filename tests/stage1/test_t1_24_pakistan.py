"""T1.24: the Pakistan loader lists every raw status, maps by D1.2, and reports first and last
dates and L.

Most tests write a small CSV with the header of the downloaded file (26 cells, five of them
blank, and ` MV ` with spaces) and blank rows after the data, as the downloaded file has, into a
temporary data folder, so CI covers the loader without the public file. The last tests read the
downloaded file (marker `public_data`) through the `pakistan_real_file` fixture of
`tests/stage1/conftest.py`, which links or copies it into a temporary data folder and skips with
a message when the file is absent.

The status map follows SD-85 (`complete` and `received` are purchases; the other 15 raw values,
the empty status `""` of SD-86 included, are removed by R2), and the column map reads the text
`#N/A` in `Customer ID` as no customer (SD-104), so R1 removes those rows.
"""

from __future__ import annotations

import importlib.util
import json
import logging
import shutil
import sqlite3
from contextlib import closing
from datetime import date
from pathlib import Path

import pandas as pd
import pytest
from helpers import files

from clvpipe.core import config, db, hashing, paths
from clvpipe.core.config import DatasetConfig, load_dataset_config
from clvpipe.core.errors import ConfigError, UnmappedStatus
from clvpipe.stage1 import clean, commands, months, pipeline, splits
from clvpipe.stage1.loaders import _MODULES, CanonicalBatch, get_loader, pakistan

HEADER = [
    "item_id",
    "status",
    "created_at",
    "sku",
    "price",
    "qty_ordered",
    "grand_total",
    "increment_id",
    "category_name_1",
    "sales_commission_code",
    "discount_amount",
    "payment_method",
    "Working Date",
    "BI Status",
    " MV ",
    "Year",
    "Month",
    "Customer Since",
    "M-Y",
    "FY",
    "Customer ID",
    "",
    "",
    "",
    "",
    "",
]
SOURCE = "public/pakistan/raw/Pakistan Largest Ecommerce Dataset.csv"
BLANK = [""] * len(HEADER)

# The 17 raw status values of the downloaded file with their row counts (S1.8b listing, SD-85).
DOWNLOADED_STATUSES = [
    ("complete", 233_685),
    ("canceled", 201_249),
    ("received", 77_290),
    ("order_refunded", 59_529),
    ("refund", 8_050),
    ("cod", 2_859),
    ("paid", 1_159),
    ("closed", 494),
    ("payment_review", 57),
    ("pending", 48),
    ("processing", 33),
    ("holded", 31),
    ("", 15),
    ("fraud", 10),
    ("pending_paypal", 7),
    ("\\N", 4),
    ("exchange", 4),
]


def _line(order: str, status: str, created: str, customer: str = "4521") -> list[str]:
    """One data row in the layout of the downloaded file; the last five cells are blank."""
    return [
        "211131",
        status,
        created,
        "kreations_YI 06-L",
        "1950",
        "2",
        "3900",
        order,
        "Women's Fashion",
        "",
        "0",
        "cod",
        created,
        "Gross",
        "3,900",
        "2016",
        "7",
        "2016-7",
        "7-2016",
        "FY17",
        customer,
        "",
        "",
        "",
        "",
        "",
    ]


def _write(data_dirs, rows: list[list[str]]) -> Path:
    """Write the CSV with blank rows after the data, as the downloaded file has them."""
    return files.write_csv(data_dirs.data / SOURCE, [HEADER, *rows, BLANK, BLANK])


def _with_file(path: Path, sha256: str | None = None) -> DatasetConfig:
    """The shipped `pakistan` config, with the hash of the CSV written at `path`, or `sha256`."""
    data = load_dataset_config("pakistan").model_dump()
    data["files"] = [{**data["files"][0], "sha256": sha256 or hashing.sha256_file(path)}]
    return DatasetConfig.model_validate(data)


def _config_with_maps(tmp_path: Path, status_map: str, column_map: dict[str, str]) -> Path:
    """A copy of the repository's config folder with `status_map` as the `pakistan` status map
    and, in the `pakistan` column map, each text that `column_map` names replaced."""
    folder = tmp_path / "config"
    shutil.copytree(paths.repo_root() / "config", folder)
    (folder / "status_maps" / "pakistan.yaml").write_text(status_map, encoding="utf-8")
    columns = folder / "column_maps" / "pakistan.yaml"
    text = columns.read_text(encoding="utf-8")
    for old, new in column_map.items():
        assert text.count(old) == 1, old
        text = text.replace(old, new)
    columns.write_text(text, encoding="utf-8")
    return folder


# -- config and registration -----------------------------------------------------------------


def test_t1_24_config_loads_and_names_the_loader() -> None:
    cfg = load_dataset_config("pakistan")
    assert _MODULES["pakistan"] == "clvpipe.stage1.loaders.pakistan"
    assert get_loader(cfg) is pakistan.load
    assert (cfg.role, cfg.coverage_basis) == ("comparison", "observed")
    assert cfg.timezone == "Asia/Karachi"
    assert (cfg.currency, cfg.minor_unit_exp) == ("PKR", 2)
    assert (cfg.column_map, cfg.status_map) == ("pakistan", "pakistan")
    assert cfg.files[0].path == SOURCE


# -- listing the raw statuses ----------------------------------------------------------------


def test_t1_24_list_statuses_lists_every_raw_value_with_its_count(data_dirs) -> None:
    path = _write(
        data_dirs,
        [
            _line("100147443", "complete", "7/1/2016"),
            _line("100147444", "complete", "7/1/2016"),
            _line("100147445", " complete ", "7/2/2016"),
            _line("100147446", "canceled", "7/2/2016"),
            _line("100147447", "canceled", "7/3/2016"),
            _line("100147448", "received", "7/3/2016"),
            _line("100147449", "\\N", "7/4/2016"),
            _line("100147450", "", "7/4/2016"),
        ],
    )
    listed = pakistan.list_statuses(path, _with_file(path))
    # Every value, the empty one and the text \N included; trimmed as intake trims it; largest
    # count first, then by value, as UnmappedStatus lists them (SD-53). Blank rows are skipped.
    assert listed == [
        ("complete", 3),
        ("canceled", 2),
        ("", 1),
        ("\\N", 1),
        ("received", 1),
    ]


def test_t1_24_list_statuses_reads_the_column_map_of_config_dir(data_dirs, tmp_path) -> None:
    """SD-83: the status column is the one the column map in `config_dir` names."""
    path = _write(data_dirs, [_line("100147443", "complete", "7/1/2016")])
    folder = _config_with_maps(
        tmp_path,
        'completed: ["complete"]\nremoved: []\n',
        {'{source: "status"}': '{source: "payment_method"}'},
    )
    assert pakistan.list_statuses(path, _with_file(path), config_dir=folder) == [("cod", 1)]


def test_t1_24_list_statuses_checks_the_file_hash(data_dirs) -> None:
    """SD-83: the listing reads through the Table 3.3 reader, which checks the file hash."""
    path = _write(data_dirs, [_line("100147443", "complete", "7/1/2016")])
    with pytest.raises(ConfigError) as caught:
        pakistan.list_statuses(path, _with_file(path, sha256="0" * 64))
    assert "files.0.sha256" in str(caught.value)
    assert "does not match the bytes of" in str(caught.value)


def test_t1_24_list_statuses_logs_counts_only(data_dirs, caplog: pytest.LogCaptureFixture) -> None:
    path = _write(data_dirs, [_line("100147443", "complete", "7/1/2016", customer="98765")])
    with caplog.at_level(logging.INFO, logger="clvpipe.stage1.loaders.pakistan"):
        pakistan.list_statuses(path, _with_file(path))
    assert "1 distinct status values in 1 rows" in caplog.text
    for value in ("98765", "100147443", "complete"):
        assert value not in caplog.text


# -- the load --------------------------------------------------------------------------------


def test_t1_24_load_maps_by_d1_2_and_reports_dates_and_l_30(data_dirs) -> None:
    path = _write(
        data_dirs,
        [
            _line("100000001", "complete", "3/1/2016"),
            _line("100000002", "received", "11/15/2017"),
            _line("100000003", "complete", "8/31/2018"),
        ],
    )
    batch = pakistan.load(_with_file(path))
    assert isinstance(batch, CanonicalBatch)
    assert batch.frame["order_status"].tolist() == ["completed", "completed", "completed"]
    # created_at is month/day/year with no time (T1.24 checks the format).
    assert batch.frame["order_timestamp"].tolist() == [
        "2016-03-01T00:00:00",
        "2017-11-15T00:00:00",
        "2018-08-31T00:00:00",
    ]
    # Table 3.7: March 2016 to August 2018 gives L = 30 and the short tier.
    info = batch.months
    assert (info.coverage_start, info.coverage_end) == (date(2016, 3, 1), date(2018, 8, 31))
    assert (info.first_complete_month, info.last_complete_month) == ("2016-03", "2018-08")
    assert (info.L, info.tier, info.coverage_basis) == (30, "short", "observed")


def test_t1_24_a_last_record_before_31_august_2018_gives_l_29(data_dirs) -> None:
    path = _write(
        data_dirs,
        [_line("100000001", "complete", "3/1/2016"), _line("100000002", "complete", "8/30/2018")],
    )
    info = pakistan.load(_with_file(path)).months
    # Stage 1 SPEC Section 5: August is partial, L = 29 and the last month is July.
    assert info.coverage_end == date(2018, 8, 30)
    assert (info.last_complete_month, info.L) == ("2018-07", 29)


def test_t1_24_an_unlisted_status_stops_the_load_with_every_value(data_dirs) -> None:
    path = _write(
        data_dirs,
        [
            _line("100000001", "complete", "3/1/2016"),
            _line("100000002", "lost_in_transit", "3/2/2016"),
            _line("100000003", "lost_in_transit", "3/3/2016"),
            _line("100000004", "on_hold", "3/4/2016"),
        ],
    )
    with pytest.raises(UnmappedStatus) as caught:
        pakistan.load(_with_file(path))
    assert str(caught.value).startswith(
        "Unmapped order status values: lost_in_transit (2), on_hold (1)."
    )


def test_t1_24_dates_are_taken_before_cleaning(data_dirs, tmp_path: Path) -> None:
    """SD-78: a row that R2 removes still sets the first and the last date.

    Both maps come through `config_dir`; the status map sends `canceled` to removed. The first and
    the last rows are canceled, so coverage taken after cleaning would run from July 2016 to
    July 2018 instead.
    """
    path = _write(
        data_dirs,
        [
            _line("100000001", "canceled", "3/1/2016"),
            _line("100000002", "complete", "7/1/2016"),
            _line("100000003", "received", "7/31/2018"),
            _line("100000004", "canceled", "8/31/2018"),
        ],
    )
    folder = _config_with_maps(
        tmp_path,
        'completed: ["complete", "received"]\nremoved: ["canceled"]\n',
        {'{source: "category_name_1"}': '{source: "sku"}'},
    )
    batch = pakistan.load(_with_file(path), config_dir=folder)
    # Both maps come from config_dir: the category is read from the sku column.
    assert set(batch.frame["product_category"]) == {"kreations_YI 06-L"}
    assert batch.frame["order_status"].tolist() == ["removed", "completed", "completed", "removed"]
    info = batch.months
    assert (info.coverage_start, info.coverage_end) == (date(2016, 3, 1), date(2018, 8, 31))
    assert (info.first_complete_month, info.last_complete_month) == ("2016-03", "2018-08")
    assert info.L == 30


def test_t1_24_load_logs_dates_and_counts_only(data_dirs, caplog: pytest.LogCaptureFixture) -> None:
    path = _write(
        data_dirs,
        [
            _line("100000001", "complete", "3/1/2016", customer="98765"),
            _line("100000002", "complete", "8/30/2018", customer="98766"),
        ],
    )
    with caplog.at_level(logging.INFO, logger="clvpipe.stage1.loaders.pakistan"):
        pakistan.load(_with_file(path))
    # The first and the last date differ, so a line that printed one date twice would fail.
    assert "pakistan: coverage 2016-03-01 to 2018-08-30, L = 29, tier short" in caplog.text
    for value in ("98765", "98766", "100000001", "100000002"):
        assert value not in caplog.text


def test_t1_24_stage1_intake_prints_the_report_of_the_batch(data_dirs) -> None:
    path = _write(data_dirs, [_line("100000001", "received", "3/1/2016")])
    batch = get_loader(load_dataset_config("pakistan"))(_with_file(path))
    text = commands.report_text("pakistan", batch.report)
    assert f"{SOURCE}: 1 rows" in text
    assert "  received: 1" in text


def test_t1_24_stage1_intake_prints_the_empty_status_as_written_in_the_map(data_dirs) -> None:
    """SD-86: the printout shows the empty status as `""`, as the status map writes it."""
    path = _write(
        data_dirs, [_line("100000001", "received", "3/1/2016"), _line("2", "", "3/2/2016")]
    )
    text = commands.report_text("pakistan", pakistan.load(_with_file(path)).report)
    assert '  "": 1' in text
    assert "  : 1" not in text


# -- the maps of SD-85, SD-86 and SD-104 -----------------------------------------------------


def test_t1_24_the_status_map_maps_the_17_raw_values_by_sd_85() -> None:
    """SD-85: `complete` and `received` are purchases; the other 15 values, `""` included, are
    removed. Each raw value of the downloaded file is listed once, so its load meets no
    unmapped value (D1.2)."""
    status_map = config.load_status_map("pakistan")
    assert status_map.completed == ("complete", "received")
    raw = {value for value, _ in DOWNLOADED_STATUSES}
    assert set(status_map.completed) | set(status_map.removed) == raw
    assert len(status_map.completed) + len(status_map.removed) == len(raw) == 17
    # In the YAML, \\N sits in single quotes: in double quotes it is an escape (SD-86).
    assert "\\N" in status_map.removed and "" in status_map.removed


def test_t1_24_the_column_map_reads_n_a_in_customer_id_as_no_customer() -> None:
    """SD-104: only the `pakistan` column map lists the marker."""
    assert config.load_column_map("pakistan").fields["username"].empty == ("#N/A",)
    for name in ("shopee_order_report", "online_retail_ii"):
        assert config.load_column_map(name).fields["username"].empty is None


def test_t1_24_the_shipped_maps_send_each_row_to_its_rule(data_dirs) -> None:
    """SD-85, SD-86 and SD-104 with the shipped maps: R1 removes the `#N/A` customer, R2 every
    status but `complete` and `received`, the empty one and `\\N` included."""
    path = _write(
        data_dirs,
        [
            _line("100000001", "complete", "7/1/2016", customer="4521"),
            _line("100000002", "received", "7/2/2016", customer="4522"),
            _line("100000003", "", "7/3/2016", customer="4523"),
            _line("100000004", "\\N", "7/4/2016", customer="4524"),
            _line("100000005", "cod", "7/5/2016", customer="4525"),
            _line("100000006", "received", "7/6/2016", customer="#N/A"),
            _line("100000007", "canceled", "7/7/2016", customer="#N/A"),
        ],
    )
    batch = pakistan.load(_with_file(path))
    assert batch.report.status_counts == {
        "": 1,
        "\\N": 1,
        "canceled": 1,
        "cod": 1,
        "complete": 1,
        "received": 2,
    }
    assert batch.frame["customer_key"].isna().tolist() == [False] * 5 + [True] * 2
    ledger: list[clean.LedgerEntry] = []
    kept = clean.apply_rules(batch.frame, ledger)
    assert [(e.rule, e.rows_removed) for e in ledger][:2] == [
        ("R1_unattributed", 2),
        ("R2_status", 3),
    ]
    assert kept["order_id"].tolist() == ["100000001", "100000002"]


def _download_like_rows() -> list[list[str]]:
    """Made-up rows in the layout of the downloaded file, from 1 July 2016 to 28 August 2018.

    Thirty customers buy in turn, about one order every four days, so every month holds orders;
    every seventh order carries a status that R2 removes, the empty one included, and one order
    has the customer `#N/A`.
    """
    removed = ["canceled", "", "\\N", "cod", "order_refunded"]
    days = pd.date_range("2016-07-01", "2018-08-28", freq="4D").append(
        pd.DatetimeIndex(["2018-08-28"])
    )
    rows = []
    for n, day in enumerate(days):
        status = removed[(n // 7) % len(removed)] if n % 7 == 6 else ("complete", "received")[n % 2]
        customer = "#N/A" if n == 100 else str(5000 + n % 30)
        rows.append(
            _line(str(100_000_000 + n), status, f"{day.month}/{day.day}/{day.year}", customer)
        )
    return rows


@pytest.mark.slow
def test_t1_24_stage1_runs_end_to_end_on_a_file_in_the_layout_of_the_download(
    data_dirs, fake_git
) -> None:
    """The Pakistan run of S1.9b: L = 25, one reporting split of 13 and 12 months (SD-84), the
    ledger counts R1 and R2, and the report lists every raw status, the empty one as `""`."""
    rows = _download_like_rows()
    path = _write(data_dirs, rows)
    cfg = _with_file(path)

    outcome = pipeline.run(cfg, seed=0)

    assert outcome.status == "succeeded"
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        conn.row_factory = sqlite3.Row
        ledger = conn.execute("SELECT rule, rows_removed FROM cleaning_ledger ORDER BY seq")
        removed = {row["rule"]: row["rows_removed"] for row in ledger}
        split_rows = conn.execute(
            "SELECT split_id, calib_start, calib_end, holdout_start, holdout_end FROM split"
        ).fetchall()
        tier = conn.execute("SELECT tier FROM dataset").fetchone()[0]
    attributed = [row for row in rows if row[20] != "#N/A"]
    assert removed["R1_unattributed"] == len(rows) - len(attributed) == 1
    assert removed["R2_status"] == sum(row[1] not in ("complete", "received") for row in attributed)
    assert [tuple(row) for row in split_rows] == [
        ("reporting", "2016-07-01", "2017-07-31", "2017-08-01", "2018-07-31")
    ]
    assert tier == "short"
    data = json.loads(outcome.report_json.read_text(encoding="utf-8"))
    counts = data["extras"]["status_counts"]
    assert set(counts) == {"", "\\N", "canceled", "cod", "complete", "order_refunded", "received"}
    assert sum(counts.values()) == len(rows)
    markdown = outcome.report_md.read_text(encoding="utf-8")
    assert '| status_counts: "" | ' in markdown
    assert "| status_map | pakistan |" in markdown


# -- the downloaded file (public_data, fixture `pakistan_real_file` in conftest.py) ----------


def test_t1_24_the_observed_dates_give_the_split_that_s1_7_builds() -> None:
    """SD-84 with S1.7: the dates of the downloaded file give L = 25 and one reporting split.

    The first and last order dates are those SD-84 records for the downloaded file. The months
    and the windows come from the functions the S1.9b runner calls, so the test does not need
    the file, whose load waits for SD-85 and SD-86.
    """
    cfg = load_dataset_config("pakistan")
    cov = months.coverage(cfg, [date(2016, 7, 1), date(2018, 8, 28)])
    info = months.months_info(cov, cfg.timezone, role=cfg.role)
    assert (info.first_complete_month, info.last_complete_month) == ("2016-07", "2018-07")
    assert (info.L, info.tier) == (25, "short")
    plan = splits.plan_windows(info, cfg.role)
    # The short tier has the reporting split alone: m_1 to m_13, then twelve months.
    assert [
        (w.split_id, w.calib_start, w.calib_end, w.holdout_start, w.holdout_end)
        for w in plan.windows
    ] == [("reporting", date(2016, 7, 1), date(2017, 7, 31), date(2017, 8, 1), date(2018, 7, 31))]
    assert (plan.windows[0].calib_months, plan.windows[0].holdout_months) == (13, 12)
    # July 2016 to July 2017 holds no whole calendar year, so P is undefined (SD-6, SD-98).
    calib = list(pd.period_range("2016-07", "2017-07", freq="M"))
    header = pd.DataFrame({"order_date": [f"{p}-15" for p in calib]})
    peak = splits.peak_window(header, calib)
    assert (peak.pair, peak.basis, peak.reason) == (None, {}, splits.NO_COMPLETE_YEAR)


def test_t1_24_a_missing_public_file_skips_without_the_home_path(data_dirs) -> None:
    # SD-106: the skip message names the file inside the data folder, never the full path,
    # whose home folder holds the username. The conftest is loaded from its file, so the test
    # does not depend on the module name pytest gives it.
    spec = importlib.util.spec_from_file_location(
        "stage1_conftest_under_test", Path(__file__).with_name("conftest.py")
    )
    assert spec is not None and spec.loader is not None
    conftest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conftest)
    missing = Path.home() / "no-such-data-folder" / conftest.PAKISTAN_SOURCE

    with pytest.raises(pytest.skip.Exception) as caught:
        conftest._place(missing, conftest.PAKISTAN_SOURCE, data_dirs, "The Pakistan dataset")

    reason = caught.value.msg
    assert reason == (
        f"The Pakistan dataset is not downloaded: {conftest.PAKISTAN_SOURCE} under the data"
        " folder (CLV_DATA_DIR, default ~/thesis-data)"
    )
    assert str(Path.home()) not in reason


@pytest.mark.public_data
@pytest.mark.slow
def test_t1_24_the_downloaded_file_holds_17_raw_status_values(pakistan_real_file) -> None:
    listed = pakistan.list_statuses(pakistan_real_file, load_dataset_config("pakistan"))
    assert listed == DOWNLOADED_STATUSES
    assert sum(count for _, count in listed) == 584_524


@pytest.mark.public_data
@pytest.mark.slow
def test_t1_24_the_downloaded_file_covers_july_2016_to_august_2018(pakistan_real_file) -> None:
    """SD-84 to SD-86 and SD-104 on the downloaded file: the load passes, every raw value is
    counted, and R1 and R2 remove what the maps send them.

    R1 removes the 11 rows whose `Customer ID` holds `#N/A` (SD-104); 10 of them are `canceled`
    or `order_refunded`, so R2 removes 273,549 - 10 = 273,539 rows, every row whose status is
    not `complete` or `received` (S1.8b trial counts).
    """
    batch = pakistan.load(load_dataset_config("pakistan"))
    assert sum(f["rows_read"] for f in batch.report.files) == 584_524
    assert batch.report.status_counts == dict(sorted(DOWNLOADED_STATUSES))
    info = batch.months
    # Observed coverage (SD-78) is 2016-07-01 to 2018-08-28: August 2018 is partial and the
    # file starts in July 2016, not March, so L = 25, not the 30 of Table 3.7 (SD-84).
    assert (info.coverage_start, info.coverage_end) == (date(2016, 7, 1), date(2018, 8, 28))
    assert (info.first_complete_month, info.last_complete_month) == ("2016-07", "2018-07")
    assert (info.L, info.tier) == (25, "short")
    ledger: list[clean.LedgerEntry] = []
    clean.apply_rules(batch.frame, ledger)
    assert [(e.rule, e.rows_removed) for e in ledger][:2] == [
        ("R1_unattributed", 11),
        ("R2_status", 273_539),
    ]
