# 2026-12-26 RD-4: the steps from the CDNOW gate to the freeze

Stage: redefense (shows Stage 2)   Driver: Andre   Reviewer: Ecie   Branch: `feature/rd-4-trace-models`   Tag: none

Status: **built, in review** (pull request 85). Built on `main` at `f59ffa0`. Brief: `docs/redefense/CLAUDE_BRIEF.md`, RD-4.

## What changed, in plain words

RD-1 and RD-2 show Stage 1 up to cleaning rule R5. This change adds four steps that show what Stage 2 recorded, each as one command: `python -m clvpipe trace <step> --dataset <id>`. Each prints its tables and writes them to `<step>.xlsx` and `<step>.json`.

| Step | Shows |
|---|---|
| `gate` | The 30 checks of the gate pass that `require_gate` accepts: published value, estimate, difference, tolerance and result. `cdnow` only |
| `fit` | Each research fit with its parameters and its five starts, the MBG/NBD trigger and the independence check |
| `validate` | The recorded errors beside the persistence baseline, the classification table, and each customer's forecast beside the actual |
| `freeze` | The candidates, who is excluded and why, the rule and the choice |

The steps read the recorded tables only. They fit nothing, compute no score, and never read the raw export or the sealed file. A fit that did not converge is shown and marked. A step whose run is missing stops with exit code 3, names the command that makes it and writes no file.

`RUNBOOK.md`, Sections 5 and 7, says which dataset each command runs on and what a short-tier dataset shows.

## Files

| File | Created or changed | Job |
|---|---|---|
| `src/clvpipe/trace/models.py` | Created | The four steps |
| `src/clvpipe/trace/policy.py` | Changed | `SCORE_COLUMNS` and `make_score_table`, for tables that name no customer |
| `src/clvpipe/trace/commands.py` | Changed | `STAGE1_STEPS`, and the four steps in a table of their own |
| `src/clvpipe/trace/writers.py` | Changed | A trace with no counts has no count header, and its content codes are still printed |
| `tests/trace/test_rd4_models.py`, `tests/trace/test_rd4_policy.py`, `tests/helpers/stage2_rows.py` | Created | The tests and their made-up Stage 2 rows |
| `tests/trace/conftest.py` | Changed | A short-tier dataset, made from the first synthetic workbook |
| `docs/redefense/RUNBOOK.md` | Changed | The four commands, and Pakistan as a short-tier dataset |

## Why `STAGE1_STEPS` exists

The viewer writes the Stage 1 traces after a live Stage 1 run (UI-21), so it needs the names of the Stage 1 steps without the four steps of this change. Pull request 83 proposed the tuple as a copy of `STEPS`. The Stage 2 steps would then have joined it without an error, so that pull request is closed in favor of this one.

Here a step belongs to one of two tables, because the two kinds of step receive different things:

| Table | A step receives |
|---|---|
| `_STAGE1` | The source that `source.load` returns |
| `_STAGE2` | The dataset's config, and it reads the main file itself. `source.load` refuses `cdnow` and reads the raw export again |

`STAGE1_STEPS` holds the names in `_STAGE1`, in the order of the pipeline. `STEPS` holds both tables. A new Stage 1 step must go into `_STAGE1`: a step that is added to `STEPS` alone counts as a Stage 2 step.

## Decisions and constraints

- SD-126, SD-127, UI-19: before the freeze, `validate` on a public or seller dataset shows the scores and only the number of the customer forecasts. Keys are cut to 12 characters.
- UI-10: customers are sorted by key, never by an amount.
- After the freeze, `fit` and `validate` show the runs that the freeze row names, even when a newer run exists. Before it, a failed or outdated newest run is refused.
- H-23, T11: a short-tier dataset has no selection split and no model until `stage2 report` chooses one. Its `validate` is a note file with exit code 0. Its `freeze` shows only the scores of the run that `freeze_choice` names.
- The files go to `reports/trace/<run ID>` of the run that the trace shows. For these steps that is a Stage 2 run. The short-tier note of `validate` names the Stage 1 run that built the splits, so it is in that run's folder.
- The steps have no counts, because they remove no rows. The terminal prints the content codes on the `Input` and `Output` lines without a row count, so the panel can see that each step starts from what the one before it left.
- The database does not store why `validate` skipped a fit. The reason comes from `stage2.validation.usable_parameters`.
- An estimate that is not finite is shown as empty, with a note.
- No file under `core`, `stage1` to `stage4` or `config` changes, so the gate pass and the recorded runs stand.

## Changes after Ecie's review of pull request 85, 26 December 2026

| Point | Change |
|---|---|
| Increment note and runbook | This note, and Sections 2, 5 and 7 of `RUNBOOK.md` |
| Research fits read without `method = 'map'` | The filter is in every query of the research fits, as in `stage2/validation.py`. `test_rd4_only_the_map_fits_are_shown` |
| A missing row in `freeze` gave a `TypeError` | A missing candidate or trigger stops with `IntegrityFailure`, exit code 4. `test_rd4_freeze_stops_when_a_row_it_needs_is_gone` |
| A second baseline could overwrite persistence in `_metrics` | No code change. `validation_metric` allows a row without a fit only for persistence, and one row of each predictor in a run and split. The docstring says so |
| The output code of `freeze` covers two tables side by side | A comment explains the empty cells |
| The terminal did not print the content codes | It prints them. `test_rd4_the_terminal_shows_the_content_codes_that_link_the_steps` |

## The gate run that the fits used

Below its tables, `trace fit` prints a line that names the gate run whose pass the fits used. It shows the first 12 characters of the run ID, the same as the `Run shown` line of `trace gate`, so the two can be matched on screen at the defense.

- The run ID comes from `model_fit.gate_run_id`, where `stage2 fit` records it. The trace does not look for a pass itself.
- The line is fixed text and compares nothing. The two run IDs differ when the gate has run again after the fits, or when `trace gate` runs on another data folder. When the gate no longer passes, `trace gate` refuses and shows no run.
- In the demo, `trace gate` runs in the `live` folder first and `trace fit` in the `data` folder. Each folder has its own gate run, so `RUNBOOK.md`, Section 6, runs `trace gate` in `data` again before `trace fit`.
- After the freeze, the line names the gate run of the frozen fits.
- Fits of one run that name more than one gate run stop the trace with `IntegrityFailure`, exit code 4. So does a run that has no research fits.
- The tables and the content codes stay the same.

Tests: `test_rd4_fit_names_the_gate_run_whose_pass_the_fits_used`, `test_rd4_fits_that_name_two_gate_runs_stop_the_trace` and `test_rd4_a_fit_run_without_fits_stops_the_trace`.

## For the packages that follow

- **RD-3 (pull request 84):** its steps go into `_STAGE1`, and `test_rd4_the_stage1_steps_are_named_in_order` gets their names. `fit` names `rfmt` as the step before it, so the output code of `rfmt` must equal the input code of `fit`. That code is `checks.frame_digest` of `split_id, customer_key, x, t_x, t_cal, m_x_amt` from `customer_calib`, for the selection and reporting splits, sorted by split and key.
- **RD-6a part 2 (pull request 86):** it adds `loaded` to `run_step`, on the lines that this change rewrites. Whichever merges second keeps both: only a Stage 1 step loads the source, a source of another dataset is refused, and the folder comes from `trace.source_run_id`. The `seed` of RD-3 belongs in the Stage 1 branch too.
- **RD-6c:** it reads the `fit`, `validate` and `freeze` files from the folder of the Stage 2 run.
