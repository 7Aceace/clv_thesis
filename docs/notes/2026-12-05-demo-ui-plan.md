# 2026-12-05 DEMO-UI Plan for a minimal Stage 1 and Stage 2 demo viewer (revised 2026-12-07)

Stage: 1 and 2 (demo only)   Driver: Ecie (proposed, pending initials)   Reviewer: Andre (proposed, pending initials)   Branch: `docs/demo-ui-plan` (this plan); code on `feature/demo-ui`   PR: 33 (plan), 36 (code, `feature/demo-ui`)   Tag: none

Status: **Proposed.** The defense is on Wed 16 or Thu 17 December 2026 (day to be confirmed), with a backend lock on Wednesday 9 December, 18:00, and a frontend lock on Friday 11 December, 18:00: confirmed in the meeting (reported by Ecie); SC-1 initialled by all three on 7 December 2026 (pull request 38, not yet merged). The viewer is frontend work: it is merged by Sat 12 Dec 2026 22:00 (SC-1, as amended on 9 December 2026, pull request 46), or dropped (FX-1, condition 3). Correction of 22 December 2026: the second SC-1 amendment (pull request 49) moved the frontend lock to Tuesday 15 December 2026, 22:00, and the defense was on Thursday 17 December. That lock passed with the viewer unmerged (`FREEZE_EXCEPTION.md`, "Dates and outcome (22 December 2026)"). Answers recorded for FX-1 option b: Ecie yes; Ayes yes (7 December 2026, comment on pull request 33); Andre yes (7 December 2026, asked Ecie to enter the initials). FX-1 and UI-1 to UI-9 are initialled by all three (Ayes and Andre filled in by Ecie at their request).

## What changes, in plain words

A small Streamlit page shows the Stage 1 report of a synthetic run, field by field, each with its field name, and the CDNOW gate table when the demo folder holds a valid gate pass. A button builds the synthetic export and runs Stage 1 on it. There is no upload, and no real seller data can reach the page.

This is the scope initialled on 7 December 2026, kept as history. On 8 December 2026 the group widened the viewer to seller data (SD-117 to SD-119, pull request 37): on a custodian laptop, a "Seller results" page shows a seller's extract (UI-10) and a "Seller upload" page takes the raw `ato` or `joenel` export and runs Stage 1 on it (UI-11, UI-12). FX-1 conditions 5, 6 and 8 are amended to match (`FREEZE_EXCEPTION.md`, "Amendment of 8 December 2026").

## Files

| File | Created or changed | Job |
|---|---|---|
| `docs/stages/demo/FREEZE_EXCEPTION.md` | Created | FX-1: option b, the conditions, the frontend-lock deadline, the SD-116 amendment, sign-off |
| `docs/stages/demo/DECISIONS.md` | Created | UI-1 to UI-9, current dependencies, sign-off |
| `docs/notes/2026-12-05-demo-ui-plan.md` | Created | This note |
| `docs/stages/demo/HANDOVER.md` | Created | Code map and How to run (stub until the code merges) |
| `src/clvpipe/demo/__init__.py` | Created (code PR) | Package docstring: what the viewer is and is not |
| `src/clvpipe/demo/source.py` | Created (code PR) | Refusals (UI-3, UI-4), the newest Stage 1 run and its report (UI-5), the gate rows through `require_gate` (UI-6), build and run |
| `src/clvpipe/demo/figures.py` | Created (code PR) | Every shown figure as a label and a report field |
| `src/clvpipe/demo/app.py` | Created (code PR) | The Streamlit page |
| `src/clvpipe/demo/__main__.py` | Created (code PR) | `python -m clvpipe.demo`: 127.0.0.1, usage statistics off |
| `tests/demo/test_ui_3_refused_datasets.py` | Created (code PR) | UI-3 |
| `tests/demo/test_ui_4_demo_folders.py` | Created (code PR) | UI-4 |
| `tests/demo/test_ui_5_viewer.py` | Created (code PR) | UI-5 to UI-9 through `streamlit.testing.v1.AppTest` |
| `tests/demo/test_ui_13_before_after.py` | Created (code PR, 10 December 2026) | UI-13: the before-and-after card |
| `tests/demo/test_ui_14_step_hold.py`, `tests/demo/conftest.py` | Created (code PR, 10 December 2026) | UI-14: each step held 5 seconds; the tests set the hold to 0 |
| `src/clvpipe/demo/public.py`, `tests/demo/test_ui_15_public_upload.py` | Created (code PR, 10 December 2026) | UI-15: the upload of a public dataset's published file |
| `tests/demo/test_ui_16_public_sample.py` | Created (code PR, 10 December 2026) | UI-16: the before-and-after rows after a public upload; `public.py`, `source.py` and `app.py` changed |
| `tests/demo/test_ui_17_run_page.py` | Created (code PR, 11 December 2026) | UI-17: the rule now running, its hold, and the plain Done and Waiting; `progress.py`, `app.py` and `tests/demo/conftest.py` changed |
| `pyproject.toml` | Changed (code PR) | UI-7: `clvpipe.demo` joins the sealed-file contract; a contract that no pipeline package imports the demo |

## Depends on

1. Pull request 30, merged 5 December 2026, and pull request 31, merged 6 December 2026. Done.
2. SC-1, FX-1, UI-1 to UI-9 and the SD-116 amendment initialled by Ayes, Andre and Ecie. Due Monday 7 December, 21:00. Done on 7 December 2026; SC-1 (pull request 38) and SD-116 (pull request 37) are not yet merged.
3. For the gate table: `backend-lock`, then `stage1 run --dataset cdnow` and `stage2 gate --dataset cdnow` in the demo folder before the day. Without a valid pass the panel shows its placeholder.

## Scope

In: the results page, the build button, the gate panel with its placeholder, their tests, the UI-7 contract.

Out: any upload; Online Retail II, Pakistan and local datasets; a dataset picker; charts; quantiles and recency, frequency or monetary values; fits, forecasts and segments; seller-facing text; styling of the Chapter 3 mockup; any change to `core`, `stage1`, `stage2`, `stage4/app/`, the schema or the configs.

"Any upload" and "local datasets" above are the scope initialled on 7 December 2026, kept as history. Since the amendment of 8 December 2026, the seller pages take an upload of `ato` or `joenel` on a custodian laptop (UI-10 to UI-12; FX-1 conditions 5, 6 and 8 as amended). Since UI-15 (10 December 2026, Accepted, initials pending), the published files of Online Retail II and Pakistan can be uploaded on any laptop too; Pakistan is offered since 14 December 2026 (`docs/notes/2026-12-14-demo-pakistan-offered.md`). The rest of "Out" stands. (Second sentence on UI-15 added on 22 December 2026, after Andre's and Ayes's reviews.)

## Tasks

A local prototype exists outside the repository, so the remaining tasks are the revisions above, review, the drills and a machine check. Estimate: 4 to 5 hours of member time, not measured.

| # | Task | Builds | Reviews | Due |
|---|---|---|---|---|
| 1 | Group decision: SC-1, FX-1, UI-1 to UI-9, the SD-116 amendment, driver and reviewer | Ecie sends, Ayes announces | All three | Mon 7 Dec, 21:00 |
| 2 | Code pull request from `feature/demo-ui`: `src/clvpipe/demo/`, `tests/demo/`, the UI-7 contract | Ecie | Andre | Open Tue 8 Dec, 21:00; first review Thu 10 Dec, 21:00 |
| 3 | Checks on a fresh clone: `ruff format --check .`, `ruff check .`, `lint-imports`, `pytest -q -m "not local_data"` | Ecie | Andre reruns | Before the merge |
| 4 | Merge, or record that the viewer is dropped | Andre | | Sat 12 Dec, 21:00 (frontend lock 22:00, SC-1, as amended on 9 December 2026) |
| 5 | Machine check on the presenter's laptop: clean checkout of `defense-50`, fresh demo folder, build once, gate run, time it, network off | Ecie | | Sat 12 Dec, 12:00 |
| 6 | Explain-it-back on the demo files (Defense Kit v3, Section 4) | All | All | Sat 12 Dec, 21:00 |

## Checks

Run on 7 December 2026 on the tree of `feature/demo-ui` with the review fixes (points 5 and 8) and the revised documents of pull request 33. `CLV_DATA_DIR` and `CLV_SECRETS_DIR` pointed at a new empty folder, so only synthetic data was used and every test that needs a public file skipped. Environment: WSL `clv-thesis`, Python 3.12.16, ruff 0.17.6, Streamlit 1.67.0. The UI-7 contract was also checked by the reviewer on a stub package against `main` at `56f8bd3`: 4 kept, 0 broken. The CI run of the pull request is the record.

| Check | Result |
|---|---|
| `ruff format --check .` | 131 files already formatted |
| `ruff check .` | All checks passed |
| `lint-imports` | 4 kept, 0 broken (the three contracts on main, the sealed-file contract now with `clvpipe.demo`, and "no pipeline package imports the demo viewer") |
| `pytest -q -m "not local_data"` | 745 passed, 10 skipped in 3 min 45 s; the 10 skips need the Online Retail II, Pakistan or CDNOW file |
| `pytest -q tests/demo` | 28 passed |
| `python -m clvpipe.demo` without its folders | Refuses with "Set CLV_DATA_DIR to the demo's own folder. The default ~/thesis-data is not used.", exit 2 (first code version; the launcher is unchanged since) |
| Build button, timed | Stage 1 run of `synthetic` succeeded in 14.3 s (first code version; not timed again) |

### Checks of UI-13 and UI-14 (10 December 2026)

Run on the tree of `feature/demo-ui` with the before-and-after card, in WSL `clv-thesis` (Python 3.12, ruff, Streamlit 1.67.0), with `PYTHONPATH=src` and the demo folders in temporary folders, so only synthetic data was used.

| Check | Result |
|---|---|
| `ruff format --check .` | 159 files already formatted |
| `ruff check .` | All checks passed |
| `lint-imports` | 4 kept, 0 broken |
| `pytest -q tests/demo` | 108 passed in 93 s (9 of them new in `test_ui_13_before_after.py`); after UI-14, 114 passed in 118 s (6 new in `test_ui_14_step_hold.py`) |
| Steps card, both states, screenshot in headless Chrome | Each row at the same height (68 px) and place while running and after the run; the tick on the line of the step name; the badge at the right edge; no line under the last step; step text 17 px, field line 15 px (Ecie, 10 December 2026) |
| One sample after a fresh build, timed | 0.5 to 0.7 s; the build and run took 6.1 s |

The full suite (`pytest -q -m "not local_data"`) was not rerun for this change; the CI run of the pull request is the record.

### Checks of UI-15 (10 December 2026)

Same environment as above.

| Check | Result |
|---|---|
| `ruff format --check .`, `ruff check .` | Clean |
| `lint-imports` | 4 kept, 0 broken |
| `pytest -q tests/demo -m "not slow"` | 130 passed (16 new in `test_ui_15_public_upload.py`) |
| The downloaded Online Retail II workbook uploaded to a temporary demo folder (`public_data`, `slow`) | Stage 1 succeeded; every customer shown by a 12-character prefix; 109 s (upload and Stage 1 run) with the step wait set to 0 in the test |
| Stage 1 of the downloaded Pakistan CSV, run directly | Refused: `ParseFailure` on `order_status` in 15 rows (SD-86, Proposed); so Pakistan is not offered on the page. That was on 10 December 2026: SD-86 closed on 12 December, and Pakistan is offered since 14 December 2026 |

### Checks of UI-16 (10 December 2026)

Same environment as above.

| Check | Result |
|---|---|
| `ruff format --check .`, `ruff check .` | Clean |
| `lint-imports` | 4 kept, 0 broken |
| `pytest -q tests/demo -m "not slow"` | 136 passed (6 new in `test_ui_16_public_sample.py`) |
| The downloaded Online Retail II workbook uploaded to a temporary demo folder, then six samples (`public_data`, `slow`) | Passed: run 105 s; each sample 1.6 to 17.8 s; every shown line has the invoice and stock code of a shown row and a 12-character key |

### Checks of the UI-16 fixes (10 December 2026)

Same environment as above.

| Check | Result |
|---|---|
| `ruff format --check .`, `ruff check .` | Clean |
| `lint-imports` | 4 kept, 0 broken |
| `pytest -q tests/demo -m "not slow"` | 144 passed (8 new in `test_ui_16_public_sample.py`) |
| 12 samples of Ecie's upload in `~/clv-demo-data`, read-only | All from `Year 2009-2010`, none after the cutoff; 7 with after lines, 5 empty (blocks without Customer ID); 2.2 to 45.4 s a pick, the slowest after a second pick |
| `Year 2009-2010`, counted | 525,461 rows; 22,523 dated after 30 November 2010, from row 502,940; 107,927 without Customer ID |

### Checks of UI-17 (11 December 2026)

Same environment as above.

| Check | Result |
|---|---|
| `ruff format --check .`, `ruff check .` | Clean |
| `lint-imports` | 4 kept, 0 broken |
| `pytest -q tests/demo -m "not slow"` | 154 passed (10 new in `test_ui_17_run_page.py`; `test_ui_3_run_progress.py` and `test_ui_16_public_sample.py` follow the new text and the rule updates) |
| A live synthetic run in a temporary demo folder (`http://127.0.0.1:8599`) | Shown to Ecie |

## Fallbacks

1. If the build button is cut, the viewer shows a demo run built before the defense in the demo data folder.
2. If the viewer is not merged by the frontend lock, the defense uses the demo script and its fallback in `23v3_Defense_Kit_Dec16`, Section 3, unchanged.

## Cut first

The before-and-after rows after a public upload (UI-16), then the public upload (UI-15), then the before-and-after card (UI-13), then the build button, then the gate table (keep the placeholder), then the splits and status tables (keep the counts), then the viewer itself.

## Tests

Test names carry the UI prefix. The tests build the synthetic export in temporary folders and never use a public or local file.

## Decisions used

SC-1 (initialled by all three, pull request 38, merged), FX-1 (option b, initialled by all three; amended on 8 December 2026 for seller data, initialled by all three on 9 December 2026), UI-1 to UI-9 (Closed), UI-10 to UI-12 (Closed, `docs/stages/demo/DECISIONS.md` Section 4), UI-13 and UI-14 (Accepted, Section 5), UI-15 (Accepted, Section 6), UI-16 (Accepted, Section 7), SD-113 (Accepted), SD-116 (amended and initialled by all three, pull request 37, not merged), SD-117 to SD-119 (pull request 37, not merged).

## Manuscript basis

Section 3.2.13 (dashboard), previewed on Stage 1 and Stage 2 outputs only; Sections 3.2.12 and 3.3.3 for the data folders; Section 3.3.5 for showing no figure without a source. The figures come from the Stage 1 report (`stage1/report.py`; T1.26; H-15 and SD-90). Table 3.13 (Integrity Rules) is cited only for its rules (one dataset per file, no raw username stored), not as the list of figures.

## Deviations from the SPEC

1. The viewer reads the main file and the Stage 1 report, while the S4.6 dashboard reads only the production file (`16_Stage4_Specification.pdf`, Section 4.7). UI-1 records this; S4.6 is unchanged.
2. The viewer sets the Streamlit address and usage statistics with command-line flags, while S4.7 sets them in `.streamlit/config.toml` (UI-9). S4.6 keeps the file.
3. For the seller pages, the raw `ato` export stays on the three custodian laptops until the defense, while Real Data Protocol Section 4, step 5, and Stage 1 SPEC Section 9, item 7, delete it once its load is verified. SD-119 records this (pull request 37); G1 item 7 waits for it (pull request 35), and the gate exception there is still to be added. Three laptops in place of "one researcher's laptop" is a departure from Section 3.2.12 (FX-1, "Manuscript basis").

## Questions for the group

1. The day of the defense: Wed 16 or Thu 17 December 2026 (day to be confirmed). The locks do not depend on it (SC-1).
2. Keep the build button, or show a run built beforehand (strict option b)?
3. Which laptop runs the viewer? As first asked, it must not be the custodian laptop that holds `~/thesis-data/local/` (FX-1, condition 8 as initialled on 7 December 2026). Answered on 8 December 2026: the synthetic pages run on any member's laptop, the seller pages on a custodian laptop only (FX-1, condition 8 as amended; SD-119).
4. Who removes the `stage2 report` line from the demo script if S2.4b does not add that command? (`23v3_Defense_Kit_Dec16`, Section 3, assigns it to the machine check on Saturday 12 December.)

Answered since the first version: the deadline (the frontend lock, SC-1); whether a viewer may merge after the freeze (SC-1 gives it a window); whether the adviser approves (the kit emails the adviser about decisions that touch the manuscript, and FX-1 touches none; SC-1 plans an adviser email from Ayes on Monday 7 December; whether it names the viewer is unknown). The dates were confirmed in the meeting (reported by Ecie).

## Next

Also on 10 December 2026 Ecie asked that Online Retail II and the Pakistan file be uploadable too, since no custodian guard applies to them, on any laptop. This is UI-15 (`DECISIONS.md`, Section 2 and Section 6). It changes UI-3 and FX-1 condition 5 as amended, so `FREEZE_EXCEPTION.md` changes only after all three initial Section 6. Pakistan is supported but not offered: Stage 1 refuses the published file until SD-86 is implemented, which is backend work for Ayes by the backend lock, Friday 11 December 2026, 22:00, if the group agrees SD-86. (Correction of 22 December 2026: SD-86 closed on 12 December 2026 and is implemented in pull request 55, on `main`; Pakistan is offered since 14 December 2026.)

Ecie then asked for the before-and-after rows of UI-13 after an Online Retail II upload. Checking it in the viewer, Ecie found the after side empty in most picks and a row without Customer ID labelled as sealed; the fixes (one sheet, a second pick, the label, the reason on the page) are in the UI-16 row. This is UI-16 (`DECISIONS.md`, Section 2 and Section 7). Ecie also asked whether the same could be shown for `ato` and `joenel` with the username masked to its first letter. It is not made: FX-1 condition 5 as amended rules out any raw row and the order ID on a seller page, so it would need an amendment of the freeze exception, UI-5, UI-11 and UI-13, with Ayes agreeing as custodian.

On 11 December 2026, after trying the page, Ecie asked for five changes: one sentence under a larger "Stage 1 steps", the five rules as sub-steps of the cleaning step, shorter texts on the before-and-after card, "Done" and "Waiting" as plain bold text, and shorter banners on #FF5F15 with no border. This is UI-17 (`DECISIONS.md`, Section 2 and Section 8); it needs the initials of all three before the merge.

On 10 December 2026 Ecie asked for the build to show, once the pipeline has run, five consecutive rows from a random place in the export next to the same orders after cleaning and hashing, so the panel can compare unclean and clean rows. This is UI-13 (`DECISIONS.md`, Section 2 and Section 5): a card "Before and after Stage 1" under the six steps of the Pipeline run page, after the post-run checks, with "Show 5 other rows". It changes UI-5 for that page (Section 2.1) and needs the initials of all three before the merge; the seller pages are unchanged and still never show a raw row.

After trying it on 10 December 2026, Ecie asked that each step stay on screen for at least 5 seconds and that the steps card keep one size and one alignment while the run goes on and after it. This is UI-14: the pipeline waits inside the log handler until the step has been shown running for 5 seconds, so nothing is replayed, and both states are drawn by one row layout with a reserved line for the report field. It replaces "nothing is timed" in the card text and in `progress.py`, and needs the same initials as UI-13 (`DECISIONS.md`, Section 5).

SC-1, FX-1, the SD-116 amendment and UI-1 to UI-9 are initialled; next, the code pull request from `feature/demo-ui` by Tuesday 8 December, 21:00. On 8 December 2026 the group widened the viewer to seller data (SD-117 to SD-119, pull request 37). FX-1 conditions 5, 6 and 8 are amended and UI-10 and UI-11 added (`FREEZE_EXCEPTION.md`, "Amendment of 8 December 2026"; `DECISIONS.md` Sections 2.1 and 4). The code is the reference of pull request 41; it merges into `feature/demo-ui` once Ayes and Andre initial Section 4. On 8 December 2026 Ecie added UI-12 from the review of pull request 41: an upload of monthly `Order.completed.<YYYYMMDD>_<YYYYMMDD>` exports must cover the declared range with no day missing, because a missing month would otherwise count as a month with no orders (D1.4). The real `ato` exports cover exactly 1 July 2020 to 20 November 2026, the range declared in `config/datasets/ato.yaml` (reported by Ecie, 8 December 2026), so `ato.yaml` stays as it is. On 8 December 2026 Andre held his initials of Section 4 until the summaries that still said "synthetic-only" and "never on the custodian laptop" were updated or marked as history; `FREEZE_EXCEPTION.md`, `HANDOVER.md` and question 3 above now do that, and UI-10 states what a hash prefix does and does not protect. On 9 December 2026, in answer to Andre's objection in Section 4 (UI-11, FX-1 condition 5) and his comment of 8 December: condition 5 as amended and UI-11 now say what the upload reads and writes (`stage1.pipeline.run` reads the raw export and the key; the Seller upload page reads the main file read-only; the sealed file is never opened, UI-7), in place of "none of them is opened by the viewer"; UI-12 says it checks the dates in the file names, not the contents of the files; and "What changes" and "Scope" above mark their 7 December text as history. Later on 9 December 2026, Ayes initialled Section 4 (entered by Ecie at Ayes's request) with one wording objection to the "Manuscript basis" of FX-1: the departure from 3.2.12 is the three laptops, while keeping the export until the defense departs from the Real Data Protocol and the Stage 1 SPEC. The paragraph now uses Ayes's text, and Deviation 3 above records the second point. Andre then confirmed that the 9 December wording answers his objection about what the upload reads and writes. He held his initials until `HANDOVER.md` lists the operating safeguards of FX-1 condition 6 as amended. Section 3 of `HANDOVER.md` now lists them: the network off while the viewer runs; the upload in a private browser window with no extensions and no sync; the viewer stopped with Ctrl+C when the demo ends. The how-to-run section of the code pull request (36) says the same.

## Dates brought to the SC-1 amendment (10 December 2026)

The SC-1 amendment of 9 December 2026 is decided: Ayes, Andre and Ecie initialled it, and pull request 46 merged it into `main`. The backend lock is Friday 11 December 2026, 22:00, and the frontend lock is Saturday 12 December 2026, 22:00; the recorded runs, G1 and G2-D move to Saturday 12 December. This plan, `DECISIONS.md` (the status line, UI-8 and the dates under Section 3), `FREEZE_EXCEPTION.md` (Needed by, Context and conditions 2 and 3) and `HANDOVER.md` now give these dates, with no condition. The dates of 7 December stay where a line records what was decided then. Nothing else in FX-1 or UI-1 to UI-12 changes.
