"""RD-5: the two tables of figures that `make_score_table` does not allow.

`policy.make_gap_table` returns the actual and expected occasions of each peak month, and
`policy.make_total_table` the totals and means of the deployment forecast. Neither can hold a
customer. Every value is made up.
"""

from __future__ import annotations

import pandas as pd
import pytest

from clvpipe.trace import policy

KEY = "a" * 64
GAP = {
    "split_id": "adversarial",
    "month": "2024-11",
    "actual": 46,
    "expected": 16.43,
    "ratio": 2.8,
    "gap": 1.5,
}
TOTAL = {
    "horizon": "12_months",
    "n_customers": 258,
    "expected_txn_total": 302.1,
    "n_with_spend": 0,
    "expected_spend_mean": "not available",
    "n_with_clv": 0,
    "clv_total": "not available",
    "clv_mean": "not available",
    "expected_txn_mean": 1.17,
    "p_alive_mean": 0.6,
    "horizon_weeks": 52.18,
}


def gap(**changes):
    return policy.make_gap_table(pd.DataFrame([GAP | changes], dtype=object))


def totals(**changes):
    return policy.make_total_table("totals", pd.DataFrame([TOTAL | changes], dtype=object))


def test_rd5_the_gap_table_holds_the_months_and_the_whole_holdout():
    assert (gap().name, gap().columns, gap().rows) == ("gap", tuple(GAP), (tuple(GAP.values()),))
    whole = gap(split_id="reporting", month="all", gap=None)
    assert whole.rows[0][-1] is None


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("customer_key", KEY),
        ("juan_private", 1),
        ("split_id", "full"),
        ("month", "2024-13"),
        ("month", "juan_private"),
        ("actual", "juan_private"),
        ("actual", 1.5),
        ("expected", None),
        ("ratio", KEY),
        ("gap", "not available"),
    ],
)
def test_rd5_gap_table_refuses_another_column_or_value(column, value):
    with pytest.raises(ValueError) as found:
        gap(**{column: value})
    assert "private" not in str(found.value) and KEY not in str(found.value)


def test_rd5_the_total_table_holds_figures_and_not_available():
    found = totals()
    assert (found.name, found.columns, found.rows) == (
        "totals",
        tuple(TOTAL),
        (tuple(TOTAL.values()),),
    )
    assert totals(clv_total=275466.19, clv_mean=None).rows[0][6:8] == (275466.19, None)


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("customer_key", KEY),
        ("juan_private", 1),
        ("horizon", "holdout"),
        ("horizon", "juan_private"),
        ("n_customers", "not available"),
        ("expected_txn_total", None),
        ("clv_total", "juan_private"),
        ("clv_mean", KEY),
    ],
)
def test_rd5_total_table_refuses_another_column_or_value(column, value):
    with pytest.raises(ValueError) as found:
        totals(**{column: value})
    assert "private" not in str(found.value) and KEY not in str(found.value)
