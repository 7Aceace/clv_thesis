# 2026-12-30 RD-10: one filter and sort control for every customer table (PC-10)

Stage: demo (shows Stage 1)   Driver: Ecie   Reviewer: Ayes   Branch: `feature/rd-10-filter-sort`   PR: 102   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

Status: **built**, from `main` at `638a3bc` (pull request 98 in). It builds UI-24, Closed on 29 December 2026 (demo `DECISIONS.md`, Section 16), for panel comment PC-10. Its seller part holds because Stage 1 `DECISIONS.md`, Section 25.9, is Closed too.

## What changed, in plain words

1. **Every customer table can be filtered and sorted.** A "Filter and sort" button, which opens a small panel, stands above each trace table, on the Data trace page and under the steps of the Pipeline run page, and above the customer table of the results pages. It holds a sort by one column, up or down, and one filter for each column: a range, "from" and "to", for a column of numbers, and "contains" for any other column. The amounts are columns like any other, so `m_x_amt`, and the spend and CLV columns of `trace deploy` once RD-6c shows them, filter and sort too.
2. **The whole table is filtered and sorted before it is cut into pages.** Page 2 of a table sorted by CLV holds rows 21 to 40 of that order, not the second page of the file with only its own rows sorted.
3. **Every table opens in the order of its file.** A trace table opens as its file holds it, and the customer table in hash-prefix order. The first choice of the sort names that order. A new run, or another extract, opens unsorted again, at page 1. A table that leaves the screen, such as a trace whose file is closed or a split not chosen, comes back at page 1 in the order of its file.
4. **The page says what it shows.** Under the control it reads "Showing N of M rows.", then "In the order of the trace file." or "In hash-prefix order." while the table is unsorted, and "Sorted by clv_amt, down; rows with no value last." once it is sorted. The number of rows that pass the filter is the only figure the control makes.
5. **A missing value sorts last and is never shown as 0.** A spend or CLV that the file leaves empty, or writes as "not available", comes after every value, up and down alike. An empty value shows as an empty cell, and "not available" shows as the text `not available`, as the file writes it; neither shows as 0. A real 0, such as the `m_x_amt` of a customer with no repeat purchase, is a value and sorts as 0.
6. **A cut table says so.** A trace table holds at most 50,000 rows (`ROW_LIMIT`). When a table holds fewer rows than it has in all, the page says "Filtered and sorted over the first N of M rows only". Rows hidden by the reporting cutoff are not a cut, since the withheld note already names them.
7. **The sellers.** A seller table (role `local`) gets the same control, because UI-24 and Section 25.9 both read Closed on `main`. One function decides this for every page. A seller table still has no download, and every table stays a static `st.table`. On `main` a seller's trace still shows counts only, so today the control reaches the sellers on the Seller results page. Their trace tables get it from the same function when RD-6d draws them, with no new code.
8. **One click draws the page once.** Every widget of the control, and "Previous" and "Next" of every table, sets the page before the page is drawn again, so a change draws the page once, and a change of filter or sort returns the table to its first page. On the Data trace page such a change reads no file for the path row and reads the opened file once, and the calls file when there is one, as a page turn does. No table is kept in memory (issue 93). "Previous" and "Next" of the customer table called `st.rerun()` and now set the page in `on_click`, as pull request 98 did for the trace tables.
9. **Numbers written as text sort by value, and month names in calendar order.** A CSV export reaches the trace as text, so the `price` of an order is the text "999.0000". A column whose every value is written as a plain number now sorts by value and gets a range, unless it holds IDs or keys, whose digits name a row: a name ending in `_id` or `_key`, the hash prefix, or, on a trace table, a column that the dataset's column map reads an ID from, such as `Customer ID` of Online Retail II and Pakistan. The hash prefix and the IDs the column map names stay text even when the export stores them as numbers. A column named `_id` or `_key` stays text when it holds text, as an order ID or a key does, and sorts by value when every value is a number, as a running number such as `occasion_id` or `fit_id` does. A column of month names sorts January to December. A date written year first, `2016-07-01`, sorts as its text, which is date order. A date written day or month first, `7/1/2016`, is not offered in the sort, since the text alone does not say which part is the month; its column keeps "contains". This is a deviation from UI-24 point 1, below.
10. **A bound typed from the results page keeps its row.** The customer table shows a figure to 4 decimal places. A range filter there widens each bound by half a unit of the fourth place, so "from 0.1235 to 0.1235" keeps every customer the page shows as 0.1235, however the page rounds a value that lies on the half: 125.00125 is shown as 125.0013, and "from 125.0013 to 125.0013" keeps it. A value on the half also passes the bound on its other side, 125.0012.

## In code terms

- `src/clvpipe/demo/tablecontrol.py` is new. `filter_sort_control(columns, rows, *, key, role, first_order, first_page, headings)` draws an `st.popover` with a `st.selectbox` for the sort, a horizontal `st.radio` for the direction, and per column a `st.text_input` or two `st.number_input` widgets side by side, each with `on_change=first_page`. It returns a `TableView` (the filters as `ColumnFilter` values, the sort column, the direction), or None when `filter_sort_offered(role)` is false or the table has no row.
- `viewed_rows(columns, rows, view, *, places=None)` applies `filtered_rows` and then the sort to plain tuples. A number column is never a column known to hold IDs (`_is_known_id`: `customer`, or one of `id_columns`). A column named `_id` or `_key` (`_has_id_name`) is a number column when every value, missing cells left out, is a number; any other column when every value is a number or text that matches `PLAIN_NUMBER` (`number_columns`, `_number_value`). `number_columns`, `sorted_rows`, `viewed_rows` and `filter_sort_control` take `id_columns`. `_sort_kind` says how the sort column sorts: by `_number_value`, by its place in `policy.MONTH_NAMES` when every value is a month name, or by the text shown. The sort puts every row with a value through Python's stable `sorted`, then appends the rows with no value in file order. With `places`, `_passes` compares the value, not rounded, with each bound widened by `0.5 * 10**-places + FLOAT_SLACK`, where `FLOAT_SLACK` is 1e-9.
- `sortable_columns(columns, rows)` gives the columns the sort offers: every column but one whose every value matches `DAY_OR_MONTH_FIRST`, such as `7/1/2016`.
- `TableView.is_set` is true when a filter or a sort column is set. `tracepage._table` and `app._customer_table` call `viewed_rows` only then, so a table with nothing set is drawn from its rows as they are.
- `filter_sort_control` calls `first_page` when `<key>_sort` is not in `st.session_state`. Streamlit drops the state of a widget that a run does not draw, so that is the first draw, or the first draw after the table left the screen, and the table opens at page 1 in file order. The page key of the customer table is `customer_page_<dataset>_<run_id>_<split>`, and the customer table passes `places=SHOWN_PLACES` (4), the places `st.table` shows a float with.
- `view_line` and `cut_line` write the two lines. `cut_line(rows_held, rows_in_all, rows_withheld)` returns None unless the rows held and the rows withheld are fewer than the rows in all.
- `tracepage.id_columns(map_name)` gives the ID columns of a dataset's trace tables. It loads the column map with `config.load_column_map`, takes the headers of the fields `order_id`, `username` and `sku_id` (`ID_FIELDS`, the identifier fields of Table 3.4) from `stage1.canonical.field_inputs`, and gives each header as `trace read` shows it and after `raw ` (`trace.raw.RAW`), as `trace canonical` shows it, with the username columns of `trace hash`: `raw_name`, `read_as` (`trace.raw.NAME`) and `normalized` (`HASH_NAME_COLUMNS`). `render_trace` passes them to every `_table` of the file.
- `tracepage._table` now takes `role`, `withheld_rows` and `id_columns`. It keeps the place of its heading with `st.empty()`, draws the control under the key `t_<table key>_<run_id>_view`, filters and sorts `table.rows`, pages the result with `page_rows`, and fills the heading last. The control's `first_page` is `functools.partial(_turn_page, state, 0)`. `render_trace` passes `cfg.role` and the table's withheld count.
- `app._customer_table` reads the split's rows from the extract as plain values (`_split_rows`), in hash-prefix order through `tablecontrol.sorted_rows`, draws the control under the key `cust_view_<dataset>_<run_id>_<split>` with the table's own headings, and shows the view line as a caption. "Previous" and "Next" call `_set_customer_page` in `on_click`, and the control's `first_page` sets page 1. When no row passes, the page says "No customer of this split passes the filter."
- `filter_sort_offered(role)` is true for every role but `local`, and true for `local` only while both entries of `SELLER_DECISIONS` read Closed. `test_rd10_the_decision_states_match_the_records_on_main` reads the UI-24 row of the demo `DECISIONS.md` and the text of Section 25.9 of the Stage 1 `DECISIONS.md`, and fails when either no longer says what `SELLER_DECISIONS` says.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/tablecontrol.py` | New: the control, `ColumnFilter`, `TableView`, `filter_sort_offered`, `is_missing`, `number_columns`, `sortable_columns`, `filtered_rows`, `sorted_rows`, `viewed_rows`, `view_line`, `cut_line` |
| `src/clvpipe/demo/tracepage.py` | `_table` draws the control and takes `role`, `withheld_rows` and `id_columns`; `render_trace` passes them; new `id_columns`, `ID_FIELDS`, `HASH_NAME_COLUMNS`; `FILE_ORDER`; module docstring |
| `src/clvpipe/demo/app.py` | `_customer_table` draws the control and the view line, its pager uses `on_click`; new `_split_rows`, `_set_customer_page`, `PREFIX_ORDER`, `NO_CUSTOMER_PASSES`, `SHOWN_PLACES`; the page key names the dataset and the run; the docstring of `_table` and the card's caption no longer say that the table cannot be sorted |
| `tests/demo/test_rd10_filter_sort.py` | New, written first |
| `tests/demo/test_ui_10_seller_extract.py`, `tests/demo/test_ui_11_seller_upload.py` | Three comments that said "so nobody can re-sort it by spend" now say that the static table offers no download; no test code changes |
| `docs/stages/demo/HANDOVER.md` | Rows of `app.py` and `tracepage.py`; new rows for `tablecontrol.py` and the test file |
| `docs/stages/demo/BACKEND_FRONTEND_MAP.md` | Update line; a Section 5.1 row |
| `docs/stages/demo/DECISIONS.md` | A dated note under Section 16 that changes no initialled row, and a second, of 31 December 2026, on the deviation from UI-24 point 1, agreed by Andre on 31 December 2026 and by Ayes on 1 January 2027; it changes no initialled row either |
| `docs/notes/2026-12-30-rd-10-filter-sort.md` | This note |

No file under `src/clvpipe/core`, `stage1` to `stage4` or `config` changes, and no package is added, removed or re-pinned. The control makes no network call and imports neither `clvpipe.core.sealed` nor `clvpipe.stage2.holdout`.

## Choices made within UI-24

- **"Every table opens in hash order" (point 2).** It is read as: each table opens in the order of its file, and no table is re-sorted when it opens. The synthetic `rfmt` table is in hash order within each split (`src/clvpipe/trace/features.py`, line 663, sorted by split, then by customer key), as on `main`. A forecast of `trace deploy` is sorted by customer key, then by horizon (`trace/results.py`, `_by_customer`). The customer table of the results pages opens in hash-prefix order within the split chosen, as before.
- **Text filters.** "contains" ignores case and matches the text the page shows for the cell. A cell with no value passes no filter that is set.
- **Number filters.** "from" and "to" both include their bound, and either may be left empty. A column of whole numbers, such as `x`, takes whole bounds; any other number column takes four decimal places, as the Stage 2 pages write a figure.
- **Sort of a text column.** It sorts by the text shown, so a sort by `customer_key` or by the prefix is hash order. Since the reviews of pull request 102, text written as a plain number sorts by value outside a column of IDs or keys, month names sort in calendar order, and a date written day or month first gets no sort (item 9 above; "Deviation from UI-24 point 1" below).
- **Ties.** Rows with an equal value keep the order of the file, up and down alike, as a stable pandas sort does.
- **"not available" is missing.** `trace deploy` writes a mean or a CLV that no customer has as "not available" (`policy.NOT_AVAILABLE`), so it sorts last and passes no number filter, as an empty cell does.
- **The cut line leaves out withheld rows.** A table's `rows_total` counts the rows hidden by the reporting cutoff (`policy.make_table`), and the withheld note names them. The cut line counts only rows that `ROW_LIMIT` left out.
- **Where the control sits.** Behind a "Filter and sort" button above the table, which opens a panel (`st.popover`), so a page with many tables stays short. The first build used an expander. On the run page that put an expander inside each step's own expander, and seven tests of `test_ui_21_run_page_traces.py` failed, since they check that the run page's expanders are exactly the traces of its rows. A popover is not an expander, so those tests pass unchanged, and no expander stands inside another. Each column's filter takes one line of the panel, with "from" and "to" side by side.
- **Names in the control.** On the results page the control and the view line name a column as the table heads it, "Average repeat spend (m_x)" and not `m_x_amt`. A trace table uses the column names of its file.
- **The Excel file.** The download beside a trace file is the Excel file the trace wrote, and it holds the whole table, not the rows the control shows. No new download is added.

## Reviews of pull request 102

Andre reviewed `2aaa57f` in review 6570543438, and Ayes reviewed `19bdc9f`, the merge of `main` into the branch, whose RD-10 files are those of `2aaa57f`, in review 6571076214; both asked for changes. Ayes offered a patch for points 1 to 4. Ecie chose to write the fixes in this branch, tests first, and chose that a table shown again starts at page 1 in the order of its file.

| Point | What it said | Answer |
|---|---|---|
| Ayes 1 (must) | The results page shows 4 decimals, but the bound compares the full value, so a bound typed as shown drops the row. | The customer table passes `places=SHOWN_PLACES` (4) and `_passes` compares the rounded value. A trace table compares the full value, as it shows it. Test: `a_bound_typed_as_the_results_page_shows_it_keeps_the_row` (`t_x`, `t_cal`). |
| Andre 1, Ayes 2 | A table that leaves the screen loses its sort and filters but keeps its page; the page key `customer_page_<split>` names no dataset or run. | The control calls `first_page` when its sort has no stored state, so the table comes back at page 1 in file order. The page key is `customer_page_<dataset>_<run_id>_<split>`. Tests: `a_trace_table_opened_again_starts_at_page_1_in_file_order`, `the_seller_table_shown_again_starts_at_page_1_in_prefix_order`, `another_extract_opens_at_page_1`, `the_customer_page_key_names_the_dataset_and_the_run`. |
| Andre 2, Ayes 3 | Numbers stored as text sort as text and get no range; dates such as `1/5/2018` and month names sort as text. | Item 9 above. Tests: `numbers_stored_as_text_sort_and_filter_by_value`, `ids_and_keys_stay_text`, `month_names_sort_in_calendar_order`, `dates_not_written_year_first_get_no_sort`, `the_sort_offers_no_date_written_month_or_day_first`. |
| Ayes 4 (optional) | Use the table as it is when nothing is set, about 0.54 s a table. | `TableView.is_set`; `viewed_rows` runs only when a filter or a sort is set. Test: `a_table_with_nothing_set_is_drawn_as_its_file_holds_it`. |
| Ayes 5 | Three broken lines still passed: `kept = split_rows`, the results view line counting every row, and `on_change` taken from "to" and "contains". | New tests: `the_results_page_shows_the_rows_and_count_a_filter_and_a_sort_give`, and the "to" and "contains" cases of `a_filter_or_sort_change_returns_to_the_first_page` and of the draws-once test. Each of the three lines now fails a test (break one line, below). |
| Ayes 6 | Item 5 said that "not available" shows as an empty cell; it shows as the text `not available`. | Item 5 now says so. |
| Andre, comment on `92669dd` (not a blocker) | `_is_name_column` matches only `customer` and names ending in `_id` or `_key`, so a raw export column such as `Customer ID`, all digits, still counts as a number column. | Ecie chose to fix it here, with the column map. The trace page reads the dataset's own ID headers from its column map (`tracepage.id_columns`), and a column of names is never a number column, so `Customer ID` stored as the number 13085.0 stays text too. Tests: `the_column_map_names_the_id_columns_of_each_export` (the three public maps), `an_id_column_the_column_map_names_stays_text`, `a_trace_table_keeps_the_ids_its_column_map_names_as_text`. |
| Ayes, comment on `3332c90`, point 1 | `st.table` shows 125.00125 as 125.0013, but `round(125.00125, 4)` gives 125.0012, since the float is 125.0012499..., so "from" and "to" 125.0013 showed 0 rows. | `_passes` no longer rounds: each bound is widened by half a unit of the last place shown (item 10). Tests: `a_bound_typed_as_shown_keeps_a_value_on_the_half`, `an_m_x_bound_typed_as_the_results_page_shows_it_keeps_the_row`, with the bound typed as 125.0013. |
| Ayes, comment on `3332c90`, point 2, and Andre's comment on it | Since `ee61f69` a column named `_id` was never a number column, so `occasion_id` sorted 1, 10, 100 and `fit_id` 1, 10, 2, with no range. | A column named `_id` or `_key` is a number column when every value is a number; the hash prefix and the IDs the column map names always stay text (item 9). Tests: `a_running_number_named_id_sorts_by_value` (`occasion_id`, `fit_id`), `occasion_id_sorts_by_value_on_the_page`. |

### Deviation from UI-24 point 1 (agreed)

UI-24 point 1 gives every column a sort. A column whose every value is a date written day or month first, such as `7/1/2016`, now has no sort; it keeps its "contains" filter. Sorted as text, `10/1/2016` comes before `7/1/2016`, and the text alone does not say whether `1/5/2018` is 1 May or 5 January. Reading it as a date is a rule of Stage 1, with each dataset's own format, and the viewer does not write that rule a second time (rule 3 of the task). The traces after the parse show dates written year first, `2016-07-01`, which sort as text in date order and keep their sort. Month names sort in calendar order (`policy.MONTH_NAMES`).

Ecie asked Ayes and Andre to agree to this deviation in the thread of pull request 102. Andre agreed on 31 December 2026 and Ayes on 1 January 2027, so the deviation is agreed. Ayes asked that it be described by the way a date is written, day or month first, and not as "not YYYY-MM-DD", which would also take the sort from Online Retail II's `InvoiceDate` and Shopee's order date; the code and these documents describe it so.

## Out-of-date lines, not edited here

These lines were true when written and are now behind `main`. They are listed for their owners and not edited in this pull request.

- `docs/redefense/PANEL_COMMENTS.md`, line 38, the PC-10 row: "The sellers' tables wait for D8" and "No. The tables are fixed in hash order (UI-10)". D8 is decided (UI-24), and the tables now filter and sort.
- `docs/redefense/PANEL_COMMENTS.md`, line 75, the recommendation for D8: sellers sort on every column except the amounts. UI-24 allows the amounts, as Section 16 of the demo `DECISIONS.md` says.
- `docs/redefense/PLAN.md`, line 326 (line 322 before `main` gained #103), the D8 row: "In review (90)". Pull request 90 is merged and UI-24 is Closed. Lines 45 and 106 of the same file still list pull request 90 as in review.

## Tests and checks

All runs are in WSL, in the `clv-thesis` environment, with `PYTHONPATH` set to the `src` of this checkout.

- The tests of `tests/demo/test_rd10_filter_sort.py` were written first and failed before any code: collection stopped on `ImportError: cannot import name 'tablecontrol' from 'clvpipe.demo'` (1 error during collection).
- With the code, the file gives 36 passed. A second run, with `test_rd6b_path_memory.py`, `test_rd6b_path_view.py`, `test_rd6b_path_steps.py`, `test_ui_19_data_trace.py`, `test_ui_21_run_page_traces.py`, `test_ui_10_seller_extract.py`, `test_ui_11_seller_upload.py`, `test_ui_18_stage2_results.py` and `test_ui_15_public_upload.py`, gave 274 passed and 7 failed, all in `test_ui_21_run_page_traces.py`: the control's expander stood among the run page's expanders (above, "Where the control sits"). With the control in a popover, the full run below passes, and those seven tests are unchanged.
- The tests of `tests/demo/test_rd6b_path_memory.py` pass unchanged.
- Break one line (WORKFLOW Section 4, question 3), on `fe0e0b4`: each line below was changed alone, the tests named for it were run, and the file was restored from Git. Every change made its tests fail.

  | Line broken | Tests that failed |
  |---|---|
  | Missing values sorted first (`_ordered`) | `a_missing_spend_or_clv_sorts_last_and_is_never_shown_as_0` (4 of 4), `not_available_sorts_last_like_a_missing_value` |
  | "contains" keeps case (`_passes`) | `a_text_filter_ignores_case_and_a_missing_cell_matches_no_filter` |
  | The cut line counts withheld rows as cut (`cut_line`) | `the_cut_line_says_over_how_many_rows` |
  | Ties reversed in a down sort (`_ordered`) | `a_made_up_deploy_file_sorts_by_spend_and_by_clv[down-expected_spend_amt]`, the one case with a tie |
  | The seller rule ignores the decisions (`filter_sort_offered`) | `a_local_table_has_the_control_only_when_both_decisions_are_closed` (2 of 3; the third, both Closed, holds) |
  | A trace change keeps the page (`tracepage._table`) | `a_filter_or_sort_change_returns_to_the_first_page` (3 of 3) |
  | The trace pages the file, not the filtered rows (`tracepage._table`) | `the_page_shows_the_rows_a_pandas_filter_keeps`, `next_shows_the_next_rows_of_the_sorted_table` |
  | The view line counts every row as shown (`tracepage._table`) | `the_page_says_how_many_rows_are_shown_and_how_they_are_sorted` |
  | A seller change keeps the page (`app._customer_table`) | `a_filter_change_returns_the_seller_table_to_its_first_page` |
  | The seller table opens sorted by spend (`app._split_rows`) | `every_table_opens_in_hash_order` |

- After the review of the pull request description, `_passes` and `_ordered` gained the `Basis:` lines they lacked (UI-24 points 1 and 4). Their code is unchanged.
- For the reviews of pull request 102, the new tests were written first, after `main` was merged in at `19bdc9f`. Before any fix they gave 11 failed and 42 passed. Each failed for the reason named: the bound typed as shown left no row; a table opened again, shown again, or of another extract was not at page 1; the page key held no dataset or run; the text numbers gave no number column (`frozenset()`); the months sorted alphabetically; `sortable_columns` did not exist; the sort offered `created_at`; and with nothing set `viewed_rows` was called with 5, 25 and 309 rows. The guards passed, as they should: the results page's rows and count, "to" and "contains" going back to page 1, and IDs and keys staying text. With the fixes the file gives 53 passed, and the demo files named above, `test_rd6b_path_memory.py` among them, give 266 passed.
- Break one line again, after the fixes, on the files before they were committed. Each line was changed alone and restored from a copy, and the three files were the same byte for byte afterwards. Every change made a test fail.

  | Line broken | Tests that failed |
  |---|---|
  | Ayes 5: the results page shows the split's rows unfiltered (`kept = split_rows`) | `the_results_page_shows_the_rows_and_count_a_filter_and_a_sort_give` |
  | Ayes 5: the results view line counts every row as shown | `the_results_page_shows_the_rows_and_count_a_filter_and_a_sort_give` |
  | Ayes 5: no `on_change` on "to" | `a_filter_or_sort_change_returns_to_the_first_page[an upper bound]` |
  | Ayes 5: no `on_change` on "contains" | `a_filter_or_sort_change_returns_to_the_first_page[a contains filter]` |
  | Ayes 1: the bound compares the full value (`_passes`) | `a_bound_typed_as_the_results_page_shows_it_keeps_the_row` (2 of 2) |
  | Andre 1, Ayes 2: no first page when the table comes back (`filter_sort_control`) | `a_trace_table_opened_again_starts_at_page_1_in_file_order`, `the_seller_table_shown_again_starts_at_page_1_in_prefix_order`; `another_extract_opens_at_page_1` holds, since the page key names the dataset |
  | Ayes 2: the page key without dataset and run (`app._customer_table`) | `the_customer_page_key_names_the_dataset_and_the_run`; `another_extract_opens_at_page_1` holds, since the control sets page 1 |
  | Andre 2, Ayes 3: text numbers stay text (`number_columns`) | `numbers_stored_as_text_sort_and_filter_by_value` |
  | Andre 2: IDs and keys read as numbers (`number_columns`) | `ids_and_keys_stay_text` |
  | Andre 2: months sort as text (`_ordered`) | `month_names_sort_in_calendar_order` |
  | Andre 2: dates written day or month first offered for sort (`sortable_columns`) | `dates_not_written_year_first_get_no_sort`, `the_sort_offers_no_date_written_month_or_day_first` |
  | Andre 2: the sort lists every column (`filter_sort_control`) | `the_sort_offers_no_date_written_month_or_day_first` |
  | Ayes 4: the trace page filters and sorts with nothing set (`tracepage._table`) | `a_table_with_nothing_set_is_drawn_as_its_file_holds_it` |

  The `is_set` shortcut of `app._customer_table` has no test of its own: with nothing set it gives the same rows either way, so only the time differs.
- For Andre's comment on `92669dd`, the new tests were written first and committed alone (`1474267`). Before the fix they gave 5 failed of 5: `tracepage.id_columns` did not exist (the three maps), `number_columns` took no `id_columns` (its guard line, that every column reads as numbers without the map, passed), and on the page `Order ID` got "from" and "to" in place of "contains". With the fix the file gives 58 passed, and the demo files named above give 266 passed. The sort check of `a_trace_table_keeps_the_ids_its_column_map_names_as_text`, that a username of digits sorts by its text, was added with the fix, when the break-one-line list showed that no test read the sort of the trace page. The spy of `a_table_with_nothing_set_is_drawn_as_its_file_holds_it` now passes on the keyword arguments of `viewed_rows`.
- Break one line for the ID columns, on the files before they were committed, restored from a copy; both files were the same byte for byte afterwards. Every change made a test fail.

  | Line broken | Tests that failed |
  |---|---|
  | `render_trace` passes no ID columns | `a_trace_table_keeps_the_ids_its_column_map_names_as_text` |
  | `_table` gives the control no ID columns | `a_trace_table_keeps_the_ids_its_column_map_names_as_text` |
  | `_table` sorts without the ID columns | `a_trace_table_keeps_the_ids_its_column_map_names_as_text` |
  | `id_columns` leaves out the header as `trace read` shows it | `the_column_map_names_the_id_columns_of_each_export` (3 of 3), the page test |
  | `id_columns` leaves out the header after `raw ` | `the_column_map_names_the_id_columns_of_each_export` (3 of 3), the page test |
  | `id_columns` leaves out the username columns of `trace hash` | `the_column_map_names_the_id_columns_of_each_export` (3 of 3), the page test |
  | `_is_name_column` ignores `id_columns` | `an_id_column_the_column_map_names_stays_text`, the page test |
  | `number_columns` reads a column of names as numbers | `ids_and_keys_stay_text`, `an_id_column_the_column_map_names_stays_text`, the page test |
  | `number_columns` reads text as no number | `numbers_stored_as_text_sort_and_filter_by_value`, `an_id_column_the_column_map_names_stays_text` |
  | `sorted_rows` drops the ID columns | `an_id_column_the_column_map_names_stays_text` |
  | `viewed_rows` drops the ID columns | `an_id_column_the_column_map_names_stays_text`, the page test |

- For Ayes's comment on `3332c90`, the new tests were written first and committed alone (`392d88e`). Before the fixes they gave 4 failed of 4: 125.00125 was dropped by the bound typed as 125.0013, in the filter and on the Seller results page (no table left); `number_columns` gave `frozenset()` for `occasion_id` and `fit_id`; and on the synthetic run's occasions trace `occasion_id` had no "from". With the fixes (`d530c19`, `755e485`) the file gives 62 passed, and the demo files named above give 266 passed.
- Break one line for that comment, restored from a copy; the file was the same byte for byte afterwards. The break-one-line list found two lines that no test read, and a test was added for each before the run below: the upper side of the widened bound (`ba6a74d`, the spend 125.00134), and `FLOAT_SLACK` (`c3fc47f`). Near 125 the slack changes nothing, but near 0 the float 0.0002 less half a unit is a hair above 0.00015: a search of 20,000 made-up small values on the half found 2,047 dropped without the slack and none with it. Every change below made a test fail.

  | Line broken | Tests that failed |
  |---|---|
  | The bounds are not widened (`_passes`) | `a_bound_typed_as_the_results_page_shows_it_keeps_the_row` (2 of 2), `a_bound_typed_as_shown_keeps_a_value_on_the_half`, `an_m_x_bound_typed_as_the_results_page_shows_it_keeps_the_row` |
  | The bounds are widened without `FLOAT_SLACK` | `a_bound_typed_as_shown_keeps_a_small_value_on_the_half` |
  | Only the upper bound is widened | `a_bound_typed_as_shown_keeps_a_value_on_the_half`, `an_m_x_bound_typed_as_the_results_page_shows_it_keeps_the_row` |
  | Only the lower bound is widened | `a_bound_typed_as_the_results_page_shows_it_keeps_the_row[t_cal-4]`, `a_bound_typed_as_shown_keeps_a_value_on_the_half` |
  | The IDs the page knows may be numbers (`number_columns`) | `an_id_column_the_column_map_names_stays_text`, `a_trace_table_keeps_the_ids_its_column_map_names_as_text`, `a_running_number_named_id_sorts_by_value` |
  | `_is_known_id` ignores `id_columns` | the same three |
  | A name ending in `_id` reads text as numbers | `ids_and_keys_stay_text`, `a_trace_table_keeps_the_ids_its_column_map_names_as_text`, `a_running_number_named_id_sorts_by_value` |
  | A name ending in `_id` is never a number column, as on `ee61f69` | `a_running_number_named_id_sorts_by_value`, `occasion_id_sorts_by_value_on_the_page` |
  | Names ending in `_id` are not told apart (`_has_id_name` skipped) | `ids_and_keys_stay_text`, `a_trace_table_keeps_the_ids_its_column_map_names_as_text`, `a_running_number_named_id_sorts_by_value` |

- Full run on `e9b2259`: `ruff format --check .` (275 files already formatted), `ruff check .` (All checks passed), `lint-imports` (7 contracts kept, 0 broken) and `pytest -q -m "not local_data"`: 2134 passed, 42 warnings, all of them from the Stage 2 fit and gate tests.
- Full run after the reviews, on `418de72` with the documents of the next commit in the tree: `ruff format --check .` (275 files already formatted), `ruff check .` (All checks passed), `lint-imports` (7 contracts kept, 0 broken) and `pytest -q -m "not local_data"`: 2152 passed, 42 warnings, all of them from the Stage 2 fit and gate tests.
- Full run after Andre's comment, on `ee61f69` with the documents of the next commit in the tree: `ruff format --check .` (275 files already formatted), `ruff check .` (All checks passed), `lint-imports` (7 contracts kept, 0 broken) and `pytest -q -m "not local_data"`: 2157 passed, 42 warnings, all of them from the Stage 2 fit and gate tests.
- Full run after Ayes's comment on `3332c90`, on `c3fc47f` with the documents of the next commit in the tree: `ruff format --check .` (275 files already formatted), `ruff check .` (All checks passed), `lint-imports` (7 contracts kept, 0 broken) and `pytest -q -m "not local_data"`: 2162 passed, 42 warnings, all of them from the Stage 2 fit and gate tests.
- `main` at `f7d7621` (#103, three files under `docs/redefense/` only) was merged in at `9eb0ea6`, with no conflict. No test reads those files, so after the merge `ruff format --check .` (275 files already formatted), `ruff check .` (All checks passed), `lint-imports` (7 contracts kept, 0 broken) and `tests/demo/test_rd10_filter_sort.py` (63 passed) were run. #103 moved the D8 row of `PLAN.md` from line 322 to line 326, and the list of out-of-date lines above says so.
- `git diff --stat backend-lock-4 -- src/clvpipe/__init__.py src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 src/clvpipe/stage3 src/clvpipe/stage4 config environment.yml conda-lock.yml` prints nothing. `backend-lock-4` is the newest backend tag, on this clone and on `origin`.
- No command was run with `--dataset ato` or `--dataset joenel`. The seller tests use the synthetic run's extract with its role set to `local`, and made-up rows.

## Not in this change

- **Issue 101.** The Pipeline run page still draws every step's trace on each click, the closed expanders included, so it still reads every trace file on each click, and so on each change of a filter or sort there. This change does not fix it.
- The tables of `trace validate` and `trace deploy` on the viewer (RD-6c). They get the control through `_table` with no new code.
- The seller trace tables (RD-6d). `render_trace` still shows counts only for a seller dataset.
- The lines listed under "Out-of-date lines".
