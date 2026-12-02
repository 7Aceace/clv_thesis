"""T1.22: new holdout customers equal the library's drop; share_x0 sits on the first split."""

from __future__ import annotations

import pandas as pd
import pytest
from helpers.frames import (
    build,
    build_orders,
    gate_batch,
    gate_cfg,
    long_orders,
    months_info,
    opened,
    stage_one,
)

from clvpipe.stage1.splits import StageOneFrames

SHARES = "SELECT split_id, share_x0 FROM split"
NEW = "SELECT split_id, n_new_in_holdout FROM split"


def _library_drop(occasions: pd.DataFrame, calib_end: str, holdout_end: str) -> int:
    from pymc_marketing.clv.utils import rfm_train_test_split

    kept = rfm_train_test_split(
        occasions.assign(value=occasions["value_minor"] / 100),
        customer_id_col="customer_key",
        datetime_col="occasion_date",
        train_period_end=calib_end,
        test_period_end=holdout_end,
        time_unit="D",
        time_scaler=7,
        monetary_value_col="value",
    )
    in_window = occasions[occasions["occasion_date"] <= pd.Timestamp(holdout_end)]
    return in_window["customer_key"].nunique() - len(kept)


def test_t1_22_new_in_holdout_equals_library_drop(synthetic_cfg, fake_git) -> None:
    """Each split's new customers are the customers the library drops without a word.

    Basis: 3.2.5; Stage 1 SPEC 4.8; SD-100.
    """
    build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    frames, _ = stage_one(long_orders(), months_info("2020-01", "2022-12"))
    drops = {
        "selection": _library_drop(frames.occasions, "2020-12-31", "2021-12-31"),
        "reporting": _library_drop(frames.occasions, "2021-12-31", "2022-12-31"),
        "adversarial": _library_drop(frames.occasions, "2022-05-31", "2022-07-31"),
    }
    with opened(synthetic_cfg) as (main, sealed):
        stored, copies = dict(main.execute(NEW)), dict(sealed.execute(NEW))

    assert drops == {"selection": 3, "reporting": 3, "adversarial": 1}
    assert copies == drops
    assert stored == {**drops, "adversarial": None}


def test_t1_22_share_x0_on_selection_for_long(synthetic_cfg, fake_git) -> None:
    """A long dataset stores share_x0 on the selection row only: 1 of 3 customers.

    Basis: 3.2.4; Table 3.6; Stage 1 SPEC 4.9.
    """
    build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    with opened(synthetic_cfg) as (main, _):
        shares = dict(main.execute(SHARES))

    assert shares == {"selection": pytest.approx(1 / 3), "reporting": None, "adversarial": None}


def test_t1_22_share_x0_on_reporting_for_short(synthetic_cfg, fake_git) -> None:
    """A short dataset stores share_x0 on its reporting row: 1 of 5 customers.

    Of loyal, peak, new_2021, edge and midnight, only midnight has one purchase by 2021-12-31.

    Basis: 3.2.4; Table 3.6; Stage 1 SPEC 4.9.
    """
    orders = [order for order in long_orders() if order[1] >= "2020-07"]
    result, _ = build_orders(synthetic_cfg, orders, "2020-07", "2022-12")
    with opened(synthetic_cfg) as (main, _):
        shares = dict(main.execute(SHARES))

    assert result.plan.tier == "short"
    assert shares == {"reporting": pytest.approx(1 / 5)}


def test_t1_22_share_x0_on_gate_for_cdnow(data_dirs, make_cfg, fake_git) -> None:
    """The gate row stores share_x0 of the 39-week calibration, and its holdout is sealed.

    Basis: 3.2.1.3; 3.2.4; Stage 1 SPEC 4.8 and 4.9; SD-97.
    """
    batch = gate_batch(
        [
            ("a", "1997-01-01", 100),
            ("a", "1997-09-30", 100),
            ("b", "1997-02-01", 100),
            ("b", "1997-10-01", 100),
            ("c", "1997-03-01", 100),
            ("d", "1998-06-30", 100),
        ]
    )
    cfg = gate_cfg(make_cfg)
    result, _ = build(cfg, batch.months, StageOneFrames(None, None, batch.occasions), [])
    with opened(cfg) as (main, sealed):
        row = main.execute(
            "SELECT tier, calib_end, holdout_start, n_customers_calib, n_new_in_holdout,"
            " share_x0, sealed_sha256 FROM split"
        ).fetchall()
        counts = {
            name: conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]  # noqa: S608
            for name, conn, table in (
                ("main orders", main, "orders"),
                ("main calib", main, "customer_calib"),
                ("main actual", main, "holdout_actual"),
                ("sealed orders", sealed, "holdout_orders"),
                ("sealed actual", sealed, "holdout_actual"),
                ("sealed full", sealed, "customer_full"),
            )
        }
        total_y = sealed.execute("SELECT sum(y) FROM holdout_actual").fetchone()

    digest = result.sealed_sha256
    assert row == [("gate", "1997-09-30", "1997-10-01", 3, 1, pytest.approx(2 / 3), digest)]
    assert counts == {
        "main orders": 4,
        "main calib": 3,
        "main actual": 0,
        "sealed orders": 2,
        "sealed actual": 3,
        "sealed full": 4,
    }
    assert total_y == (1,)
