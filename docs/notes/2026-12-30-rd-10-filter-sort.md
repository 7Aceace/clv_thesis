# 2026-12-30 RD-10: one filter and sort control for every customer table (PC-10)

Stage: demo (shows Stage 1)   Driver: Ecie   Reviewer: Ayes   Branch: `feature/rd-10-filter-sort`   PR: 102   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

Status: **built**, from `main` at `638a3bc` (pull request 98 in). It builds UI-24, Closed on 29 December 2026 (demo `DECISIONS.md`, Section 16), for panel comment PC-10. Its seller part holds because Stage 1 `DECISIONS.md`, Section 25.9, is Closed too.

## What changed, in plain words

1. **Every customer table can be filtered and sorted.** A "Filter and sort" button, which opens a small panel, stands above each trace table, on the Data trace page and under the steps of the Pipeline run page, and above the customer table of the results pages. It holds a sort by one column, up or down, and one filter for each column: a range, "from" and "to", for a column of numbers, and "contains" for any other column. The amounts are columns like any other, so `m_x_amt`, and the spend and CLV columns of `trace deploy` once RD-6c shows them, filter and sort too.
2. **The whole table is filtered and sorted before it is cut into pages.** Page 2 of a table sorted by CLV holds rows 21 to 40 of that order, not the second page of the file with only its own rows sorted.
3. **Every table opens in the order of its file.** A trace table opens as its file holds it, and the customer table in hash-prefix order. The first choice of the sort names that order. A new run, or another extract, opens unsorted again.
4. **The page says what it shows.** Under the control it reads "Showing N of M rows.", then "In the order of the trace file." or "In hash-prefix order." while the table is unsorted, and "Sorted by clv_amt, down; rows with no value last." once it is sorted. The number of rows that pass the filter is the only figure the control makes.
5. **A missing value sorts last and stays empty.** A spend or CLV that the file leaves empty, or writes as "not available", comes after every value, up and down alike, and shows as an empty cell, never as 0. A real 0, such as the `m_x_amt` of a customer with no repeat purchase, is a value and sorts as 0.
6. **A cut table says so.** A trace table holds at most 50,000 rows (`ROW_LIMIT`). When a table holds fewer rows than it has in all, the page says "Filtered and sorted over the first N of M rows only". Rows hidden by the reporting cutoff are not a cut, since the withheld note already names them.
7. **The sellers.** A seller table (role `local`) gets the same control, because UI-24 and Section 25.9 both read Closed on `main`. One function decides this for every page. A seller table still has no download, and every table stays a static `st.table`. On `main` a seller's trace still shows counts only, so today the control reaches the sellers on the Seller results page. Their trace tables get it from the same function when RD-6d draws them, with no new code.
8. **One click draws the page once.** Every widget of the control, and "Previous" and "Next" of every table, sets the page before the page is drawn again, so a change draws the page once, and a change of filter or sort returns the table to its first page. On the Data trace page such a change reads no file for the path row and reads the opened file once, and the calls file when there is one, as a page turn does. No table is kept in memory (issue 93). "Previous" and "Next" of the customer table called `st.rerun()` and now set the page in `on_click`, as pull request 98 did for the trace tables.

## In code terms

- `src/clvpipe/demo/tablecontrol.py` is new. `filter_sort_control(columns, rows, *, key, role, first_order, first_page, headings)` draws an `st.popover` with a `st.selectbox` for the sort, a horizontal `st.radio` for the direction, and per column a `st.text_input` or two `st.number_input` widgets side by side, each with `on_change=first_page`. It returns a `TableView` (the filters as `ColumnFilter` values, the sort column, the direction), or None when `filter_sort_offered(role)` is false or the table has no row.
- `viewed_rows(columns, rows, view)` applies `filtered_rows` and then the sort of `sorted_rows` to plain tuples. A number column is one that holds at least one number and nothing but numbers and missing cells (`number_columns`). The sort puts every row with a value through Python's stable `sorted`, then appends the rows with no value in file order.
- `view_line` and `cut_line` write the two lines. `cut_line(rows_held, rows_in_all, rows_withheld)` returns None unless the rows held and the rows withheld are fewer than the rows in all.
- `tracepage._table` now takes `role` and `withheld_rows`. It keeps the place of its heading with `st.empty()`, draws the control under the key `t_<table key>_<run_id>_view`, filters and sorts `table.rows`, pages the result with `page_rows`, and fills the heading last. The control's `first_page` is `functools.partial(_turn_page, state, 0)`. `render_trace` passes `cfg.role` and the table's withheld count.
- `app._customer_table` reads the split's rows from the extract as plain values (`_split_rows`), in hash-prefix order through `tablecontrol.sorted_rows`, draws the control under the key `cust_view_<dataset>_<run_id>_<split>` with the table's own headings, and shows the view line as a caption. "Previous" and "Next" call `_set_customer_page` in `on_click`, and the control's `first_page` sets page 1. When no row passes, the page says "No customer of this split passes the filter."
- `filter_sort_offered(role)` is true for every role but `local`, and true for `local` only while both entries of `SELLER_DECISIONS` read Closed. `test_rd10_the_decision_states_match_the_records_on_main` reads the UI-24 row of the demo `DECISIONS.md` and the text of Section 25.9 of the Stage 1 `DECISIONS.md`, and fails when either no longer says what `SELLER_DECISIONS` says.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/tablecontrol.py` | New: the control, `ColumnFilter`, `TableView`, `filter_sort_offered`, `is_missing`, `number_columns`, `filtered_rows`, `sorted_rows`, `viewed_rows`, `view_line`, `cut_line` |
| `src/clvpipe/demo/tracepage.py` | `_table` draws the control and takes `role` and `withheld_rows`; `render_trace` passes them; `FILE_ORDER`; module docstring |
| `src/clvpipe/demo/app.py` | `_customer_table` draws the control and the view line, its pager uses `on_click`; new `_split_rows`, `_set_customer_page`, `PREFIX_ORDER`, `NO_CUSTOMER_PASSES`; the docstring of `_table` and the card's caption no longer say that the table cannot be sorted |
| `tests/demo/test_rd10_filter_sort.py` | New, written first |
| `tests/demo/test_ui_10_seller_extract.py`, `tests/demo/test_ui_11_seller_upload.py` | Three comments that said "so nobody can re-sort it by spend" now say that the static table offers no download; no test code changes |
| `docs/stages/demo/HANDOVER.md` | Rows of `app.py` and `tracepage.py`; new rows for `tablecontrol.py` and the test file |
| `docs/stages/demo/BACKEND_FRONTEND_MAP.md` | Update line; a Section 5.1 row |
| `docs/stages/demo/DECISIONS.md` | A dated note under Section 16 that changes no initialled row |
| `docs/notes/2026-12-30-rd-10-filter-sort.md` | This note |

No file under `src/clvpipe/core`, `stage1` to `stage4` or `config` changes, and no package is added, removed or re-pinned. The control makes no network call and imports neither `clvpipe.core.sealed` nor `clvpipe.stage2.holdout`.

## Choices made within UI-24

- **"Every table opens in hash order" (point 2).** It is read as: each table opens in the order of its file, and no table is re-sorted when it opens. The synthetic `rfmt` table is in hash order within each split (`src/clvpipe/trace/features.py`, line 663, sorted by split, then by customer key), as on `main`. A forecast of `trace deploy` is sorted by customer key, then by horizon (`trace/results.py`, `_by_customer`). The customer table of the results pages opens in hash-prefix order within the split chosen, as before.
- **Text filters.** "contains" ignores case and matches the text the page shows for the cell. A cell with no value passes no filter that is set.
- **Number filters.** "from" and "to" both include their bound, and either may be left empty. A column of whole numbers, such as `x`, takes whole bounds; any other number column takes four decimal places, as the Stage 2 pages write a figure.
- **Sort of a text column.** It sorts by the text shown, so a sort by `customer_key` or by the prefix is hash order.
- **Ties.** Rows with an equal value keep the order of the file, up and down alike, as a stable pandas sort does.
- **"not available" is missing.** `trace deploy` writes a mean or a CLV that no customer has as "not available" (`policy.NOT_AVAILABLE`), so it sorts last and passes no number filter, as an empty cell does.
- **The cut line leaves out withheld rows.** A table's `rows_total` counts the rows hidden by the reporting cutoff (`policy.make_table`), and the withheld note names them. The cut line counts only rows that `ROW_LIMIT` left out.
- **Where the control sits.** Behind a "Filter and sort" button above the table, which opens a panel (`st.popover`), so a page with many tables stays short. The first build used an expander. On the run page that put an expander inside each step's own expander, and seven tests of `test_ui_21_run_page_traces.py` failed, since they check that the run page's expanders are exactly the traces of its rows. A popover is not an expander, so those tests pass unchanged, and no expander stands inside another. Each column's filter takes one line of the panel, with "from" and "to" side by side.
- **Names in the control.** On the results page the control and the view line name a column as the table heads it, "Average repeat spend (m_x)" and not `m_x_amt`. A trace table uses the column names of its file.
- **The Excel file.** The download beside a trace file is the Excel file the trace wrote, and it holds the whole table, not the rows the control shows. No new download is added.

## Out-of-date lines, not edited here

These lines were true when written and are now behind `main`. They are listed for their owners and not edited in this pull request.

- `docs/redefense/PANEL_COMMENTS.md`, line 38, the PC-10 row: "The sellers' tables wait for D8" and "No. The tables are fixed in hash order (UI-10)". D8 is decided (UI-24), and the tables now filter and sort.
- `docs/redefense/PANEL_COMMENTS.md`, line 75, the recommendation for D8: sellers sort on every column except the amounts. UI-24 allows the amounts, as Section 16 of the demo `DECISIONS.md` says.
- `docs/redefense/PLAN.md`, line 322, the D8 row: "In review (90)". Pull request 90 is merged and UI-24 is Closed. Lines 45 and 106 of the same file still list pull request 90 as in review.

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
- Full run: `ruff format --check .` (275 files already formatted), `ruff check .` (All checks passed), `lint-imports` (7 contracts kept, 0 broken) and `pytest -q -m "not local_data"`: 2134 passed, 42 warnings, all of them from the Stage 2 fit and gate tests.
- `git diff --stat backend-lock-4 -- src/clvpipe/__init__.py src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 src/clvpipe/stage3 src/clvpipe/stage4 config environment.yml conda-lock.yml` prints nothing. `backend-lock-4` is the newest backend tag, on this clone and on `origin`.
- No command was run with `--dataset ato` or `--dataset joenel`. The seller tests use the synthetic run's extract with its role set to `local`, and made-up rows.

## Not in this change

- **Issue 101.** The Pipeline run page still draws every step's trace on each click, the closed expanders included, so it still reads every trace file on each click, and so on each change of a filter or sort there. This change does not fix it.
- The tables of `trace validate` and `trace deploy` on the viewer (RD-6c). They get the control through `_table` with no new code.
- The seller trace tables (RD-6d). `render_trace` still shows counts only for a seller dataset.
- The lines listed under "Out-of-date lines".
