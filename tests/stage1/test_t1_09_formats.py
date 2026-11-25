"""T1.09: Table 3.3 accepts .xlsx, UTF-8 .csv and archives of them, and refuses the rest."""

from __future__ import annotations

import hashlib

import pytest
from helpers import files

from clvpipe.core import hashing
from clvpipe.core.errors import FileContentRefused, FileFormatRefused
from clvpipe.stage1 import formats

LEGACY = "Legacy .xls files are not accepted. Re-export or save the file as .xlsx."
NOT_AN_EXPORT = "Upload an .xlsx or .csv export."
NOT_UTF8 = "The .csv file is not UTF-8 text. Re-export it as UTF-8 or as .xlsx."
OLE_SIGNATURE = bytes.fromhex("d0cf11e0a1b11ae1")


def _records() -> list[dict[str, object]]:
    return [
        files.record("250101AAA001", "syn_alpha"),
        files.record("250101AAA002", "syn_beta", quantity="2"),
    ]


def _order_ids(table: formats.RawTable) -> list[object]:
    index = table.columns.index(files.ORDER_ID)
    return [row[index] for row in table.rows]


def test_t1_09_xlsx_accepted(synthetic_cfg):
    path = files.write_xlsx(files.raw_folder(synthetic_cfg) / "orders.xlsx", files.rows(_records()))
    tables = formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert len(tables) == 1
    (table,) = tables
    assert table.rel_path == files.rel(synthetic_cfg, "orders.xlsx")
    assert table.file_sha256 == hashing.sha256_file(path)
    assert table.src_file == 0
    assert table.src_sheet == "Orders"
    assert table.first_row == 2
    assert _order_ids(table) == ["250101AAA001", "250101AAA002"]


def test_t1_09_csv_with_bom_accepted(synthetic_cfg):
    path = files.write_csv(
        files.raw_folder(synthetic_cfg) / "orders.csv",
        files.rows(_records()),
        delimiter=";",
        bom=True,
    )
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")
    (table,) = formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert table.src_sheet is None
    assert table.first_row == 2
    assert files.ORDER_ID in table.columns
    assert _order_ids(table) == ["250101AAA001", "250101AAA002"]


@pytest.mark.parametrize("delimiter", [",", ";", "\t"], ids=["comma", "semicolon", "tab"])
def test_t1_09_csv_each_delimiter_accepted(synthetic_cfg, delimiter):
    path = files.write_csv(
        files.raw_folder(synthetic_cfg) / "orders.csv", files.rows(_records()), delimiter=delimiter
    )
    (table,) = formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert _order_ids(table) == ["250101AAA001", "250101AAA002"]


@pytest.mark.parametrize("name", ["orders.xls", "ORDERS.XLS"])
def test_t1_09_xls_refused_with_exact_message(synthetic_cfg, name):
    path = files.raw_folder(synthetic_cfg) / name
    path.write_bytes(OLE_SIGNATURE + bytes(504))
    with pytest.raises(FileFormatRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == LEGACY


def test_t1_09_xlsx_named_legacy_file_refused_with_xls_message(synthetic_cfg):
    path = files.raw_folder(synthetic_cfg) / "orders.xlsx"
    path.write_bytes(OLE_SIGNATURE + bytes(504))
    with pytest.raises(FileFormatRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == LEGACY


@pytest.mark.parametrize("suffix", [".txt", ".json", ".parquet"])
def test_t1_09_other_types_refused_with_exact_message(synthetic_cfg, suffix):
    path = files.raw_folder(synthetic_cfg) / f"orders{suffix}"
    path.write_bytes(files.csv_bytes(files.rows(_records())))
    with pytest.raises(FileFormatRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == NOT_AN_EXPORT


def test_t1_09_non_utf8_csv_refused(synthetic_cfg):
    line = files.record(**{files.PROVINCE: "Peñafrancia"})
    path = files.write_csv(
        files.raw_folder(synthetic_cfg) / "orders.csv", files.rows([line]), encoding="cp1252"
    )
    assert b"\xf1" in path.read_bytes()  # the Windows-1252 byte for the letter n with tilde
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == NOT_UTF8


def test_t1_09_zip_of_two_csv_accepted(synthetic_cfg):
    january = files.csv_bytes(files.rows([files.record("250101AAA001")]))
    february = files.csv_bytes(files.rows([files.record("250201AAA001")]))
    path = files.write_zip(  # written out of name order; read in name order
        files.raw_folder(synthetic_cfg) / "orders.zip",
        {"2025-02.csv": february, "exports/": b"", "2025-01.csv": january},
    )
    tables = formats.read_export(path, 3, synthetic_cfg, files.column_map())
    archive = files.rel(synthetic_cfg, "orders.zip")
    assert [t.rel_path for t in tables] == [f"{archive}/2025-01.csv", f"{archive}/2025-02.csv"]
    assert [t.src_file for t in tables] == [3, 4]
    assert [t.file_sha256 for t in tables] == [
        hashlib.sha256(january).hexdigest(),
        hashlib.sha256(february).hexdigest(),
    ]
    assert [_order_ids(t) for t in tables] == [["250101AAA001"], ["250201AAA001"]]


def test_t1_09_zip_with_other_member_refused(synthetic_cfg):
    path = files.write_zip(
        files.raw_folder(synthetic_cfg) / "orders.zip",
        {
            "2025-01.csv": files.csv_bytes(files.rows([files.record()])),
            "notes.txt": b"made-up note",
        },
    )
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert str(refusal.value) == "The archive holds a file that is not accepted: notes.txt."
