# 2026-12-15 DEMO-UI Stage 2 results page (UI-18, Closed 24 December 2026)

Stage: demo   Driver: Ecie   Reviewer: Andre   Branch: `feature/demo-stage2` (from `feature/demo-ui` at `f73f46f`)   PR: 67 (base `main` since 23 December 2026; "not opened" until it was)   Tag: none (after the frontend lock `defense-50`; see Timing)

## What changed, in plain words

The panel wants to see the results, and Stage 2 holds them. The viewer cannot run Stage 2: fits take far longer than a demo, and the backend is locked. So it shows the recorded reports that the manuscript and deck cite, copied unchanged.

1. `python -m clvpipe.demo stage2-extract --dataset <id> --to <demo data folder>` runs in the custodian's plain terminal, with the real data folder. It takes the newest Stage 2 reporting run of the dataset, and copies its report only when that run succeeded and the report on disk is the one the run recorded (the SHA-256 of its `report_json` artifact). There is no fallback to an older run. The copy, `stage2/<id>.json`, keeps the report unchanged with its SHA-256, run ID and commit, owner-only. It refuses if any full customer key of the main file appears in it. It copies a seller dataset (role local), `synthetic`, or a public one of UI-15 (roles benchmark and comparison: `online_retail_ii`, `pakistan`); not the CDNOW gate, and not `orii_bench`, which has no split. A local dataset meets the custodian guard before any file is opened. The target folder follows the rule of the seller extract.
2. A page "Stage 2 results" opens from the sidebar of the Results report, shown only when the folder holds a copy. It shows every value with its field path: the headline model and tier, the comparison with the baselines, the independence check and trigger, the run, then static tables of the errors, the classification scores and the fitted parameters. Floats show four places, as the report's own Markdown writes them. A short-tier report shows its same-data flag in the info mark of the tier tile (a warning above the cards until 15 December evening). Nothing is computed by the viewer: the marks of item 7 pick among the recorded values and add no figure.
3. The "Later stages" card now says that recorded Stage 2 reports are on that page, and that fitted parameters of a demo run are not shown.

4. Look, asked by Ecie on the first try (15 December 2026):
   - No Stage 2 link on step 1 or at the top right of the Results report; the sidebar holds it.
   - The sidebar of both report pages: Ingestion, Pipeline run, then a "Stage 1" group (Results report) and a "Stage 2" group (Stage 2 results). The open page is marked across the full width of the sidebar, with the links to its cards under it; the other stage is one button. The "not built yet" lines left the sidebar (the "Later stages" card still says so).
   - Hover on a sidebar item is a light grey (#f5f6f8) across the full width.
   - The run ID at the bottom of the sidebar is plain black text, 12 px, with its field, not a card.
   - Each report page has a header above its cards: "Stage 1" with one line on what Stage 1 does, or "Stage 2".
   - The Stage 2 cards are white cards with grey tiles, as on the Stage 1 page.
   - Second look: the group labels and the run ID overlapped, because Streamlit pulls each markdown block up by 1rem for a paragraph margin these blocks do not have; the pull is turned off in the sidebar. The marked and hovered fills reach both edges of the sidebar through a same-coloured shadow that the sidebar clips (it adds its own side padding, so negative margins fell short). The run ID is fixed to the very bottom of the sidebar.

5. Look, second round, asked by Ecie on the evening of 15 December 2026 (checked on screen after each change):
   - Sidebar: Ingestion, Pipeline run and Results report form a vertical stepper. A done step is a navy (#0F172A, the top-bar colour) circle with a white tick, and the step you are on is a navy circle with a white centre. A line joins the markers, which sit at the left edge. Below the stepper come "▾ STAGE 1" (the open page: navy with white text, then its card links) and "▸ STAGE 2". The clicked card link is navy too. Links were renamed "Months and splits" and "Run details".
   - The step bar's done and current marks, and the Pipeline run ticks, are navy.
   - A "Proceed to Stage 2" button at the right of the STAGE 1 header opens the Stage 2 page. Until it is pressed, STAGE 2 in the sidebar is grey and cannot be clicked, with the tooltip "Proceed to Step 2". A new synthetic build or upload locks it again. The button shows only when the folder holds a Stage 2 copy.
   - The subtitle under each page title is gone. The dataset tag ("synthetic", "seller upload", "public upload") sits at the far right of the title line, in black.
   - The page source line under each stage header, the Stage 2 provenance line, each tile's field line and each table's source line are now ⓘ marks that show the same text on hover (UI-5 as amended, proposed in DECISIONS Section 2.2). A tile's ⓘ is at its bottom right.
   - Sizes: page title 32 px; stage name 26 px, upper case; stage description 15 px; card titles 20 px bold; tile labels 15 px black; tile values 25 px. The space above a card's title is 22 px, the same as inside the card.
   - The small kicker above each page title is hidden on every page (kept for screen readers). The back link moved above the title as "← Back to step 1", on Results, Pipeline run, Stage 2 and Seller results.
   - The top-bar text at the right of the Stage 2 page reads "Stage 2 results · recorded report only".

6. Look, third round, asked by Ecie on 15 December 2026 (items 12 to 15 of her list):
   - The hover fill of a sidebar item and of a card link is #E0E9FB.
   - The run ID at the bottom of the sidebar is an ⓘ mark after its label; it shows the run ID and its field on hover, opening upward.
   - The Stage 2 page is laid out as the Stage 1 report: the step bar, "Results report" with the dataset at the far right of its line (a choice of dataset in its place when the folder holds more than one copy), then the STAGE 2 header and its cards.
   - Every table: title 18px (was 15px); the header row navy with white names, 15px (was 12px), first letter in capitals; values 15px (was 14px) black; every second row grey (#f1f5f9); corners 3px (were 10px).

7. Look, fourth round, asked by Ecie on 15 December 2026 (her lists 1 to 5):
   - List 1: the dataset tag sits right after the page title, 14px from it, in dark orange (#A83500), 32px semibold, the title's size, written "Synthetic", "Seller upload" or "Public upload" (was 16px medium black lower case at the far right; tried in #FF5F15 at 18px, then #762500).
   - List 2: the `share_x0` column of the splits table is marked: its heading in the banner's orange (#FF5F15) with white text, its cells light orange (#FFE8DB). Table cells stay on one line, so a wide table scrolls sideways; the splits table is wider than the card and `share_x0` is its eleventh column.
   - Lists 3 and 4: the tiles "headline model", "Pearson r" and "independence passed" on the Stage 2 page are light orange (#FFE8DB) with a 1px #FF5F15 edge.
   - List 5: the tiles of every card are laid out in rows, so the tiles of a row line up and are as tall as the tallest (the Run cards, where the commit wraps, were uneven).
   - List 6: the error tables mark the lowest MAE, bold on light orange. RMSE and Spearman were marked at first and then unmarked (fifth round): the long tier's freeze picks the lowest MAE, RMSE only breaks an exact tie, and Spearman decides nothing (Stage 2 DECISIONS T7), so marking them pointed at other "winners". "mae" and "rmse" are headed MAE and RMSE. The marks only pick among the recorded values (`stage2_best`); on a tie every tied row is marked.
   - List 7: the classification table marks the highest balanced accuracy the same way. A report recorded before S2.4b (13 December 2026, `871d1c2`) has no balanced accuracy, so nothing is marked; the `online_retail_ii` copy on Ecie's laptop is such a report (commit `d2ff6af`, 11 December).
   - List 8: the yellow short-tier warning is gone; the flag is in the tier tile's info mark. The Stage 2 page has no dataset choice: it shows `synthetic` after a build and the uploaded dataset after an upload, and says so when the folder holds no copy of it. "Proceed to Stage 2" and the sidebar's Stage 2 item show only when that copy is there.
   - List 9: the grey footer text ("Demo viewer for the defense. On these two steps ...") is removed from every page.
   - List 10: the two source lines of the "Before and after Stage 1" card are info marks after the two table titles. "Show 5 other rows" is kept for now (question to Ecie).

8. Look, fifth round, asked by Ecie on the night of 15 to 16 December 2026 (after a safety check: main had moved to `c172101`, S2.2 MAP convergence, which touches no demo file):
   - Marked tiles have a 2px edge. "gate passed" is green (#E4F8EB, 2px #76DD9D edge) when the gate passed.
   - Pipeline run: each step's report value (steps 2 to 5) is dark orange (#A83500, semibold), as the data name after the title, and its field is an info mark after it; the source lines under the steps and after R5 are gone, so every row is one line. Steps 1 and 6 are fixed words, not report values, and stay black. The run's outcome ("Stage 1 run ... succeeded.") is the last line of the steps card, in green, in place of the green box under it; R5 closes the cleaning step with the line between steps.
   - "Show 5 other rows" is a small button at the right of the sample card.
   - Customers card: the count of each split is a marked tile at the right of the title; a page is 10 rows (was 50), with "Rows 1 to 10 of N" and "Previous" and "Next" buttons at the right, in place of the page number; the split is a choice only when the extract holds more than one (a short tier has its reporting split only; a long tier has selection and reporting; the adversarial split has no calibration customers).
   - The Results report of an upload names its dataset after the title (for example online_retail_ii), not "Public upload" or "Seller upload".
   - The step you are on is the banner's orange (#FF5F15) in the step bar and in the sidebar's stepper; steps done stay navy.
   - Each page is drawn in its own container (`page_<step>`), so the cards of the page before go at once when the page changes. Streamlit keeps the elements of the last run, greyed, until the new run writes over them; that showed the Stage 2 cards under the Stage 1 header for a moment.
   - Upload page: the mark is an upload tray with an arrow; the title is "Drop or Upload your files" for every dataset; a public dataset's line names its one file only (the pinned SHA-256 is still checked; the line about it is gone). A seller dataset keeps its line on the file names (UI-12).
   - Ingestion page: the build box shows a new mark (a file, an arrow and its dashed copy) over its centred title "Build the synthetic export"; its line of text is gone.
9. Column names, asked by Ecie on 16 December 2026 ("it depends on the context, like mae, it has to be capital"): every table shows its column names with spaces for underscores and a capital first letter only (`heading`); abbreviations are capitals (MAE, RMSE, TP, FP, TN, FN, ID), so `rows_removed` reads "Rows removed" and `split_id` "Split ID". A part in brackets keeps the report's symbol, as "(t_x)". The table header no longer uses CSS `capitalize`, which made every word a capital. The "Before: as uploaded" table keeps the file's own column names. Only the shown names change; no value does.
10. Look, sixth round, asked by Ecie on 16 December 2026:
   - Tables: a value or name stays on one line (Streamlit wraps each cell's text in a block that set its own wrapping, so the earlier rule on the cells did not hold); a table wider than its card scrolls sideways, as the splits table does.
   - Upload card: the drop zone keeps its empty height (102px) when a file is chosen, so the card does not shrink.
   - Pipeline run: each step row has 10px above and below (was 8px); R5 has 14px under it before the line, as R1 has space above it. During a run the two slots under the steps are written empty at once: the upload card's "Start", greyed, had stayed there until the run and the read of the sample rows ended.
   - Customers card: the text reads "One row per customer, named by the first 12 characters of a keyed hash." in black, without "(UI-10)"; the source moved into an info mark after the title; the count tile reads "Reporting customers" (16px bold, was 15px) over its number (27px, was 25px); "Rows 1 to 10 of N" is black and 16px (was 14px grey); "‹ Previous" and "Next ›" are text buttons of 16px (were 13px boxed buttons), in the same columns.
   - The column the viewer adds to the uploaded rows reads "After Stage 1" (was "after Stage 1", capitalised by the header style that the column names change removed).
   - The build card's title and button read "Build synthetic dataset" (were "Build the synthetic export"), chosen by Ecie on 16 December 2026 to match "Upload a dataset". The first run step, which builds the export, keeps its name. Only UI-3's button name changes; what the button does is unchanged.
11. The UI-18 row in `DECISIONS.md` is reworded to match the page, on 16 December 2026, before any initials: the short-tier flag is in the info mark of the tier tile (it said "as a warning"); the page shows the session's dataset with no choice; "Proceed to Stage 2" also opens it. What UI-18 allows is unchanged.
12. Look, seventh round, asked by Ecie on 16 December 2026, after checking the viewer:
   - Every mark is the green of a passed gate (#E4F8EB, 2px #76DD9D edge on a tile); the marked column's header is dark green (#15803D). Marks were orange (#FFE8DB, 2px #FF5F15). Orange stays for the step you are on and the banner.
   - The error tables mark the whole row of the predictor with the lowest MAE, in both the reporting- and selection-origin tables; its MAE stays bold. The classification table marks the whole row of the highest balanced accuracy the same way.
   - A value read from the data is blue (#1D4ED8, the viewer's own blue): the dataset name after the page title and the result of each run step (was dark orange #A83500). Green stays for Done and the ticks, so a result does not read as a state.
   - The Pipeline run page's card text names the dataset of the run it shows; it said "synthetic" after a public or seller upload too.
   - The dataset name after "Results report" is bold (700; was 600).
   - Every page's banner is "Demo only." and one plain sentence, with no decision IDs: synthetic "Made-up data. A run here is a practice run, not a result of the study."; public upload "Public data. A run here is a practice run, not a result of the study."; seller upload "Seller data, on the custodian laptop only. Type the dataset ID in the terminal when asked, and stop the viewer (Ctrl+C) when done."; seller results "Seller results, shown under the NDA. Each customer is a short hash."; Stage 2 "Recorded Stage 2 results, shown as saved. The viewer does not run Stage 2." "Demo only." used to lead the synthetic banner only, and the banners cited UI-8, UI-15, UI-18, SD-117, SD-118 and S4.6. The top bar still labels the app "Demo viewer" (UI-1), and no rule of what is shown or read changes.

No pipeline code changes. The import contracts are unchanged: the demo package already reads `clvpipe.stage2.gate`, and `stage2view` imports only `clvpipe.core` and the demo package itself.

## Decision

UI-18 is **Closed** since 24 December 2026 (it was Proposed until then) in `docs/stages/demo/DECISIONS.md`, Section 2 (row), Section 2.2 (changes to UI-1, UI-5, UI-6 and UI-8, and since 24 December 2026 the look of UI-14 and UI-17; UI-4 unchanged) and Section 9 (sign-off and the FX-1 wording for condition 5, now in `FREEZE_EXCEPTION.md`; the proposed change to condition 3 passed unused). The code is on this branch, pushed as pull request 67, and may merge once it has passed its review (D1, item 5). It said "not pushed" until the branch was pushed.

## Timing

Proposed on Tuesday 15 December 2026, before the frontend lock at 22:00 that day but after it in practice, since #36 must merge first. Section 9 asks the group to allow a merge after the lock, by the hard stop on Wednesday 16 December 2026, 18:00, or to drop it. If it is dropped, the defense shows the Stage 2 report files as they are.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/stage2view.py` | New: `write_stage2_extract`, `newest_report_run`, `recorded_report`, `check_copy`, `copy_names`, `read_copy` |
| `src/clvpipe/demo/__main__.py` | `stage2-extract` subcommand, through `extract(..., command="stage2-extract")` |
| `src/clvpipe/demo/app.py` | The Stage 2 results page (`_step_stage2`, `_stage2_panel`, `STAGE2_CARDS`), opened from "Proceed to Stage 2" and the Results report sidebar (the link on step 1 was dropped in the first look round, item 4), step 6 in `main`; "Later stages" text |
| `tests/demo/test_ui_5_viewer.py` | The page text it checks includes each tile's ⓘ text (field names moved there) |
| `tests/demo/test_ui_18_stage2_results.py` | New: a made-up Stage 2 run and report; no model is fitted. 24 tests when first written; 45 since 24 December 2026, counting each parameter (sections below) |
| `docs/stages/demo/DECISIONS.md` | UI-18 row, Section 2.2, Section 9 |
| `docs/stages/demo/HANDOVER.md` | Code-map rows of `stage2view.py`, `__main__.py` and the UI-18 test |

## Checks

On 15 December 2026, in WSL, in a throwaway clone of `~/clv_dev` with the demo package and tests of this branch: `ruff format`, `ruff check`, `lint-imports` (4 kept, 0 broken), `pytest -q -m "not local_data and not public_data" tests/demo`: 189 passed (after the role fix), 190 after the look changes, 191 after the second and third rounds, 193 after the fourth (a test of `stage2_best` and one of the page without a dataset choice) and after the fifth (the customer pager tests now step with Next and expect 10 rows a page), 194 after the column names on 16 December 2026 (a test of `heading`; the tests that read a table by column name use the shown names), 194 after the sixth round (the pager test also finds the customers source in its info mark; the split is read from the "Reporting customers" tile) (second round: a new test of the stepper line; the nav test now checks the Stage 2 lock and the Proceed button; `test_ui_5_viewer.py` reads the tiles' ⓘ text).

First try on Ecie's laptop, 15 December 2026, with the recorded public reports: `synthetic` was copied; `online_retail_ii` and `pakistan` were refused, because the roles were first written as "public" while the configs say benchmark and comparison. Fixed by taking the roles from `public.PUBLIC_ROLES`, with a test that pins each dataset's role. The copy refuses a report whose top-level keys differ from `build_report`'s. That does not refuse every report of an older `stage2/report.py`: a report recorded before S2.4b (13 December 2026, `871d1c2`) has the same top-level keys and is copied and shown, with `n/a` for the scores it lacks, so its classification table marks nothing (item 7, list 7). Corrected on 24 December 2026 (Ayes, pull request 67): it said such a report "would be refused, not shown wrongly". The first try should be a public dataset.

## Fix of 22 December 2026, after the defense

Andre found (pull request 67, comment of 22 December 2026) that at `9875409`, `stage2view._customer_keys` caught every error and returned an empty set. On a locked main file, an I/O error or a schema mismatch, the full-key check then passed without checking, and the copy was written with nothing logged. Every `stage2-extract` run at the defense used `9875409`; `FREEZE_EXCEPTION.md`, "Dates and outcome (22 December 2026)" (pull request 36), records which.

- `_customer_keys` now returns an empty set only when the main file has no `customer_calib` table (`sqlite3.OperationalError`, "no such table"), and raises every other error, so nothing is written. It has a type hint, a docstring and a `Basis:` line.
- `test_ui_18_customer_keys_raises_every_error_but_a_missing_table`: no table gives an empty set; a `customer_calib` without `customer_key` raises; a closed connection raises.
- `test_ui_18_a_copy_that_would_hold_a_full_key_is_not_written`: a made-up key equal to the run ID, which every copy holds, makes the copy refuse, and no `stage2/` folder is made. Before this, no test removed the full-key check and failed.
- Made now, before D1 of the redefense plan, at Ayes's request (pull request 36, comment of 22 December 2026). The commit comes after `9875409`, so the record of what ran at the defense stays exact. UI-18 is not reworded: it already says the copy refuses when a full key appears.

Checks, 22 December 2026, WSL, on a copy of this branch: `ruff format --check .` and `ruff check .` pass; `lint-imports`, 4 kept, 0 broken; `test_ui_18_stage2_results.py`, 29 passed; `pytest -q -m "not slow and not local_data and not public_data" tests/demo`, 196 passed. With `except Exception: return set()` put back, the first new test fails; with the full-key check removed, the second fails.

## Questions for review

1. Should the seller datasets' Stage 2 figures be shown at all, or the public ones only? SD-117 covers the seller pages; this page shows only aggregate figures.
2. Is a merge after the frontend lock acceptable, and who reviews it by Wednesday?

## Update, 23 December 2026, after pull request 36 merged

- **Merged in:** `feature/demo-ui` at `ce8473f`, which pull request 36 put on `main` squashed (`d17f05c`, the same tree), then `main` itself, taking no file. Against `main`, this pull request now shows only its own changes.
- **Conflicts.** `app.py`: the banners take `main`'s text (Ecie, 23 December 2026), so the synthetic, seller, public-upload and seller-upload banners are UI-1's again, with "Not S4.6, not Figure 3.8."; the short texts of 16 December are dropped. `DECISIONS.md`: UI-18, Section 2.2 and Section 9 sit beside UI-19, UI-20, Section 2.3 and Sections 10 and 11.
- **Code and tests that follow the banner choice.** `STAGE2_BANNER` ends with "Not S4.6, not Figure 3.8.", and `test_ui_1_every_banner_says_not_s4_6_not_figure_3_8` covers it. `test_ui_5_viewer.py`, `test_ui_11_seller_upload.py` and `test_ui_15_public_upload.py` check `main`'s banner text again; the check that no banner names a decision ID is dropped, because UI-1's banners do. The "Demo only." lead on every page stays.
- **Documents.** The UI-18 row says how it sits with SD-127 and UI-19: the aggregate report only for `ato` and `joenel`, their per-customer results on the Seller results page, no download (SD-127 point 8; every table is `st.table`), and the full-key fix of `0ea016c`. Section 2.2: the "Text now" of UI-1, UI-5 and UI-6 as UI-19 reads them; UI-6 redrafted so it no longer says forecasts are never shown; the look row on the banners. Section 9: a dated note that the 16 December deadline passed and D1 item 5 sets the merge. UI-18 stays Proposed, all three initials pending.
- **Checks** (WSL, on a copy of the merged tree): `ruff format --check .` (215 files) and `ruff check .` pass; `lint-imports`, 4 kept, 0 broken; `tests/demo -m "not slow and not local_data"`, 210 passed, 1 deselected.
- **Not recorded yet:** the look of the Pipeline run page as this branch draws it (the step rows and their spacing, the step values in colour, the source lines turned into info marks) differs from UI-14 and UI-17 as written. Section 2.2 records the info marks under UI-5 but has no UI-14 or UI-17 row.

## Second review, 24 December 2026

Andre reviewed `0f8932b` (pull request 67, comment of 24 December 2026) and asked for two fixes before merge, and one optional change.

- **1. A fit that did not converge could be marked best.** `app.stage2_best` picked the lowest MAE or the highest balanced accuracy without looking at `converged`. Stage 2 still scores a fit that did not converge when its parameters are usable, but selection lets only converged fits compete (`stage2/selection.py`, `_converged`), so the green row could be a model the freeze excludes. Now a row whose `converged` is false is never picked; a baseline, whose `converged` is null, stays a candidate. The classification table gains the `converged` column, so a reader can see why a row with the best score is not marked. The UI-5 look row in Section 2.2 says so, and that the mark is the best value of its table, not the freeze's choice.
- **2. The full-key check read only `customer_calib`.** UI-18 says the copy is refused "if any full customer key of the main file appears in it", but a customer who first buys in the holdout has no `customer_calib` row. `stage2view._customer_keys` now reads the keys of every table of the main file that has a `customer_key` column (Andre's second option), from `sqlite_master` and `PRAGMA table_info`. The sealed file is not opened. A `customer_calib` table without the column is refused, and any database error is still raised, so the check never passes without checking. UI-18 needs no new wording: the code now does what it says.
- **3. Not made: `check_copy` does not verify `report_sha256` (optional).** `check_copy` checks only that the hash has the right form. The hash itself is checked once, by `stage2-extract`, against the run's `report_json` artifact, before the copy is written. A copy edited later in the demo folder would still be shown with its original hash. The copy is written owner-only (mode 600) into the demo folder, which only the member's own account can write, so the risk is low. Left out by Ecie's choice of 24 December 2026, recorded here as a known limit. If it is made later, `check_copy` writes `report` again as `stage2/report.py` `write_report` does (`sort_keys=True`, `indent=2`, `ensure_ascii=False`, `allow_nan=False`, and a final newline) and compares the SHA-256.
- **Tests, written first and seen to fail on `0f8932b`:** `test_ui_18_a_model_that_did_not_converge_is_never_marked_best`, `test_ui_18_the_classification_table_shows_converged`, `test_ui_18_customer_keys_reads_every_table_with_a_customer_key` (a key held only in `customer_full_features` and `forecast` is found, a quoted table name is read, a table with no `customer_key` is skipped), and `test_ui_18_customer_keys_raises_every_error_but_a_missing_table`, which now expects the refusal for a `customer_calib` without the column.
- **Still open:** UI-18 is Proposed. Ayes and Andre initial Section 9, then Ecie, so the final text is initialled once; then the pull request may merge (D1, item 5).

## Third review, 24 December 2026

Andre reviewed `4908240` (pull request 67, comment of 24 December 2026) and approved it: points 1 and 2 of the second review are fixed, point 3 may stay a recorded limit, and no new problem was found. CI passes.

- **Initials.** Andre accepts UI-18, the changes in Section 2.2 and the FX-1 wording in Section 9, with no objections, and asked Ecie to enter the initials. They are in Section 9, dated 24 December 2026. Ayes initials next, then Ecie.
- **Windows.** Andre ran `tests/demo` on Windows: 210 passed and 4 failed, all from platform assumptions in the tests, not from this change. Three tests (in `test_ui_10`, `test_ui_11` and `test_ui_18`) expect mode `0600`, which Windows does not apply, and `test_ui_4_default_data_folder_refused` sets `HOME`, which `Path.home()` ignores on Windows. CI runs on Linux, where all pass.
- **Known limit, for a separate issue.** "Owner-only" is not enforced on a Windows custodian laptop, where files inherit the folder's permissions. This holds for the Stage 2 copy here and for the seller extract and upload already on `main`, so point 3 above leans on a protection Windows does not give. Until it is handled, a custodian on Windows keeps the demo folder where only their own account can open it, for example on the Linux side of WSL.

## Fourth review, 24 December 2026

Ayes reviewed `0c642a8` (pull request 67, comment of 24 December 2026), requested changes and held the initials. Each point was checked against the code before it was fixed.

Text (DECISIONS Sections 2, 2.2 and 9):

- **1. UI-14 and UI-17.** Both are Closed, and the Pipeline run page of this branch no longer matches them: each step's value is blue with its field in an ⓘ mark, where `main` puts the field on a second line, and the source lines after R5 and under the sample tables are ⓘ marks. Section 2.2 now has a look row for each, with the text now and the proposed reading; the holds are unchanged.
- **2. Which table marks which score.** The look row said that the error tables mark the highest balanced accuracy and the lowest MAE. The error tables mark the lowest MAE, and the classification table the highest balanced accuracy. Corrected.
- **3. "Each report value".** `accuracy`, `f1` and `independence_check.reason` were not shown. The classification table now shows Accuracy and F1 (`app.STAGE2_CLASS_COLUMNS`), and the Checks card has an "independence reason" tile. A few fields are still not shown, since they are IDs or repeat a shown value. The UI-18 row now names them in place of "each report value". The list was completed in the fifth review, below.
- **4. The FX-1 wording.** In synthetic mode the sidebar of the Stage 2 page calls `source.newest_report`, which reads the main file and Stage 1 report of `synthetic`, and shows its refusal when the newest Stage 1 run failed. The wording now says so. It said the page reads `stage2/<id>.json` "only".

Code (`src/clvpipe/demo/app.py`):

- **5. Back after an upload.** "Back to step 1" on the Stage 2 page set `step = 1`, the synthetic build page, after an upload too. It now uses `_ingest_step()`, as the Results and Pipeline run pages do.
- **6. The independence mark.** The "Pearson r" and "independence passed" tiles were green whatever the check said, so a failed check ("no") or a missing one ("n/a") looked like a passed gate. `stage2_mark` now marks them only when `independence_check.passed` is true; the headline model is always marked, and "gate passed" is green only when the gate passed, as before.
- **7. The customer pager.** The page number is a plain session key (`customer_page_<split>`), set by "Previous" and "Next", so it outlived its page: the table reopened at rows 21 to 30. On `main` it was a widget, which Streamlit drops with its page. `main()` now drops every `customer_page_*` key when the step changes (`shown_step`), so the table opens at row 1, and keeps them while the page stays open.
- **8. Rules with no test.** The Stage 2 lock is now set in one place: the Pipeline run page locks Stage 2 when a new run starts, a build or an upload. It was set by the build and upload buttons, which only open that page.

Tests (`tests/demo/test_ui_18_stage2_results.py`), written first; 8 failed on `0c642a8` and all pass now:

- `test_ui_18_back_opens_step_1_of_the_session` (synthetic opens step 1, an upload step 4);
- `test_ui_18_a_new_run_locks_stage_2_again` (a build and a public upload, each stopped at once by a test stub, so nothing is written);
- `test_ui_18_the_customer_page_starts_again_when_the_page_changes`;
- `test_ui_18_independence_is_marked_only_when_it_passed` (passed true, false and missing);
- `test_ui_18_the_page_shows_accuracy_f1_and_the_independence_reason`.

These pass on `0c642a8` too, since they test rules that already held:

- `test_ui_18_after_an_upload_the_page_shows_the_uploaded_dataset_not_synthetic`;
- `test_ui_18_extract_refuses_a_report_of_another_shape_or_run` (an extra key, a missing key, another run ID).

With the session's dataset, the lock and the two checks of `recorded_report` taken out together, as Ayes did, 6 tests fail: the session-dataset test, both re-lock tests and all three refusal tests. The made-up report gains `f1` and an independence reason, as `stage2/report.py` writes them.

Documents:

- `app.py` docstring: "Back to step 1" is right above the title. The Stage 2 page opens from "Proceed to Stage 2" and the sidebar, not from step 1. The sidebar has no "not built yet" lines. A new run locks Stage 2 again, and the sidebar reads Stage 1 in synthetic mode. The comments on the dataset tag and the step values said "dark orange" for what is blue since the seventh round.
- `HANDOVER.md`: "Back to step 1" is above the title, and the UI-18 test row covers the new tests.
- `BACKEND_FRONTEND_MAP.md`: the `stage2 report` row says the recorded report reaches the Stage 2 page once this pull request merges, with a dated note.
- This note: the PR line, "not pushed", the test count and the claim on older reports (Checks, "First try") are corrected where they stand.

Checks, 24 December 2026, WSL, in the worktree of this branch:

- `ruff format --check .` (232 files) and `ruff check .` pass.
- `lint-imports`: 6 kept, 0 broken.
- `test_ui_18_stage2_results.py`: 45 passed.
- `pytest -q -m "not local_data" tests/demo tests/trace`: 354 passed.
- No file under `src/clvpipe/core`, `stage1`, `stage2` or `config` changes.

Andre agreed with the review (pull request 67, comment of 24 December 2026, 06:13 UTC): he confirmed points 1, 2, 3, 5 and 6 and the sidebar part of point 4 at `0c642a8`, found no test of the `stage2-extract` refusals either, and named point 6 as the one that matters most, since a failed or missing independence check must not look like a passed one in front of the panel. He withdrew his approval of `4908240` and asked that his row in Section 9 be set back to pending; it is.

## Fifth review, 24 December 2026

Andre reviewed `2b5f5e4` (pull request 67, comment of 24 December 2026, 06:23 UTC). He approved the code once CI was green; CI passed on `2b5f5e4`. He held his initials for one text fix.

- **The list of fields left out was incomplete.** The UI-18 row said the page "leaves out only" the fields it named, but the page does not show these `freeze` fields either: `rule`, `evidence`, `git_commit`, `created_at`, `run_id`, `selected_fit_id` and `flagged_same_data`. The row now names them, and the sentence also covers the freeze's own record (its rule, evidence, commit, date and run). They are not added to the page.
- **Checked against the whole report.** `build_report` and `_read_freeze` of `stage2/report.py` on `main` were compared with every field the page shows (`app.STAGE2_CARDS`, the table columns and the skipped-models line). Beyond Andre's list, the `flagged_same_data` of `trigger`, `independence_check` and `baseline_comparison` were not named either. The row now names every `flagged_same_data`, whose value the tier tile shows.
- **Docstring.** `app._step_stage2` still said that the page reads `stage2/<id>.json` "only" and shows "every value". It now says that the page takes its Stage 2 figures from that file, that the fields left out are named in UI-18, and that the sidebar reads Stage 1 in synthetic mode.
- **Windows.** Andre ran `tests/demo` on Windows at `4df8e9f`: 223 passed, 4 failed, the four of issue 77.

## Ayes's initials, 24 December 2026

Ayes checked `d721b77` (pull request 67, comment of 24 December 2026, 06:39 UTC) and cleared the request for changes:

- All eight points of the fourth review are fixed, and so is the sentence Andre raised.
- The UI-18 tests pass: 45, with ruff and lint-imports clean, run at `2b5f5e4`, since `d721b77` changes wording only. The UI-5, UI-10 and UI-17 tests also pass: 60.
- On the `0c642a8` code, 8 cases of the new tests fail. With the session's dataset, the lock and the two `recorded_report` checks removed, 6 fail. Both match the numbers above.
- Back from Stage 2 returns to the upload page, the independence tiles are marked only when the check passed, and the customer table reopens at its first rows.
- The "leaves out only" list matches the report's fields.

Ayes initials UI-18, Section 2.2 and the FX-1 wording as they read at `d721b77`, with no objections, and asked Ecie to enter the initials. They are in Section 9, with a link to that comment. CI passed on `d721b77`.

## Andre's initials, 24 December 2026

Andre checked `d721b77` (pull request 67, comment of 24 December 2026, 06:42 UTC). The UI-18 row names every report field the page leaves out, including the three `flagged_same_data` fields he had not listed. The only code change is a docstring. He approved the code once CI was green on that commit; it passed.

Andre accepts UI-18, the changes in Section 2.2 and the FX-1 wording as they read at `d721b77`, with no objections, and asked Ecie to enter the initials. They are in Section 9, with a link to that comment. If any of that text changes again, Andre is asked to confirm before his initials are kept.

## Ecie's initials, 24 December 2026

Ecie, the proposer, initials UI-18, the changes in Section 2.2 and the FX-1 wording last, on the same text as Ayes and Andre (`d721b77`), with no objections. Section 9 now holds three sets of initials. The status changes that follow from it (UI-18 Closed, the FX-1 wording in `FREEZE_EXCEPTION.md`, and the "proposed" labels) are a separate commit, so the initialled text itself stays as it read at `d721b77`. The pull request may merge after it (D1, item 5), by `redefense-lock`, Wednesday 6 January 2027, 12:00.

## UI-18 Closed, 24 December 2026

With three sets of initials in Section 9, UI-18 is Closed. This commit changes the status only; the initialled text is the one at `d721b77`, and Andre asked to confirm again before his initials are kept if that text changes, which this commit does not do.

- `DECISIONS.md`: the UI-18 row reads Closed; the status paragraph at the top says so; a line under the Section 9 table says that UI-1, UI-5, UI-6, UI-8, and the look of UI-14 and UI-17, read as Section 2.2 proposes, and that the change to condition 3 proposed for 16 December 2026 passed unused.
- `FREEZE_EXCEPTION.md`: a section "Amendment of 24 December 2026: the Stage 2 results page (UI-18)" adds the Section 9 wording, word for word, at the end of condition 5; the note under the conditions and "Consequences" point to it.
- "Proposed" labels of UI-18 removed in `stage2view.py`, `__main__.py`, the `app.py` docstring, the UI-18 test docstring, `HANDOVER.md` and the title of this note. Docstrings only; no code changes.
- Not changed: `docs/redefense/PLAN.md` and `docs/stages/stage1/DECISIONS.md` (Section 25) still say "UI-18, proposed". Both are on `main` and outside this pull request's documents, so a later documents pull request updates them after this one merges.

Next: pull request 67 merges after its review (D1, item 5), by `redefense-lock`, Wednesday 6 January 2027, 12:00. Merging is the group's step; the pull request is not merged from this branch.
