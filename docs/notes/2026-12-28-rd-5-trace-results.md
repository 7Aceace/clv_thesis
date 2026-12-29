# 2026-12-28 RD-5: the steps after the freeze

Stage: redefense (shows Stage 2)   Driver: Andre   Reviewer: Ayes   Branch: `feature/rd-5-trace-results`   Tag: none

Status: **built, ready for review**. Built on `main` at `01f996c`. Brief: `docs/redefense/CLAUDE_BRIEF.md`, RD-5.

## What changed, in plain words

RD-4 shows Stage 2 up to the freeze. This change adds the three steps after it, each as one command: `python -m clvpipe trace <step> --dataset <id>`. Each prints its tables and writes them to `<step>.xlsx` and `<step>.json`.

| Step | Shows |
|---|---|
| `report` | The recorded scores on the reporting holdout and the classification table, with the chosen model marked |
| `seasonality` | The actual and expected occasions of each peak month, beside the whole holdout |
| `deploy` | Each customer's expected purchases for 30 days, 90 days and 12 months, with spend and CLV, and the totals for each horizon. All of it is labeled "unvalidated deployment forecast" |

The steps read what the runs recorded. They fit nothing, compute no score, and never read the raw export or the sealed file. A step whose run is missing stops with exit code 3, names the commands still to run and writes no file.

`RUNBOOK.md`, Sections 5 and 7, says which dataset each command runs on.

## Files

| File | Created or changed | Job |
|---|---|---|
| `src/clvpipe/trace/results.py` | Created | The three steps |
| `src/clvpipe/trace/policy.py` | Changed | `make_gap_table` and `make_total_table`, each with a fixed list of columns |
| `src/clvpipe/trace/models.py` | Changed | The functions that RD-5 shares have public names, and the two score readers take the split. In `trace fit`, the status of a fit stands beside its model. The other RD-4 output is unchanged |
| `src/clvpipe/trace/writers.py` | Changed | The terminal keeps the spend and CLV columns when the rows shown have none |
| `src/clvpipe/trace/commands.py` | Changed | Three entries in `_STAGE2` |
| `tests/trace/test_rd5_results.py`, `tests/trace/test_rd5_policy.py` | Created | The tests |
| `tests/helpers/stage2_rows.py` | Changed | Made-up seasonality and deploy rows |
| `tests/trace/test_rd4_models.py` | Changed | The list of all steps includes the three new ones |
| `docs/redefense/RUNBOOK.md` | Changed | The three commands |

## Decisions and constraints

- **No customer in `report`.** The actual of each reporting customer is in the sealed file only, so the step shows scores.
- **Missing spend.** When the spend model did not converge, the 12-month CLV total and mean and the mean spend are "not available". A note gives the reason that the deploy run recorded. The cell of a customer without spend is empty, never 0.
- **The totals are not computed a second time.** `stage2.deploy_report` finds the run, checks the SHA-256 of its settings file and gives the totals. The step calls its private function `_read_deploy`, so a change to that function can break the trace. The tests cover it.
- **Seller data (SD-127).** The decision lists neither the monthly counts of the holdout nor the full-data features, so a seller trace shows only how many rows there are. The forecast, spend and CLV of each customer are on the list and are shown by the first 12 characters of the key.
- **Rows kept out.** `stage2 deploy` also saves CLV for the reporting calibration, as input for Stage 3. The trace does not show those rows.
- **Which run.** On the long tier, `report` needs the newest report run to have succeeded (UI-18). On the short tier it shows the run that chose the model. `seasonality` and `deploy` show the newest run that succeeded, as `stage2 deploy-report` does.
- **Content codes.** All three steps start from the frozen choice, so they carry the code of `freeze`. On the short tier, `stage2 report` makes the choice and so changes that code. `trace freeze` must run again after it.
- **Column order.** The terminal leaves out the columns that do not fit. The status in `metrics` and the CLV total in `unvalidated_totals` therefore stand before the less important columns. So does the status in the `fits` table of `trace fit`. The `metrics` table of `trace validate` still has its status last, and a terminal of 120 characters leaves it out.
- **Folders.** RD-4 promised a test of the folder path of `fit`, `validate` and `freeze` (pull request 85). `test_rd5_the_files_are_in_the_folder_of_the_stage2_run_they_show` covers them and the three new steps.
- No file under `core`, `stage1` to `stage4` or `config` changes, so the gate pass and the recorded runs stand.

## Checked on a recorded run

The three commands ran on a temporary copy of the recorded synthetic run with seed 7 (264 customers), without the sealed file. The scores, the gap rows and the 792 forecast rows equal the database, and the totals equal those of the deploy report. Spend and CLV are not available in that run: `fit did not converge`. The commands were not run on seed 11, Online Retail II, Pakistan or a seller dataset.

## For the packages that follow

- **RD-6a part 2 (pull request 86)** also edits `commands.py`, in `run_step`. This change edits only the import line and `_STAGE2`.
- **RD-6c** reads the three files from the folders of their own runs: each step belongs to a different Stage 2 run.
- **RD-10** can filter `unvalidated_deployment_forecast`: one row for each customer and horizon, sorted by key.

## Changes after the review of pull request 89, 28 December 2026

| Point | Change |
|---|---|
| The `deploy` preview lost the spend and CLV columns when the customers in its five rows bought once | The two columns always stay on screen. `test_rd5_the_preview_keeps_spend_and_clv_when_its_rows_have_none` |
| The column order of `report` had no test | `test_rd5_the_status_stands_beside_the_predictor` |
| Three cases had no test | The period of each discount rate, the commands named when `validate` is missing, and a newer fit run after the freeze |
| The terminal cuts a long status at 24 characters | No change yet. The Excel and JSON files hold the whole status |
