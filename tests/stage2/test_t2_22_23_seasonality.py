"""T2.22 and T2.23: the monthly expectations of P and the planted-peak check.

T2.22 checks that the months of P split the adversarial holdout exactly, so the monthly
expectations add up to the expectation over the whole holdout that S2.3a and S2.4b forecast.
T2.23 runs the gap on two seeded exports built inside the test (H-28): one with the purchase
rate doubled in November and December, and a stationary one. The calibration statistics come
from the Stage 1 function `rfm_t`, P from the Stage 1 rule `peak_window`, and the fits from
`fit_mle`; under flat priors the MAP point of the run is the maximum-likelihood point (D2.2).
Every value is made up at test time.

Basis: manuscript 3.2.5, 3.2.9; Stage 2 SPEC 4.7, T2.22, T2.23; D2.2, D2.7; T8; H-28.
"""

from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
import pytest
from synthetic import planted_peak

from clvpipe.stage1 import splits
from clvpipe.stage1.features import rfm_t
from clvpipe.stage2 import seasonality
from clvpipe.stage2.forecast import ForecastSplit, forecast_split
from clvpipe.stage2.likelihoods import fit_mle

PARAMS = {
    "pareto_nbd": {"r": 0.8, "alpha": 6.0, "s": 0.7, "beta": 12.0},
    "bg_nbd": {"r": 0.8, "alpha": 6.0, "a": 0.9, "b": 3.1},
    "mbg_nbd": {"r": 0.8, "alpha": 6.0, "a": 0.9, "b": 3.1},
}
CALIB = pd.DataFrame(
    {
        "customer_key": [f"{number:064x}" for number in range(1, 7)],
        "x": [0, 1, 2, 5, 0, 9],
        "t_x": [0.0, 3.0, 20.0, 40.0, 0.0, 70.5],
        "t_cal": [10.0, 30.0, 52.0, 60.0, 80.0, 75.0],
    }
)
# (calibration end, first day of P, last day of P): Nov and Dec, Dec and Jan across a year,
# and Jan and Feb of a leap year.
WINDOWS = [
    (date(2023, 10, 31), date(2023, 11, 1), date(2023, 12, 31)),
    (date(2023, 11, 30), date(2023, 12, 1), date(2024, 1, 31)),
    (date(2023, 12, 31), date(2024, 1, 1), date(2024, 2, 29)),
]
STARTS = {
    "pareto_nbd": [
        {"r": 1.0, "alpha": 8.0, "s": 0.8, "beta": 10.0},
        {"r": 0.5, "alpha": 4.0, "s": 0.5, "beta": 30.0},
    ]
}
REPORTING_CUT, HOLDOUT_END = date(2022, 12, 31), date(2023, 12, 31)
ADVERSARIAL_CUT, P_START = date(2023, 10, 31), date(2023, 11, 1)


# T2.22 (catalogue)


@pytest.mark.parametrize("model", sorted(PARAMS))
@pytest.mark.parametrize(("calib_end", "first", "last"), WINDOWS)
def test_t2_22_monthly_expected_sums_to_the_whole_holdout(
    model: str, calib_end: date, first: date, last: date
) -> None:
    months = seasonality.month_windows(calib_end, first, last)
    monthly = seasonality.expected_by_month(model, PARAMS[model], CALIB, months)
    whole = forecast_split(
        {"model": model, "params": PARAMS[model]},
        ForecastSplit("adversarial", date(2021, 1, 1), calib_end, last, CALIB),
    )["expected_txn"].sum()

    assert len(monthly) == 2
    assert np.all(monthly > 0)
    assert monthly.sum() == pytest.approx(whole, rel=1e-9, abs=1e-12)


@pytest.mark.parametrize(("calib_end", "first", "last"), WINDOWS)
def test_t2_22_month_windows_partition_the_holdout(
    calib_end: date, first: date, last: date
) -> None:
    months = seasonality.month_windows(calib_end, first, last)

    assert months[0].t_start == 0.0
    assert months[0].first_day == first and months[-1].last_day == last
    for before, after in zip(months, months[1:], strict=False):
        assert after.t_start == before.t_end
        assert (after.first_day - before.last_day).days == 1
    assert months[-1].t_end == pytest.approx((last - calib_end).days / 7.0)  # D2.7
    assert [m.month for m in months] == [f"{d:%Y-%m}" for d in (first, last)]


def test_t2_22_months_count_the_occasions_of_their_own_days() -> None:
    months = seasonality.month_windows(date(2023, 10, 31), date(2023, 11, 1), date(2023, 12, 31))
    keys = CALIB["customer_key"]
    occasions = pd.DataFrame(
        {
            "customer_key": [keys[0], keys[0], keys[1], keys[2], "f" * 64, keys[3]],
            "occasion_date": [
                "2023-11-01",  # the first day of P
                "2023-11-30",
                "2023-12-31",  # the last day of P
                "2024-01-01",  # after P
                "2023-11-15",  # not a calibration customer
                "2023-10-31",  # the cutoff day
            ],
        }
    )

    assert seasonality.actual_by_month(occasions, keys, months).tolist() == [2, 1]


# T2.23 (catalogue)


def _origin(occasions: pd.DataFrame, cutoff: date, end: date, split_id: str):
    table = rfm_t(occasions, cutoff, end, minor_unit_exp=2)
    split = ForecastSplit(split_id, planted_peak.FIRST_DAY, cutoff, end, table.drop(columns="y"))
    fit = fit_mle("pareto_nbd", table, STARTS["pareto_nbd"])
    assert fit["converged"]
    return split, table.loc[:, ["customer_key", "y"]], fit["params"]


def _gap(peak: float, seed: int = 23) -> seasonality.GapTable:
    occasions = planted_peak.build(seed, peak=peak)
    reporting, actual, reporting_params = _origin(
        occasions, REPORTING_CUT, HOLDOUT_END, "reporting"
    )
    adversarial, _, adversarial_params = _origin(
        occasions, ADVERSARIAL_CUT, HOLDOUT_END, "adversarial"
    )
    after_cutoff = occasions.loc[occasions["occasion_date"] > pd.Timestamp(REPORTING_CUT)]
    return seasonality.gap_table(
        "pareto_nbd",
        adversarial=adversarial,
        adversarial_params=adversarial_params,
        holdout_start=P_START,
        occasions=after_cutoff,
        reporting=reporting,
        reporting_params=reporting_params,
        reporting_actual=actual,
    )


def test_t2_23_planted_peak_is_detected() -> None:
    occasions = planted_peak.build(23, peak=2.0)
    calib_months = pd.period_range("2021-01", "2022-12", freq="M")
    peak = splits.peak_window(planted_peak.order_header(occasions), list(calib_months))
    assert peak.pair == (11, 12)  # the Stage 1 rule finds the planted peak (D1.8)

    table = _gap(2.0)
    months = [row for row in table.rows if row.split_id == "adversarial"]
    (reporting,) = [row for row in table.rows if row.split_id == "reporting"]

    assert [row.month for row in months] == ["2023-11", "2023-12"]
    assert reporting.month == "all" and reporting.gap is None
    for row in months:
        assert row.ratio > 1.3
        assert row.ratio > reporting.ratio
        assert row.gap == pytest.approx(row.ratio - reporting.ratio)
        assert row.ratio == pytest.approx(row.actual / row.expected)


def test_t2_23_stationary_export_has_no_gap() -> None:
    table = _gap(1.0)

    assert len(table.rows) == 3
    for row in table.rows:
        assert 0.9 <= row.ratio <= 1.1, (row.month, row.ratio)
