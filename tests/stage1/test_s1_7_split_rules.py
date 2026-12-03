"""S1.7 rule tests: the edges of the window plan and the peak window beyond T1.20."""

from __future__ import annotations

import sqlite3
from dataclasses import replace
from datetime import date

import pandas as pd
import pytest
from helpers.frames import months_info, order_header

from clvpipe.stage1.months import Coverage
from clvpipe.stage1.months import months_info as stage1_months_info
from clvpipe.stage1.splits import PeakResult, Window, adversarial_plan, peak_window, plan_windows

PAIR_KEYS = ["01-02", "02-03", "03-04", "04-05", "05-06", "06-07"]
PAIR_KEYS += ["07-08", "08-09", "09-10", "10-11", "11-12", "12-01"]


def test_basis_keys_match_peak_window_glob() -> None:
    """Every basis key passes the GLOB of `split.peak_window`, and all twelve pairs appear.

    Basis: 3.2.5; Table 3.12 (Tables of the Project Database, `split`); SD-6.
    """
    calib = list(pd.period_range("2021-01", "2023-06", freq="M"))
    result = peak_window(order_header({str(p): 3 for p in calib}), calib)

    assert list(result.basis) == PAIR_KEYS
    with sqlite3.connect(":memory:") as conn:
        for key in result.basis:
            (ok,) = conn.execute("SELECT ? GLOB '[0-1][0-9]-[0-1][0-9]'", (key,)).fetchone()
            assert ok == 1, key


def test_pair_with_no_qualifying_year_left_out() -> None:
    """With one complete year and no January after it, (Dec, Jan) is left out of the basis.

    Basis: 3.2.5; SD-6.
    """
    calib = list(pd.period_range("2021-01", "2021-12", freq="M"))
    result = peak_window(order_header({str(p): 2 for p in calib}), calib)

    assert list(result.basis) == PAIR_KEYS[:-1]
    assert result.pair == (1, 2)


def test_orders_after_the_calibration_do_not_move_p() -> None:
    """Orders dated after the reporting calibration never reach the count.

    Basis: 3.2.5 (P uses the complete calendar years inside the reporting calibration); D1.6.
    """
    calib = list(pd.period_range("2021-01", "2022-12", freq="M"))
    inside = {str(p): 1 for p in calib}
    after = {"2023-07": 500, "2023-08": 500}
    result = peak_window(order_header(inside | after), calib)
    alone = peak_window(order_header(inside), calib)

    assert result == alone
    assert result.pair == (1, 2)


def test_undefined_peak_stores_no_basis() -> None:
    """With no complete calendar year, no pair average is stored, not even (Dec, Jan).

    Basis: 3.2.5; SD-6; SD-98.
    """
    calib = list(pd.period_range("2009-12", "2010-11", freq="M"))
    result = peak_window(order_header({str(p): 4 for p in calib}), calib)

    assert result == PeakResult(pair=None, basis={}, reason="no_complete_calendar_year")


def test_gate_window_is_fixed() -> None:
    """Tier gate gives the one CDNOW window, and its calibration end is the cutoff.

    Basis: 3.2.1.3; Table 3.7 (Calibration and Holdout Windows); SD-97.
    """
    plan = plan_windows(months_info("1997-01", "1998-06", tier="gate"), "gate")

    assert plan.tier == "gate"
    assert plan.rep_cut == date(1997, 9, 30)
    assert plan.windows == (
        Window("gate", date(1997, 1, 1), date(1997, 9, 30), date(1997, 10, 1),
               date(1998, 6, 30), None, None),
    )  # fmt: skip


@pytest.mark.parametrize(
    ("first", "last"),
    [
        ("2020-01", "2020-12"),
        ("1997-02", "1998-06"),
        ("1997-01", "1998-05"),
        ("1997-01", "1998-07"),
        ("1997-02", "1998-07"),
    ],
)
def test_gate_months_must_be_the_cdnow_window(first: str, last: str) -> None:
    """The fixed gate window needs the months January 1997 to June 1998, and no others.

    Basis: 3.2.1.3; Table 3.7 (Calibration and Holdout Windows); SD-97.
    """
    with pytest.raises(ValueError, match="1997-01 to 1998-06"):
        plan_windows(months_info(first, last, tier="gate"), "gate")


def test_too_short_and_none_have_no_windows() -> None:
    """A too-short dataset and a dataset of tier none get no split and no cutoff.

    Basis: 3.2.5; Stage 1 SPEC 4.8; SD-82.
    """
    too_short = plan_windows(months_info("2024-01", "2025-11"), "local")
    no_split = plan_windows(months_info("2010-12", "2011-11", tier="none"), "benchmark_cut")

    assert (too_short.tier, too_short.rep_cut, too_short.windows) == ("too_short", None, ())
    assert (no_split.tier, no_split.rep_cut, no_split.windows) == ("none", None, ())


def test_long_tier_without_peak_is_refused() -> None:
    """A long tier always has P, so an undefined P there is a broken contract.

    Basis: 3.2.5; Stage 1 SPEC 4.8 (P rule, step 5).
    """
    undefined = PeakResult(pair=None, basis={}, reason="no_complete_calendar_year")
    with pytest.raises(ValueError, match="long tier"):
        adversarial_plan(months_info("2020-07", "2026-10"), undefined, "local")


def test_months_info_must_match_its_tier_and_role() -> None:
    """A tier that disagrees with L, or a gate tier without the gate role, is refused.

    Basis: Stage 1 SPEC 4.7; 3.2.1.3.
    """
    with pytest.raises(ValueError, match="tier"):
        plan_windows(months_info("2023-01", "2025-06", tier="long"), "local")  # L = 30
    with pytest.raises(ValueError, match="tier"):
        plan_windows(months_info("2020-07", "2026-10", tier="short"), "local")  # L = 76
    with pytest.raises(ValueError, match="gate"):
        plan_windows(months_info("1997-01", "1998-06", tier="gate"), "benchmark")
    with pytest.raises(ValueError, match="gate"):
        plan_windows(months_info("2020-07", "2026-10"), "gate")


def test_months_info_span_must_match_l() -> None:
    """A span that does not hold L months, or that has one end only, is refused.

    Basis: 3.2.5; H-11; SD-75.
    """
    months = months_info("2020-07", "2026-10")
    with pytest.raises(ValueError, match="spans 76 months but L is 75"):
        plan_windows(replace(months, n_complete_months=75), "local")
    for field in ("first_complete_month", "last_complete_month"):
        with pytest.raises(ValueError, match="only one of"):
            plan_windows(replace(months, **{field: None}), "local")


def test_no_complete_month_has_no_windows() -> None:
    """A dataset with no complete month is too short and gets no window.

    Basis: 3.2.5; SD-75.
    """
    coverage = Coverage(date(2024, 1, 5), date(2024, 2, 10), "observed")
    months = stage1_months_info(coverage, "Asia/Manila")
    plan = plan_windows(months, "comparison")

    assert (months.first_complete_month, months.L) == (None, 0)
    assert (plan.tier, plan.rep_cut, plan.windows) == ("too_short", None, ())


def test_tier_none_belongs_to_the_benchmark_cut_alone() -> None:
    """Tier none with another role, or a benchmark cut with another tier, is refused.

    Basis: SD-82.
    """
    with pytest.raises(ValueError, match="none needs both"):
        plan_windows(months_info("2020-07", "2026-10", tier="none"), "local")
    with pytest.raises(ValueError, match="none needs both"):
        plan_windows(months_info("2020-07", "2026-10"), "benchmark_cut")
