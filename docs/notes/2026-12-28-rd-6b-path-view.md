# 2026-12-28 RD-6b: the path view of the Data trace page and the function calls under a step

Stage: demo (shows Stage 1)   Driver: Ecie   Reviewer: Andre   Branch: `feature/rd-6b-path-view`   PR: 91   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

Status: **built**, from `main` at `2f9a967` (pull request 86 in), with `main` merged in at `94f3759` (pull requests 88 and 89 in) and, by Ayes, at `36947d9` (pull request 95, the plan of 29 December, documents only). It builds the "Data trace, path view" row of the redefense plan, Section 3.6, for Stage 1. RD-6c completes the "all steps in one row" part of the plan with the Stage 2 steps, whose trace files sit in the folders of their own Stage 2 runs (Andre's review of the brief).

## What changed, in plain words

1. **One row with the steps of the run.** The Data trace page draws, above the file index, the Stage 1 steps of the newest succeeded run in the order their own files link them by `previous_step` and `next_step`. On a synthetic run the main path reads export, read, canonical, r1 to r5, occasions, splits and rfmt, with arrows between them, and `fit`, which `rfmt` names after it, follows as plain text. Each step shows the first count of its file, under the count's own name, for example "r1 rows 1,797 in, 1,796 out". The row is display only; a file still opens from the index on the left.
2. **Branches stand apart.** A file stands on the main path only when the file of a step it names names it back. `hash`, `sealed` and `peak` name a step of the main path that names another step in their place, or whose file is missing, so they stand under "Off the main path" with their links as the files give them, for example "hash: from canonical, to r1". `journey` has no links and stands there too. When the files of both neighbours of a main step are missing, the files cannot tell it from a branch, so it stands apart as well: `r2` without `r1` and `r3`, `export` without `read`, and `rfmt` without `splits`, since `fit` has no Stage 1 file (Andre's review of pull request 91, point 2).
3. **A step with no file reads "not run yet".** It keeps its place where a file of the main path names it. When no file names the step after it, the row ends there and the rest starts a new row with no arrow between them, so no link is filled in. A step that no file names stands under "Not run yet, and named by no file". A file that the page refuses gives no links, keeps its place in the same way and reads "refused".
4. **The calls under the step opened.** Under the trace of the step opened, the page reads `calls_stage1.json` of the same run, written by `trace calls-stage1` (RD-9). It shows the file's notes, then the calls of the step's own functions, as its file lists them, and every call nested in them, in the file's order, each function set in by its depth. Each `from` is shown as the file writes it, "filtered in the pipeline" and an empty cell included. With no calls file the page shows the path, "No function calls recorded for this run." and, for a synthetic run only, the command that writes the file, since `trace calls-stage1` records a synthetic run only (Ayes's review of pull request 91).
5. **The calls file is not a step.** It is left out of the file list, and any command the page gives for it reads `trace calls-stage1`, never the step name `calls_stage1`.
6. **A seller dataset.** Its path row shows the step names, the counts and the links, which SD-127 allows, and its page draws no calls section.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/tracepage.py` | New: `PathStep`, `TracePath`, `path_order`, `trace_path`, `load_calls`, `step_calls`, `calls_frame`, and the private `_path_row`, `_path_box` and `_calls_section`; `trace_files` leaves out the calls file; `_command` gives `calls-stage1` for the calls step; `data_trace_page` draws the path row and the calls section |
| `src/clvpipe/demo/app.py` | Styles `cid-path-*` only |
| `tests/demo/test_rd6b_path_view.py` | New, 43 tests (23 of them added for Andre's review of pull request 91) |
| `tests/demo/test_ui_19_data_trace.py` | `test_ui_19_each_figure_on_screen_equals_the_json` expects a second command, `trace calls-stage1`, after the step's own, since its run has no calls file |
| `docs/stages/demo/HANDOVER.md` | Rows of `tracepage.py`, the UI-19 tests and the new test file |
| `docs/stages/demo/BACKEND_FRONTEND_MAP.md` | Sections 2, 3.1 and 5.1 |
| `docs/notes/2026-12-28-rd-6b-path-view.md` | This note |

No file under `src/clvpipe/trace`, `core`, `stage1` to `stage4` or `config` changes, and no package is added.

## The calls file (agreed with Andre and Ayes, 28 December 2026)

- **Format.** The trace format of plan Section 3.4, `trace_version` 1, step `calls_stage1`, with one table, `calls`, of the columns `depth`, `function`, `input`, `from`, `output` and `time`. `depth` is a whole number from 0, `function` the full name, such as `clvpipe.stage1.clean.apply_rules`, as the trace files name their functions, and `from` a function name, "filtered in the pipeline", or empty when the input comes from no function. The page refuses a file with another table or other columns, a depth below 0 or a function that is not a name.
- **Which run.** `trace calls-stage1` records Stage 1 in a temporary folder from the export and key of the newest succeeded synthetic run, compares the ledger, the dataset row and the seven Stage 1 tables with that run, ignoring the run ID (Andre) and `created_at`, `applied_at` and `sealed_sha256` (Ayes), and writes `calls_stage1.json` into that run's trace folder with that run's ID; when they differ it stops with exit code 4 and writes nothing (Andre). The latest-run rule of UI-19 and `load_trace` therefore stay as they are, and a calls file of another run is refused.
- **Notes.** The file says in its notes that the calls come from a replay checked against the run, and the page shows the notes.
- **Run again after every new run.** The file belongs to the run it was checked against, so a new build leaves it in the old run's folder, and the page shows the path with no calls and the command until `trace calls-stage1` is run again. Andre adds this to `RUNBOOK.md` in RD-9; this change does not edit the runbook. Andre also proposes moving the command from part 0 of the demo to right after part 1, since it needs a finished run.
- **The "Write it again" text.** A calls file of another run is refused with the command to write it again. The command is built from the dataset's config with the hyphenated name, as for every other step, and not taken from the refused file, whose `command` field is free text and is not checked. Andre suggested the file's `command`; Ecie kept the config, since the message follows a refusal of that very file.

## Choices made within the plan

| Point | Choice | Why |
|---|---|---|
| What orders the row | The files' own `previous_step` and `next_step`; the list `commands.STAGE1_STEPS` decides only which steps take part | Rule 3 of the brief: no second version of the order. RD-6c extends the list |
| When a file is off the main path | When no file of a step it names names it back, or a file it names names another step in its place | `hash`, `sealed` and `peak` are branches in the files, and `journey` has no links (Andre). A branch whose neighbour's file is missing stays apart; the cost is that a main step whose neighbours' files are both missing stands apart too (Andre's review of pull request 91, point 2) |
| A gap | A missing step is placed only where a file names it; past it, a new row with no arrow | "Never fill in a link" |
| Rows in and out | The first count of each file, under its own name | Not every step counts rows: `splits` counts occasions, `peak` orders |
| Which calls belong to a step | The calls of the functions the step's own file lists, and the calls nested in them | The calls table has no step column. A function that several steps list, such as `apply_rules` (r1 to r4 and journey), shows under each of them |
| The row | Display only, as HTML with every text escaped | Ecie's choice; a file opens from the index, and twelve buttons with arrows would crowd one row |

## Tests and checks

- The RD-6b tests were written first and failed (18 failed, 2 passed: the row guard with no button, and a UI-21 test changed in the reverted commit below), then passed with the code.
- The notes test and the `calls-stage1` checks were each shown failing by taking their code out once and putting it back. The seller test passes on code that already did what it checks, so it was shown failing twice the same way: with the seller check taken out of the calls section, and with each step's title added to its path box.
- The UI-19 test above failed in the first full run, before commit 2, and passes since its change.
- Ecie checked the Data trace page in a browser before commit 2. No change followed.
- The tests for Andre's review of pull request 91 were written first and failed on `3639cbb` (10 failed, 12 passed: the drops of a step that one file names already worked), and the test of two files that name one missing step failed there with the `IndexError`. All 43 pass with the fix. Each half of the fix was taken out once and put back: without the stop at a placed step the made-up test fails, and without the check that a neighbour names the file back the `read`, `occasions` and `splits` drops and the five branch cases fail.
- The full run of `ruff format --check .`, `ruff check .`, `lint-imports` and `pytest -q -m "not local_data"`, and the `git diff --stat backend-lock-4` check of the closed paths, are in the pull request description.

## Ayes's point 2 of the re-review of pull request 86: tried and reverted

Andre asked to take point 2 into this change: draw a trace on the run page only inside an open expander. Commit `63006ce` did so with the expander's `.open`. The full run then failed four tests of `test_ui_21_run_page_counts.py`, which passed on `main`: after a build, the run page draws its rows into one slot twice in one run, first the live rows, then the finished rows with their trace expanders. When `AppTest` places a block where a block stood, it keeps the old block's children whatever the new block's type, so a live R1 row stayed inside the empty `export` expander and each rule row was found twice. Emptying the slot first did not help, since Streamlit sends only the newest delta of a path that has not been sent yet. Whether a browser shows the same was not checked. Commit `3278398` reverts `63006ce`. Point 2 moves to its own follow-up, which first checks the page in a browser and then either redraws the finished run page from scratch, as a revisit does, or finds another way that the four tests accept.

## Andre's review of pull request 91 (28 December 2026)

Ecie checked each point at `3639cbb` before the fix, with the real `path_order` and files that carry the links of a synthetic run.

1. **The page stopped when some files were missing.** Accurate. With `occasions.json` or `splits.json` missing, or with only the nine files the viewer writes plus `peak` and `rfmt`, `path_order` raised `IndexError`, the page showed "The step stopped with IndexError" and no file buttons. Two files named the missing step before them, so the first segment ended there, and the walk back from the next file went through steps already placed, which left the new segment empty. Fixed: the walk back stops at a step already placed, so a new segment is never empty and no arrow joins it to the one before.
2. **Branches could stand on the main path.** Accurate, in all three cases of the review. Fixed with the rule of item 2 above: a file stands on the main path only when the file of a step it names names it back. Andre's second condition, that a step may also stand there when it is the only one that claims its place, was left out: with `canonical.json` and `r1.json` missing, `hash` is the only file that claims the place after `canonical`, so it would still stand on the main path. The reply to the review gives the cost, the `r2` case.
3. **`build_splits` shows under no step.** Accurate: the `splits` trace lists `plan_windows`, `peak_window` and `adversarial_plan`, and no Stage 1 trace lists `build_splits`, the function the pipeline calls. The fix is in `src/clvpipe/trace/features.py`, outside this change, so it is a follow-up: issue 92.
4. **Each click reads every trace file again, twice.** The count is accurate from the code: 15 files on the first draw, then 16 after `st.rerun()`, 31 with no calls file. The 3 seconds for a 15.7 MB file were not measured here. A cache of loaded files and an `on_click` for the index buttons are a follow-up: issue 93.

Both issues must merge by the last feature merge on Monday 4 January 2027, 18:00 (redefense plan, Section 6); issue 93 measures one real trace of Online Retail II first, since its traces are shown on this page at the redefense.

Andre checked again at `1a34ed8`: points 1 and 2 are fixed; over all 32,768 combinations of the 15 Stage 1 files, `path_order` never raises, never drops or repeats a step, and never puts a branch on the main path. Points 3 and 4 as issues 92 and 93 are fine, with issues 93 and 94 before RD-6c, and until issue 93 merges the Data trace page is not opened on Online Retail II. He answered questions 3 and 4 below and found the change good to merge.

## Ayes's review of pull request 91 (29 December 2026)

Ayes checked at `08955a8` and found the change good to merge.

- **Andre's points 1 and 2: fixed.** Over all 32,768 combinations of the 15 Stage 1 files, `path_order` never raises and never drops or repeats a step; `hash`, `sealed`, `peak` and `journey` never stand on the main path, and every arrow is a link that a file states. Ayes accepts the cost of the rule, a main step with no neighbouring file standing apart.
- **Point 3 (issue 92).** Ayes, who wrote RD-3, agrees that Ecie changes `src/clvpipe/trace/features.py`; the `splits` trace is written again after it.
- **Point 4 (issue 93) is bigger than it looked.** On the real Stage 1 traces of Online Retail II, about 105 MB, the path row alone took 17 to 21 s of CPU per draw, and a click draws twice. The cache keeps what the path row needs, the links and counts, not the tables; the first draw stays slow, so the page is opened once before presenting. Until issue 93 merges, the Data trace page is not opened on Online Retail II.
- **`export` on a run that is not synthetic.** `trace export` refuses every dataset but `synthetic`, and on such a run `read` names no step before it, so the path row lists `export` under "Not run yet, and named by no file". This holds for both public datasets the viewer offers, Online Retail II and Pakistan, and for the seller datasets; CDNOW has no trace files. Ayes asks to leave it out there. A follow-up, issue 94, done with issue 93, since both change the path row.
- **Item 4 above** now says the command shows for a synthetic run only.
- **Two tests Ayes proposes**, in issue 94: a folder that cannot be read shows no path (`trace_path`, `load_calls`), and no arrow follows a row that ends at a gap.
- **Questions for review:** see the answers below. Ayes also agrees that point 2 of the re-review of pull request 86 moves to its own follow-up.
- Ayes asks for issues 93 and 94 before RD-6c, since RD-6c adds steps to the same row.

## Not in this change

- Points 3 and 4 of Andre's review of pull request 91 (above): issues 92 and 93.
- `export` left out of the path row of a run that is not synthetic, and Ayes's two tests (above): issue 94, done with issue 93.
- The Stage 2 steps of the row (RD-6c).
- `trace calls-stage1` itself, and the runbook line on running it again (RD-9, Andre).
- Ayes's point 2 (above) and the other follow-ups of the re-review of pull request 86.
- A browser check of the path view on a public upload or a seller dataset. The tests cover a seller's path row with synthetic files under the role `local`; no public trace files were used.

## Questions for review

1. The heading of the row reads "The steps of this run, linked by the step before and after that each file names". Is a shorter one better, such as "Steps of this run, as their files link them"? **Ayes, 29 December:** either is fine, not worth another commit; the heading stays.
2. Right after a build, the viewer writes only the nine traces with a row on the run page, so the path shows `occasions` as "not run yet" and the other RD-3 steps under "Not run yet" until the terminal writes them. Should the viewer also write the RD-3 steps after a run? This is question 0 of the RD-6a part 2 note. **Ayes, 29 December:** not in this change; the RD-3 steps are written from the terminal.
3. SD-127 allows a seller's counts. Andre and Ayes, please confirm that the first count of each step, with the step names and links, may stand in a seller's path row. **Ayes, 29 December:** confirmed, SD-127 Section 25.3 allows the counts of each Stage 1 step for a seller. **Andre, 29 December:** confirmed; SD-127 allows the counts of each Stage 1 step for a seller, so the first count, the step names and the links may stand in a seller's path row.
4. Andre, is the main-path rule of point 2 of the review of pull request 91 acceptable with its cost: `r2`, `export` or `rfmt` standing apart when the files of their neighbours are missing? **Ayes, 29 December:** accepts the cost. **Andre, 29 December:** the rule is acceptable as it is, with its cost; his second condition would have kept the `canonical → hash → r1` case wrong. He asks to keep the rule simple: accepting a step with nothing on its other side could also let `sealed` and `peak` back onto the main path, so the rule stays as it is.
