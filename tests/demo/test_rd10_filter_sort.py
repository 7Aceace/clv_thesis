"""RD-10, panel comment PC-10: the filter and sort control of the customer tables (UI-24).

One module fixture builds the synthetic export, runs Stage 1 in a temporary data folder and
writes every Stage 1 trace step with `clvpipe.trace.commands.run_step`. A made-up trace file of
`trace deploy` is put beside them by the tests that need one, and a seller (role `local`) is
played by the synthetic run's extract with its role set to `local`. Every value is synthetic or
made up by the test; no seller data is read.

Basis: UI-24; PC-10; SD-127 points 2 and 8 (Stage 1 DECISIONS.md, Section 25.9).
"""

from __future__ import annotations

import json
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
import streamlit as st
from helpers.traces import (
    copy_run,
    finished_run,
    folders,
    local_server,
    read_trace,
    screen_text,
    table_text,
    write_trace,
)
from streamlit.testing.v1 import AppTest

from clvpipe.demo import app, local, source, tablecontrol, tracepage
from clvpipe.trace.model import Table, Trace, Withheld
from clvpipe.trace.raw import RAW
from clvpipe.trace.results import FORECAST, FORECAST_COLUMNS

APP = str(Path(source.__file__).with_name("app.py"))
TIMEOUT = 300
TRACE_STEP = 7  # the page number of the Data trace page in `app._page`
SELLER_STEP = 3  # the page number of the Seller results page
REPOSITORY = Path(__file__).resolve().parents[2]
CUSTOMER_COLUMN = app.heading(app.CUSTOMER_HEADINGS["customer"])
# Made-up rows of `trace deploy`: two customers share a spend, two have no spend and no CLV, and
# one has a spend but no CLV. The keys are 12 characters, as the trace writes them.
DEPLOY_ROWS = (
    ("0a1b2c3d4e5f", "12_months", 2.5, 0.91, 150.0, 375.25),
    ("1b2c3d4e5f60", "12_months", 0.4, 0.33, None, None),
    ("2c3d4e5f6071", "12_months", 3.1, 0.88, 80.5, 249.55),
    ("3d4e5f607182", "12_months", 1.2, 0.75, 150.0, 180.0),
    ("4e5f60718293", "12_months", 0.0, 0.12, None, None),
    ("5f60718293a4", "12_months", 4.0, 0.97, 20.0, 80.0),
    ("60718293a4b5", "12_months", 1.9, 0.64, 95.25, None),
)
# Made-up rows of a seller table, in hash order, as `policy.make_local_table` writes them.
SELLER_ROWS = (
    ("05aa11bb22cc", "reporting", 0, 0.0),
    ("1f00ee99dd88", "reporting", 3, 412.5),
    ("2e77cc66bb55", "reporting", 1, 99.0),
    ("9d44aa33ff22", "reporting", 2, 1250.75),
)
SELLER_COLUMNS = ("customer_key", "split_id", "x", "m_x_amt")
SELLER_DECISION_NAMES = ("UI-24", "Stage 1 DECISIONS.md Section 25.9")


# ---------------------------------------------------------------------------------------------
# Fixtures and helpers


@pytest.fixture(scope="module")
def run(tmp_path_factory) -> SimpleNamespace:
    return finished_run(tmp_path_factory.mktemp("rd_10") / "run", 7)


@pytest.fixture
def own(run, tmp_path) -> SimpleNamespace:
    """A copy of the run that the test may change, with paths the viewer has never seen."""
    return copy_run(run, tmp_path)


@pytest.fixture(scope="module")
def seller(run, tmp_path_factory) -> SimpleNamespace:
    """A demo folder whose one extract is the synthetic run's, with its role set to `local`."""
    base = tmp_path_factory.mktemp("rd_10_seller")
    demo = base / "demo"
    demo.mkdir()
    with folders(run):
        written = local.write_extract("synthetic", demo)
    extract = json.loads(written.read_text(encoding="utf-8"))
    extract["role"] = "local"
    written.write_text(json.dumps(extract, sort_keys=True, indent=1), encoding="utf-8")
    return SimpleNamespace(demo=demo, secrets=base / "secrets", extract=extract)


def _view_key(run: SimpleNamespace, step: str, table: str) -> str:
    """The key of the control of one table of the Data trace page (`tracepage._table`)."""
    return f"t_page_{step}_{table}_{run.run_id}_view"


def _seller_view_key(seller: SimpleNamespace, split: str = "reporting") -> str:
    """The key of the control of the customer table of the Seller results page."""
    extract = seller.extract
    return f"cust_view_{extract['dataset_id']}_{extract['run_id']}_{split}"


def _rfmt_customers(run: SimpleNamespace) -> Table:
    trace = read_trace(run.folder / "rfmt.json")
    return next(t for t in trace.tables if t.name == "customers")


def _deploy_trace(
    run: SimpleNamespace,
    rows: tuple[tuple, ...] = DEPLOY_ROWS,
    *,
    rows_total: int | None = None,
    withheld: Withheld | None = None,
) -> Trace:
    """A made-up trace file of `trace deploy` for the run, with one forecast table."""
    total = len(rows) if rows_total is None else rows_total
    table = Table(FORECAST, tuple(FORECAST_COLUMNS), total, tuple(rows))
    return replace(
        read_trace(run.folder / "rfmt.json"),
        step="deploy",
        title="Made up by the test: unvalidated deployment forecast",
        functions=(),
        command="python -m clvpipe trace deploy --dataset synthetic",
        previous_step="seasonality",
        next_step=None,
        counts=(),
        tables=(table,),
        withheld=withheld,
        notes=("Made up by the test.",),
    )


def _shown(at: AppTest, columns: tuple[str, ...]) -> list[list[str]]:
    """The cells of the one table on the page with these columns, as text."""
    frames = [t.value for t in at.table if list(t.value.columns) == list(columns)]
    assert len(frames) == 1, f"{len(frames)} tables with the columns {columns}"
    return frames[0].astype(str).values.tolist()


def _seller_shown(at: AppTest) -> list[list[str]]:
    frames = [t.value for t in at.table if CUSTOMER_COLUMN in t.value.columns]
    assert len(frames) == 1
    return frames[0].astype(str).values.tolist()


def _spy_loads(patch: pytest.MonkeyPatch, loads: list[Path]) -> None:
    """Record each call of `tracepage.load_trace` by the path it reads, then make the call."""
    real = tracepage.load_trace

    def counted(path, cfg, run_id):
        loads.append(Path(path).resolve())
        return real(path, cfg, run_id)

    patch.setattr(tracepage, "load_trace", counted)


def _spy_draws(patch: pytest.MonkeyPatch, draws: list[str]) -> None:
    """Record each draw of the Data trace page, then draw it."""
    real = tracepage.data_trace_page

    def counted(cfg):
        draws.append(cfg.dataset_id)
        return real(cfg)

    patch.setattr(tracepage, "data_trace_page", counted)


@contextmanager
def _trace_page(
    run: SimpleNamespace, opened: str | None = None
) -> Iterator[tuple[AppTest, pytest.MonkeyPatch]]:
    """The Data trace page of `run`, with the file `opened` opened from the index if given."""
    with folders(run) as patch, local_server():
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.run()
        if opened is not None:
            at.button(key=f"trace_file_{opened}").click().run()
        yield at, patch


@contextmanager
def _seller_page(seller: SimpleNamespace) -> Iterator[tuple[AppTest, pytest.MonkeyPatch]]:
    """The Seller results page of the made-up role-local extract."""
    with pytest.MonkeyPatch.context() as patch, local_server():
        patch.setenv("CLV_DATA_DIR", str(seller.demo))
        patch.setenv("CLV_SECRETS_DIR", str(seller.secrets))
        patch.delenv("CLV_CUSTODIAN", raising=False)
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = SELLER_STEP
        at.run()
        yield at, patch


def _seller_table_script(rows: tuple[tuple, ...]) -> None:
    """Draw one made-up seller table with the function that draws every trace table."""
    from clvpipe.demo import tracepage as page
    from clvpipe.trace.model import Table as TraceTable

    table = TraceTable("customers", ("customer_key", "split_id", "x", "m_x_amt"), len(rows), rows)
    page._table(table, "seller_customers", "made_up_run", role="local")


def _control_keys(at: AppTest) -> list[str]:
    """The keys of every widget of a filter and sort control on the page."""
    found = []
    for kind in ("selectbox", "radio", "text_input", "number_input"):
        for widget in at.get(kind):
            if "_view_" in str(widget.key):
                found.append(str(widget.key))
    return found


def _pandas_rows(columns: tuple[str, ...], rows: tuple[tuple, ...]) -> pd.DataFrame:
    return pd.DataFrame(list(rows), columns=list(columns))


# ---------------------------------------------------------------------------------------------
# Filter


def _x_from_2(frame: pd.DataFrame) -> pd.Series:
    return frame["x"] >= 2


def _spend_from_10_to_60(frame: pd.DataFrame) -> pd.Series:
    return frame["m_x_amt"].between(10, 60)


def _key_holds_a(frame: pd.DataFrame) -> pd.Series:
    return frame["customer_key"].str.contains("a", case=False, regex=False)


def _reporting_with_x_to_1(frame: pd.DataFrame) -> pd.Series:
    in_reporting = frame["split_id"].str.contains("rep", regex=False)
    return in_reporting & (frame["x"] <= 1)


# Each filter of the control, with the pandas filter of the file that must keep the same rows.
FILTERS: dict[str, tuple[tuple, Callable[[pd.DataFrame], pd.Series]]] = {
    "x from 2": ((tablecontrol.ColumnFilter("x", low=2),), _x_from_2),
    "m_x_amt from 10 to 60": (
        (tablecontrol.ColumnFilter("m_x_amt", low=10, high=60),),
        _spend_from_10_to_60,
    ),
    "customer_key contains A, case ignored": (
        (tablecontrol.ColumnFilter("customer_key", contains="A"),),
        _key_holds_a,
    ),
    "split_id contains rep and x to 1": (
        (
            tablecontrol.ColumnFilter("split_id", contains="rep"),
            tablecontrol.ColumnFilter("x", high=1),
        ),
        _reporting_with_x_to_1,
    ),
}


@pytest.mark.parametrize("name", list(FILTERS))
def test_rd10_the_filtered_rows_equal_a_pandas_filter_of_the_file(run, name) -> None:
    filters, mask = FILTERS[name]
    table = _rfmt_customers(run)
    frame = _pandas_rows(table.columns, table.rows)
    expected = [table.rows[place] for place in frame.index[mask(frame)]]
    assert expected, "the filter keeps at least one row of the file"
    assert len(expected) < len(table.rows), "the filter leaves at least one row out"
    assert tablecontrol.filtered_rows(table.columns, table.rows, filters) == expected


def test_rd10_the_page_shows_the_rows_a_pandas_filter_keeps(own) -> None:
    table = _rfmt_customers(own)
    frame = _pandas_rows(table.columns, table.rows)
    kept = frame["split_id"].str.contains("rep", regex=False) & (frame["x"] >= 2)
    expected = [table.rows[place] for place in frame.index[kept]]
    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, _patch):
        at.text_input(key=f"{key}_contains_1").input("rep").run()
        at.number_input(key=f"{key}_from_2").set_value(2).run()
        assert not at.exception
        assert _shown(at, table.columns) == table_text(expected[: tracepage.TRACE_PAGE_ROWS])
        assert f"Showing {len(expected):,} of {len(table.rows):,} rows." in screen_text(at)


def test_rd10_a_text_filter_ignores_case_and_a_missing_cell_matches_no_filter() -> None:
    columns = ("name", "amount")
    rows = (("Alpha", 1.0), ("beta", None), (None, 3.0), ("ALPHABET", 4.0))
    by_name = (tablecontrol.ColumnFilter("name", contains="alpha"),)
    assert tablecontrol.filtered_rows(columns, rows, by_name) == [rows[0], rows[3]]
    by_amount = (tablecontrol.ColumnFilter("amount", low=0),)
    assert tablecontrol.filtered_rows(columns, rows, by_amount) == [rows[0], rows[2], rows[3]]
    no_filter = (tablecontrol.ColumnFilter("name"),)
    assert tablecontrol.filtered_rows(columns, rows, no_filter) == list(rows)


# ---------------------------------------------------------------------------------------------
# Sort


@pytest.mark.parametrize("column", ["expected_spend_amt", "clv_amt"])
@pytest.mark.parametrize("descending", [False, True], ids=["up", "down"])
def test_rd10_a_made_up_deploy_file_sorts_by_spend_and_by_clv(
    own, tmp_path, column, descending
) -> None:
    path = tmp_path / "deploy.json"
    write_trace(path, _deploy_trace(own))
    table = read_trace(path).tables[0]
    frame = _pandas_rows(table.columns, table.rows)
    order = frame.sort_values(column, ascending=not descending, kind="stable", na_position="last")
    expected = [table.rows[place] for place in order.index]
    shown = tablecontrol.sorted_rows(table.columns, table.rows, column, descending=descending)
    assert shown == expected
    view = tablecontrol.TableView(sort_column=column, descending=descending)
    assert tablecontrol.viewed_rows(table.columns, table.rows, view) == expected


def test_rd10_the_page_sorts_a_made_up_deploy_file_by_clv(own) -> None:
    write_trace(own.folder / "deploy.json", _deploy_trace(own))
    frame = _pandas_rows(tuple(FORECAST_COLUMNS), DEPLOY_ROWS)
    order = frame.sort_values("clv_amt", ascending=False, kind="stable", na_position="last")
    expected = [DEPLOY_ROWS[place] for place in order.index]
    key = _view_key(own, "deploy", FORECAST)
    with _trace_page(own, "deploy") as (at, _patch):
        at.selectbox(key=f"{key}_sort").set_value("clv_amt").run()
        at.radio(key=f"{key}_direction").set_value("down").run()
        assert not at.exception
        assert _shown(at, tuple(FORECAST_COLUMNS)) == table_text(expected)
        assert "Sorted by clv_amt, down; rows with no value last." in screen_text(at)


@pytest.mark.parametrize("column", ["expected_spend_amt", "clv_amt"])
@pytest.mark.parametrize("descending", [False, True], ids=["up", "down"])
def test_rd10_a_missing_spend_or_clv_sorts_last_and_is_never_shown_as_0(column, descending) -> None:
    columns = tuple(FORECAST_COLUMNS)
    position = columns.index(column)
    ordered = tablecontrol.sorted_rows(columns, DEPLOY_ROWS, column, descending=descending)
    missing_in_file_order = [row for row in DEPLOY_ROWS if row[position] is None]
    present = [row for row in ordered if row[position] is not None]
    assert ordered == present + missing_in_file_order
    page = tracepage.page_rows(Table(FORECAST, columns, len(ordered), tuple(ordered)), 0)
    for row in page.values.tolist()[len(present) :]:
        assert row[position] == "", "a missing value is an empty cell"
    assert "0" not in [row[position] for row in page.values.tolist()]
    assert "0.0" not in [row[position] for row in page.values.tolist()]


def test_rd10_not_available_sorts_last_like_a_missing_value() -> None:
    columns = ("horizon", "clv_total")
    rows = (("30_days", "not available"), ("90_days", 12.5), ("12_months", None), ("x", 3.0))
    assert tablecontrol.number_columns(columns, rows) == frozenset({"clv_total"})
    up = tablecontrol.sorted_rows(columns, rows, "clv_total")
    assert up == [rows[3], rows[1], rows[0], rows[2]]
    down = tablecontrol.sorted_rows(columns, rows, "clv_total", descending=True)
    assert down == [rows[1], rows[3], rows[0], rows[2]]
    above = (tablecontrol.ColumnFilter("clv_total", low=0),)
    assert tablecontrol.filtered_rows(columns, rows, above) == [rows[1], rows[3]]


# ---------------------------------------------------------------------------------------------
# Paging, the cut line, the order a table opens in and the line under the control


def test_rd10_paging_keeps_the_order(run) -> None:
    table = _rfmt_customers(run)
    ordered = tablecontrol.sorted_rows(table.columns, table.rows, "m_x_amt", descending=True)
    held = Table(table.name, table.columns, table.rows_total, tuple(ordered))
    pages = -(-len(ordered) // tracepage.TRACE_PAGE_ROWS)
    assert pages > 2
    joined: list[list[str]] = []
    for page in range(pages):
        joined += tracepage.page_rows(held, page).values.tolist()
    assert joined == table_text(ordered)


def test_rd10_next_shows_the_next_rows_of_the_sorted_table(own) -> None:
    table = _rfmt_customers(own)
    ordered = tablecontrol.sorted_rows(table.columns, table.rows, "m_x_amt", descending=True)
    size = tracepage.TRACE_PAGE_ROWS
    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, _patch):
        at.selectbox(key=f"{key}_sort").set_value("m_x_amt").run()
        at.radio(key=f"{key}_direction").set_value("down").run()
        assert _shown(at, table.columns) == table_text(ordered[:size])
        at.button(key="t_page_rfmt_customers_next").click().run()
        assert not at.exception
        assert _shown(at, table.columns) == table_text(ordered[size : 2 * size])
        assert f"customers: rows {size + 1} to {2 * size} of the" in screen_text(at)


def test_rd10_the_cut_line_says_over_how_many_rows() -> None:
    line = tablecontrol.cut_line(50_000, 150_000)
    assert line == "Filtered and sorted over the first 50,000 of 150,000 rows only"
    assert tablecontrol.cut_line(9, 9) is None
    assert tablecontrol.cut_line(9, 109, 100) is None, "rows withheld by the cutoff are no cut"
    assert tablecontrol.cut_line(9, 209, 100) == (
        "Filtered and sorted over the first 9 of 209 rows only"
    )


@pytest.mark.parametrize("how", ["cut", "whole", "withheld only"])
def test_rd10_a_cut_table_shows_the_first_n_of_m_line(own, how) -> None:
    held = len(DEPLOY_ROWS)
    if how == "cut":
        trace = _deploy_trace(own, rows_total=held + 100)
    elif how == "whole":
        trace = _deploy_trace(own)
    else:
        withheld = Withheld("Rows after the reporting cutoff", "2023-12-31", {FORECAST: 100})
        trace = _deploy_trace(own, rows_total=held + 100, withheld=withheld)
    write_trace(own.folder / "deploy.json", trace)
    with _trace_page(own, "deploy") as (at, _patch):
        assert not at.exception
        text = screen_text(at)
    line = f"Filtered and sorted over the first {held:,} of {held + 100:,} rows only"
    assert (line in text) is (how == "cut")
    if how != "cut":
        assert "Filtered and sorted over the first" not in text


def test_rd10_every_table_opens_in_hash_order(own, seller) -> None:
    table = _rfmt_customers(own)
    # the synthetic rfmt table is written in hash order within each split (trace/features.py:663)
    keys = [(row[table.columns.index("split_id")], row[0]) for row in table.rows]
    assert keys == sorted(keys)
    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, _patch):
        assert not at.exception
        assert _shown(at, table.columns) == table_text(table.rows[: tracepage.TRACE_PAGE_ROWS])
        assert at.selectbox(key=f"{key}_sort").value == ""
        assert at.radio(key=f"{key}_direction").value == "up"
        assert "In the order of the trace file." in screen_text(at)
    reporting = sorted(
        row["customer"] for row in seller.extract["customers"] if row["split_id"] == "reporting"
    )
    with _seller_page(seller) as (at, _patch):
        assert not at.exception
        assert [row[0] for row in _seller_shown(at)] == reporting[: app.CUSTOMER_PAGE_ROWS]
        assert at.selectbox(key=f"{_seller_view_key(seller)}_sort").value == ""
        assert "In hash-prefix order." in screen_text(at)


def test_rd10_the_page_says_how_many_rows_are_shown_and_how_they_are_sorted(own) -> None:
    table = _rfmt_customers(own)
    repeat_purchases = table.columns.index("x")
    kept = [row for row in table.rows if row[repeat_purchases] >= 3]
    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, _patch):
        text = screen_text(at)
        assert f"Showing {len(table.rows):,} of {len(table.rows):,} rows." in text
        at.number_input(key=f"{key}_from_2").set_value(3).run()
        at.selectbox(key=f"{key}_sort").set_value("t_x").run()
        assert not at.exception
        text = screen_text(at)
    assert f"Showing {len(kept):,} of {len(table.rows):,} rows." in text
    assert "Sorted by t_x, up; rows with no value last." in text
    assert f"customers: rows 1 to {min(len(kept), 20)} of the {len(kept):,} shown" in text


# ---------------------------------------------------------------------------------------------
# The first page, one draw, and no st.rerun()


def _set_filter(at: AppTest, key: str) -> None:
    """Keep the rows whose third column, `x`, is 1 or more."""
    at.number_input(key=f"{key}_from_2").set_value(1).run()


def _set_sort(at: AppTest, key: str) -> None:
    at.selectbox(key=f"{key}_sort").set_value("m_x_amt").run()


def _set_direction(at: AppTest, key: str) -> None:
    at.radio(key=f"{key}_direction").set_value("down").run()


def _set_upper_bound(at: AppTest, key: str) -> None:
    """Keep the rows whose `x` is 5 or less, which leaves more than one page."""
    at.number_input(key=f"{key}_to_2").set_value(5).run()


def _set_contains(at: AppTest, key: str) -> None:
    """Keep the rows whose second column, `split_id`, contains "e"."""
    at.text_input(key=f"{key}_contains_1").input("e").run()


# Every widget of the control, each with a change that keeps more than one page of rows
# (Ayes's review of pull request 102, point 5, asked for "to" and "contains").
CHANGES: dict[str, Callable[[AppTest, str], None]] = {
    "a filter": _set_filter,
    "the sort": _set_sort,
    "the direction": _set_direction,
    "an upper bound": _set_upper_bound,
    "a contains filter": _set_contains,
}


@pytest.mark.parametrize("change", list(CHANGES))
def test_rd10_a_filter_or_sort_change_returns_to_the_first_page(own, change) -> None:
    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, _patch):
        at.button(key="t_page_rfmt_customers_next").click().run()
        assert "customers: rows 21 to 40" in screen_text(at)
        CHANGES[change](at, key)
        assert not at.exception
        assert "customers: rows 1 to 20" in screen_text(at)


def test_rd10_a_filter_change_returns_the_seller_table_to_its_first_page(seller) -> None:
    key = _seller_view_key(seller)
    with _seller_page(seller) as (at, _patch):
        at.button(key="cust_next_reporting").click().run()
        assert "Rows 11 to 20 of" in screen_text(at)
        at.number_input(key=f"{key}_from_2").set_value(1).run()
        assert not at.exception
        assert "Rows 1 to 10 of" in screen_text(at)


@pytest.mark.parametrize("change", list(CHANGES))
def test_rd10_a_filter_or_sort_change_draws_the_page_once_and_reads_only_the_opened_file(
    own, change
) -> None:
    loads: list[Path] = []
    draws: list[str] = []
    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, patch):
        _spy_loads(patch, loads)
        _spy_draws(patch, draws)
        CHANGES[change](at, key)
        assert not at.exception
    assert draws == ["synthetic"], "one change draws the page once"
    assert loads == [(own.folder / "rfmt.json").resolve()], "the path row reads no file"


def _no_rerun(*args, **kwargs) -> None:
    raise AssertionError("st.rerun() was called")


def test_rd10_no_control_uses_st_rerun(own, seller) -> None:
    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, patch):
        patch.setattr(st, "rerun", _no_rerun)
        at.button(key="t_page_rfmt_customers_next").click().run()
        _set_filter(at, key)
        _set_sort(at, key)
        assert not at.exception
    seller_key = _seller_view_key(seller)
    with _seller_page(seller) as (at, patch):
        patch.setattr(st, "rerun", _no_rerun)
        at.button(key="cust_next_reporting").click().run()
        assert not at.exception
        assert "Rows 11 to 20 of" in screen_text(at)
        at.button(key="cust_prev_reporting").click().run()
        assert not at.exception
        assert "Rows 1 to 10 of" in screen_text(at)
        _set_filter(at, seller_key)
        _set_sort(at, seller_key)
        assert not at.exception


# ---------------------------------------------------------------------------------------------
# The reviews of pull request 102: Ayes's points 1 to 5 and Andre's points 1 and 2


def _reporting_rows(seller: SimpleNamespace) -> list[dict]:
    """The customers of the reporting split of the made-up seller extract, in prefix order."""
    rows = [row for row in seller.extract["customers"] if row["split_id"] == "reporting"]
    return sorted(rows, key=_prefix)


def _prefix(row: dict) -> str:
    """The hash prefix of one extract row, the order the customer table opens in."""
    return row["customer"]


def _spend(row: dict) -> float:
    """The average repeat spend of one extract row."""
    return row["m_x_amt"]


def _shown_prefixes(at: AppTest) -> list[str]:
    """The hash prefixes of the customer table on the page, in the order shown."""
    return [row[0] for row in _seller_shown(at)]


@pytest.mark.parametrize(("column", "position"), [("t_x", 3), ("t_cal", 4)])
def test_rd10_a_bound_typed_as_the_results_page_shows_it_keeps_the_row(
    seller, column, position
) -> None:
    """The results page shows 4 decimals, so a bound typed as shown must keep that row."""
    rows = _reporting_rows(seller)
    cut_short = [row for row in rows if round(row[column], 4) != row[column]]
    assert cut_short, "a value with more than 4 decimals, which the page rounds"
    chosen = cut_short[0]
    shown_value = round(chosen[column], 4)
    expected = [row for row in rows if round(row[column], 4) == shown_value]
    key = _seller_view_key(seller)
    with _seller_page(seller) as (at, _patch):
        at.number_input(key=f"{key}_from_{position}").set_value(shown_value).run()
        at.number_input(key=f"{key}_to_{position}").set_value(shown_value).run()
        assert not at.exception
        shown = [row["customer"] for row in expected[: app.CUSTOMER_PAGE_ROWS]]
        assert chosen["customer"] in [row["customer"] for row in expected]
        assert _shown_prefixes(at) == shown
        assert f"Showing {len(expected):,} of {len(rows):,} rows." in screen_text(at)


def test_rd10_the_results_page_shows_the_rows_and_count_a_filter_and_a_sort_give(seller) -> None:
    rows = _reporting_rows(seller)
    kept = [row for row in rows if row["x"] >= 2]
    by_spend = sorted(kept, key=_spend, reverse=True)
    size = app.CUSTOMER_PAGE_ROWS
    spend_heading = app.heading(app.CUSTOMER_HEADINGS["m_x_amt"])
    key = _seller_view_key(seller)
    with _seller_page(seller) as (at, _patch):
        at.number_input(key=f"{key}_from_2").set_value(2).run()
        assert _shown_prefixes(at) == [row["customer"] for row in kept[:size]]
        assert f"Showing {len(kept):,} of {len(rows):,} rows." in screen_text(at)
        at.selectbox(key=f"{key}_sort").set_value("m_x_amt").run()
        at.radio(key=f"{key}_direction").set_value("down").run()
        assert not at.exception
        assert _shown_prefixes(at) == [row["customer"] for row in by_spend[:size]]
        text = screen_text(at)
        assert f"Showing {len(kept):,} of {len(rows):,} rows." in text
        assert f"Sorted by {spend_heading}, down; rows with no value last." in text


def test_rd10_a_trace_table_opened_again_starts_at_page_1_in_file_order(own) -> None:
    """Andre's point 1 and Ayes's point 2: the sort is gone, so the page must go too."""
    table = _rfmt_customers(own)
    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, _patch):
        _set_sort(at, key)
        at.button(key="t_page_rfmt_customers_next").click().run()
        at.button(key="t_page_rfmt_customers_next").click().run()
        assert "customers: rows 41 to 60" in screen_text(at)
        at.button(key="trace_file_splits").click().run()
        at.button(key="trace_file_rfmt").click().run()
        assert not at.exception
        assert at.selectbox(key=f"{key}_sort").value == ""
        assert "customers: rows 1 to 20" in screen_text(at)
        assert _shown(at, table.columns) == table_text(table.rows[: tracepage.TRACE_PAGE_ROWS])


def test_rd10_the_seller_table_shown_again_starts_at_page_1_in_prefix_order(seller) -> None:
    reporting = [row["customer"] for row in _reporting_rows(seller)]
    key = _seller_view_key(seller)
    with _seller_page(seller) as (at, _patch):
        splits = at.selectbox(key="seller_split").options
        other = next(name for name in splits if name != "reporting")
        _set_sort(at, key)
        at.button(key="cust_next_reporting").click().run()
        assert "Rows 11 to 20 of" in screen_text(at)
        at.selectbox(key="seller_split").set_value(other).run()
        at.selectbox(key="seller_split").set_value("reporting").run()
        assert not at.exception
        assert "Rows 1 to 10 of" in screen_text(at)
        assert "In hash-prefix order." in screen_text(at)
        assert _shown_prefixes(at) == reporting[: app.CUSTOMER_PAGE_ROWS]


@pytest.fixture(scope="module")
def two_sellers(seller, tmp_path_factory) -> SimpleNamespace:
    """The made-up seller extract twice, as `synthetic` and as `synthetic_b`."""
    base = tmp_path_factory.mktemp("rd_10_two_sellers")
    demo = base / "demo"
    (demo / "extracts").mkdir(parents=True)
    for name in ("synthetic", "synthetic_b"):
        extract = {**seller.extract, "dataset_id": name}
        text = json.dumps(extract, sort_keys=True, indent=1)
        (demo / "extracts" / f"{name}.json").write_text(text, encoding="utf-8")
    return SimpleNamespace(demo=demo, secrets=base / "secrets", extract=seller.extract)


def test_rd10_another_extract_opens_at_page_1(two_sellers) -> None:
    """The page number of one extract never carries over to another (Ayes's point 2)."""
    with _seller_page(two_sellers) as (at, _patch):
        at.button(key="cust_next_reporting").click().run()
        assert "Rows 11 to 20 of" in screen_text(at)
        at.selectbox(key="seller_dataset").set_value("synthetic_b").run()
        assert not at.exception
        assert "Extract of synthetic_b" in screen_text(at)
        assert "Rows 1 to 10 of" in screen_text(at)


def test_rd10_the_customer_page_key_names_the_dataset_and_the_run(seller) -> None:
    extract = seller.extract
    named = f"customer_page_{extract['dataset_id']}_{extract['run_id']}_reporting"
    with _seller_page(seller) as (at, _patch):
        at.button(key="cust_next_reporting").click().run()
        assert named in at.session_state
        assert at.session_state[named] == 2
        assert "customer_page_reporting" not in at.session_state


# Made-up cells as a CSV export holds them, all text: Pakistan's `price` and `qty_ordered`.
CSV_COLUMNS = ("order_id", "price", "qty_ordered", "created_at", "order_date", "customer_key")
CSV_ROWS = (
    ("100045", "999.0000", "2", "7/1/2016", "2016-07-01", "0a1b2c3d4e5f"),
    ("100046", "85.0000", "10", "1/5/2018", "2018-01-05", "1b2c3d4e5f60"),
    ("99", "1500.0000", "1", "12/31/2017", "2017-12-31", "2c3d4e5f6071"),
    ("100048", "10000.0000", "", "3/15/2017", "2017-03-15", "123456789012"),
)


def test_rd10_numbers_stored_as_text_sort_and_filter_by_value() -> None:
    numbers = tablecontrol.number_columns(CSV_COLUMNS, CSV_ROWS)
    assert {"price", "qty_ordered"} <= numbers
    up = tablecontrol.sorted_rows(CSV_COLUMNS, CSV_ROWS, "price")
    assert [row[1] for row in up] == ["85.0000", "999.0000", "1500.0000", "10000.0000"]
    down = tablecontrol.sorted_rows(CSV_COLUMNS, CSV_ROWS, "qty_ordered", descending=True)
    assert [row[2] for row in down] == ["10", "2", "1", ""], "a missing quantity stays last"
    middle = (tablecontrol.ColumnFilter("price", low=100, high=2000),)
    assert tablecontrol.filtered_rows(CSV_COLUMNS, CSV_ROWS, middle) == [CSV_ROWS[0], CSV_ROWS[2]]


def test_rd10_ids_and_keys_stay_text() -> None:
    """Andre's point 2: an order ID or a key made of digits is a name, not an amount."""
    numbers = tablecontrol.number_columns(CSV_COLUMNS, CSV_ROWS)
    assert "order_id" not in numbers
    assert "customer_key" not in numbers
    up = tablecontrol.sorted_rows(CSV_COLUMNS, CSV_ROWS, "order_id")
    assert [row[0] for row in up] == ["100045", "100046", "100048", "99"]


def test_rd10_month_names_sort_in_calendar_order() -> None:
    columns = ("month", "y2016")
    rows = (("March", 4), ("January", 9), ("December", None), ("August", 2))
    up = tablecontrol.sorted_rows(columns, rows, "month")
    assert [row[0] for row in up] == ["January", "March", "August", "December"]
    down = tablecontrol.sorted_rows(columns, rows, "month", descending=True)
    assert [row[0] for row in down] == ["December", "August", "March", "January"]


def test_rd10_dates_not_written_year_first_get_no_sort() -> None:
    """Andre's point 2: `7/1/2016` sorts wrongly as text, and reading it is Stage 1's rule."""
    sortable = tablecontrol.sortable_columns(CSV_COLUMNS, CSV_ROWS)
    assert "created_at" not in sortable
    assert "order_date" in sortable, "a date written year first sorts as text"
    assert [row[4] for row in tablecontrol.sorted_rows(CSV_COLUMNS, CSV_ROWS, "order_date")] == [
        "2016-07-01",
        "2017-03-15",
        "2017-12-31",
        "2018-01-05",
    ]
    contains = (tablecontrol.ColumnFilter("created_at", contains="2017"),)
    assert tablecontrol.filtered_rows(CSV_COLUMNS, CSV_ROWS, contains) == [
        CSV_ROWS[2],
        CSV_ROWS[3],
    ]


def _csv_table_script(rows: tuple[tuple, ...]) -> None:
    """Draw one made-up table of text cells with the function that draws every trace table."""
    from clvpipe.demo import tracepage as page
    from clvpipe.trace.model import Table as TraceTable

    columns = ("order_id", "price", "qty_ordered", "created_at", "order_date", "customer_key")
    page._table(
        TraceTable("read", columns, len(rows), rows), "page_read_read", "run", role="public"
    )


def test_rd10_the_sort_offers_no_date_written_month_or_day_first() -> None:
    with local_server():
        at = AppTest.from_function(_csv_table_script, args=(CSV_ROWS,), default_timeout=TIMEOUT)
        at.run()
    assert not at.exception
    offered = list(at.selectbox(key="t_page_read_read_run_view_sort").options)
    assert "created_at" not in offered
    assert "order_date" in offered
    assert at.text_input(key="t_page_read_read_run_view_contains_3") is not None


def test_rd10_a_table_with_nothing_set_is_drawn_as_its_file_holds_it(own) -> None:
    """Ayes's point 4: with no filter and no sort, the rows are not filtered and sorted again."""
    calls: list[int] = []
    real = tablecontrol.viewed_rows

    def counted(columns, rows, view, **options):
        calls.append(len(rows))
        return real(columns, rows, view, **options)

    key = _view_key(own, "rfmt", "customers")
    with _trace_page(own, "rfmt") as (at, patch):
        patch.setattr(tablecontrol, "viewed_rows", counted)
        at.run()
        assert calls == [], "nothing set, so no filter or sort runs"
        _set_filter(at, key)
        assert calls, "a filter runs the filter"


# ---------------------------------------------------------------------------------------------
# Andre's comment on 92669dd: the export's own ID columns, as the column map names them


# The headers of the `order_id`, `username` and `sku_id` fields of each public column map
# (`config/column_maps`), copied from the map by hand, and one header of an amount or a
# quantity, which stays a number column.
MAP_ID_HEADERS = {
    "online_retail_ii": ("Invoice", "Customer ID", "StockCode"),
    "pakistan": ("increment_id", "Customer ID", "sku"),
    "shopee_order_report": ("Order ID", "Username (Buyer)", "SKU Reference No."),
}
MAP_NUMBER_HEADER = {
    "online_retail_ii": "Quantity",
    "pakistan": "price",
    "shopee_order_report": "Deal Price",
}
# The columns of `trace hash` that hold the username (`trace/cleaning.py`, `hashed`).
HASH_NAME_COLUMNS = ("raw_name", "read_as", "normalized")


@pytest.mark.parametrize("map_name", sorted(MAP_ID_HEADERS))
def test_rd10_the_column_map_names_the_id_columns_of_each_export(map_name) -> None:
    named = tracepage.id_columns(map_name)
    for header in MAP_ID_HEADERS[map_name]:
        assert header in named, "the read step shows the export's own header"
        assert RAW + header in named, "the canonical step shows it after `raw `"
    assert set(HASH_NAME_COLUMNS) <= named, "the hash step shows the username"
    number = MAP_NUMBER_HEADER[map_name]
    assert number not in named
    assert RAW + number not in named


# Made-up cells of an Online Retail II export. The workbook stores Customer ID as a number, so
# the read step holds 13085.0; the canonical step holds the text the loader read.
EXPORT_COLUMNS = ("Invoice", "Customer ID", "raw Customer ID", "Quantity")
EXPORT_ROWS = (
    ("489434", 13085.0, "13085", 12),
    ("489435", 9.0, "9", 3),
    ("489436", 120.0, "120", 48),
)
EXPORT_IDS = frozenset({"Invoice", "Customer ID", "raw Customer ID"})


def test_rd10_an_id_column_the_column_map_names_stays_text() -> None:
    """Andre's comment: `Customer ID` of digits is a name, not an amount, as `customer_key` is."""
    unnamed = tablecontrol.number_columns(EXPORT_COLUMNS, EXPORT_ROWS)
    assert set(EXPORT_COLUMNS) <= unnamed, "without the map, every column here reads as numbers"
    numbers = tablecontrol.number_columns(EXPORT_COLUMNS, EXPORT_ROWS, id_columns=EXPORT_IDS)
    assert numbers == {"Quantity"}
    up = tablecontrol.sorted_rows(EXPORT_COLUMNS, EXPORT_ROWS, "Customer ID", id_columns=EXPORT_IDS)
    assert [row[1] for row in up] == [120.0, 13085.0, 9.0], "by the text shown"
    view = tablecontrol.TableView(sort_column="raw Customer ID")
    viewed = tablecontrol.viewed_rows(EXPORT_COLUMNS, EXPORT_ROWS, view, id_columns=EXPORT_IDS)
    assert [row[2] for row in viewed] == ["120", "13085", "9"]
    by_quantity = tablecontrol.TableView(sort_column="Quantity")
    viewed = tablecontrol.viewed_rows(
        EXPORT_COLUMNS, EXPORT_ROWS, by_quantity, id_columns=EXPORT_IDS
    )
    assert [row[3] for row in viewed] == [3, 12, 48], "a quantity still sorts by value"


# Made-up tables of `trace read`, `trace canonical` and `trace hash` of a Shopee export whose
# IDs and usernames are digits, with the synthetic run's column map (`shopee_order_report`).
EXPORT_TABLES = (
    Table(
        "rows",
        ("Order ID", "Username (Buyer)", "SKU Reference No.", "Deal Price"),
        3,
        (("2201", "1045", "77", 199.0), ("2202", "988", "78", 15.5), ("2203", "1046", "79", 80.0)),
    ),
    Table(
        "fields",
        ("raw Order ID", "order_id", "raw Deal Price"),
        3,
        (("2201", "2201", 199.0), ("2202", "2202", 15.5), ("2203", "2203", 80.0)),
    ),
    Table(
        "names",
        ("raw_name", "read_as", "normalized", "customer_key"),
        3,
        (
            ("1045", "1045", "1045", "0a1b2c3d4e5f"),
            ("988", "988", "988", "1b2c3d4e5f60"),
            ("1046", "1046", "1046", "2c3d4e5f6071"),
        ),
    ),
)
# For each made-up table, its columns that hold an amount and get "from" and "to".
EXPORT_NUMBER_COLUMNS = {"rows": {"Deal Price"}, "fields": {"raw Deal Price"}, "names": set()}


def test_rd10_a_trace_table_keeps_the_ids_its_column_map_names_as_text(own) -> None:
    """On the Data trace page, an ID of digits gets "contains", and an amount "from" and "to"."""
    trace = replace(
        read_trace(own.folder / "read.json"),
        tables=EXPORT_TABLES,
        withheld=None,
        notes=("Made up by the test.",),
    )
    write_trace(own.folder / "read.json", trace)
    with _trace_page(own, "read") as (at, _patch):
        assert not at.exception
        text_keys = {str(widget.key) for widget in at.text_input}
        number_keys = {str(widget.key) for widget in at.number_input}
        for table in EXPORT_TABLES:
            key = _view_key(own, "read", table.name)
            for place, column in enumerate(table.columns):
                if column in EXPORT_NUMBER_COLUMNS[table.name]:
                    assert f"{key}_from_{place}" in number_keys, column
                    assert f"{key}_contains_{place}" not in text_keys, column
                else:
                    assert f"{key}_contains_{place}" in text_keys, column
                    assert f"{key}_from_{place}" not in number_keys, column
        # A username of digits sorts by its text, so 988 comes after 1045 and 1046.
        rows_table = EXPORT_TABLES[0]
        key = _view_key(own, "read", rows_table.name)
        at.selectbox(key=f"{key}_sort").set_value("Username (Buyer)").run()
        assert not at.exception
        shown = _shown(at, rows_table.columns)
        assert [row[1] for row in shown] == ["1045", "1046", "988"]


# ---------------------------------------------------------------------------------------------
# Ayes's comment on 3332c90: a bound typed as shown, and running numbers named `_id`


# Made-up average repeat spends around 125.00125, which is stored as 125.0012499... and shown
# as 125.0013 by the page, and 125.00134, which is shown as 125.0013 too.
CENT_COLUMNS = ("customer", "m_x_amt")
CENT_ROWS = (
    ("0a1b2c3d4e5f", 125.00125),
    ("1b2c3d4e5f60", 125.0013),
    ("2c3d4e5f6071", 125.0012),
    ("3d4e5f607182", 125.0014),
    ("4e5f60718293", 125.00134),
)


def test_rd10_a_bound_typed_as_shown_keeps_a_value_on_the_half() -> None:
    """Ayes's point 1: from and to typed as 125.0013 keep 125.00125, which the page shows so."""
    typed = (tablecontrol.ColumnFilter("m_x_amt", low=125.0013, high=125.0013),)
    kept = tablecontrol.filtered_rows(CENT_COLUMNS, CENT_ROWS, typed, places=app.SHOWN_PLACES)
    assert [row[0] for row in kept] == ["0a1b2c3d4e5f", "1b2c3d4e5f60", "4e5f60718293"]
    full = tablecontrol.filtered_rows(CENT_COLUMNS, CENT_ROWS, typed)
    assert [row[0] for row in full] == ["1b2c3d4e5f60"], "a trace table compares the full value"


def test_rd10_a_bound_typed_as_shown_keeps_a_small_value_on_the_half() -> None:
    """The float 0.0002 less half a unit is a hair above 0.00015, so the bound needs its slack."""
    columns = ("customer", "t_x")
    rows = (("0a1b2c3d4e5f", 0.00015), ("1b2c3d4e5f60", 0.00125))
    for typed, expected in ((0.0002, "0a1b2c3d4e5f"), (0.0012, "1b2c3d4e5f60")):
        bound = (tablecontrol.ColumnFilter("t_x", low=typed, high=typed),)
        kept = tablecontrol.filtered_rows(columns, rows, bound, places=app.SHOWN_PLACES)
        assert [row[0] for row in kept] == [expected], typed


@pytest.fixture(scope="module")
def cent_seller(seller, tmp_path_factory) -> SimpleNamespace:
    """The made-up seller extract with the first reporting customer's spend set to 125.00125."""
    base = tmp_path_factory.mktemp("rd_10_cent_seller")
    extract = json.loads(json.dumps(seller.extract))
    first = _reporting_rows(SimpleNamespace(extract=extract))[0]
    first["m_x_amt"] = 125.00125
    (base / "demo" / "extracts").mkdir(parents=True)
    text = json.dumps(extract, sort_keys=True, indent=1)
    written = base / "demo" / "extracts" / f"{extract['dataset_id']}.json"
    written.write_text(text, encoding="utf-8")
    return SimpleNamespace(
        demo=base / "demo", secrets=base / "secrets", extract=extract, changed=first["customer"]
    )


def test_rd10_an_m_x_bound_typed_as_the_results_page_shows_it_keeps_the_row(cent_seller) -> None:
    """Ayes's point 1: the page shows 125.0013, so "from" and "to" typed so keep that row."""
    rows = _reporting_rows(cent_seller)
    near = [row for row in rows if row["m_x_amt"] is not None and 125 <= row["m_x_amt"] < 126]
    assert [row["customer"] for row in near] == [cent_seller.changed], "one spend near 125"
    key = _seller_view_key(cent_seller)
    with _seller_page(cent_seller) as (at, _patch):
        at.number_input(key=f"{key}_from_5").set_value(125.0013).run()
        at.number_input(key=f"{key}_to_5").set_value(125.0013).run()
        assert not at.exception
        assert _shown_prefixes(at) == [cent_seller.changed]
        assert f"Showing 1 of {len(rows):,} rows." in screen_text(at)


# Made-up cells: two running numbers named `_id`, an order ID and a hash prefix of digits, and
# an ID that the column map names, stored as a number.
RUNNING_COLUMNS = ("occasion_id", "fit_id", "order_id", "customer", "Customer ID")
RUNNING_ROWS = (
    (1, 2, "100045", 7, 13085.0),
    (10, 1, "99", 12, 9.0),
    (2, 10, "100046", 3, 120.0),
)


def test_rd10_a_running_number_named_id_sorts_by_value() -> None:
    """Ayes's point 2 and Andre's comment: `occasion_id` and `fit_id` of integers are numbers."""
    numbers = tablecontrol.number_columns(RUNNING_COLUMNS, RUNNING_ROWS, id_columns={"Customer ID"})
    assert numbers == {"occasion_id", "fit_id"}, "text IDs, the prefix and map IDs stay text"
    up = tablecontrol.sorted_rows(RUNNING_COLUMNS, RUNNING_ROWS, "occasion_id")
    assert [row[0] for row in up] == [1, 2, 10]
    view = tablecontrol.TableView(sort_column="fit_id", descending=True)
    viewed = tablecontrol.viewed_rows(RUNNING_COLUMNS, RUNNING_ROWS, view)
    assert [row[1] for row in viewed] == [10, 2, 1]


def test_rd10_occasion_id_sorts_by_value_on_the_page(own) -> None:
    """Ayes's point 2: on the synthetic run, `occasion_id` gets a range and sorts 1, 2, 3."""
    trace = read_trace(own.folder / "occasions.json")
    table = next(t for t in trace.tables if "occasion_id" in t.columns)
    place = table.columns.index("occasion_id")
    values = sorted(row[place] for row in table.rows)
    assert all(isinstance(value, int) for value in values), "the trace holds integers"
    key = _view_key(own, "occasions", table.name)
    with _trace_page(own, "occasions") as (at, _patch):
        assert not at.exception
        assert f"{key}_from_{place}" in {str(widget.key) for widget in at.number_input}
        at.selectbox(key=f"{key}_sort").set_value("occasion_id").run()
        assert not at.exception
        shown = [row[place] for row in _shown(at, table.columns)]
        assert shown == [str(value) for value in values[: tracepage.TRACE_PAGE_ROWS]]


# ---------------------------------------------------------------------------------------------
# A seller table (role local)


STATES = {
    "both Closed": ("Closed", "Closed"),
    "UI-24 not Closed": ("Proposed", "Closed"),
    "Section 25.9 not Closed": ("Closed", "Proposed"),
}


@pytest.mark.parametrize("state", list(STATES))
def test_rd10_a_local_table_has_the_control_only_when_both_decisions_are_closed(
    seller, monkeypatch, state
) -> None:
    for name, status in zip(SELLER_DECISION_NAMES, STATES[state], strict=True):
        monkeypatch.setitem(tablecontrol.SELLER_DECISIONS, name, status)
    offered = state == "both Closed"
    assert tablecontrol.filter_sort_offered("local") is offered
    assert tablecontrol.filter_sort_offered("synthetic") is True
    with local_server():
        trace_table = AppTest.from_function(
            _seller_table_script, args=(SELLER_ROWS,), default_timeout=TIMEOUT
        )
        trace_table.run()
    assert not trace_table.exception
    assert bool(_control_keys(trace_table)) is offered
    assert not trace_table.get("download_button")
    assert _shown(trace_table, SELLER_COLUMNS) == table_text(SELLER_ROWS), "hash order"
    with _seller_page(seller) as (at, _patch):
        assert not at.exception
        assert bool(_control_keys(at)) is offered
        assert not at.get("download_button")
        assert not at.dataframe
        shown = [row[0] for row in _seller_shown(at)]
        assert shown == sorted(shown), "the table opens in hash order"


def _ui_24_status() -> str:
    text = (REPOSITORY / "docs/stages/demo/DECISIONS.md").read_text(encoding="utf-8")
    row = next(line for line in text.splitlines() if line.startswith("| UI-24 |"))
    return row.rstrip(" |").rsplit("|", 1)[1].strip()


def _section_25_9_status() -> str:
    text = (REPOSITORY / "docs/stages/stage1/DECISIONS.md").read_text(encoding="utf-8")
    section = text.split("### 25.9 ", 1)[1]
    section = re.split(r"\n#{2,3} ", section, maxsplit=1)[0]
    return "Closed" if "this amendment is **Closed**" in section else "not Closed"


def test_rd10_the_decision_states_match_the_records_on_main() -> None:
    assert set(tablecontrol.SELLER_DECISIONS) == set(SELLER_DECISION_NAMES)
    assert tablecontrol.SELLER_DECISIONS["UI-24"] == _ui_24_status()
    assert tablecontrol.SELLER_DECISIONS["Stage 1 DECISIONS.md Section 25.9"] == (
        _section_25_9_status()
    )
