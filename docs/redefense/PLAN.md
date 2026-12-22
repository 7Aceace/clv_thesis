# Redefense plan: 8 January 2027

Status: **Proposed**, 22 December 2026. It becomes the plan once Ayes, Ecie and Andre initial Section 8.

| Read this | For |
|---|---|
| This file | What is built, who does it, on which day, and in which order it merges |
| `RUNBOOK.md` | Every command of the demo, what changes at each step, and the expected numbers |
| `CLAUDE_BRIEF.md` | The rules and one ready prompt per work package, to paste into a Claude session |

## 1. The goal

On Friday 8 January 2027 the panel can point at any number and see where it comes from. For every step that changes data or makes an output, the group shows:

1. the data **before** the step,
2. what the step **removed or changed**, and which function did it,
3. the data **after** the step,
4. the same result in the **Ubuntu terminal**, in the **UI**, and in an **Excel file**.

The hard lock for UI and backend, Stage 1 and Stage 2, is Wednesday 6 January 2027.

## 2. Where the project stands

- `main` is at `c172101`, tagged `backend-lock-3`. Stage 1 and Stage 2 (S2.1 to S2.6) are complete on it.
- **No UI is on `main`.** The viewer waits in pull request 36, and the Stage 2 results page in pull request 67.
- The rules R1 to R5 already run and record their counts in `cleaning_ledger`. The rows themselves are not shown per rule. The viewer shows five sample rows for the whole of Stage 1 (UI-13).
- `stage2 validate`, `report`, `deploy` and `deploy-report` print a run ID or a status, not the figures. The figures sit in the database and in the report files.
- By the group's own audit (`docs/stages/demo/BACKEND_FRONTEND_MAP.md`, pull request 36), the viewer covers 2 of 12 commands fully, 2 partly and 8 not at all.
- The repository holds no record of the panel's comments of 17 December. **Writing them down is the first task**, because they can change this plan.

So the pipeline is built. What is missing is the evidence layer, which shows each step.

## 3. What gets built: the `trace` commands

One new read-only package, `src/clvpipe/trace/`, and one new viewer page that shows its output. RD-1, the core and `trace r1`, is built on the branch `claude/admiring-davinci-0duezi`; `RD-1_PLAN.md` states what it checks and shows.

```
pipeline functions (unchanged)
        |
        v
python -m clvpipe trace r1 --dataset synthetic
        |
        +--> table printed in the Ubuntu terminal
        +--> r1.xlsx   sheets: summary, before, removed, after
        +--> r1.json   ----> "Data trace" page in the UI
```

The terminal, the Excel file and the UI all read the same result, so they cannot disagree.

### 3.1 Rules of the design

| Rule | Reason |
|---|---|
| The trace calls the pipeline's own functions (`clean.RULES`, `occasions.build_occasions` and so on). It never rewrites a rule | A second version of R1 could differ from the real one |
| Each Stage 1 trace compares its counts with the recorded `cleaning_ledger` and tables. A mismatch stops with exit code 4 | The panel sees the recorded run, not a lookalike |
| It opens the database read-only and writes only under `reports/trace/<run_id>/` of the dataset's data folder | No recorded result can change |
| No file under `core/`, `stage1/`, `stage2/` or `config/` changes | The gate pass fingerprints most of these files (`stage2/gate.py`, `relevant_files`). A change there voids the pass, and the recorded runs must be repeated |
| It never opens the sealed file | Rule S; import contract SD-40 |
| For a non-synthetic dataset without a freeze row, rows after the reporting cutoff are left out and only counted | R1 to R5 run before the split, so their rows include the holdout period |
| `orii_bench` gives counts only | It reads the file of `online_retail_ii`, so its rows can lie in that dataset's holdout |
| For `ato` and `joenel` it shows counts per rule and no rows | SD-117 allows a hash prefix with `x`, `t_x`, `t_cal` and `m_x_amt` only |
| At most 50,000 rows go on one Excel sheet, and the summary gives the full count | One Excel sheet holds 1,048,576 rows, and Online Retail II has 1,067,371 |

### 3.2 The steps

| Command | Shows | Pipeline function |
|---|---|---|
| `trace read` | Raw export rows as Excel holds them, per file | `formats.read_export` |
| `trace canonical` | Raw columns to canonical fields, dates, money, status map, username to key | `canonical.to_canonical`, `pseudonymize.hash_usernames` |
| `trace r1` | Before, removed, after: rows with no buyer | `clean.r1_unattributed` |
| `trace r2` | Before, removed, after: orders not completed, by raw status label | `clean.r2_status` |
| `trace r3` | Before, removed, after: duplicates, each beside the copy that is kept | `clean.r3_duplicate` |
| `trace r4` | Before, removed, after: zero or negative lines and orders | `clean.r4_non_positive`, `occasions.apply_r4_orders` |
| `trace r5` | Before, removed, after: rows outside complete months | `months.complete_months`, `clean.apply_r5` |
| `trace occasions` | Lines to orders to occasions, with the merged orders side by side | `occasions.build_order_header`, `build_occasions` |
| `trace splits` | The calibration and holdout windows, and rows on each side | `splits.plan_windows`, `peak_window`, `adversarial_plan` |
| `trace rfmt` | A customer's occasions, then `x`, `t_x`, `t_cal`, `m_x_amt` | `features.rfm_t` |
| `trace journey` | One order per rule and one that survives, followed from Excel row to customer figures. `--seed` picks others | all of the above |
| `trace gate` | 30 published values beside the group's estimates | table `gate_check` |
| `trace fit` | Every model, split, start, log-likelihood, convergence and parameter | `model_fit`, `model_param`, `model_trigger`, `independence_check` |
| `trace validate` | Forecast beside actual per customer, then MAE, RMSE, Spearman and the baselines | `forecast`, `validation_metric`, `classification_metric` |
| `trace freeze` | The candidates, who is excluded and why, and the choice | `freeze`, `freeze_choice` |
| `trace report` | Reporting-origin scores after the freeze | `validation_metric`, `classification_metric` |
| `trace seasonality` | Actual and expected occasions per month, ratio and gap | `seasonality_gap` |
| `trace deploy` | Full-data features, then the 30-day, 90-day and 12-month forecast, spend and CLV | `customer_full_features`, `forecast` |
| `trace calls-stage1` | Every data function in the order it really ran, nested, with its input, its output, and the function that made the input (Section 3.5) | recorded from a live run |
| `trace calls-stage2` | The same for Stage 2, recorded while the demo folder is prepared | recorded from a live run |
| `trace stage1`, `trace stage2` | Every step of the stage in order | |

A new command needs no change to `core/cli.py`. Each stage fills a `COMMANDS` table and `src/clvpipe/__main__.py` joins them; that file is outside the gate fingerprint.

### 3.3 What was checked on 22 December

A throwaway prototype on synthetic data (seed 7) used the pipeline's own functions to write the before, removed and after Excel for R1 to R5 in 3.3 seconds. All five counts matched the recorded ledger. The prototype is not in the repository; the real package is work packages RD-1 to RD-5. The real `trace r1` takes 1.7 seconds on seed 11. On 1,067,371 made-up rows, the size of Online Retail II, it takes about 30 seconds after the workbook is read and uses 1.6 GB of memory, so it runs before the day and not live.

### 3.4 The shared file format

RD-1 merges this first, so the other packages can work at the same time. Each trace file holds:

```json
{
  "trace_version": 1,
  "step": "r1",
  "title": "R1: remove rows with no order ID or no buyer",
  "dataset": "synthetic", "role": "synthetic",
  "functions": ["clvpipe.stage1.clean.apply_rules", "clvpipe.stage1.clean.r1_unattributed"],
  "basis": "Section 3.2.3; Table 3.1 (R1)",
  "command": "python -m clvpipe trace r1 --dataset synthetic",
  "previous_step": "canonical", "next_step": "r2",
  "source_run_id": "<stage 1 run id>",
  "source_commit": "<commit of that run>",
  "trace_commit": "<commit that made this file>", "trace_dirty": false,
  "input_digest": "<12 characters>", "output_digest": "<12 characters>",
  "counts": [{"name": "rows", "before": 1797, "removed": 1, "after": 1796,
              "recorded": [1797, 1, 1796], "change": "removed", "match": true}],
  "tables": [{"name": "before", "columns": ["..."], "rows_total": 1797,
              "rows": [["..."]], "rows_shown": 1797}],
  "withheld": null,
  "notes": []
}
```

Every row table carries the source file number and the Excel row number (`_src_file`, `_src_row`), so a panel member can open the raw export and find the same row.

### 3.5 From one output to the next input

The panel sees the movement of data at two levels.

**Between steps.** Every step names the step before it and the step after it. The rows it receives must equal the rows the step before gave out, compared by content and not only by count. A difference stops with exit code 4. The first line on screen reads, for example, "Input: 1,796 rows, the output of R1. Match."

**Inside a step.** `trace calls-stage1` runs Stage 1 and records the pipeline's real function calls with Python's own `sys.setprofile`, so no pipeline file changes. A prototype on synthetic data (seed 11) gave this, shortened here:

```text
clean.apply_rules          in  1797 rows  [from canonical.to_canonical]    out 1617 rows
  clean.r1_unattributed    in  1797 rows                                   out 1 marked
  clean.r2_status          in  1796 rows                                   out 117 marked
  clean.r3_duplicate       in  1679 rows                                   out 61 marked
  clean.r4_non_positive    in  1618 rows                                   out 1 marked
occasions.build_order_header  in 1617 rows [from clean.apply_rules]        out 1036 orders
clean.apply_r5             in  1617 rows  [from clean.apply_rules]         out 1598 rows
occasions.build_occasions  in  1023 orders                                 out 1004 occasions
splits.build_splits        in  1598 lines, 1023 orders, 1004 occasions
  features.rfm_t           in  1004 occasions [from occasions.build_occasions]  out 195 customers
```

- One Stage 1 run makes 167,436 calls, most of them on single cells. The view shows the 19 public calls that take or return a data table. It also prints the full number, so nothing is hidden.
- The ledger of a recorded run equals the ledger of a normal run, so recording does not change the result.
- Not every input can be linked. In the prototype 1,023 orders had no "from", because the pipeline filters the table between two functions. Such an input reads "filtered in the pipeline", never a guess.
- It runs on synthetic data only, in a temporary data folder that is deleted at the end, because it makes a new Stage 1 run. It prints names and row counts, never cell values.
- Stage 2 was not tried. Its fit makes many more calls and may run much slower under recording. RD-9 tests that first. If it is too slow, the Stage 2 view records `validate`, `freeze` and `report` only, and `trace fit` shows the fit's input table and output tables.

### 3.6 The UI

The viewer of pull requests 36 and 67 has six pages. The redefense adds one page, "Data trace", and one view inside it. Each page reads the files that the terminal wrote, so the UI never works out a figure of its own.

| Page | State | Shows | Backend it stands for |
|---|---|---|---|
| Upload a dataset | PR 36 | Choosing a public dataset, or a seller one on a custodian start | `loaders.intake` |
| Ingestion | PR 36 | Building the synthetic export | the builder of S1.2 |
| Pipeline run | PR 36 | Stage 1 running, with R1 to R5 as sub-steps | `stage1 run` |
| Results report | PR 36 | Ledger, months, splits, CDNOW gate | `stage1 report`, `stage2 gate` |
| Seller results | PR 36 | Recorded seller figures, by hash prefix | `demo extract` |
| Stage 2 results | PR 67 | Recorded fit, validation, freeze and deploy figures | `stage2 report`, `deploy-report` |
| **Data trace**, Stage 1 | **RD-6a** | Any step: function, command, counts with the match, the tables before, removed and after with the removed rows coloured, the withheld note, the Excel button, links to the step before and after | `trace read` to `trace rfmt`, `trace journey` |
| **Data trace**, path view | **RD-6b** | All steps in one row, each with its rows in and out, and the function calls nested under their step | `trace calls-stage1` |
| **Data trace**, Stage 2 | **RD-6c** | The same page for Stage 2, with "not available" and its reason where a model did not converge | `trace gate` to `trace deploy` |

- **The page needs no other package to start.** It is built on the real `r1.json` of RD-1. Each later step appears on its own when its file exists.
- **Two viewers on the day.** A frozen dataset refuses `stage1 run`, so the live folder and the finished folder each get their own viewer, on ports 8501 and 8502. Section 3 of `RUNBOOK.md` has the commands.
- **One new file.** The page goes into `src/clvpipe/demo/tracepage.py`, because `app.py` already has more than 2,200 lines. `app.py` only gains the link to it.

## 4. Decisions the group makes first

Due **Wednesday 23 December**. No trace code merges before D1 and D2 are initialled. RD-1 is built and waits for them. The IDs are the next free ones today; check again before use.

| # | Question | Recommendation | Record |
|---|---|---|---|
| D1 | New dates and what may still merge | Lock on Wed 6 January, 12:00, one tag `redefense-lock`. Open until then: `src/clvpipe/trace/`, `src/clvpipe/demo/`, their tests, `__main__.py`, the import contracts in `pyproject.toml`, documents. Closed: `core`, `stage1`, `stage2`, `config` | SC-1 fourth amendment; FX-1 deadline |
| D2 | What `trace` may show | Section 3.1 of this plan | SD-126 |
| D3 | Seller data in `trace` | Counts per rule, no rows. Row-level before and after is shown on synthetic and on Online Retail II | SD-127 |
| D4 | SD-119 deletes the raw seller exports after the defense. Do they stay until 8 January? | Keep until the redefense, then delete. First confirm that no laptop has deleted them, that the signed NDAs cover the new date, and that the adviser is told | SD-128 |
| D5 | The "Data trace" page | It renders the trace files and shows the exact command. Stage 2 is run in the terminal and shown in the UI, as UI-18 already says | UI-19 |
| D6 | Which synthetic data the demo uses | Builder seed 11 in place of 7. With 7, the spend model does not converge, so spend and CLV read "not available". Say on screen that the data is made up and why this seed is used | UI-20 |
| D7 | Pull request 68 (issue 66) | Leave it out until after 8 January. The recorded `ato` and `joenel` fits all converged, so no shown result changes | Known limit |

**If the panel asked for a change to a formula, rule or model,** that is different work: it opens `stage1` or `stage2`, voids the gate pass or the recorded runs, and needs all three initials. It must merge by Tuesday 29 December, so that the gate and every recorded run can be repeated on 2 to 4 January.

## 5. Work packages

One branch and one pull request each. Tests come first. The author never reviews their own pull request.

| ID | What | Owner | Reviewer | Files | Done when |
|---|---|---|---|---|---|
| RD-0 | Panel comments list; records D1 to D7 | Ayes | Ecie, Andre | `docs/` | Every comment has an owner and the step that answers it |
| RD-1 | Trace core: file format, terminal table, Excel writer, masking and holdout rules, ledger check, command table, import contract, `trace r1` as the first step | Ayes | Andre | `src/clvpipe/trace/`, `__main__.py`, `pyproject.toml`, `tests/trace/` | `trace r1` prints, writes both files, matches the ledger, and refuses on a changed count |
| RD-2 | `trace read`, `canonical`, `r2` to `r5` | Ayes | Ecie, who owns the cleaning code | `trace/cleaning.py` | R1 to R5 match the ledger on seeds 7 and 11 |
| RD-3 | `trace occasions`, `splits`, `rfmt`, `journey` | Ayes | Andre | `trace/features.py` | Main plus sealed counts equal the total after R5, and the sealed file is never opened |
| RD-4 | `trace gate`, `fit`, `validate`, `freeze` | Andre | Ecie | `trace/models.py` | Every figure equals its table row |
| RD-5 | `trace report`, `seasonality`, `deploy` | Andre | Ayes | `trace/results.py` | Same, and a missing spend model shows as "not available" with its reason |
| **RD-6a** | "Data trace" page, Stage 1: step list, counts, tables, Excel button, exact command | Ecie | Ayes | `demo/tracepage.py`, `tests/demo/` | Any trace file renders with no step-specific code |
| **RD-6b** | Path view: every step in one row, and the function calls under it | Ecie | Andre | `demo/tracepage.py` | Each "from" on screen equals the file; a missing step reads "not run yet" |
| **RD-6c** | "Data trace" page, Stage 2 | Ecie | Andre | `demo/tracepage.py` | Every Stage 2 step renders on seeds 7 and 11 |
| **RD-7** | Demo seed, page order for the panel, wording | Ecie | Ayes | `src/clvpipe/demo/` | The page order follows `RUNBOOK.md` |
| RD-9 | `trace calls-stage1`, `trace calls-stage2` (Section 3.5) | Andre | Ayes | `trace/calls.py` | The recorded run's ledger equals a normal run's; every shown input is linked or marked as filtered |
| RD-8 | Dry runs, timings per laptop, final runbook, deck, drills | Andre | Ecie | `docs/redefense/` | All three laptops finish the runbook from a clean clone |

Ecie works on the UI only, from 23 December to the lock, apart from two reviews. That is why RD-2 goes to Ayes and RD-9 to Andre.

RD-2 to RD-5 touch different files, so they can run in parallel after RD-1. Each only adds its own lines to the `STEPS` table of `trace/commands.py`.

## 6. Schedule

No work: Thursday 24 December evening, all of Friday 25 December, Thursday 31 December and Friday 1 January. Wednesday 30 December is Rizal Day, a public holiday that is not on the group's list of days off, so it is planned as a light day.

| Day | Ayes: backend, Stage 1 | Ecie: UI | Andre: backend, Stage 2 | End of day |
|---|---|---|---|---|
| **Tue 22 Dec** | List the panel comments; draft D1 to D4; fix pull requests 40 and 59 | Collect the three initials on UI-13 to UI-17; bring 36 up to date with `main`; make the changes Ayes asked for in 63; draft D5, D6 | Review 36; approve 62 | Group call: agree on this plan. RD-1 is on its branch |
| **Wed 23** | Read RD-1 line by line; review the seller pages of 36 and all of 63 | Review 40; fix 67 (below) | Merge 36; review 59; start test cases for RD-4 | D1 to D7 initialled; 36, 40, 59, 63, 62 merged; 33 and 41 closed |
| **Thu 24, until 17:00** | Open and merge RD-1; start RD-2 | Retarget 67 to `main`, merge it; start RD-6a | Review RD-1 and 67 | RD-1 and 67 merged, or first on Saturday |
| Fri 25 | Off | Off | Off | |
| **Sat 26** | RD-2 | RD-6a | RD-4 | Drafts open |
| **Sun 27** | RD-2 merged; start RD-3 | Review RD-2; RD-6a ready for review | RD-4 | R1 to R5 on `main` |
| **Mon 28** | Review RD-6a; RD-3 | RD-6a merged; review RD-4; start RD-6b | RD-4 merged; start RD-5 | R1 to R5 visible in the UI |
| **Tue 29** | RD-3 merged; review RD-5 | RD-6b ready for review | Review RD-3; RD-5 merged; start RD-9 | All `trace` commands except RD-9 on `main` |
| **Wed 30, light** | First dry run, terminal | RD-6b merged; first dry run, UI | Review RD-6b; first dry run, timings; RD-9 | One list of defects, each with an owner |
| Thu 31, Fri 1 Jan | Off | Off | Off | |
| **Sat 2 Jan** | Review RD-9; fix defects; run Online Retail II | RD-6c merged | RD-9 merged; review RD-6c; Stage 2 run for the demo folder | Defects from the first dry run closed |
| **Sun 3** | Review RD-7; second dry run | RD-7 merged; second dry run | Second dry run; draft RD-8 | **UI complete.** Runbook passes on all three laptops |
| **Mon 4** | Last fixes | Last UI fixes; no new page | Last fixes; review | **18:00: last feature merged. What is unfinished is cut** |
| **Tue 5** | Third dry run from a clean clone; bug fixes only | Same; deck screenshots | Same; final timings | RD-8 merged; `main` is green |
| **Wed 6: LOCK** | 09:00 final check; seller counts on the custodian laptop, by hand | Prepare the live folder and both viewers | **12:00 tag `redefense-lock`**; prepare the Stage 2 demo folder | Three laptops on the tag; demo folders built and copied |
| **Thu 7** | Rehearse twice; drills on each other's code | Same | Same | No code. The deck closes at 18:00 |
| **Fri 8** | **Redefense** | **Redefense** | **Redefense** | |

### UI milestones

| Merged by | Package | What the panel can see from then on | Waits for |
|---|---|---|---|
| Wed 23 Dec | PR 36 | Stage 1 running, its report, the CDNOW gate | Initials on UI-13 to UI-17 |
| Thu 24 Dec | PR 67 | Stage 2 results | PR 36 |
| Mon 28 Dec | RD-6a | R1 to R5: before, removed and after, with the Excel button | RD-1, PR 67 |
| Wed 30 Dec | RD-6b | The whole path on one screen. The calls fill in when RD-9 merges | RD-6a |
| Sat 2 Jan | RD-6c | Every Stage 2 step | RD-4, RD-5 |
| Sun 3 Jan | RD-7 | Pages in the order of the demo, seed 11 | RD-6c |
| Mon 4 Jan, 18:00 | Fixes | No new page after Sunday | Dry runs |

There are 13 working days to the lock and the buffer is small: 2 to 4 January.

## 7. Merge sequence

Rules (GitFlow v2): branch from fresh `main`; update by merging `main`, never rebase; one approval; green CI; the reviewer squash-merges. After each merge, the next branch in the table merges `main` before its review ends.

| # | Pull request | Needs before merge | Target |
|---|---|---|---|
| 1 | **#36** demo viewer | Initials on UI-13 to UI-17; Andre's review; Ayes on the seller pages; merge `main` | Wed 23 Dec |
| 2 | Close **#33** | Superseded by 36 | with 1 |
| 3 | **#40** kit v3 | A first line saying that the SC-1 fourth amendment replaces its dates; Ecie's review | Wed 23 |
| 4 | **#59** SD-124 | Andre's three points of 16 December; the N5 record that repeats the recorded runs on `backend-lock-3` | Wed 23 |
| 5 | **#63** G1 evidence | Ayes's three changes | Wed 23 |
| 6 | **#62** G2-D pack | Andre's approval; merge `main` | Wed 23 |
| 7 | **RD-0** decisions D1 to D7 | Three sets of initials | Wed 23 |
| 8 | **#67** Stage 2 results page | 1; initials on UI-18 and the UI-5 look row; the fix below; then retarget from `feature/demo-ui` to `main` | Thu 24 |
| 9 | Close **#41** | Reference only | with 8 |
| 10 | **RD-1** trace core | 7 | Thu 24 |
| 11 | **RD-2** cleaning rules | 10 | Sun 27 |
| 12 | **RD-6a** Data trace page, Stage 1 | 8, 10 | Mon 28 |
| 13 | **RD-4** gate, fit, validate, freeze | 10 | Mon 28 |
| 14 | **RD-3** occasions, splits, features | 10 | Tue 29 |
| 15 | **RD-5** report, seasonality, deploy | 13 | Tue 29 |
| 16 | **RD-6b** path view | 12 | Wed 30 |
| 17 | **RD-9** function calls | 14, 15 | Sat 2 Jan |
| 18 | **RD-6c** Data trace page, Stage 2 | 12, 15 | Sat 2 Jan |
| 19 | **RD-7** demo seed and page order | 18 | Sun 3 Jan |
| 20 | Defect fixes, one pull request each | A dry run that found them | Mon 4, 18:00 |
| 21 | **RD-8** final runbook | 20 | Tue 5 |
| 22 | Tag `redefense-lock` | CI green; the check below | **Wed 6, 12:00** |
| | **#68** degenerate starts | Stays a draft until after 8 January (D7) | |

- **Why this order.** #40, #59 and #62 all edit the Stage 2 checklist; #59 and #63 both edit the Stage 1 decisions; #59 and #62 both edit the Stage 2 decisions. One at a time avoids conflicts. All open branches merged cleanly with `main` when checked on 22 December.
- **Do not delete `feature/demo-ui` when 36 merges** until 67 is retargeted to `main`. Because 36 is squash-merged, 67 then needs `main` merged into it, and its diff checked for repeated changes.
- **The fix in 67.** `_customer_keys` in `src/clvpipe/demo/stage2view.py` catches every exception, so the check for full customer keys can pass without checking anything. It must catch only the missing-table error.

**The check before the tag.** This prints nothing when the pipeline is untouched, and then the runs recorded on `backend-lock-3` stay valid:

```bash
git diff --stat backend-lock-3 HEAD -- src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 config
```

If it prints a file, repeat the gate and every recorded run on the new tag.

Pull request 59 records whether the runs were in fact repeated on `backend-lock-3`. Ayes confirms that on 22 December; if they were not, they are repeated on 26 and 27 December.

## 8. If time runs short

Cut from the top. Never cut R1 to R5.

1. RD-7 wording and page order.
2. `trace journey` and `trace calls-stage2`. `trace calls-stage1` stays.
3. RD-6c. The results page of pull request 67 already shows Stage 2; the terminal and Excel show each step.
4. RD-6b. The step list of RD-6a already links each step to the next.

**Must exist on 8 January:** `trace calls-stage1`, `trace r1` to `r5`, `occasions`, `splits`, `rfmt`, `gate`, `fit`, `validate`, `freeze`, `report` and `deploy` in the terminal and in Excel, and the "Data trace" page for all Stage 1 steps.

| Risk | Answer |
|---|---|
| A long Stage 2 command runs in front of the panel | Fit and seasonality run before the day. `RUNBOOK.md` lists which commands are live |
| The UI fails on the day | The same step runs in the terminal, and the Excel files are already on the laptop |
| A laptop fails | All three laptops hold the tag and the same demo folder |
| A late change breaks a recorded run | The `git diff` check above, and no pipeline change after 29 December |
| Seller data appears on screen or in a Claude session | `trace` gives counts only for `ato` and `joenel`, and only the custodian runs it, by hand |

### Sign-off

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | | | |
| Ecie | | | |
| Andre | | | |
