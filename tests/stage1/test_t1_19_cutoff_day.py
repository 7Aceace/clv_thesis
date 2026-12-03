"""T1.19: the cutoff day belongs to the calibration, and the next midnight to the holdout."""

from __future__ import annotations

from datetime import date

import pytest
from helpers.frames import build_orders, key_of, long_orders, opened

CALIB = "SELECT x, t_x FROM customer_calib WHERE split_id = 'reporting' AND customer_key = ?"
ACTUAL = "SELECT y FROM holdout_actual WHERE split_id = 'reporting' AND customer_key = ?"
MAIN_DAYS = "SELECT occasion_date FROM orders WHERE customer_key = ? ORDER BY 1"
SEALED_DAYS = "SELECT occasion_date FROM holdout_orders WHERE customer_key = ? ORDER BY 1"


@pytest.fixture
def files(synthetic_cfg, fake_git):
    build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    with opened(synthetic_cfg) as connections:
        yield connections


def test_t1_19_occasion_at_2330_lands_in_calibration(files) -> None:
    """An order at 23:30 on 2021-12-31, the reporting cutoff, is a calibration purchase.

    Basis: 3.2.5; Stage 1 SPEC 4.10.
    """
    main, sealed = files
    key = key_of("edge")
    weeks = (date(2021, 12, 31) - date(2021, 11, 5)).days / 7

    assert main.execute(CALIB, (key,)).fetchone() == (1, pytest.approx(weeks, abs=1e-12))
    assert sealed.execute(ACTUAL, (key,)).fetchone() == (0,)
    assert main.execute(MAIN_DAYS, (key,)).fetchall() == [("2021-11-05",), ("2021-12-31",)]
    assert sealed.execute(SEALED_DAYS, (key,)).fetchall() == []


def test_t1_19_occasion_at_midnight_next_day_lands_in_holdout(files) -> None:
    """An order at 00:00:00 on 2022-01-01 is a holdout purchase.

    Basis: 3.2.5; Stage 1 SPEC 4.10.
    """
    main, sealed = files
    key = key_of("midnight")

    assert main.execute(CALIB, (key,)).fetchone() == (0, 0.0)
    assert sealed.execute(ACTUAL, (key,)).fetchone() == (1,)
    assert main.execute(MAIN_DAYS, (key,)).fetchall() == [("2021-11-05",)]
    assert sealed.execute(SEALED_DAYS, (key,)).fetchall() == [("2022-01-01",)]
