"""T1.14: no personal column or value reaches a frame, the field report or a log (3.3.1)."""

from __future__ import annotations

import dataclasses
import json
import logging
import re

import pytest
import yaml
from helpers import files

from clvpipe.core import config, keys
from clvpipe.core.errors import ConfigError
from clvpipe.stage1 import loaders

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
