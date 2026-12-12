"""S1.3 rules beyond the catalogue: coverage, archive limits, cell parsing, maps and the command."""

from __future__ import annotations

import hashlib
import io
import logging
import re
import zipfile
from datetime import date, datetime
from decimal import Decimal

import pytest
from helpers import files

from clvpipe.core import cli, config, paths
from clvpipe.core.errors import (
    ConfigError,
    CoverageGap,
    CustodianRefused,
    FileContentRefused,
    FileFormatRefused,
    ParseFailure,
)
from clvpipe.stage1 import canonical, derive, formats, loaders, months, splits
from clvpipe.stage1.commands import COMMANDS
from clvpipe.stage1.loaders import shopee

LEGACY = "Legacy .xls files are not accepted. Re-export or save the file as .xlsx."
NOT_AN_EXPORT = "Upload an .xlsx or .csv export."
TOO_LARGE = "The archive is too large to read safely."
NO_DELIMITER = "The .csv delimiter could not be determined. Use comma, semicolon or tab."
HEX64 = re.compile(r"[0-9a-f]{64}")


def _intake(cfg, column_map=None, status_map=None):
    return loaders.intake(cfg, column_map or files.column_map(), status_map or files.status_map())


def _xlsx(cfg, records, header=files.HEADER):
    return files.write_xlsx(files.raw_folder(cfg) / "orders.xlsx", files.rows(records, header))


def _csv(cfg, records, header=files.HEADER):
    return files.write_csv(files.raw_folder(cfg) / "orders.csv", files.rows(records, header))


def _parse_failure(field, n_rows, file, rows):
    shown = ", ".join(str(r) for r in rows)
    return (
        f"Could not parse {field} in {n_rows} rows of {file} (first rows: {shown}). "
        "Check the column map options."
    )


# Repository configuration -----------------------------------------------------------------


def test_repo_dataset_configs_and_maps_validate():
    ato = config.load_dataset_config("ato")
    assert (ato.role, ato.loader, ato.column_map, ato.status_map) == (
        "local",
        "shopee",
        "shopee_order_report",
        "shopee",
    )
    synthetic = config.load_dataset_config("synthetic")
    assert (synthetic.role, synthetic.loader) == ("synthetic", "shopee")
    for name in ("shopee_order_report", "online_retail_ii", "pakistan"):
        column_map = config.load_column_map(name)
        inputs = canonical.field_inputs(column_map, name)
        assert set(files.REQUIRED) <= set(inputs)
    for name in ("shopee", "online_retail_ii", "pakistan"):
        assert config.load_status_map(name).completed


def test_repo_joenel_config_holds_the_declared_range():
    # SD-123: the range agreed for the seller gives 36 complete months, the long tier, and the
    # same two holdout years as ato.
    joenel = config.load_dataset_config("joenel")
    assert (joenel.role, joenel.loader, joenel.column_map, joenel.status_map) == (
        "local",
        "shopee",
        "shopee_order_report",
        "shopee",
    )
    assert [(f.path, f.declared_start, f.declared_end) for f in joenel.files] == [
        ("local/joenel/raw/", date(2023, 11, 1), date(2026, 10, 31))
    ]
    info = months.months_info(months.coverage(joenel, []), joenel.timezone, role=joenel.role)
    assert (info.n_complete_months, info.tier) == (36, "long")

    def holdouts(cfg):
        cfg_months = months.months_info(months.coverage(cfg, []), cfg.timezone, role=cfg.role)
        plan = splits.plan_windows(cfg_months, cfg.role)
        return {w.split_id: (w.holdout_start, w.holdout_end) for w in plan.windows}

    assert holdouts(joenel) == holdouts(config.load_dataset_config("ato"))


def test_repo_local_config_refuses_an_empty_declared_range(tmp_path):
    # SD-16: a local dataset never runs on a guessed range.
    source = (paths.repo_root() / "config" / "datasets" / "joenel.yaml").read_text(encoding="utf-8")
    emptied, n_changed = re.subn(r"(declared_(?:start|end)): \S+", r"\1: null", source)
    assert n_changed == 2
    folder = tmp_path / "datasets"
    folder.mkdir()
    (folder / "joenel.yaml").write_text(emptied, encoding="utf-8")
    with pytest.raises(ConfigError) as refusal:
        config.load_dataset_config("joenel", config_dir=tmp_path)
    assert "files.0.declared_start" in str(refusal.value)


def test_repo_shopee_map_matches_the_fixture_header():
    column_map = config.load_column_map("shopee_order_report")
    assert column_map.model_dump() == files.column_map().model_dump() | {
        "not_read": column_map.not_read
    }


def test_repo_shopee_map_reads_the_seller_discount_headers():
    # Header text from the seller's header row of 26 Nov 2026 (H-03); discounts stay
    # order-level until an export with nonzero seller discounts shows otherwise (SD-4, SD-64).
    seller_headers = {
        "platform_voucher_value": "Shopee Voucher(PHP)",
        "seller_voucher_value": "Seller Voucher(PHP)",
        "bundle_discount_value": "Seller Bundle Discount(PHP)",
        "coin_cashback_value": "Coin Cashback Voucher Amount Sponsored by Seller",
        "card_discount_value": "Credit Card Discount Total(PHP)",
    }
    column_map = config.load_column_map("shopee_order_report")
    for name, header in seller_headers.items():
        spec = column_map.fields[name]
        assert (spec.source, str(spec.level)) == (header, "order"), name


def test_repo_shopee_status_map_removes_the_s1_2_placeholder_statuses():
    status_map = config.load_status_map("shopee")
    assert status_map.completed == ("Completed", "Order Received")  # SD-120
    dated = "Order Received, but buyer can raise return/refund until "
    assert any(value.startswith(dated) for value in status_map.removed)
    assert {"Cancelled", "Returned", "Refunded", "Unpaid", "Shipping"} <= set(status_map.removed)


def test_repo_synthetic_folder_never_reads_a_subfolder_of_side_fixtures(data_dirs):
    synthetic = config.load_dataset_config("synthetic")
    assert [spec.path for spec in synthetic.files] == ["public/synthetic/raw/"]
    folder = files.raw_folder(synthetic)
    files.write_xlsx(folder / "shopee_like_a.xlsx", files.rows([files.record()]))
    unknown = files.rows([files.record(status="Pending Review")])
    files.write_xlsx(folder / "fixtures" / "shopee_like_unknown_status.xlsx", unknown)
    assert [path.name for path in paths.raw_paths(synthetic)] == ["shopee_like_a.xlsx"]


def test_repo_ato_config_describes_the_seller_without_naming_it():
    ato = config.load_dataset_config("ato")
    assert ato.source == "Shopee Seller Centre order report of the first local seller, under NDA"


# Column map validation -----------------------------------------------------------------------


def test_money_field_without_level_refused(tmp_path):
    config_dir = tmp_path / "config"
    (config_dir / "column_maps").mkdir(parents=True)
    (config_dir / "column_maps" / "no_level.yaml").write_text(
        "fields:\n  seller_voucher_value: {source: Seller Voucher}\n", encoding="utf-8"
    )
    with pytest.raises(ConfigError) as refusal:
        config.load_column_map("no_level", config_dir)
    assert str(refusal.value) == (
        "Invalid configuration in config/column_maps/no_level.yaml: "
        "fields.seller_voucher_value.level: is required on a money field"
    )


def test_unknown_derivation_refused(synthetic_cfg):
    _csv(synthetic_cfg, [files.record()])
    spec = {"derive": "evaluate", "sources": [files.DEAL_PRICE], "level": "line"}
    with pytest.raises(ConfigError) as refusal:
        _intake(synthetic_cfg, files.column_map(line_net_value=spec))
    assert str(refusal.value) == (
        "Invalid configuration in config/column_maps/shopee_order_report.yaml: "
        "fields.line_net_value.derive: evaluate is not a named derivation (SD-5)"
    )


def test_derivation_without_its_arguments_refused(synthetic_cfg):
    _csv(synthetic_cfg, [files.record()])
    spec = {"derive": "difference", "minuend": files.DEAL_PRICE, "level": "line"}
    with pytest.raises(ConfigError) as refusal:
        _intake(synthetic_cfg, files.column_map(line_net_value=spec))
    assert str(refusal.value) == (
        "Invalid configuration in config/column_maps/shopee_order_report.yaml: "
        "fields.line_net_value.subtrahend: is required by the difference derivation"
    )


def test_named_derivations_work_on_decimals():
    d = derive.DERIVATIONS
    assert set(d) == {"product", "difference", "sum", "invoice_prefix_status", "constant"}
    assert d["product"](Decimal("2.55"), Decimal("3")) == Decimal("7.65")
    assert d["difference"](Decimal("10.00"), Decimal("2.55")) == Decimal("7.45")
    assert d["sum"](Decimal("0.10"), Decimal("0.20")) == Decimal("0.30")
    assert d["invoice_prefix_status"]("C489434", "C") == "cancelled"
    assert d["invoice_prefix_status"]("489434", "C") == "completed"
    assert d["constant"]("Completed") == "Completed"


# Coverage (SD-16) ----------------------------------------------------------------------------


def _ranges(make_cfg, *spans):
    specs = [
        {"path": f"public/cov_t1/raw/{n}.csv", "declared_start": start, "declared_end": end}
        for n, (start, end) in enumerate(spans)
    ]
    return make_cfg("cov_t1", "synthetic", files=specs)


def test_declared_ranges_touching_or_overlapping_pass(data_dirs, make_cfg):
    loaders.check_declared_coverage(
        _ranges(
            make_cfg,
            (date(2024, 7, 1), date(2024, 12, 31)),
            (date(2024, 1, 1), date(2024, 6, 30)),
            (date(2024, 12, 1), date(2025, 3, 31)),
        )
    )


def test_declared_range_gap_refused(data_dirs, make_cfg):
    cfg = _ranges(
        make_cfg,
        (date(2024, 1, 1), date(2024, 6, 30)),
        (date(2024, 7, 3), date(2024, 12, 31)),
    )
    with pytest.raises(CoverageGap) as refusal:
        loaders.check_declared_coverage(cfg)
    assert str(refusal.value) == "Declared export ranges leave a gap from 2024-07-01 to 2024-07-02."


# Folders and archives ------------------------------------------------------------------------


def test_xls_in_export_folder_refused(synthetic_cfg):
    _csv(synthetic_cfg, [files.record()])
    (files.raw_folder(synthetic_cfg) / "old_export.XLS").write_bytes(b"made-up bytes")
    with pytest.raises(FileFormatRefused) as refusal:
        _intake(synthetic_cfg)
    assert str(refusal.value) == LEGACY


def test_export_folder_without_files_refused(synthetic_cfg):
    files.raw_folder(synthetic_cfg)
    with pytest.raises(FileFormatRefused) as refusal:
        _intake(synthetic_cfg)
    assert str(refusal.value) == NOT_AN_EXPORT


def _member_csv(order_id="250101AAA001"):
    return files.csv_bytes(files.rows([files.record(order_id)]))


@pytest.mark.parametrize(
    ("members", "encrypted", "named"),
    [
        ({"a.csv": b"", "inner.zip": b"PK"}, (), "inner.zip"),
        ({"a.csv": b"", "b.xls": b""}, (), "b.xls"),
        ({"a.csv": b"", "b.xlsx": b""}, (), "b.xlsx"),
        ({"a.csv": b"", "b.csv": b""}, ("b.csv",), "b.csv"),
    ],
    ids=["nested-archive", "legacy-member", "mixed-types", "encrypted"],
)
def test_archive_member_refused(synthetic_cfg, members, encrypted, named):
    filled = {name: (content or _member_csv()) for name, content in members.items()}
    path = files.write_zip(
        files.raw_folder(synthetic_cfg) / "orders.zip", filled, encrypted=encrypted
    )
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == f"The archive holds a file that is not accepted: {named}."


def test_archive_with_too_many_members_refused(synthetic_cfg):
    members = {f"{n:03d}.csv": b"x" for n in range(201)}
    path = files.write_zip(files.raw_folder(synthetic_cfg) / "orders.zip", members)
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == TOO_LARGE


def test_archive_above_size_limit_refused(synthetic_cfg, monkeypatch):
    monkeypatch.setattr(formats, "ARCHIVE_MAX_BYTES", 100)
    path = files.write_zip(files.raw_folder(synthetic_cfg) / "orders.zip", {"a.csv": b"x" * 101})
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == TOO_LARGE


def test_empty_archive_refused(synthetic_cfg):
    path = files.write_zip(files.raw_folder(synthetic_cfg) / "orders.zip", {"exports/": b""})
    with pytest.raises(FileFormatRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == NOT_AN_EXPORT


def test_archive_of_xlsx_members_read_with_their_sheets(synthetic_cfg):
    member = files.xlsx_bytes({"Orders": files.rows([files.record()])})
    path = files.write_zip(files.raw_folder(synthetic_cfg) / "orders.zip", {"jan.xlsx": member})
    (table,) = formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert table.src_sheet == "Orders"
    assert table.file_sha256 == hashlib.sha256(member).hexdigest()


def test_operating_system_files_in_an_archive_are_skipped(synthetic_cfg):
    path = files.write_zip(
        files.raw_folder(synthetic_cfg) / "orders.zip",
        {
            "__MACOSX/._jan.csv": b"\x00\x05\x16\x07made-up resource fork",
            ".DS_Store": b"\x00\x00\x00\x01Bud1",
            "jan.csv": _member_csv(),
        },
    )
    tables = formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert [t.rel_path.rsplit("/", 1)[1] for t in tables] == ["jan.csv"]


def test_unreadable_workbook_member_is_named(synthetic_cfg):
    plain_zip = io.BytesIO()
    with zipfile.ZipFile(plain_zip, "w") as inner:
        inner.writestr("readme.txt", "not a workbook")
    good = files.xlsx_bytes({"Orders": files.rows([files.record()])})
    path = files.write_zip(
        files.raw_folder(synthetic_cfg) / "orders.zip",
        {"a.xlsx": good, "b.xlsx": plain_zip.getvalue()},
    )
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == "The archive holds a file that is not accepted: b.xlsx."


def test_member_bytes_are_counted_while_read(tmp_path):
    path = files.write_zip(tmp_path / "a.zip", {"a.csv": b"x" * 64})
    with zipfile.ZipFile(path) as archive:
        (info,) = archive.infolist()
        assert formats._member_bytes(archive, info, 64) == b"x" * 64
        with pytest.raises(FileContentRefused) as refusal:
            formats._member_bytes(archive, info, 63)
    assert str(refusal.value) == TOO_LARGE


# Text files ----------------------------------------------------------------------------------


def test_csv_without_a_known_delimiter_refused(synthetic_cfg):
    path = files.raw_folder(synthetic_cfg) / "orders.csv"
    path.write_text("Order report\nno columns here\n", encoding="utf-8")
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == NO_DELIMITER


@pytest.mark.parametrize("delimiter", [",", ";", "\t"], ids=["comma", "semicolon", "tab"])
def test_csv_header_found_below_title_rows_with_any_delimiter(synthetic_cfg, delimiter):
    header = [h for h in files.HEADER if h not in (files.RECEIVER, files.PHONE, files.ADDRESS)]
    records = [files.record(f"A{n}") for n in range(5)]
    titles = [["Order report"], ["Shop: synthetic"]]
    path = files.write_csv(
        files.raw_folder(synthetic_cfg) / "orders.csv",
        files.rows(records, header=header, title_rows=titles),
        delimiter=delimiter,
    )
    assert b'"' not in path.read_bytes()  # no quoted cell gives the sniffer a hint
    (table,) = formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert table.first_row == 4
    assert len(table.rows) == 5


def test_csv_row_with_an_unquoted_delimiter_refused(synthetic_cfg):
    moved = (files.RECEIVER, files.PHONE, files.ADDRESS, files.STATUS, files.PROVINCE)
    base = [h for h in files.HEADER if h not in moved]
    header = [*base, files.ADDRESS, files.STATUS]
    lines = [",".join(header)]
    for n in range(6):
        line = files.record(f"A{n}")
        address = files.PLANTED_ADDRESS if n in (2, 4) else "Planted Street"
        cells = [*(str(line[h]) for h in base), address, "Completed"]
        lines.append(",".join(cells))  # the comma inside the address is not quoted
    path = files.raw_folder(synthetic_cfg) / "orders.csv"
    # bytes, not text: text mode on Windows would turn each "\r\n" into "\r\r\n"
    path.write_bytes(("\r\n".join(lines) + "\r\n").encode("utf-8"))
    with pytest.raises(FileContentRefused) as refusal:
        _intake(synthetic_cfg)
    message = str(refusal.value)
    assert message == (
        f"2 rows of {files.rel(synthetic_cfg, 'orders.csv')} do not hold as many cells as the"
        " header row (first rows: 4, 6). Quote every cell that contains the delimiter, or"
        " export the file as .xlsx."
    )
    assert "Barangay" not in message


def test_utf16_csv_refused_as_not_utf8(synthetic_cfg):
    text = files.csv_bytes(files.rows([files.record()])).decode("utf-8")
    path = files.raw_folder(synthetic_cfg) / "orders.csv"
    path.write_bytes(text.encode("utf-16"))
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert (
        str(refusal.value) == "The .csv file is not UTF-8 text. Re-export it as UTF-8 or as .xlsx."
    )


def test_text_file_with_zip_signature_refused(synthetic_cfg):
    path = files.raw_folder(synthetic_cfg) / "orders.csv"
    path.write_bytes(b"PK\x03\x04" + bytes(60))
    with pytest.raises(FileFormatRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == NOT_AN_EXPORT


def test_duplicate_mapped_header_refused(synthetic_cfg):
    header = (*files.HEADER, files.QUANTITY)
    path = _csv(synthetic_cfg, [files.record()], header=header)
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == (
        f"The header row of {files.rel(synthetic_cfg, 'orders.csv')} names Quantity more than once."
    )


def test_blank_rows_skipped_and_source_rows_kept(synthetic_cfg):
    data = files.rows([files.record("250101AAA001")])
    data += [[None] * len(files.HEADER)]
    data += files.rows([files.record("250101AAA002")])[1:]
    files.write_xlsx(files.raw_folder(synthetic_cfg) / "orders.xlsx", data)
    batch = _intake(synthetic_cfg)
    assert batch.frame["order_id"].tolist() == ["250101AAA001", "250101AAA002"]
    assert batch.frame["_src_row"].tolist() == [2, 4]
    assert batch.report.files[0]["rows_read"] == 2


# Cells ---------------------------------------------------------------------------------------


def test_identifier_numbers_become_integer_text(synthetic_cfg):
    _xlsx(synthetic_cfg, [files.record(250101123456, 4004.0, sku=77)])
    frame = _intake(synthetic_cfg).frame
    assert frame["order_id"].tolist() == ["250101123456"]
    assert frame["sku_id"].tolist() == ["77"]
    assert HEX64.fullmatch(frame["customer_key"].iloc[0])


@pytest.mark.parametrize(
    "order_id",
    [2**53, 12.5, datetime(2025, 1, 1, 10, 30), "X" * 65],
    ids=["two-to-the-53", "non-integral", "date-cell", "longer-than-64"],
)
def test_identifier_that_lost_precision_or_is_not_an_id_fails(synthetic_cfg, order_id):
    path = _xlsx(synthetic_cfg, [files.record("250101AAA001"), files.record(order_id)])
    with pytest.raises(ParseFailure) as refusal:
        _intake(synthetic_cfg)
    shown = f"{files.rel(synthetic_cfg, path.name)}, sheet Orders"
    assert str(refusal.value) == _parse_failure("order_id", 1, shown, [3])


def test_timestamps(synthetic_cfg):
    zone_text = {"format": "%Y-%m-%d %H:%M %z"}
    day_first = {"format": "%d/%m/%Y %H:%M"}
    records = [
        files.record("A1", created=datetime(2025, 1, 31, 23, 30, 15)),
        files.record("A2", created="2025-01-31 18:30 +0000"),
    ]
    _xlsx(synthetic_cfg, records)
    batch = _intake(
        synthetic_cfg,
        files.column_map(order_timestamp={"source": files.CREATED, **zone_text}),
    )
    # A date cell is used as is; an aware text value converts to Asia/Manila (UTC+8).
    assert batch.frame["order_timestamp"].tolist() == ["2025-01-31T23:30:15", "2025-02-01T02:30:00"]

    _csv(synthetic_cfg, [files.record("B1", created="02/01/2025 08:00")])
    (files.raw_folder(synthetic_cfg) / "orders.xlsx").unlink()
    batch = _intake(
        synthetic_cfg, files.column_map(order_timestamp={"source": files.CREATED, **day_first})
    )
    assert batch.frame["order_timestamp"].tolist() == ["2025-01-02T08:00:00"]


def test_text_timestamp_without_format_fails(synthetic_cfg):
    _csv(synthetic_cfg, [files.record()])
    with pytest.raises(ParseFailure) as refusal:
        _intake(synthetic_cfg, files.column_map(order_timestamp={"source": files.CREATED}))
    assert str(refusal.value) == _parse_failure(
        "order_timestamp", 1, files.rel(synthetic_cfg, "orders.csv"), [2]
    )


def test_thousands_separator_needs_the_map_option(synthetic_cfg):
    _csv(synthetic_cfg, [files.record(deal_price="1,234.50")])
    with pytest.raises(ParseFailure) as refusal:
        _intake(synthetic_cfg)
    assert str(refusal.value) == _parse_failure(
        "line_net_value", 1, files.rel(synthetic_cfg, "orders.csv"), [2]
    )


@pytest.mark.parametrize("price", ["12,50", "1,2,3.5", "1,23.50", ",123.50"])
def test_thousands_separator_must_group_in_threes(synthetic_cfg, price):
    _csv(
        synthetic_cfg,
        [files.record("A1", deal_price="1,234,567.89"), files.record("A2", deal_price=price)],
    )
    changes = {"line_net_value": {**files.FIELDS["line_net_value"], "thousands": ","}}
    with pytest.raises(ParseFailure) as refusal:
        _intake(synthetic_cfg, files.column_map(**changes))
    assert str(refusal.value) == _parse_failure(
        "line_net_value", 1, files.rel(synthetic_cfg, "orders.csv"), [3]
    )


@pytest.mark.parametrize(
    ("cell", "field"),
    [
        ("abc", "seller_voucher_value"),
        ("-5.00", "seller_voucher_value"),
        ("-0.004", "seller_voucher_value"),
        ("-1", "returned_quantity"),
    ],
    ids=["text", "negative-discount", "negative-below-the-minor-unit", "negative-returns"],
)
def test_unreadable_recommended_cell_fails(synthetic_cfg, cell, field):
    header = files.FIELDS[field]["source"]
    _csv(synthetic_cfg, [files.record("A1"), files.record("A2", **{header: cell})])
    with pytest.raises(ParseFailure) as refusal:
        _intake(synthetic_cfg)
    assert str(refusal.value) == _parse_failure(
        field, 1, files.rel(synthetic_cfg, "orders.csv"), [3]
    )


def test_empty_recommended_cell_is_null_and_empty_required_cell_fails(synthetic_cfg):
    _csv(synthetic_cfg, [files.record("A1", **{files.SELLER_VOUCHER: ""})])
    assert _intake(synthetic_cfg).frame["seller_voucher_value"].isna().all()
    _csv(synthetic_cfg, [files.record("A1", status="")])
    with pytest.raises(ParseFailure) as refusal:
        _intake(synthetic_cfg)
    assert str(refusal.value) == _parse_failure(
        "order_status", 1, files.rel(synthetic_cfg, "orders.csv"), [2]
    )


def test_zero_and_negative_values_pass_to_r4(synthetic_cfg):
    _csv(
        synthetic_cfg,
        [
            files.record("A1", quantity="0"),
            files.record("A2", quantity="-1", deal_price="2.50"),
            files.record("A3", quantity="1", deal_price="-2.50"),
        ],
    )
    frame = _intake(synthetic_cfg).frame
    assert frame["quantity"].tolist() == [0, -1, 1]
    assert frame["line_net_value"].tolist() == [0, -250, -250]


def test_empty_required_cells_in_a_row_for_r1_are_not_failures(synthetic_cfg):
    footer = {name: None for name in files.HEADER} | {files.DEAL_PRICE: "1234.00"}
    _csv(
        synthetic_cfg,
        [
            files.record("A1"),
            files.record("", status="", quantity=""),
            files.record("A3", "", created=""),
            footer,
        ],
    )
    batch = _intake(synthetic_cfg)
    frame = batch.frame
    assert frame["order_id"].tolist() == ["A1", None, "A3", None]
    assert frame["customer_key"].iloc[2] is None
    assert frame["order_status"].tolist() == ["completed", None, "completed", None]
    assert frame["order_timestamp"].iloc[2] is None
    assert batch.report.status_counts == {"Completed": 2}


def test_unparseable_cell_in_a_row_for_r1_still_fails(synthetic_cfg):
    _csv(synthetic_cfg, [files.record("A1"), files.record("", quantity="many")])
    with pytest.raises(ParseFailure) as refusal:
        _intake(synthetic_cfg)
    assert str(refusal.value) == _parse_failure(
        "quantity", 1, files.rel(synthetic_cfg, "orders.csv"), [3]
    )


# The canonical frame -------------------------------------------------------------------------


def test_canonical_frame_columns_types_and_money_levels(synthetic_cfg):
    _xlsx(synthetic_cfg, [files.record(**{files.SELLER_VOUCHER: "15.00"})])
    frame = _intake(synthetic_cfg).frame
    assert list(frame.columns) == [
        "order_id",
        "customer_key",
        "order_timestamp",
        "order_status",
        "quantity",
        "line_net_value",
        "sku_id",
        "product_category",
        "returned_quantity",
        "platform_voucher_value",
        "seller_voucher_value",
        "bundle_discount_value",
        "coin_cashback_value",
        "card_discount_value",
        "delivery_province",
        "order_completed_timestamp",
        "_src_file",
        "_src_sheet",
        "_src_row",
    ]
    for name in ("quantity", "line_net_value", "returned_quantity", "seller_voucher_value"):
        assert str(frame[name].dtype) == "Int64", name
    for name in ("order_id", "customer_key", "order_timestamp", "sku_id", "_src_sheet"):
        assert frame[name].dtype == object, name
    assert frame["seller_voucher_value"].tolist() == [1500]
    assert frame["order_completed_timestamp"].tolist() == ["2025-01-05T09:00:00"]
    assert frame["_src_sheet"].tolist() == ["Orders"]
    assert frame.attrs["money_levels"] == {
        "line_net_value": "line",
        "platform_voucher_value": "order",
        "seller_voucher_value": "order",
        "bundle_discount_value": "order",
        "coin_cashback_value": "order",
        "card_discount_value": "order",
    }


def test_missing_sheet_or_wrong_file_hash_is_a_config_error(data_dirs, make_cfg):
    cfg = make_cfg(
        "sheets_t1", "synthetic", files=[{"path": "public/sheets_t1/raw/", "sheets": ["Missing"]}]
    )
    _xlsx(cfg, [files.record()])
    with pytest.raises(ConfigError) as refusal:
        _intake(cfg)
    assert "files.0.sheets" in str(refusal.value)

    path = files.write_csv(data_dirs.data / "public/hash_t1/orders.csv", files.rows([]))
    hashed = make_cfg(
        "hash_t1", "synthetic", files=[{"path": "public/hash_t1/orders.csv", "sha256": "0" * 64}]
    )
    with pytest.raises(ConfigError) as refusal:
        formats.read_export(path, 0, hashed, files.column_map())
    assert "files.0.sha256" in str(refusal.value)


# Public maps ---------------------------------------------------------------------------------


def test_online_retail_ii_map_reads_two_sheets(data_dirs, make_cfg):
    sheets = ["Year 2009-2010", "Year 2010-2011"]
    cfg = make_cfg(
        "orii_t1",
        "synthetic",
        loader="online_retail_ii",
        currency="GBP",
        timezone="Europe/London",
        coverage_basis="published",
        column_map="online_retail_ii",
        status_map="online_retail_ii",
        files=[{"path": "public/orii_t1/raw/", "sheets": sheets}],
    )
    header = ["Invoice", "StockCode", "Description", "Quantity", "InvoiceDate", "Price",
              "Customer ID", "Country"]  # fmt: skip
    when = datetime(2009, 12, 1, 7, 45)
    first = [header, [489434, "85048", "Made-up item", 12, when, 6.95, 13085.0, "Nowhere"]]
    second = [
        header,
        ["C489449", "22087", "Made-up item", -12, when, 0.85, 16321.0, "Nowhere"],
        [489435, "22350", "Made-up item", 3, when, 2.55, None, "Nowhere"],
    ]
    folder = files.raw_folder(cfg)
    workbook = {sheets[0]: first, sheets[1]: second}
    files.write_xlsx(folder / "online_retail_II.xlsx", sheets=workbook)
    batch = loaders.intake(
        cfg, config.load_column_map("online_retail_ii"), config.load_status_map("online_retail_ii")
    )
    frame = batch.frame
    assert frame["order_id"].tolist() == ["489434", "C489449", "489435"]
    assert frame["order_status"].tolist() == ["completed", "removed", "completed"]
    assert frame["line_net_value"].tolist() == [8340, -1020, 765]
    assert frame["_src_sheet"].tolist() == [sheets[0], sheets[1], sheets[1]]
    assert frame["customer_key"].iloc[2] is None
    assert batch.report.status_counts == {"cancelled": 1, "completed": 2}
    assert "Made-up item" not in {str(v) for c in frame.columns for v in frame[c]}


def test_online_retail_ii_empty_invoice_goes_to_r1(data_dirs, make_cfg):
    cfg = make_cfg(
        "orii_t2",
        "synthetic",
        loader="online_retail_ii",
        currency="GBP",
        timezone="Europe/London",
        coverage_basis="published",
        column_map="online_retail_ii",
        status_map="online_retail_ii",
        files=[{"path": "public/orii_t2/raw/"}],
    )
    header = ["Invoice", "StockCode", "Quantity", "InvoiceDate", "Price", "Customer ID"]
    when = datetime(2010, 1, 4, 9, 0)
    data = [header, [489434, "85048", 1, when, 1.25, 13085.0], [None, "22350", 1, when, 2.0, None]]
    files.write_xlsx(files.raw_folder(cfg) / "online_retail_II.xlsx", data)
    batch = loaders.intake(
        cfg, config.load_column_map("online_retail_ii"), config.load_status_map("online_retail_ii")
    )
    assert batch.frame["order_id"].tolist() == ["489434", None]
    assert batch.frame["order_status"].tolist() == ["completed", None]


def test_pakistan_map_reads_the_published_header(data_dirs, make_cfg):
    cfg = make_cfg(
        "pak_t1",
        "synthetic",
        loader="pakistan",
        currency="PKR",
        timezone="Asia/Karachi",
        coverage_basis="published",
        column_map="pakistan",
        status_map="pakistan",
        files=[{"path": "public/pak_t1/raw/"}],
    )
    header = ["item_id", "status", "created_at", "sku", "price", "qty_ordered", "grand_total",
              "increment_id", "category_name_1", "sales_commission_code", "discount_amount",
              "payment_method", "Working Date", "BI Status", " MV ", "Year", "Month",
              "Customer Since", "M-Y", "FY", "Customer ID"]  # fmt: skip
    line = ["211131", "complete", "7/1/2016", "made_up_sku", "1950", "2", "3900", "100147443",
            "Women's Fashion", "\\N", "0", "cod", "7/1/2016", "Gross", "3,900", "2016", "7",
            "2016-7", "7-2016", "FY17", "1"]  # fmt: skip
    files.write_csv(files.raw_folder(cfg) / "pakistan.csv", [header, line])
    batch = loaders.intake(
        cfg, config.load_column_map("pakistan"), config.load_status_map("pakistan")
    )
    frame = batch.frame
    assert frame["order_id"].tolist() == ["100147443"]
    assert frame["order_timestamp"].tolist() == ["2016-07-01T00:00:00"]
    assert frame["line_net_value"].tolist() == [390000]
    assert frame["product_category"].tolist() == ["Women's Fashion"]
    assert frame["order_status"].tolist() == ["completed"]


# Loaders and the command ---------------------------------------------------------------------


def test_local_dataset_refused_before_any_file_or_key_is_opened(local_cfg, data_dirs, monkeypatch):
    path = files.write_csv(files.raw_folder(local_cfg) / "orders.csv", files.rows([files.record()]))
    opened = []
    real_read_bytes = type(path).read_bytes

    def watched(self):
        opened.append(self)
        return real_read_bytes(self)

    monkeypatch.setattr(type(path), "read_bytes", watched)
    calls = [
        lambda: formats.read_export(path, 0, local_cfg, files.column_map()),
        lambda: loaders.intake(local_cfg, files.column_map(), files.status_map()),
        lambda: shopee.load(local_cfg),
    ]
    for call in calls:
        with pytest.raises(CustodianRefused) as refusal:
            call()
        assert "CLV_CUSTODIAN is not set to 1" in str(refusal.value)
    assert opened == []
    assert not data_dirs.secrets.exists()


def test_loader_without_a_module_is_a_config_error(data_dirs, make_cfg, monkeypatch):
    # Every loader name has a module since S1.8b, so the registry entry is taken out here.
    monkeypatch.delitem(loaders._MODULES, "pakistan")
    cfg = make_cfg("cd_t1", "synthetic", loader="pakistan")
    with pytest.raises(ConfigError) as refusal:
        loaders.get_loader(cfg)
    assert str(refusal.value) == (
        "Invalid configuration in config/datasets/cd_t1.yaml: "
        "loader: pakistan has no loader module yet (S1.8)"
    )


@pytest.fixture
def restored_logging():
    """Undo what logs.setup adds to the root logger, so later tests start clean."""
    root = logging.getLogger()
    handlers = list(root.handlers)
    handler_filters = {handler: list(handler.filters) for handler in handlers}
    filters = list(root.filters)
    level = root.level
    yield root
    for handler in list(root.handlers):
        if handler not in handlers:
            root.removeHandler(handler)
    for handler, saved in handler_filters.items():
        handler.filters[:] = saved
    root.filters[:] = filters
    root.setLevel(level)


def test_stage1_intake_prints_the_field_report(data_dirs, capsys, restored_logging):
    cfg = config.load_dataset_config("synthetic")
    records = [
        files.record("250101AAA001", "syn_alpha"),
        files.record("250101AAA002", "SYN_ALPHA", quantity="2"),
    ]
    files.write_xlsx(files.raw_folder(cfg) / "orders.xlsx", files.rows(records))
    assert cli.main(["stage1", "intake", "--dataset", "synthetic"], COMMANDS) == 0
    out = capsys.readouterr().out
    assert "Field report for synthetic" in out
    assert "Parse failures: 0" in out
    assert "Case-fold collisions: 1" in out
    assert "Completed: 2" in out
    assert "syn_" not in out.lower()
    assert not HEX64.search(out)
