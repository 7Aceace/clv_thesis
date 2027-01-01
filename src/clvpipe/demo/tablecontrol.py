"""The filter and sort control of the viewer's customer tables (UI-24; panel comment PC-10).

One control serves every customer table: the trace tables of the Data trace page and of the
Pipeline run page (`tracepage._table`), and the customer table of the results pages
(`app._customer_table`). It filters on each column and sorts by one column, up or down, over
every row the table holds, before the rows are cut into pages. A table opens in the order its
file holds it, which for a customer table is hash order. The table itself stays an `st.table`,
so the control adds no download.

A column sorts by value when every value is a number, or is text written as a plain number
(as a CSV export holds an amount), unless the column holds IDs: the hash prefix, the IDs the
dataset's column map names (`tracepage.id_columns`), or text in a column named `_id` or
`_key`. A column named `_id` or `_key` whose every value is a number, such as `occasion_id`,
is a running number and sorts by value. Month names sort in
calendar order. A date written year first sorts as its text; a date written day or month
first gets no sort, since the text alone does not say which comes first (pull request 102).
A results page may pass the places its table shows, so that a bound typed as the page shows a
value keeps the row.

Whether a seller table (role `local`) gets the control is decided here once, by
`filter_sort_offered`, from the state of UI-24 and of Stage 1 `DECISIONS.md`, Section 25.9.

The only figure the control makes is the number of rows that pass the filter, which UI-24
point 3 asks the page to say. Nothing else is computed from the rows it keeps.

Basis: UI-24; PC-10; SD-127 points 2 and 8 (Stage 1 DECISIONS.md, Section 25.9).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass

import streamlit as st

from clvpipe.trace import policy
from clvpipe.trace.model import Cell

LOCAL_ROLE = "local"
CLOSED = "Closed"
# The state of the two decisions a seller table waits for, as the records on `main` read.
# `tests/demo/test_rd10_filter_sort.py` reads both records and fails when one of them no
# longer says what this table says.
SELLER_DECISIONS: dict[str, str] = {
    "UI-24": CLOSED,
    "Stage 1 DECISIONS.md Section 25.9": CLOSED,
}
CONTROL_LABEL = "Filter and sort"
SORT_LABEL = "Sort by"
DIRECTION_LABEL = "Direction"
UP = "up"
DOWN = "down"
NO_SORT = ""  # the first choice of the sort: the order of the file
CONTAINS_LABEL = "{column} contains"
FROM_LABEL = "{column} from"
TO_LABEL = "{column} to"
SHOWING = "Showing {matching:,} of {held:,} rows."
SORTED_BY = "Sorted by {column}, {direction}; rows with no value last."
IN_ORDER = "In {order}."
CUT_LINE = "Filtered and sorted over the first {held:,} of {total:,} rows only"
NUMBER_FORMAT = "%.4f"  # four places, as the Stage 2 pages write a figure
# Far below half a unit of any place shown, and far above the error of a float typed as a bound.
FLOAT_SLACK = 1e-9
# Text written as a plain number, as a CSV export gives an amount or a quantity: "999.0000".
PLAIN_NUMBER = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)")
# A date written day or month first, with or without a time: "7/1/2016", "1-5-2018 13:05".
DAY_OR_MONTH_FIRST = re.compile(r"\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}(?:[ T].*)?")
NAME_SUFFIXES = ("_id", "_key")  # a column of IDs or keys names rows; its digits are no amount
NAME_COLUMNS = ("customer",)  # the hash prefix of the results pages
NUMBER_SORT = "number"
MONTH_SORT = "month"
TEXT_SORT = "text"


@dataclass(frozen=True)
class ColumnFilter:
    """The filter of one column: text the cell holds, or the range its number lies in.

    `contains` keeps a row whose cell, as the page shows it, holds this text, case ignored.
    `low` and `high` keep a row whose cell is a number at least `low` and at most `high`. A
    part left empty or None does not filter, and a cell with no value passes no part that is
    set.

    Basis: UI-24.
    """

    column: str
    contains: str = ""
    low: float | None = None
    high: float | None = None

    @property
    def is_set(self) -> bool:
        """Whether any part of the filter is set, so that it can leave a row out."""
        return bool(self.contains) or self.low is not None or self.high is not None


@dataclass(frozen=True)
class TableView:
    """What the presenter chose for one table: its filters, and the column it is sorted by.

    `sort_column` None keeps the order of the file, in which every table opens.

    Basis: UI-24 points 1 and 2.
    """

    filters: tuple[ColumnFilter, ...] = ()
    sort_column: str | None = None
    descending: bool = False

    @property
    def is_set(self) -> bool:
        """Whether a filter or a sort is set, so that the rows differ from the file's.

        The direction alone changes nothing while no column is chosen.
        """
        return bool(self.filters) or self.sort_column is not None


# ---------------------------------------------------------------------------------------------
# Who gets the control


def filter_sort_offered(role: str) -> bool:
    """Whether a table of a dataset of `role` gets the filter and sort control.

    Every role but `local` gets it (UI-24 point 1). A seller dataset (role `local`) gets it only
    while UI-24 and the amendment of SD-127 point 2 in Stage 1 `DECISIONS.md`, Section 25.9,
    both read Closed, as `SELLER_DECISIONS` records them. Otherwise its table has no control and
    stays in hash order. The pages never decide this themselves: `filter_sort_control` asks
    here.

    Basis: UI-24; SD-127 point 2 (Section 25.9); demo DECISIONS.md Section 16.
    """
    if role != LOCAL_ROLE:
        return True
    return all(status == CLOSED for status in SELLER_DECISIONS.values())


# ---------------------------------------------------------------------------------------------
# Filtering and sorting rows


def is_missing(cell: Cell) -> bool:
    """Whether a cell holds no value: None, empty text, or the text `not available`.

    The totals of `trace deploy` write a mean or a CLV that no customer has as `not available`
    (`policy.NOT_AVAILABLE`), never 0, so it counts as missing here too.

    Basis: UI-24 point 4; T2.26.
    """
    if cell is None:
        return True
    return isinstance(cell, str) and cell in ("", policy.NOT_AVAILABLE)


def _is_number(cell: Cell) -> bool:
    """Whether a cell is a number. True and false are not, though Python counts them as ints."""
    return isinstance(cell, int | float) and not isinstance(cell, bool)


def _number_value(cell: Cell) -> int | float | None:
    """The number a cell holds: a number, or text written as a plain number; otherwise None.

    A CSV export reaches the trace as text, so Pakistan's `price` is the text "999.0000". Text
    with no decimal point is a whole number, as a CSV writes a quantity.

    Basis: UI-24 point 1; Andre's and Ayes's reviews of pull request 102.
    """
    if _is_number(cell):
        return cell
    if not isinstance(cell, str):
        return None
    text = cell.strip()
    if not PLAIN_NUMBER.fullmatch(text):
        return None
    if "." in text:
        return float(text)
    return int(text)


def _is_known_id(column: str, id_columns: Collection[str] = ()) -> bool:
    """Whether a column is known to hold IDs: the hash prefix, or one of `id_columns`.

    `id_columns` are the columns the page knows to hold IDs, such as the export's own headers
    that the dataset's column map reads as an ID (`tracepage.id_columns`), `Customer ID` among
    them. Their digits name a row and are no amount, however the export stores them.

    Basis: Andre's review of pull request 102, point 2, and his comment on `92669dd`.
    """
    return column in NAME_COLUMNS or column in id_columns


def _has_id_name(column: str) -> bool:
    """Whether a column's name ends in `_id` or `_key`, as an order ID, a key or a count does.

    Such a column holds IDs when its values are text, as `order_id` and `customer_key` are, and
    a running number when every value is a number, as `occasion_id` and `fit_id` are.

    Basis: Andre's review of pull request 102, point 2; Andre's and Ayes's comments on
    `3332c90`.
    """
    return column.endswith(NAME_SUFFIXES)


def _is_month(cell: Cell) -> bool:
    """Whether a cell is the name of a month, as `trace peak` writes it (`policy.MONTH_NAMES`)."""
    return isinstance(cell, str) and cell in policy.MONTH_NAMES


def _is_day_or_month_first(cell: Cell) -> bool:
    """Whether a cell is a date written day or month first, such as `7/1/2016`."""
    return isinstance(cell, str) and DAY_OR_MONTH_FIRST.fullmatch(cell.strip()) is not None


def _every_value(
    rows: Sequence[Sequence[Cell]], position: int, test: Callable[[Cell], bool]
) -> bool:
    """Whether the column at `position` holds at least one value, and every value passes `test`.

    Missing cells are left out, so a column with a gap is judged by the values it holds.
    """
    has_value = False
    for row in rows:
        cell = row[position]
        if is_missing(cell):
            continue
        if not test(cell):
            return False
        has_value = True
    return has_value


def _is_number_like(cell: Cell) -> bool:
    """Whether a cell is a number or text written as a plain number."""
    return _number_value(cell) is not None


def _shown_text(cell: Cell) -> str:
    """A cell as the page shows it (`tracepage.page_rows`): a missing one empty."""
    return "" if cell is None else str(cell)


def _positions(columns: Sequence[str]) -> dict[str, int]:
    """The place of each column in a row, by the column's name."""
    return {name: position for position, name in enumerate(columns)}


def number_columns(
    columns: Sequence[str],
    rows: Sequence[Sequence[Cell]],
    *,
    id_columns: Collection[str] = (),
) -> frozenset[str]:
    """The columns that hold numbers, which filter by a range and sort by value.

    A column known to hold IDs (`_is_known_id`, with `id_columns`) never holds numbers. A
    column named `_id` or `_key` (`_has_id_name`) holds numbers when every value it holds is a
    number, as a running number such as `occasion_id` is. Any other column holds numbers when
    every value is a number or text written as a plain number, as a CSV export gives it.
    Missing cells are left out. Every other column filters by the text it shows and sorts by
    that text. A column of true or false is a text column.

    Basis: UI-24 point 1; Andre's and Ayes's reviews of pull request 102; Andre's comment on
    `92669dd`; Andre's and Ayes's comments on `3332c90`.
    """
    found = set()
    for position, column in enumerate(columns):
        # An ID the page knows names a row, whether the export stores it as a number or as
        # text, so it is never a number column.
        if _is_known_id(column, id_columns):
            continue
        # A name ending in `_id` or `_key` is a running number when the trace writes numbers,
        # and an ID when it writes text, so only real numbers make it a number column there.
        if _has_id_name(column):
            holds_numbers = _every_value(rows, position, _is_number)
        else:
            holds_numbers = _every_value(rows, position, _is_number_like)
        if holds_numbers:
            found.add(column)
    return frozenset(found)


def sortable_columns(columns: Sequence[str], rows: Sequence[Sequence[Cell]]) -> tuple[str, ...]:
    """The columns the sort offers: every column but one of dates written day or month first.

    `7/1/2016` sorts wrongly as text, and turning it into a date is the rule of Stage 1, with
    each dataset's own format, so the viewer does not do it a second time. Such a column keeps
    its "contains" filter. A date written year first, such as `2016-07-01`, sorts as text in
    date order, and the dates Stage 1 parsed are shown that way in the later traces.

    Basis: UI-24 point 1, as the deviation recorded for pull request 102 reads it.
    """
    offered = []
    for position, column in enumerate(columns):
        if not _every_value(rows, position, _is_day_or_month_first):
            offered.append(column)
    return tuple(offered)


def _sort_kind(
    columns: Sequence[str],
    rows: Sequence[Sequence[Cell]],
    column: str,
    id_columns: Collection[str] = (),
) -> str:
    """How a column sorts: by value, in calendar order for month names, or by its text."""
    if column in number_columns(columns, rows, id_columns=id_columns):
        return NUMBER_SORT
    if _every_value(rows, list(columns).index(column), _is_month):
        return MONTH_SORT
    return TEXT_SORT


def _whole_number_columns(
    columns: Sequence[str], rows: Sequence[Sequence[Cell]], numbers: frozenset[str]
) -> set[str]:
    """The number columns whose every number is whole, so their range is typed as whole."""
    whole = set()
    for position, column in enumerate(columns):
        if column not in numbers:
            continue
        only_whole = True
        for row in rows:
            if isinstance(_number_value(row[position]), float):
                only_whole = False
                break
        if only_whole:
            whole.add(column)
    return whole


def _passes(cell: Cell, column_filter: ColumnFilter, places: int | None = None) -> bool:
    """Whether one cell passes every part of its column's filter that is set.

    "contains" ignores case and reads the cell as the page shows it; "from" and "to" include
    their bound. With `places`, each bound is widened by half a unit of the last place shown,
    so a bound typed as the page shows a number keeps its row however the page rounds a value
    that lies on the half: 125.00125 is shown as 125.0013, and "from" and "to" 125.0013 keep
    it. A value on the half also passes the bound on its other side, 125.0012. A cell with no
    value passes no part that is set, so a filter on spend never keeps a customer whose spend
    is missing.

    Basis: UI-24 points 1 and 4; Ayes's review of pull request 102, point 1, and his comment on
    `3332c90`.
    """
    if column_filter.contains:
        if is_missing(cell):
            return False
        if column_filter.contains.casefold() not in _shown_text(cell).casefold():
            return False
    if column_filter.low is not None or column_filter.high is not None:
        value = _number_value(cell)
        if value is None:
            return False
        # Python's round and the page can round a value on the half apart, since the float
        # 125.00125 is stored as 125.0012499..., so the bounds are widened and the value is not
        # rounded.
        half = 0.0
        if places is not None:
            half = 0.5 * 10**-places + FLOAT_SLACK
        if column_filter.low is not None and value < column_filter.low - half:
            return False
        if column_filter.high is not None and value > column_filter.high + half:
            return False
    return True


def filtered_rows(
    columns: Sequence[str],
    rows: Sequence[Sequence[Cell]],
    filters: Sequence[ColumnFilter],
    *,
    places: int | None = None,
) -> list[tuple[Cell, ...]]:
    """The rows that pass every filter, in the order they are given.

    A row passes when its cell of each filtered column passes that column's filter
    (`ColumnFilter`). The filters work on every row given, so a page cut from the result holds
    only rows that pass. `places` is the number of decimal places the page shows a number
    with, when it rounds it; None compares the full value, as a trace table shows it.

    Basis: UI-24 point 1; Ayes's review of pull request 102, point 1.
    """
    positions = _positions(columns)
    kept = []
    for row in rows:
        passes_all = True
        for column_filter in filters:
            if not _passes(row[positions[column_filter.column]], column_filter, places):
                passes_all = False
                break
        if passes_all:
            kept.append(tuple(row))
    return kept


def _ordered(
    rows: Sequence[Sequence[Cell]], position: int, kind: str, descending: bool
) -> list[tuple[Cell, ...]]:
    """`rows` sorted by the cell at `position`, with every row that has no value there last.

    `kind` says what the column holds (`_sort_kind`). A missing value is never compared with a
    number, so it is never ranked as the smallest or the largest: it follows every value
    whichever way the rows are sorted.

    Basis: UI-24 point 4.
    """
    with_value = []
    without_value = []
    for row in rows:
        if is_missing(row[position]):
            without_value.append(tuple(row))
        else:
            with_value.append(tuple(row))

    def sort_key(row: tuple[Cell, ...]) -> Cell:
        """The value a row sorts by: its number, its month's place, or the text shown."""
        cell = row[position]
        if kind == NUMBER_SORT:
            return _number_value(cell)
        if kind == MONTH_SORT:
            return policy.MONTH_NAMES.index(cell)
        return _shown_text(cell)

    # Python's sort keeps the file's order among equal values, up and down alike, and the rows
    # with no value keep the file's order after the others, so a missing spend is never first.
    return sorted(with_value, key=sort_key, reverse=descending) + without_value


def sorted_rows(
    columns: Sequence[str],
    rows: Sequence[Sequence[Cell]],
    sort_column: str | None,
    *,
    descending: bool = False,
    id_columns: Collection[str] = (),
) -> list[tuple[Cell, ...]]:
    """The rows sorted by one column, up or down; with no column, in the order given.

    A number column sorts by value, a column of month names in calendar order, and any other
    column by the text it shows. Rows with an equal value keep the order given. A row with no
    value in the column comes last, whichever way the rows are sorted, so a missing spend or
    CLV is never ranked as the smallest. `id_columns` is passed to `number_columns`.

    Basis: UI-24 points 1 and 4; Andre's review of pull request 102, point 2.
    """
    if sort_column is None:
        return [tuple(row) for row in rows]
    kind = _sort_kind(columns, rows, sort_column, id_columns)
    return _ordered(rows, list(columns).index(sort_column), kind, descending)


def viewed_rows(
    columns: Sequence[str],
    rows: Sequence[Sequence[Cell]],
    view: TableView,
    *,
    places: int | None = None,
    id_columns: Collection[str] = (),
) -> list[tuple[Cell, ...]]:
    """The rows of a table as the presenter chose them: filtered first, then sorted.

    How the sort column sorts is read from every row the table holds, not only from the rows
    that pass the filter, so a filter never changes how a column sorts. `places` is passed to
    `filtered_rows`, and `id_columns` to `number_columns`.

    Basis: UI-24 points 1 and 4.
    """
    kept = filtered_rows(columns, rows, view.filters, places=places)
    if view.sort_column is None:
        return kept
    kind = _sort_kind(columns, rows, view.sort_column, id_columns)
    return _ordered(kept, list(columns).index(view.sort_column), kind, view.descending)


# ---------------------------------------------------------------------------------------------
# What the page says


def view_line(
    view: TableView,
    rows_matching: int,
    rows_held: int,
    *,
    first_order: str,
    headings: Mapping[str, str] | None = None,
) -> str:
    """How many of how many rows are shown, and by what they are sorted.

    `rows_held` is every row the table holds and `rows_matching` those that pass the filter.
    `first_order` names the order the table opens in. `headings` gives the name the page shows
    for a column, where it differs from the column's own.

    Basis: UI-24 point 3; UI-5 as Section 2.6 of the demo DECISIONS.md reads it.
    """
    words = SHOWING.format(matching=rows_matching, held=rows_held)
    if view.sort_column is None:
        return f"{words} {IN_ORDER.format(order=first_order)}"
    names = headings or {}
    column = names.get(view.sort_column, view.sort_column)
    direction = DOWN if view.descending else UP
    return f"{words} {SORTED_BY.format(column=column, direction=direction)}"


def cut_line(rows_held: int, rows_in_all: int, rows_withheld: int = 0) -> str | None:
    """The line beside the control of a table that the trace cut at `ROW_LIMIT`, or None.

    A trace table holds at most `ROW_LIMIT` rows (`trace/policy.py`), and its `rows_total`
    counts every row, those hidden by the reporting cutoff included. `rows_withheld` is the
    number of those hidden rows, which the withheld note already names, so a table is cut only
    when the rows it holds and the rows withheld are fewer than the rows in all.

    Basis: UI-24 point 5; SD-126 point 3.
    """
    if rows_held + rows_withheld >= rows_in_all:
        return None
    return CUT_LINE.format(held=rows_held, total=rows_in_all)


# ---------------------------------------------------------------------------------------------
# The control on the page


def filter_sort_control(
    columns: Sequence[str],
    rows: Sequence[Sequence[Cell]],
    *,
    key: str,
    role: str,
    first_order: str,
    first_page: Callable[[], None],
    headings: Mapping[str, str] | None = None,
    id_columns: Collection[str] = (),
) -> TableView | None:
    """Draw the filter and sort control of one table, and return what it is set to.

    The control is a "Filter and sort" button that opens a panel (`st.popover`): a sort by one
    column, up or down, and one filter for each column, a range for a number column and
    "contains" for any other. A popover is not an expander, so the control can stand inside
    the expander of a step on the run page, and the run page still lists only its traces as
    expanders. Every widget calls `first_page` when it changes, before the page is drawn
    again, so a change draws the page once and shows the first page of the new rows. Its
    widgets are keyed under `key`, so a key that names the run makes a new run open in the
    order of its file.

    Streamlit forgets a widget that a run does not draw, so a table that leaves the screen
    comes back in the order of its file. The control then calls `first_page` too, so the table
    also comes back at its first page (pull request 102). The sort offers no column of dates
    written day or month first (`sortable_columns`); such a column keeps its filter. A column
    named in `id_columns` is a column of names, so it gets "contains" and sorts by its text.

    Returns None, and draws nothing, when the dataset's role gets no control
    (`filter_sort_offered`) or the table has no row: the table then stays in the order of its
    file.

    Basis: UI-24; SD-127 point 2 (Section 25.9).
    """
    if not filter_sort_offered(role) or not rows:
        return None
    # No stored sort means the control is drawn for the first time, or again after the table
    # left the screen: either way the table opens in file order, so it opens at its first page.
    if f"{key}_sort" not in st.session_state:
        first_page()
    names = dict(headings or {})
    numbers = number_columns(columns, rows, id_columns=id_columns)
    whole = _whole_number_columns(columns, rows, numbers)

    def option_text(option: str) -> str:
        """The words the sort shows for a choice: the opening order, or the column's name."""
        if option == NO_SORT:
            return first_order
        return names.get(option, option)

    filters = []
    with st.popover(CONTROL_LABEL):
        sort_column = st.selectbox(
            SORT_LABEL,
            (NO_SORT, *sortable_columns(columns, rows)),
            format_func=option_text,
            key=f"{key}_sort",
            on_change=first_page,
        )
        direction = st.radio(
            DIRECTION_LABEL,
            (UP, DOWN),
            horizontal=True,
            key=f"{key}_direction",
            on_change=first_page,
        )
        # one line for each column's filter, since the panel is narrower than the page
        for position, column in enumerate(columns):
            column_filter = _column_filter(
                column,
                names.get(column, column),
                key,
                position,
                number=column in numbers,
                whole=column in whole,
                first_page=first_page,
            )
            if column_filter.is_set:
                filters.append(column_filter)
    chosen = None if sort_column == NO_SORT else sort_column
    return TableView(tuple(filters), chosen, direction == DOWN)


def _column_filter(
    column: str,
    label: str,
    control_key: str,
    place: int,
    *,
    number: bool,
    whole: bool,
    first_page: Callable[[], None],
) -> ColumnFilter:
    """Draw the filter of one column and return it: a range of numbers, or a text to contain.

    `place` is the column's place in the table, so the widget keys read
    `<control key>_from_<place>`, `<control key>_to_<place>` and
    `<control key>_contains_<place>`, and two columns never share a key.
    """
    if not number:
        text = st.text_input(
            CONTAINS_LABEL.format(column=label),
            key=f"{control_key}_contains_{place}",
            on_change=first_page,
        )
        return ColumnFilter(column, contains=text)
    # A whole-number column takes whole bounds; any other number column takes four places.
    step = 1 if whole else None
    shown_as = "%d" if whole else NUMBER_FORMAT
    # "from" and "to" stand side by side, so each column's filter takes one line
    low_place, high_place = st.columns(2)
    with low_place:
        low = st.number_input(
            FROM_LABEL.format(column=label),
            value=None,
            step=step,
            format=shown_as,
            key=f"{control_key}_from_{place}",
            on_change=first_page,
        )
    with high_place:
        high = st.number_input(
            TO_LABEL.format(column=label),
            value=None,
            step=step,
            format=shown_as,
            key=f"{control_key}_to_{place}",
            on_change=first_page,
        )
    return ColumnFilter(column, low=low, high=high)
