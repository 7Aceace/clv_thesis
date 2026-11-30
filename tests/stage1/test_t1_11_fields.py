"""T1.11: Table 3.4 fields resolve or refuse; unmapped columns are never read; money is exact."""

from __future__ import annotations

import pytest
from helpers import files

from clvpipe.core.errors import ParseFailure, RequiredFieldMissing
from clvpipe.stage1 import formats, loaders

PLANTED_EMAIL = "planted.buyer@example.invalid"
UNMAPPED_EMAIL = "Buyer Email"


def _intake(cfg, column_map=None, status_map=None):
    return loaders.intake(cfg, column_map or files.column_map(), status_map or files.status_map())


def _write(cfg, records, *, kind="csv", header=files.HEADER, name="orders"):
    folder = files.raw_folder(cfg)
    data = files.rows(records, header=header)
    if kind == "xlsx":
        return files.write_xlsx(folder / f"{name}.xlsx", data)
    return files.write_csv(folder / f"{name}.csv", data)


@pytest.mark.parametrize("field", files.REQUIRED)
def test_t1_11_missing_required_field_refuses_and_names_it(synthetic_cfg, field):
    _write(synthetic_cfg, [files.record()])
    with pytest.raises(RequiredFieldMissing) as refusal:
        _intake(synthetic_cfg, files.column_map(drop=(field,)))
    assert str(refusal.value) == (
        f"Required field missing: {field}. "
        "Map it in config/column_maps/shopee_order_report.yaml (Table 3.4)."
    )


@pytest.mark.parametrize("where", ["map", "file"])
@pytest.mark.parametrize("field", sorted(files.RECOMMENDED))
def test_t1_11_missing_recommended_field_warns_and_disables_dependent(synthetic_cfg, field, where):
    records = [files.record("250101AAA001"), files.record("250101AAA002", "syn_beta")]
    if where == "map":
        _write(synthetic_cfg, records)
        batch = _intake(synthetic_cfg, files.column_map(drop=(field,)))
    else:
        source = files.FIELDS[field]["source"]
        _write(synthetic_cfg, records, header=[h for h in files.HEADER if h != source])
        batch = _intake(synthetic_cfg)
    report = batch.report
    dependent = files.RECOMMENDED[field]
    assert report.features_disabled == sorted({dependent, files.ALWAYS_DISABLED})
    assert field not in report.present
    assert set(files.REQUIRED) <= set(report.present)
    assert len(report.warnings) == 2
    assert [w for w in report.warnings if field in w and dependent in w]
    assert len(batch.frame) == 2
    assert batch.frame[field].isna().all()


@pytest.mark.parametrize("kind", ["csv", "xlsx"])
def test_t1_11_unmapped_column_never_read(synthetic_cfg, kind):
    header = (*files.HEADER, UNMAPPED_EMAIL)
    line = files.record(**{UNMAPPED_EMAIL: PLANTED_EMAIL})
    path = _write(synthetic_cfg, [line], kind=kind, header=header)
    (table,) = formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert table.columns == (
        files.ORDER_ID,
        files.USERNAME,
        files.CREATED,
        files.STATUS,
        files.QUANTITY,
        files.DEAL_PRICE,
        files.SKU,
        files.RETURNED,
        files.SHOPEE_VOUCHER,
        files.SELLER_VOUCHER,
        files.BUNDLE,
        files.COIN,
        files.CARD,
        files.PROVINCE,
        files.COMPLETED,
    )
    assert all(len(row) == len(table.columns) for row in table.rows)
    held = {str(cell) for row in table.rows for cell in row}
    for planted in (*files.PLANTED_VALUES, PLANTED_EMAIL):
        assert planted not in held
    frame = _intake(synthetic_cfg).frame
    cells = {str(cell) for column in frame.columns for cell in frame[column]}
    for planted in (*files.PLANTED_VALUES, PLANTED_EMAIL):
        assert planted not in cells


THOUSANDS_PRICE = {
    "line_net_value": {
        "derive": "product",
        "sources": [files.DEAL_PRICE, files.QUANTITY],
        "level": "line",
        "thousands": ",",
    }
}
NEGATED_VOUCHER = {
    "seller_voucher_value": {"source": files.SELLER_VOUCHER, "level": "order", "negate": True}
}

MONEY_CASES = [
    # id, file kind, cells by header, column-map changes, field, minor units, rounded cells
    ("text-2.55-times-3", "csv", {files.DEAL_PRICE: "2.55", files.QUANTITY: "3"}, {},
     "line_net_value", 765, 0),
    ("number-2.55-times-3", "xlsx", {files.DEAL_PRICE: 2.55, files.QUANTITY: 3}, {},
     "line_net_value", 765, 0),
    ("thousands-separator", "csv", {files.DEAL_PRICE: "1,234.50"}, THOUSANDS_PRICE,
     "line_net_value", 123450, 0),
    ("currency-sign", "csv", {files.DEAL_PRICE: "₱1,234.50"}, THOUSANDS_PRICE,
     "line_net_value", 123450, 0),
    ("negated-discount", "csv", {files.SELLER_VOUCHER: "-50.00"}, NEGATED_VOUCHER,
     "seller_voucher_value", 5000, 0),
    ("half-even-down", "csv", {files.DEAL_PRICE: "0.125"}, {}, "line_net_value", 12, 1),
    ("half-even-up", "csv", {files.DEAL_PRICE: "0.135"}, {}, "line_net_value", 14, 1),
    ("rounded-once-after-product", "csv", {files.DEAL_PRICE: "0.165", files.QUANTITY: "12"}, {},
     "line_net_value", 198, 0),
    # Through a binary float, 1.015 and 2.675 sit just below the half and round down to 101
    # and 267; read exactly, they round half-even to 102 and 268.
    ("exact-1.015-text", "csv", {files.DEAL_PRICE: "1.015"}, {}, "line_net_value", 102, 1),
    ("exact-1.015-number", "xlsx", {files.DEAL_PRICE: 1.015, files.QUANTITY: 1}, {},
     "line_net_value", 102, 1),
    ("exact-2.675-text", "csv", {files.DEAL_PRICE: "2.675"}, {}, "line_net_value", 268, 1),
    ("exact-2.675-number", "xlsx", {files.DEAL_PRICE: 2.675, files.QUANTITY: 1}, {},
     "line_net_value", 268, 1),
]  # fmt: skip


@pytest.mark.parametrize(
    ("kind", "cells", "changes", "field", "minor", "rounded"),
    [case[1:] for case in MONEY_CASES],
    ids=[case[0] for case in MONEY_CASES],
)
def test_t1_11_money_parsed_exactly_from_cell_text(
    synthetic_cfg, kind, cells, changes, field, minor, rounded
):
    _write(synthetic_cfg, [files.record(**cells)], kind=kind)
    batch = _intake(synthetic_cfg, files.column_map(**changes))
    assert batch.frame[field].tolist() == [minor]
    assert batch.report.money_cells_rounded == rounded


def test_t1_11_parse_failure_lists_rows_not_values(synthetic_cfg):
    bad = "abc-PLANTED-quantity"
    records = [files.record("250101AAA000")] + [
        files.record(f"250101AAA00{n}", quantity=bad) for n in range(1, 7)
    ]
    _write(synthetic_cfg, records)
    with pytest.raises(ParseFailure) as refusal:
        _intake(synthetic_cfg)
    message = str(refusal.value)
    assert message == (
        f"Could not parse quantity in 6 rows of {files.rel(synthetic_cfg, 'orders.csv')} "
        "(first rows: 3, 4, 5, 6, 7). Check the column map options."
    )
    assert bad not in message
    assert "250101AAA00" not in message
