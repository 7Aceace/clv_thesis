"""T1.14: unmapped personal columns and their cells never reach a frame, the field report or a
log. A column map that names a personal field, reads the province from an address column, or
reads a personal column under any field other than the username is refused, a column of a
person's name or of a buyer's free text included. File names, sheet names, archive members and
status labels reach the report and refusals as given, with emails and Philippine mobile numbers
in them masked, and the account folder of a home path is masked in every message.

Basis: 3.3.1; Section 4.5; SD-33; SD-63; SD-67; SD-68.
"""

from __future__ import annotations

import dataclasses
import json
import logging
import re

import pytest
import yaml
from helpers import files

from clvpipe.core import config, keys
from clvpipe.core.errors import ConfigError, FileContentRefused, PathRefused, UnmappedStatus
from clvpipe.stage1 import formats, loaders
from clvpipe.stage1.commands import report_text

PERSONAL_TOKENS = {
    "name",
    "username",
    "user",
    "buyer",
    "receiver",
    "recipient",
    "phone",
    "mobile",
    "email",
    "mail",
    "address",
    "contact",
}
USERNAMES = ["syn_alpha", "SYN_ALPHA", "syn_beta "]
PLANTED_EMAIL = "planted.buyer@example.com"


def _batch(cfg) -> loaders.CanonicalBatch:
    records = [files.record(f"250101AAA{n:03d}", name) for n, name in enumerate(USERNAMES)]
    files.write_xlsx(files.raw_folder(cfg) / "orders.xlsx", files.rows(records))
    return loaders.intake(cfg, files.column_map(), files.status_map())


def _report_text(batch: loaders.CanonicalBatch) -> str:
    return json.dumps(dataclasses.asdict(batch.report), sort_keys=True)


def test_t1_14_no_frame_column_matches_personal_patterns(synthetic_cfg):
    frame = _batch(synthetic_cfg).frame
    assert "username" not in frame.columns
    for column in frame.columns:
        tokens = set(re.split(r"[_\s]+", column.strip("_").lower()))
        assert not tokens & PERSONAL_TOKENS, column


def test_t1_14_planted_phone_and_address_values_never_appear(synthetic_cfg):
    batch = _batch(synthetic_cfg)
    cells = [str(cell) for column in batch.frame.columns for cell in batch.frame[column]]
    report = _report_text(batch)
    for planted in (*files.PLANTED_VALUES, *(name.strip() for name in USERNAMES)):
        assert not [cell for cell in cells if planted in cell], planted
        assert planted not in report, planted
    assert "syn_" not in report
    assert not [cell for cell in cells if "syn_" in cell]


def test_t1_14_logs_hold_no_username_or_key(synthetic_cfg, caplog):
    caplog.set_level(logging.DEBUG)
    batch = _batch(synthetic_cfg)
    key = keys.load_key(synthetic_cfg)
    logged = caplog.text + "\n".join(record.getMessage() for record in caplog.records)
    forbidden = [
        key.hex(),
        *files.PLANTED_VALUES,
        *(name.strip() for name in USERNAMES),
        *(value for value in batch.frame["customer_key"] if value is not None),
    ]
    for value in forbidden:
        assert value not in logged
    assert "syn_" not in logged


def test_t1_14_logs_name_no_source_file(synthetic_cfg, caplog):
    caplog.set_level(logging.DEBUG)
    rows = files.rows([files.record()])
    path = files.raw_folder(synthetic_cfg) / "orders_planted_name.xlsx"
    files.write_xlsx(path, sheets={"PlantedSheet": rows})
    loaders.intake(synthetic_cfg, files.column_map(), files.status_map())
    logged = caplog.text + "\n".join(record.getMessage() for record in caplog.records)
    assert "read 1 rows from file 0" in logged
    for planted in ("orders_planted_name", "PlantedSheet"):
        assert planted not in logged, planted


def test_t1_14_report_text_masks_email_and_phone_in_file_and_sheet_names(synthetic_cfg):
    rows = files.rows([files.record()])
    path = files.raw_folder(synthetic_cfg) / f"{PLANTED_EMAIL}_orders.xlsx"
    files.write_xlsx(path, sheets={files.PLANTED_PHONE: rows})
    batch = loaders.intake(synthetic_cfg, files.column_map(), files.status_map())
    text = report_text(synthetic_cfg.dataset_id, batch.report)
    assert "[email]_orders.xlsx (sheet [phone]): 1 rows" in text
    for planted in (PLANTED_EMAIL, files.PLANTED_PHONE):
        assert planted not in text, planted


def _no_header(cfg) -> None:
    path = files.write_xlsx(
        files.raw_folder(cfg) / f"{PLANTED_EMAIL}_orders.xlsx", [["Order Note"], ["made-up"]]
    )
    formats.read_export(path, 0, cfg, files.column_map())


def _archive_member(cfg) -> None:
    members = {
        "2025-01.csv": files.csv_bytes(files.rows([files.record()])),
        f"notes_{files.PLANTED_PHONE}.txt": b"made-up note",
    }
    path = files.write_zip(files.raw_folder(cfg) / "orders.zip", members)
    formats.read_export(path, 0, cfg, files.column_map())


def _unmapped_status(cfg) -> None:
    rows = files.rows([files.record(status=PLANTED_EMAIL)])
    files.write_csv(files.raw_folder(cfg) / "orders.csv", rows)
    loaders.intake(cfg, files.column_map(), files.status_map())


@pytest.mark.parametrize(
    ("refuse", "error", "expected"),
    [
        (_no_header, FileContentRefused, "No header row with every required field was found in"
         " the first 20 rows of {rel}, sheet Orders."),
        (_archive_member, FileContentRefused, "The archive holds a file that is not accepted:"
         " notes_[phone].txt."),
        (_unmapped_status, UnmappedStatus, "Unmapped order status values: [email] (1). Add each"
         " to config/status_maps/shopee.yaml as completed or removed (D1.2)."),
    ],
    ids=["no-header", "archive-member", "unmapped-status"],
)  # fmt: skip
def test_t1_14_refusal_messages_mask_email_and_phone(synthetic_cfg, refuse, error, expected):
    with pytest.raises(error) as refusal:
        refuse(synthetic_cfg)
    shown = expected.format(rel=files.rel(synthetic_cfg, "[email]_orders.xlsx"))
    assert str(refusal.value) == shown
    assert refusal.value.message == shown


@pytest.mark.parametrize(
    ("fields", "reason"),
    [
        ({"buyer_phone": {"source": files.PHONE}}, "fields.buyer_phone: is not a canonical field"
         " of Section 4.3"),
        ({"receiver_name": {"source": files.RECEIVER}}, "fields.receiver_name: is not a canonical"
         " field of Section 4.3"),
        ({"delivery_province": {"source": files.ADDRESS}}, "fields.delivery_province.source:"
         " names an address column; map a province-level column (D1.10)"),
    ],
    ids=["phone", "receiver-name", "address-as-province"],
)  # fmt: skip
def test_t1_14_column_map_with_personal_field_refused(tmp_path, fields, reason):
    config_dir = tmp_path / "config"
    (config_dir / "column_maps").mkdir(parents=True)
    spec = {name: dict(value) for name, value in files.FIELDS.items()}
    spec.update(fields)
    (config_dir / "column_maps" / "personal_map.yaml").write_text(
        yaml.safe_dump({"fields": spec}, sort_keys=False), encoding="utf-8"
    )
    with pytest.raises(ConfigError) as refusal:
        config.load_column_map("personal_map", config_dir)
    assert str(refusal.value) == (
        f"Invalid configuration in config/column_maps/personal_map.yaml: {reason}"
    )


@pytest.mark.parametrize(
    ("fields", "option"),
    [
        ({"order_status": {"source": files.RECEIVER}}, "order_status.source"),
        ({"sku_id": {"source": files.PHONE}}, "sku_id.source"),
        ({"line_net_value": {"derive": "product", "sources": [files.DEAL_PRICE, files.ADDRESS],
                             "level": "line"}}, "line_net_value.sources"),
        ({"username": {"source": "Customer ID"}, "order_id": {"source": "Customer ID"}},
         "order_id.source"),
        ({"order_status": {"source": "Customer Name"}}, "order_status.source"),
        ({"order_status": {"source": "Buyer Name"}}, "order_status.source"),
        ({"sku_id": {"source": "Name"}}, "sku_id.source"),
        ({"sku_id": {"source": "Full_Name"}}, "sku_id.source"),
        ({"order_status": {"source": "Surname"}}, "order_status.source"),
        ({"sku_id": {"source": "Remark from buyer"}}, "sku_id.source"),
        ({"order_status": {"source": "Note"}}, "order_status.source"),
    ],
    ids=["status-from-receiver", "sku-from-phone", "value-from-address", "order-id-from-username",
         "status-from-customer-name", "status-from-buyer-name", "sku-from-bare-name",
         "sku-from-full-name", "status-from-surname", "sku-from-buyer-remark", "status-from-note"],
)  # fmt: skip
def test_t1_14_column_map_reading_a_personal_column_refused(tmp_path, fields, option):
    config_dir = tmp_path / "config"
    (config_dir / "column_maps").mkdir(parents=True)
    spec = {name: dict(value) for name, value in files.FIELDS.items()}
    spec.update(fields)
    (config_dir / "column_maps" / "personal_map.yaml").write_text(
        yaml.safe_dump({"fields": spec}, sort_keys=False), encoding="utf-8"
    )
    with pytest.raises(ConfigError) as refusal:
        config.load_column_map("personal_map", config_dir)
    assert str(refusal.value) == (
        "Invalid configuration in config/column_maps/personal_map.yaml:"
        f" fields.{option}: names a personal column; only username may read it (SD-67)"
    )


@pytest.mark.parametrize(
    ("field", "header"),
    [
        ("sku_id", "Product Name"),
        ("sku_id", "Variation Name"),
        ("product_category", "category_name_1"),
        ("platform_voucher_value", "Buyer Paid Shipping Fee"),
    ],
    ids=["product-name", "variation-name", "category-name", "buyer-paid-shipping"],
)
def test_t1_14_column_map_reading_a_product_name_loads(tmp_path, field, header):
    config_dir = tmp_path / "config"
    (config_dir / "column_maps").mkdir(parents=True)
    spec = {name: dict(value) for name, value in files.FIELDS.items()}
    spec[field] = {"source": header, **({"level": "order"} if "value" in field else {})}
    (config_dir / "column_maps" / "product_map.yaml").write_text(
        yaml.safe_dump({"fields": spec}, sort_keys=False), encoding="utf-8"
    )
    assert config.load_column_map("product_map", config_dir).fields[field].source == header


@pytest.mark.parametrize(
    ("path", "shown"),
    [
        ("/home/planted.member/clv-thesis/data", "/home/[user]/clv-thesis/data"),
        ("/Users/plantedmember/clv-thesis/data", "/Users/[user]/clv-thesis/data"),
        ("/mnt/c/Users/Planted Member/clv-thesis", "/mnt/c/Users/[user]/clv-thesis"),
        ("C:\\Users\\Planted Member\\clv-thesis", "C:\\Users\\[user]\\clv-thesis"),
    ],
    ids=["linux-home", "macos-home", "wsl-windows-home", "windows-home"],
)
def test_t1_14_path_refusal_masks_the_account_folder(path, shown):
    refusal = PathRefused(path)
    assert refusal.message == f"Data paths must be outside the repository: {shown}"
    assert "lanted" not in str(refusal)
