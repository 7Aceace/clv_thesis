# 2026-12-14 DEMO-UI Customer table a page at a time

Stage: demo   Driver: Ecie   Reviewer: Andre   Branch: `feature/demo-ui`   PR: 36   Tag: none (frontend lock `defense-50`, Tue 15 December 2026, 22:00)

## What changed, in plain words

After a Pakistan upload, opening the Results report froze the browser tab: the page could not be scrolled. The Stage 1 run had succeeded and the viewer's server was idle. The cause was the "Customers" card, which drew every customer of the chosen split as one static `st.table`: 40,377 rows for Pakistan's reporting split, all written into the page at once. The synthetic run and the seller datasets hold far fewer customers, so it had not shown before; `online_retail_ii` holds a few thousand.

The card now draws 50 rows at a time, with a page number to step through them and a line that says which rows of how many are shown. The rows stay in hash-prefix order and the table stays static, so nobody can re-sort it by spend (UI-10). The counts per split above the table are unchanged. The Seller results and Seller upload pages use the same card, so they page the same way.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/app.py` | `CUSTOMER_PAGE_ROWS = 50`; `customer_page` returns one page of the rows, the first or last page for a number out of range; `_customer_table` shows a page number when a split has more than 50 customers (`customer_page_<split>`) and the "Rows a to b of n" line |
| `tests/demo/test_ui_10_seller_extract.py` | The page test expects the first 50 prefixes; `customer_page` gives 50 rows at most, in order; an extract of 120 made-up prefixes is drawn 50 at a time, page 3 shows rows 101 to 120, and the table stays static; a split of 50 or fewer has no page number. `_page` steps the page inside the patched data folder |
| `docs/stages/demo/DECISIONS.md` | A dated paragraph under Section 6 |
| `docs/stages/demo/HANDOVER.md` | Code-map row of `app.py` |
| `docs/stages/demo/BACKEND_FRONTEND_MAP.md` | Test count in Section 5.1 |

## Checks

On 14 December 2026, in WSL: `ruff format --check`, `ruff check`, `lint-imports` (4 kept, 0 broken), and `pytest -q -m "not local_data and not public_data" tests/demo`: 166 passed.

## Decisions

None new. The change is how many rows are drawn at once, not what may be shown: UI-10, UI-11 and UI-15 stand as initialled.

## Questions for review

1. Is 50 rows a page right for the panel, or should it be fewer?
