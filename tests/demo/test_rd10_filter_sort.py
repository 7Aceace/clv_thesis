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


CHANGES: dict[str, Callable[[AppTest, str], None]] = {
    "a filter": _set_filter,
    "the sort": _set_sort,
    "the direction": _set_direction,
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
