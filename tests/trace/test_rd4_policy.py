"""RD-4: the tables that name no customer, such as fits, scores and gate checks.

`policy.make_score_table(name, frame)` returns the `Table` for every dataset, sellers and CDNOW
included, before and after a freeze (SD-116, SD-127). It takes its columns from one fixed list,
`policy.SCORE_COLUMNS`, so nothing about a customer can pass. Every value is made up.
"""

from __future__ import annotations

import pandas as pd
import pytest

from clvpipe.trace import policy

KEY = "a" * 64
COLUMNS = {  # the tables of test_rd4_models.py that name no customer
    "checks": "model method param published estimate difference tolerance tolerance_kind passed",
    "fits": "split_id model converged loglik n_customers status",
    "params": "split_id model param estimate",
    "starts": "split_id model attempt param start loglik success",
    "trigger": "model share_x0 threshold enabled",
    "independence": "split_id n_customers pearson_r ci_low ci_high passed reason",
    "metrics": "predictor mae rmse spearman n_scored n_new_excluded",
    "classification": "predictor threshold hiatus_months tp fp tn fn",
    "candidates": "model fit_id converged mae status",
    "choice": "selected_model selected_fit_id rule",
}
TEXT = {
    "model": "bg_nbd",
    "selected_model": "bg_nbd",
    "predictor": "hiatus",
    "split_id": "selection",
    "method": "map",
    "param": "alpha",
    "tolerance_kind": "relative",
    "status": "excluded: did not converge",
    "reason": "fewer than three repeat buyers",
    "rule": "the lowest MAE",
}


@pytest.mark.parametrize("name", COLUMNS)
def test_rd4_every_score_table_is_allowed(name):
    names = COLUMNS[name].split()
    row = tuple(TEXT.get(column, 1) for column in names)
    found = policy.make_score_table(name, pd.DataFrame([row], columns=names))
    assert (found.name, found.columns, found.rows) == (name, tuple(names), (row,))
    assert found.rows_total == 1


def test_rd4_the_list_holds_no_other_column():
    assert {c for names in COLUMNS.values() for c in names.split()} == policy.SCORE_COLUMNS


@pytest.mark.parametrize(
    "column",
    ["customer_key", "actual", "expected_txn", "p_alive", "clv_amt", "m_x_amt", "username", KEY],
)
def test_rd4_any_other_column_is_refused_and_not_named(column):
    frame = pd.DataFrame({"model": ["bg_nbd"], column: [1]})
    with pytest.raises(ValueError, match="1 column") as found:
        policy.make_score_table("fits", frame)
    assert column not in str(found.value)


@pytest.mark.parametrize("column", ["model", "predictor", "split_id", "method", "param", "mae"])
def test_rd4_text_that_is_not_a_known_label_is_refused(column):
    with pytest.raises(ValueError, match=column) as found:
        policy.make_score_table("fits", pd.DataFrame({column: ["juan_private"]}))
    assert "private" not in str(found.value)


@pytest.mark.parametrize("column", ["status", "reason", "rule"])
def test_rd4_a_sentence_that_holds_a_key_is_refused(column):
    with pytest.raises(ValueError, match=column) as found:
        policy.make_score_table("fits", pd.DataFrame({column: [f"excluded: {KEY}"]}))
    assert KEY not in str(found.value)


def test_rd4_the_rows_keep_their_order_and_a_missing_figure_stays_missing():
    frame = pd.DataFrame({"predictor": ["pareto_nbd", "hiatus"], "threshold": [0.5, None]})
    found = policy.make_score_table("classification", frame)
    assert found.rows == (("pareto_nbd", 0.5), ("hiatus", None))
