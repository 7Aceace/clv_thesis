# 2026-12-15 DEMO-UI Stage 2 results page (UI-18, proposed)

Stage: demo   Driver: Ecie   Reviewer: Andre   Branch: `feature/demo-stage2` (from `feature/demo-ui` at `f73f46f`)   PR: not opened; it waits for UI-18   Tag: none (after the frontend lock `defense-50`; see Timing)

## What changed, in plain words

The panel wants to see the results, and Stage 2 holds them. The viewer cannot run Stage 2: fits take far longer than a demo, and the backend is locked. So it shows the recorded reports that the manuscript and deck cite, copied unchanged.

1. `python -m clvpipe.demo stage2-extract --dataset <id> --to <demo data folder>` runs in the custodian's plain terminal, with the real data folder. It takes the newest Stage 2 reporting run of the dataset, and copies its report only when that run succeeded and the report on disk is the one the run recorded (the SHA-256 of its `report_json` artifact). There is no fallback to an older run. The copy, `stage2/<id>.json`, keeps the report unchanged with its SHA-256, run ID and commit, owner-only. It refuses if any full customer key of the main file appears in it. It copies a seller dataset (role local), `synthetic`, or a public one of UI-15 (roles benchmark and comparison: `online_retail_ii`, `pakistan`); not the CDNOW gate, and not `orii_bench`, which has no split. A local dataset meets the custodian guard before any file is opened. The target folder follows the rule of the seller extract.
2. A page "Stage 2 results" opens from the sidebar of the Results report, shown only when the folder holds a copy. It shows every value with its field path: the headline model and tier, the comparison with the baselines, the independence check and trigger, the run, then static tables of the errors, the classification scores and the fitted parameters. Floats show four places, as the report's own Markdown writes them. A short-tier report shows its same-data flag as a warning. Nothing is computed by the viewer.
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

No pipeline code changes. The import contracts are unchanged: the demo package already reads `clvpipe.stage2.gate`, and `stage2view` imports only `clvpipe.core` and the demo package itself.

## Decision

UI-18 is **Proposed** in `docs/stages/demo/DECISIONS.md`, Section 2 (row), Section 2.2 (changes to UI-1, UI-5, UI-6 and UI-8; UI-4 unchanged) and Section 9 (sign-off and the proposed FX-1 wording for conditions 3 and 5). The code waits on this branch, not pushed, until the decision has three sets of initials.

## Timing

Proposed on Tuesday 15 December 2026, before the frontend lock at 22:00 that day but after it in practice, since #36 must merge first. Section 9 asks the group to allow a merge after the lock, by the hard stop on Wednesday 16 December 2026, 18:00, or to drop it. If it is dropped, the defense shows the Stage 2 report files as they are.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/stage2view.py` | New: `write_stage2_extract`, `newest_report_run`, `recorded_report`, `check_copy`, `copy_names`, `read_copy` |
| `src/clvpipe/demo/__main__.py` | `stage2-extract` subcommand, through `extract(..., command="stage2-extract")` |
| `src/clvpipe/demo/app.py` | The Stage 2 results page (`_step_stage2`, `_stage2_panel`, `STAGE2_CARDS`), its link on step 1 and the results page, step 6 in `main`; "Later stages" text |
| `tests/demo/test_ui_5_viewer.py` | The page text it checks includes each tile's ⓘ text (field names moved there) |
| `tests/demo/test_ui_18_stage2_results.py` | New: 24 tests on a made-up Stage 2 run and report; no model is fitted |
| `docs/stages/demo/DECISIONS.md` | UI-18 row, Section 2.2, Section 9 |
| `docs/stages/demo/HANDOVER.md` | Code-map rows of `stage2view.py`, `__main__.py` and the UI-18 test |

## Checks

On 15 December 2026, in WSL, in a throwaway clone of `~/clv_dev` with the demo package and tests of this branch: `ruff format`, `ruff check`, `lint-imports` (4 kept, 0 broken), `pytest -q -m "not local_data and not public_data" tests/demo`: 189 passed (after the role fix), 190 after the look changes, 191 after the second round (a new test of the stepper line; the nav test now checks the Stage 2 lock and the Proceed button; `test_ui_5_viewer.py` reads the tiles' ⓘ text).

First try on Ecie's laptop, 15 December 2026, with the recorded public reports: `synthetic` was copied; `online_retail_ii` and `pakistan` were refused, because the roles were first written as "public" while the configs say benchmark and comparison. Fixed by taking the roles from `public.PUBLIC_ROLES`, with a test that pins each dataset's role. The copy refuses a report whose top-level keys differ from `build_report`'s, so a report recorded by an older version of `stage2/report.py` would be refused, not shown wrongly. The first try should be a public dataset.

## Questions for review

1. Should the seller datasets' Stage 2 figures be shown at all, or the public ones only? SD-117 covers the seller pages; this page shows only aggregate figures.
2. Is a merge after the frontend lock acceptable, and who reviews it by Wednesday?
