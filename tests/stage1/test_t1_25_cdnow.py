from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
import pytest

from clvpipe.core import hashing, keys
from clvpipe.core.config import DatasetConfig, load_dataset_config
from clvpipe.core.errors import FileContentRefused, ParseFailure
from clvpipe.stage1 import pseudonymize
from clvpipe.stage1.loaders import _MODULES, get_loader
from clvpipe.stage1.loaders.cdnow import CdnowBatch, load

SOURCE = "public/cdnow/raw/CDNOW_sample.txt"


def _source(data_dirs, text: str) -> Path:
    path = data_dirs.data / SOURCE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _cfg(path: Path, *, sha256: str | None = None) -> DatasetConfig:
    digest = sha256 or hashing.sha256_file(path)
    return DatasetConfig.model_validate(
        {
            "dataset_id": "cdnow",
            "role": "gate",
            "loader": "cdnow",
            "source": (
                "CDNOW 1/10th systematic sample, 2,357 of 23,570 customers, Fader and Hardie (2001)"
            ),
            "currency": "USD",
            "minor_unit_exp": 2,
            "timezone": "America/New_York",
            "coverage_basis": "published",
            "files": [{"path": SOURCE, "sha256": digest}],
            "column_map": None,
            "status_map": None,
        }
    )


def test_cdnow_config_and_loader_registration() -> None:
    cfg = load_dataset_config("cdnow")

    assert cfg.source == (
        "CDNOW 1/10th systematic sample, 2,357 of 23,570 customers, Fader and Hardie (2001)"
    )
    assert cfg.files[0].path == SOURCE
    assert _MODULES["cdnow"] == "clvpipe.stage1.loaders.cdnow"
    assert get_loader(cfg) is load


def test_cdnow_builds_hashed_customer_day_occasions(data_dirs) -> None:
    source = _source(
        data_dirs,
        "master-b 000002 19970102 1 5.20\n"
        "master-b 000002 19970101 1 4.00\n"
        "master-a 000001 19970101 1 10.00\n"
        "master-a 000001 19970101 1 12.00\n"
        "master-a 000001 19971001 1 25.00\n",
    )
    cfg = _cfg(source)

    batch = load(cfg)

    assert isinstance(batch, CdnowBatch)
    assert list(batch.occasions.columns) == [
        "occasion_id",
        "customer_key",
        "occasion_date",
        "value_minor",
        "n_orders",
        "n_orders_discounted",
        "platform_voucher_minor",
        "seller_voucher_minor",
        "bundle_discount_minor",
        "coin_cashback_minor",
        "card_discount_minor",
    ]
    assert batch.occasions["occasion_date"].dtype == "datetime64[ns]"
    assert batch.occasions["occasion_date"].tolist() == [
        pd.Timestamp("1997-01-01"),
        pd.Timestamp("1997-01-01"),
        pd.Timestamp("1997-01-02"),
        pd.Timestamp("1997-10-01"),
    ]
    assert batch.occasions["occasion_id"].tolist() == [1, 2, 3, 4]
    assert batch.occasions.loc[:1, "customer_key"].tolist() == sorted(
        batch.occasions.loc[:1, "customer_key"].tolist()
    )
    assert batch.occasions["n_orders_discounted"].tolist() == [0, 0, 0, 0]
    assert (batch.occasions[list(batch.occasions.columns[-5:])] == 0).all().all()

    key = keys.load_key(cfg)
    hashed_sample_id = pseudonymize.hash_usernames(["000001"], key)[0]
    first_purchase = batch.occasions.loc[
        (batch.occasions["customer_key"] == hashed_sample_id)
        & (batch.occasions["occasion_date"] == pd.Timestamp("1997-01-01"))
    ].iloc[0]
    assert first_purchase["value_minor"] == 2200
    assert first_purchase["n_orders"] == 2
    assert all(
        re.fullmatch(r"[0-9a-f]{64}", customer_key)
        for customer_key in batch.occasions["customer_key"]
    )
    assert not hasattr(batch, "customers")
    assert not hasattr(batch, "holdout_counts")


def test_cdnow_months_are_fixed_to_published_gate_coverage(data_dirs) -> None:
    source = _source(data_dirs, "000001 19970101 1 10.00\n")

    months = load(_cfg(source)).months

    assert months.first_complete_month == "1997-01"
    assert months.last_complete_month == "1998-06"
    assert months.n_complete_months == months.L == 18
    assert months.tier == "gate"
    assert months.coverage_basis == "published"
    assert months.coverage_start.isoformat() == "1997-01-01"
    assert months.coverage_end.isoformat() == "1998-06-30"


def test_cdnow_refuses_hash_mismatch_before_parsing(data_dirs) -> None:
    source = _source(data_dirs, "not a valid CDNOW layout\n")

    with pytest.raises(FileContentRefused, match="configured SHA-256"):
        load(_cfg(source, sha256="0" * 64))


@pytest.mark.parametrize(
    ("row", "field"),
    [
        ("000001 not-a-date 1 10.00\n", "date"),
        ("000001 19970101 1 not-an-amount\n", "amount"),
    ],
)
def test_cdnow_reports_unparseable_dates_and_amounts(data_dirs, row: str, field: str) -> None:
    source = _source(data_dirs, row)

    with pytest.raises(ParseFailure, match=field):
        load(_cfg(source))


def test_cdnow_refuses_unrecognized_layout(data_dirs) -> None:
    source = _source(data_dirs, "one two three\n")

    with pytest.raises(FileContentRefused, match="expected 4 or 5"):
        load(_cfg(source))


def test_t1_25_published_sample_customer_count_assertion(data_dirs) -> None:
    source = _source(
        data_dirs,
        "".join(f"{customer:06d} 19970101 1 10.00\n" for customer in range(1, 2358)),
    )

    batch = load(_cfg(source))

    assert batch.occasions["customer_key"].nunique() == 2357
