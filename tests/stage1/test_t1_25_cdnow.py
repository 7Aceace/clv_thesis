from __future__ import annotations

from pathlib import Path

import pandas as pd
import pytest

from clvpipe.stage1.loaders.cdnow import (
    CALIBRATION_END,
    HOLDOUT_END,
    CdnowLoadError,
    load_cdnow,
)


def _write_sample(path: Path, n_customers: int = 2357) -> None:
    n_repeat = n_customers - 1411
    rows: list[str] = []
    for customer in range(1, n_customers + 1):
        key = f"{customer:06d}"
        rows.append(f"{key} 19970101 1 10.00")
        if customer <= n_repeat:
            rows.append(f"{key} 19970201 1 20.00")
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")


def test_cdnow_published_customer_and_zero_repeat_counts(tmp_path: Path) -> None:
    source = tmp_path / "CDNOW_sample.txt"
    _write_sample(source)

    cohort = load_cdnow(source)

    assert cohort.n_customers == 2357
    assert cohort.n_zero_repeat == 1411
    assert cohort.calibration_end == CALIBRATION_END
    assert cohort.holdout_end == HOLDOUT_END
    assert cohort.customers["x"].sum() == 946
    assert cohort.source_sha256


def test_cdnow_collapses_customer_day_and_keeps_holdout_count(tmp_path: Path) -> None:
    source = tmp_path / "CDNOW_sample.txt"
    source.write_text(
        "000001 19970101 1 10.00\n"
        "000001 19970101 1 12.00\n"
        "000001 19971001 1 25.00\n",
        encoding="utf-8",
    )

    cohort = load_cdnow(source, expected_customers=None)
    customer = cohort.customers.loc[0]
    january = cohort.occasions[
        (cohort.occasions["customer_key"] == "000001")
        & (cohort.occasions["date"] == pd.Timestamp("1997-01-01"))
    ]

    assert len(january) == 1
    assert january.iloc[0]["value_minor"] == 2200
    assert customer["x"] == 0
    assert customer["holdout_count"] == 1
    assert customer["mx_amt"] is not None


def test_cdnow_rejects_wrong_customer_count(tmp_path: Path) -> None:
    source = tmp_path / "CDNOW_sample.txt"
    _write_sample(source, n_customers=10)

    with pytest.raises(CdnowLoadError, match="10 calibration customers; expected 2357"):
        load_cdnow(source)
