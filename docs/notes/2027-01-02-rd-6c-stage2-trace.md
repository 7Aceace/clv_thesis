# 2027-01-02 RD-6c: the Stage 2 trace files on the Data trace page

Stage: demo (shows Stage 2)   Driver: Ecie   Reviewer: Andre   Branch: `feature/rd-6c-stage2-trace`   PR: to be opened   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

Status: **built**, from `main` at `3ae5bb0` (pull request 104 in). It builds the part of UI-19 (demo `DECISIONS.md`, Section 11) that RD-6c names in the redefense plan, Section 2.1 and row 18: the Stage 2 steps `validate` and `deploy`, and a seller's customer rows of `rfmt`. `gate`, `fit`, `freeze`, `report` and `seasonality` come in a later pull request, and only if time is left after RD-7.

## What changed, in plain words

1. **The Data trace page draws `validate` and `deploy`.** After the Stage 1 files, the index lists the two Stage 2 steps. Each opens the trace file of the Stage 2 run that `trace validate` or `trace deploy` shows, from the folder of that run, where the command writes it. The same function that the trace uses finds the run, so the page and the terminal never name different runs. The file is drawn by `render_trace`, the function that draws every Stage 1 file.
2. **Stage 2 runs in the terminal.** The page has no run button. A Stage 2 step with no run to show has no button in the index: the index gives the trace's own reason, which names the Stage 2 commands to run, and the trace command to run after them, as text. A step whose run has no trace file says "No trace file of this run" and gives the trace command (UI-18).
3. **A Stage 2 file has no counts.** A Stage 2 step removes no rows, so its file holds none. The page says "This file holds no counts: the step removes no rows." where the counts table of a Stage 1 file stands.
4. **"Not available" keeps its reason.** A deploy run whose spend model did not converge shows `not available` in the totals, as the file writes it, and the note that gives the reason, such as "fit did not converge". The page never shows a missing spend or CLV as 0.
5. **The label stays on screen.** The heading of every deploy table reads, for example, "unvalidated_totals (unvalidated deployment forecast): rows 1 to 3 of the 3 shown". The heading is written again after each sort or filter, so the label stays while the table is open. The title of the deploy file carries it too.
6. **The path row.** `validate` and `deploy` stand off the main path, each with its links ("validate: from fit, to freeze"), because their neighbours' files are not drawn yet. Before Stage 2 has run, both read "not run yet". `fit`, `freeze` and the other Stage 2 files are not drawn.
7. **A seller dataset (role `local`).** The Data trace page shows the tables that UI-19 lists, and the notes of those steps: the `customers` table of `rfmt`; the `metrics`, `classification` and, after the freeze, `forecast` tables of `validate`; and the two tables of `deploy`. Every other step shows counts only, `peak` included. A table the file holds but the list does not name stays unseen. There is still no Excel button and no other download, and every table is drawn with `st.table`. The Pipeline run page still shows counts only for a seller.
8. **The filter and sort control of RD-10 works on both forecast tables.** It comes with `_table`, so no new code was needed for it.

## In code terms

- `trace/models.py` (Andre's file): `validate_run(conn, cfg) -> Run` holds the lines of `validate` that chose the run: the short-tier note's Stage 1 run, the freeze's `metric_run_id`, or the newest validate run that follows the newest fits. `validate` calls it, and `_no_selection(cfg, run)` now takes that run. A pure extraction: `trace validate` shows the same run and refuses with the same message, and the RD-4 tests pass unchanged.
- `trace/results.py` (Andre's file): `deploy_run(conn, cfg) -> models.Run` holds the four lines of `deploy` that chose the run: the tier, the freeze check, the commands still to run, and the newest deploy run that succeeded, as `stage2 deploy-report` picks it. `deploy` calls it. A pure extraction too; the RD-5 tests pass unchanged. The two lines `tier = ...` and `short = tier == "short"` became one, since `tier` was used for `short` only.
- `trace/commands.py`: `STAGE2_STEPS = tuple(_STAGE2)`, and `applicable_stage2_steps(cfg, policy)`, the steps of `STAGE2_STEPS` that `step_applies` allows, as `applicable_stage1_steps` does for Stage 1. `step_applies` allows every Stage 2 step, and `trace/policy.py` is unchanged: the tier refusal stays in `models.require_tier` (SD-82), which reads the tier from the main file, so a role list would be a second version of the rule.
- `demo/tracepage.py`:
  - `LOCAL_TABLES`, the tables a seller sees, by step and table name, in one place. `STAGE2_RUNS` maps `validate` to `models.validate_run` and `deploy` to `results.deploy_run`. `TABLE_LABELS` gives `deploy` the label `results.LABEL`. `NO_COUNTS` and `TERMINAL_LINE` are the two new lines of text.
  - `stage2_steps(cfg, decided)`: the steps of `applicable_stage2_steps` that are in `STAGE2_RUNS`.
  - `stage2_run_id(cfg, step)`: opens the main file read-only and calls the function of `STAGE2_RUNS`; a refusal of the trace becomes `TraceFileRefused` with the trace's own message.
  - `step_file(cfg, run_id, step) -> (path, run)`: the one lookup of where a step's file is and which run it must show. A step not in `STAGE2_RUNS` is read from the Stage 1 run's folder. A Stage 2 step is read from the Stage 1 run's folder when that folder holds its file, and otherwise from the folder of `stage2_run_id`. The Stage 1 folder comes first because the short-tier note of `validate` shows the Stage 1 run that made the reporting split, so `run_step` writes it there (RUNBOOK Section 7), and because a file put there, as the RD-10 tests put a deploy file, is drawn as before.
  - `render_trace` takes `seller_tables` (default False). Only `data_trace_page` sets it. For a seller, with it set and the step in `LOCAL_TABLES`, the listed tables and the notes are drawn; otherwise counts only, as before. A file with no counts gets `NO_COUNTS` in place of an empty counts table. The Excel button is never drawn for a seller.
  - `_table` takes `label` and writes it in brackets after the table's name in the heading.
  - `trace_path` lists the Stage 1 steps that apply, then `stage2_steps`, and finds each file through `step_file`. A Stage 2 step with no run reads "not run yet".
  - `data_trace_page` adds each Stage 2 step with a file to the index, gives the reason and the command for one without, draws the file opened from `step_file` with `seller_tables=True`, and draws no calls section for a Stage 2 step, since `trace calls-stage2` is cut (RD-9, pull request 103).
  - Kept from pull request 104: `step_openings` still reads and draws a file only while its expander is open, `_quiet` in `trace/commands.py` is unchanged, and so are the page address, `_page_query` and UI-25.
- `demo/app.py`: the docstring of `_step_trace` only.

## Files

| File | Change |
|---|---|
| `src/clvpipe/trace/models.py` | `validate_run`, taken out of `validate`; `_no_selection` takes the run (Andre's file) |
| `src/clvpipe/trace/results.py` | `deploy_run`, taken out of `deploy` (Andre's file) |
| `src/clvpipe/trace/commands.py` | `STAGE2_STEPS`, `applicable_stage2_steps` |
| `src/clvpipe/demo/tracepage.py` | `LOCAL_TABLES`, `STAGE2_RUNS`, `TABLE_LABELS`, `NO_COUNTS`, `TERMINAL_LINE`; `stage2_steps`, `stage2_run_id`, `step_file`; `render_trace`, `_table`, `trace_path` and `data_trace_page` changed |
| `src/clvpipe/demo/app.py` | docstring of `_step_trace` |
| `tests/trace/test_rd6c_stage2_steps.py` | new: the Stage 2 steps that apply, the run each trace shows, and the tables a seller run writes |
| `tests/demo/test_rd6c_stage2_page.py` | new: the page on seeds 7 and 11 |
| `tests/demo/test_rd6b_path_steps.py` | two expectations: see "Tests changed" |
| `docs/stages/demo/HANDOVER.md`, `docs/stages/demo/BACKEND_FRONTEND_MAP.md`, `docs/stages/demo/DECISIONS.md` (a dated note in Section 11) | the records |

Nothing under `core`, `stage1` to `stage4`, `config`, `src/clvpipe/__init__.py`, `environment.yml` or `conda-lock.yml` changes, and no package is added. The files of the open pull request 105 are not touched.

## Tests changed

`test_rd6b_a_public_run_lists_no_export` and `test_rd6b_a_role_local_run_lists_no_export_and_no_journey` in `tests/demo/test_rd6b_path_steps.py` asserted `path.not_run == ()`. Their runs have no Stage 2 run, and the path row now lists `validate` and `deploy` after the Stage 1 steps, so both read "not run yet": the expectation is now `("validate", "deploy")`. What the two tests check, that `export` and `journey` are left out, is unchanged.

## Questions for review

1. **Which run UI-19 means for a Stage 2 file.** UI-19 says "A trace file whose run ID is not the newest succeeded run is refused". For a Stage 2 step I read "the newest succeeded run" as the run that the trace itself shows: for `validate` after the freeze, the validate run the freeze names, not a newer one; before the freeze, the newest validate run, which must have succeeded and follow the newest fits; on the short tier, the Stage 1 run of the note; for `deploy`, the newest deploy run that succeeded. A file of any other run is refused. Ecie accepted this reading on 2 January 2027; the group may read UI-19 otherwise.
2. **The refusal's wording.** `load_trace` refuses a file of another run with "... not the newest succeeded run <run>". For a Stage 2 file the run named is the one the trace shows, which after the freeze may not be the newest. The wording is left as it is, as Ecie asked; it could say "not the run this trace shows".
3. **Synthetic `validate` before the freeze.** For `synthetic` data, `trace validate` writes the forecast beside the actual before the freeze too (`models.validate`; RUNBOOK Section 5), so the page shows those rows. UI-19 says "only after the dataset's freeze". A public or seller dataset shows no customer before the freeze, and the tests check this.
4. **What the page reads.** UI-5 as UI-19 amends it says the Data trace page reads the trace files and the `run` rows that name the newest succeeded run, "and nothing else". Since RD-6b, `dataset_policy` also reads the freeze row and the reporting split through `policy.decide`. RD-6c adds the reads of `validate_run` and `deploy_run`: the tier, the freeze row and its evidence, the reporting split's run and the Stage 2 `run` rows, all read-only and no customer row. Does UI-5 need a line for this?
5. **A sidebar on the Data trace page.** Should the Data trace page get the sidebar that the results pages have? Ecie asked on 27 December 2026 to decide this when RD-6c reworks the page. For: it matches the results pages and makes moving between them easier. Against: the page would have two lists on the left, the sidebar and its file index, and the index now grows by the Stage 2 steps. RD-6c adds no sidebar.

## Tests and checks

The tests were written first and run before the code: 26 failed and 24 errored in the first run; after a fix to the test set-up (`write_reporting` with `choose=False` for a long-tier dataset), 27 of the 28 page tests failed for want of the code, and so did the two changed RD-6b expectations. One planned test was dropped: a public (`benchmark`) run before the freeze, played from the synthetic run, is refused by the pipeline because the main file records its role (`dataset_identity`). What it would have checked is covered by `test_rd6c_validate_before_the_freeze_shows_no_customer` in `tests/trace` (a real public and a real seller run) and by the made-up seller file in `tests/demo`.

Final run, in WSL with the `clv-thesis` environment and `PYTHONPATH` set to this tree, on 2 January 2027:

```
ruff format --check . && ruff check . && lint-imports && pytest -q -m "not local_data"
280 files already formatted
All checks passed!
Contracts: 7 kept, 0 broken.
2252 passed, 42 warnings in 3330.81s (0:55:30)
```

`git diff --stat backend-lock-4 -- src/clvpipe/__init__.py src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 src/clvpipe/stage3 src/clvpipe/stage4 config environment.yml conda-lock.yml` prints nothing.

## Not in this change

- `gate`, `fit`, `freeze`, `report` and `seasonality` on the page: a later pull request, only if time is left after RD-7.
- A seller's `peak` months: they stay in the terminal (redefense plan, Section 2.1).
- The Seller results page for Stage 2 (RD-6d).
- `trace calls-stage2`: cut for the redefense (pull request 103).
