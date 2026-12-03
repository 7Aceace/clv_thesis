"""T1.20: the window plan follows Table 3.7, and the peak window P follows its rule."""

from __future__ import annotations

from datetime import date, timedelta
from fractions import Fraction

import pandas as pd
import pytest
from helpers.frames import months_info, order_header
from hypothesis import given, settings
from hypothesis import strategies as st

from clvpipe.stage1.splits import PeakResult, Window, adversarial_plan, peak_window, plan_windows

ATO = ("2020-07", "2026-10")  # coverage 2020-07-01 to 2026-11-20; 76 complete months


def _by_id(windows: tuple[Window, ...]) -> dict[str, Window]:
    return {w.split_id: w for w in windows}


def _peak(pair: tuple[int, int]) -> PeakResult:
    return PeakResult(pair=pair, basis={}, reason=None)


def _n_months(first_day: date, last_day: date) -> int:
    return (last_day.year - first_day.year) * 12 + last_day.month - first_day.month + 1


def test_t1_20_table_3_7_rows() -> None:
    """Every window date of pack Section 2.4 for the Ato, Online Retail II and Pakistan cases.

    `pakistan_observed` is the coverage of the downloaded file, L = 25 (SD-84, proposed in S1.8b).

    Basis: 3.2.5; Table 3.7 (Calibration and Holdout Windows).
    """
    ato = plan_windows(months_info(*ATO), "local")
    assert (ato.tier, ato.rep_cut) == ("long", date(2025, 10, 31))
    assert _by_id(ato.windows) == {
        "selection": Window(
            "selection", date(2020, 7, 1), date(2024, 10, 31), date(2024, 11, 1),
            date(2025, 10, 31), 52, 12,
        ),
        "reporting": Window(
            "reporting", date(2020, 7, 1), date(2025, 10, 31), date(2025, 11, 1),
            date(2026, 10, 31), 64, 12,
        ),
    }  # fmt: skip

    cases = {
        "online_retail_ii": (("2009-12", "2011-11"), "benchmark", 24, date(2010, 11, 30), 12),
        "pakistan": (("2016-03", "2018-08"), "comparison", 30, date(2017, 8, 31), 18),
        "pakistan_partial_aug": (("2016-03", "2018-07"), "comparison", 29, date(2017, 7, 31), 17),
        "pakistan_observed": (("2016-07", "2018-07"), "comparison", 25, date(2017, 7, 31), 13),
    }
    for name, (span, role, n_months, cut, calib_n) in cases.items():
        months = months_info(*span)
        plan = plan_windows(months, role)
        assert (months.L, plan.tier, plan.rep_cut) == (n_months, "short", cut), name
        assert [w.split_id for w in plan.windows] == ["reporting"], name
        reporting = plan.windows[0]
        assert reporting.calib_start == pd.Period(span[0], freq="M").start_time.date(), name
        assert reporting.calib_end == cut, name
        assert reporting.holdout_start == cut + timedelta(days=1), name
        assert reporting.holdout_end == pd.Period(span[1], freq="M").end_time.date(), name
        assert (reporting.calib_months, reporting.holdout_months) == (calib_n, 12), name
    assert plan_windows(months_info("2016-03", "2018-08"), "comparison").windows[0] == Window(
        "reporting", date(2016, 3, 1), date(2017, 8, 31), date(2017, 9, 1),
        date(2018, 8, 31), 18, 12,
    )  # fmt: skip
    assert plan_windows(months_info("2016-07", "2018-07"), "comparison").windows[0] == Window(
        "reporting", date(2016, 7, 1), date(2017, 7, 31), date(2017, 8, 1),
        date(2018, 7, 31), 13, 12,
    )  # fmt: skip

    dec_jan = adversarial_plan(months_info(*ATO), _peak((12, 1)), "local")
    assert dec_jan == Window(
        "adversarial", date(2020, 7, 1), date(2025, 11, 30), date(2025, 12, 1),
        date(2026, 1, 31), 65, 2,
    )  # fmt: skip
    jun_jul = adversarial_plan(months_info(*ATO), _peak((6, 7)), "local")
    assert jun_jul == Window(
        "adversarial", date(2020, 7, 1), date(2026, 5, 31), date(2026, 6, 1),
        date(2026, 7, 31), 71, 2,
    )  # fmt: skip


@settings(deadline=None)
@given(
    n_months=st.integers(min_value=12, max_value=120),
    start=st.dates(min_value=date(2000, 1, 1), max_value=date(2030, 12, 31)),
)
def test_t1_20_plan_invariants_for_any_length(n_months: int, start: date) -> None:
    """Holdouts of 12 months, calibrations of 12 or more, month-end cutoffs, for any L.

    Basis: 3.2.5; Table 3.7 (Calibration and Holdout Windows); Stage 1 SPEC 4.7.
    """
    first = pd.Period(start, freq="M")
    last = first + n_months - 1
    months = months_info(str(first), str(last))
    plan = plan_windows(months, "local")
    windows = _by_id(plan.windows)

    if n_months < 24:
        assert (plan.tier, plan.rep_cut, plan.windows) == ("too_short", None, ())
        return

    assert set(windows) == ({"selection", "reporting"} if n_months >= 36 else {"reporting"})
    for w in plan.windows:
        assert w.calib_start == first.start_time.date()
        assert w.calib_months is not None and w.calib_months >= 12
        assert w.holdout_months == 12
        assert w.holdout_start == w.calib_end + timedelta(days=1)
        assert w.holdout_start is not None and w.holdout_end is not None
        for cutoff in (w.calib_end, w.holdout_end):
            assert (cutoff + timedelta(days=1)).day == 1
        assert _n_months(w.holdout_start, w.holdout_end) == 12
        assert _n_months(w.calib_start, w.calib_end) == w.calib_months

    reporting = windows["reporting"]
    assert plan.rep_cut == reporting.calib_end
    assert reporting.holdout_end == last.end_time.date()
    if "selection" in windows:
        assert windows["selection"].holdout_end == plan.rep_cut


def test_t1_20_dec_jan_winner() -> None:
    """December of one year with January of the next wins when its average is highest.

    Basis: 3.2.5; D1.8; SD-6.
    """
    calib = list(pd.period_range("2021-01", "2022-12", freq="M"))
    counts = {str(p): 1 for p in calib}
    counts.update({"2021-12": 10, "2022-01": 10, "2022-12": 10})
    result = peak_window(order_header(counts), calib)

    assert result.pair == (12, 1)
    assert result.reason is None
    assert result.basis["12-01"] == "20"  # December 2021 with January 2022, the one pair-year
    assert result.basis["01-02"] == "13/2"  # (1 + 1 + 10 + 1) / 2 complete years
    assert result.basis["11-12"] == "11"


def test_t1_20_tie_goes_to_earliest_pair() -> None:
    """An exact tie goes to the pair that starts earliest from January, (Dec, Jan) last.

    Basis: 3.2.5; D1.8; SD-6.
    """
    calib = list(pd.period_range("2021-01", "2022-12", freq="M"))
    counts = {str(p): 0 for p in calib}
    for year in (2021, 2022):
        counts.update({f"{year}-03": 5, f"{year}-04": 5, f"{year}-11": 5, f"{year}-12": 5})
    counts["2022-01"] = 5
    result = peak_window(order_header(counts), calib)

    assert result.basis["03-04"] == result.basis["11-12"] == result.basis["12-01"] == "10"
    assert max(Fraction(v) for v in result.basis.values()) == 10
    assert result.pair == (3, 4)


def test_t1_20_counts_orders_not_occasions() -> None:
    """Three orders by one customer on one day count three times, not once.

    Basis: 3.2.5; D1.8.
    """
    calib = list(pd.period_range("2022-01", "2022-12", freq="M"))
    frame = pd.concat(
        [
            order_header({"2022-03": 3}, customer_key="syn_same_day"),  # 3 orders, 1 occasion
            order_header({"2022-07": 2}),  # 2 orders, 2 occasions
        ],
        ignore_index=True,
    )
    result = peak_window(frame, calib)

    assert result.basis["02-03"] == result.basis["03-04"] == "3"
    assert result.basis["06-07"] == result.basis["07-08"] == "2"
    assert result.pair == (2, 3)  # a count of customer-days would pick (6, 7)


def test_t1_20_no_complete_year_gives_no_peak() -> None:
    """A reporting calibration of December 2009 to November 2010 leaves P undefined.

    Basis: 3.2.5; SD-6.
    """
    calib = list(pd.period_range("2009-12", "2010-11", freq="M"))
    result = peak_window(order_header({str(p): 4 for p in calib}), calib)

    assert result.pair is None
    assert result.reason == "no_complete_calendar_year"


def test_t1_20_adversarial_shortcut_when_p_opens_holdout() -> None:
    """P of (Nov, Dec) opens the Ato reporting holdout, so its calibration is reused.

    Basis: 3.2.5; Table 3.7 (Calibration and Holdout Windows).
    """
    window = adversarial_plan(months_info(*ATO), _peak((11, 12)), "local")

    assert window == Window(
        "adversarial", date(2020, 7, 1), date(2025, 10, 31), date(2025, 11, 1),
        date(2025, 12, 31), 64, 2, calib_ref="reporting",
    )  # fmt: skip


def test_t1_20_adversarial_skipped_when_p_crosses_boundary() -> None:
    """P of (Oct, Nov) has no whole occurrence in the Ato reporting holdout.

    Basis: 3.2.5; SD-96.
    """
    window = adversarial_plan(months_info(*ATO), _peak((10, 11)), "local")

    assert window is not None
    assert window.skipped_reason == "peak_crosses_holdout_boundary"
    assert (window.holdout_start, window.holdout_end, window.holdout_months) == (None,) * 3
    assert (window.calib_start, window.calib_end) == (date(2020, 7, 1), date(2025, 10, 31))


def test_t1_20_adversarial_only_for_long_local_or_synthetic() -> None:
    """Only a long tier with role local or synthetic gets an adversarial window.

    Basis: 3.2.5; SD-82.
    """
    long_months = months_info(*ATO)
    short_months = months_info("2016-03", "2018-08")
    gate_months = months_info("1997-01", "1998-06", tier="gate")
    peak = _peak((6, 7))

    assert adversarial_plan(long_months, peak, "local") is not None
    assert adversarial_plan(long_months, peak, "synthetic") is not None
    for role in ("benchmark", "comparison"):
        assert adversarial_plan(long_months, peak, role) is None, role
    with pytest.raises(ValueError, match="none needs both"):
        adversarial_plan(long_months, peak, "benchmark_cut")  # its tier is none (SD-82)
    assert adversarial_plan(short_months, peak, "local") is None
    assert adversarial_plan(gate_months, peak, "gate") is None
