"""RD-2: the one table a seller dataset may give (SD-127). Every value is made up."""

from __future__ import annotations

import sqlite3
from contextlib import closing

import pandas as pd
import pytest

from clvpipe.trace import policy

A, B, C = ("a" * 64, "b" * 64, "c" * 64)


@pytest.fixture
def conn():
    with closing(sqlite3.connect(":memory:")) as made:
        yield made


def freeze(conn) -> None:
    conn.execute("CREATE TABLE freeze (model TEXT)")
    conn.execute("INSERT INTO freeze VALUES ('pareto_nbd')")


def test_rd2_a_seller_table_is_sorted_by_the_cut_key(conn):
    frame = pd.DataFrame({"customer_key": [B, C, A], "clv_amt": [9.0, 5.0, 1.0]})
    found = policy.make_local_table("deploy", frame, conn=conn)
    assert found.columns == ("customer_key", "clv_amt")
    assert found.rows == (("a" * 12, 1.0), ("b" * 12, 9.0), ("c" * 12, 5.0))


def test_rd2_equal_cut_keys_do_not_keep_the_order_of_an_amount(conn):
    first, second = "a" * 12 + "0" * 52, "a" * 12 + "1" * 52
    frame = pd.DataFrame({"customer_key": [second, first], "clv_amt": [9.0, 1.0]})
    assert [r[1] for r in policy.make_local_table("deploy", frame, conn=conn).rows] == [1.0, 9.0]


def test_rd2_every_column_of_sd_127_is_allowed(conn):
    freeze(conn)
    names = [
        "customer_key", "split_id", "model", "horizon", "x", "t_x", "t_cal", "m_x_amt", "actual",
        "expected_txn", "p_alive", "expected_spend_amt", "clv_amt", "clv_hdi_low_amt",
        "clv_hdi_high_amt",
    ]  # fmt: skip
    labels = [A, "reporting", "pareto_nbd", "12_months"]
    frame = pd.DataFrame([[*labels, *range(4, len(names))]], columns=names)
    assert policy.make_local_table("all", frame, conn=conn).columns == tuple(names)


@pytest.mark.parametrize(
    "name", ["username", "order_id", "delivery_province", "_src_row", "CLV_AMT", "value_minor"]
)
def test_rd2_any_other_column_is_refused(conn, name):
    frame = pd.DataFrame({"customer_key": [A], name: ["private"]})
    with pytest.raises(ValueError, match="SD-127") as found:
        policy.make_local_table("deploy", frame, conn=conn)
    assert "private" not in str(found.value)


def test_rd2_a_refused_column_is_not_named(conn):
    """A frame with one column per customer has keys or names as its column names."""
    frame = pd.DataFrame({"customer_key": [A], "juan_private": [1], B: [1]})
    with pytest.raises(ValueError, match="2 columns") as found:
        policy.make_local_table("deploy", frame, conn=conn)
    assert "private" not in str(found.value)
    assert B not in str(found.value)


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("customer_key", "juan_private"),
        ("customer_key", None),
        ("split_id", "Order private"),
        ("model", "Order private"),
        ("horizon", "Order private"),
        ("clv_amt", "private"),
    ],
)
def test_rd2_text_that_is_not_a_key_or_a_known_label_is_refused(conn, column, value):
    frame = pd.DataFrame({"customer_key": [A], "clv_amt": [1.0]}).astype(object)
    frame[column] = [value]
    with pytest.raises(ValueError, match=column) as found:
        policy.make_local_table("deploy", frame, conn=conn)
    assert "private" not in str(found.value)


def test_rd2_a_missing_figure_is_shown_as_missing(conn):
    frame = pd.DataFrame({"customer_key": [A, B], "clv_amt": [1.0, None]})
    assert policy.make_local_table("deploy", frame, conn=conn).rows[1] == ("b" * 12, None)


def test_rd2_the_actual_needs_a_freeze(conn):
    frame = pd.DataFrame({"customer_key": [A], "actual": [2], "expected_txn": [1.5]})
    with pytest.raises(ValueError, match="freeze"):
        policy.make_local_table("validate", frame, conn=conn)
    freeze(conn)
    assert policy.make_local_table("validate", frame, conn=conn).rows == (("a" * 12, 2, 1.5),)


def test_rd2_a_seller_table_names_its_customers(conn):
    with pytest.raises(ValueError, match="customer_key"):
        policy.make_local_table("deploy", pd.DataFrame({"clv_amt": [1.0]}), conn=conn)


def test_rd2_every_other_table_of_a_seller_stays_refused():
    rule = policy.Policy("counts_only", "counts")
    frame = pd.DataFrame({"customer_key": [A], "clv_amt": [1.0]})
    with pytest.raises(ValueError, match="counts only"):
        policy.make_table(rule, "deploy", frame, day=None)
