# 2026-12-26 RD-3: occasions, splits, the sealed file, the peak window and the features

Stage: redefense (shows Stage 1)   Driver: Ayes   Reviewer: Andre   Branch: `feature/rd-3-trace-features`   Tag: none

Status: **built, ready for review.** Built on `main` at `f1be210`. Plan: `docs/redefense/RD-3_PLAN.md`.

## What changed, in plain words

RD-1 and RD-2 show Stage 1 up to rule R5. This change adds the steps after it, each as one command: `python -m clvpipe trace <step> --dataset <id>`.

| Step | Shows | Thesis |
|---|---|---|
| `occasions` | Lines grouped into orders, and the orders of one customer and day merged into one occasion | 3.2.5 |
| `splits` | The windows, the average of each pair of months, and the rows kept and sealed | 3.2.5, Table 3.7 |
| `sealed` | PC-2: the recorded hash, the result of Stage 1's own check of the file, and the freeze time | 3.2.5, 3.2.12 |
| `peak` | PC-4 and PC-11: orders per month, the pair chosen, and the chart `peak.png` | 3.2.5, 3.2.11 |
| `rfmt` | Five customers' occasions beside `x`, `t_x`, `t_cal` and `m_x_amt`, and every customer's features | 3.2.3, Equations 24 to 27 |
| `journey` | One row removed by each rule and one kept, from the Excel row to the buyer's features. `--seed` changes the pick | 3.2.1.2 to 3.2.5 |

Every step works the rows out again with the pipeline's own functions. It then compares the lines, the orders and the occasions up to the cutoff with the main file, value by value. `splits`, `sealed`, `peak`, `rfmt` and `journey` also compare the windows, the peak window and its averages, and the last two compare `customer_calib`. A difference stops the command with exit code 4, and no file is written.

## Files

| File | Created or changed | Job |
|---|---|---|
| `src/clvpipe/trace/features.py` | Created | The six steps and the chart |
| `src/clvpipe/trace/cleaning.py` | Changed | Five helpers lose their underscore because `features.py` uses them; `after_r5` is shared by `r5` and `occasions`; `r4` names `occasions` as its next step for a dataset without R5 |
| `src/clvpipe/trace/checks.py` | Changed | `require_main`, the comparison with a table of the main file |
| `src/clvpipe/trace/policy.py` | Changed | `make_peak_table`, the allow list for the two peak tables |
| `src/clvpipe/trace/writers.py` | Changed | The chart is moved into place together with the two files; five short tables are printed in full; the decimals of a number, and the cut hash of a file, are no longer taken for a mobile number |
| `src/clvpipe/trace/commands.py`, `source.py` | Changed | Six lines in `STEPS`, the chart, and the seed for `journey` |
| `tests/trace/test_rd3_features.py` | Created | The tests |
| `tests/trace/test_rd2_cleaning.py` | Changed | One assertion: the next step of `r4` without R5 |
| `docs/redefense/RUNBOOK.md` | Changed | The output of the six steps, and when `peak` may run on a seller dataset |
| `docs/stages/stage1/DECISIONS.md` | Changed | The `trace peak` row of Section 25.3, PNG files in SD-128 point 6, and their sign-off in Section 25.8 |

## Decisions and constraints

- **Sellers' orders per month (Ayes, 26 December).** `trace peak` shows `ato` and `joenel` the orders per month of the reporting calibration, the pair averages and the chart, read as "Counts of each Stage 1 step" in SD-127. The months show when a seller's data starts and how much is sold in each month. `trace r5` keeps its total only, as agreed in PR 76. Andre accepted it on conditions and Ecie accepted it (pull request 84). Section 25.8 of the Stage 1 `DECISIONS.md` records them. The NDA check for monthly order totals and the three sets of initials are done since 27 December, so the custodian may run `trace peak` on a seller dataset, by hand. A seller's figure goes into the manuscript or the repository only under D9.
- The chart of a seller does not name the dataset, so it can be captioned as the seller prefers (3.3.4).
- `peak.png` of a seller is a trace file. It is deleted with the exports (SD-128 point 6, with PNG named by Section 25.8), and it is never downloaded from the viewer (SD-127 point 8).
- The other steps give a seller counts only, and `rfmt` gives one row per customer through `make_local_table`. `journey` refuses a dataset that gives counts only.
- The trace never opens the sealed file (SD-126 point 1). `sealed` calls `integrity.check_main`, which hashes the file as bytes (SD-112). The other five steps work when the file is not there.
- `splits` and `sealed` print the number of sealed rows for a public dataset before its freeze, as the brief asks. The numbers go into the trace and never into a log line (SD-7).
- `sealed` names `occasions` as its previous step, not `splits` as the plan says, because its input is all the occasions. The content code then matches the step it names.
- The chart marks only the months that the average counts. With seed 11 those are November and December of 2022 and 2023, not of 2021, so the marked bars give 109.5. The chart is refused when they do not give the average of the table.
- P is undefined for a dataset without a complete calendar year in its calibration. `peak` then shows the months, no pair and the reason.
- The five customers and the six rows are picked by their place in the export, never by key, because a key differs on each laptop.
- No file under `core`, `stage1` to `stage4` or `config` changes, so the gate pass and the recorded runs stand.

## For the reviewer

- An average such as 31,054.09227272727 holds digits that read as a mobile number, and the check of RD-1 refused the whole trace. It now searches a number without its decimals. A number of 12 digits that starts with 639 is still refused.
- Known limit: a number still passes the mask when an export file name carries it as `sha256:` and 12 digits, or in private-use characters. Windows does not allow the first name, and a seller dataset prints no file name.
- The labels of the marked bars stand upright, so that they stay apart over 64 months.
- `peak` names `splits` as its previous step, but its content code covers the orders and that of `splits` the occasions. A note in the trace says so.
- `rfmt` names `fit` as its next step. Its output code covers `split_id, customer_key, x, t_x, t_cal, m_x_amt` of `customer_calib`, sorted by split and key, as `trace fit` reads them, so both show the same code. `test_rd4_fit_starts_from_what_rfmt_passes_on` holds this for synthetic, short-tier and seller-like data.
- `features.py` uses `splits._cell` and `splits._pair_text`, as `cleaning.py` uses `clean._source_order`. The other choice is a second version of the stored format.
- The equality of `line_item` covers the count check that the brief names. The count is still shown as "recorded by the run".

## `main` merged in after pull request 85, 27 December 2026

| Where | Result |
|---|---|
| `src/clvpipe/trace/commands.py` | The six steps are in `_STAGE1`, so `STAGE1_STEPS` names them. `run_step` loads the source with its `seed` for a Stage 1 step only, takes the folder from `trace.source_run_id`, and writes the chart |
| `src/clvpipe/trace/policy.py` | Both table makers stay: `make_peak_table` and `make_score_table` |
| `src/clvpipe/trace/features.py` | The output code of `rfmt` uses the order of columns that `trace fit` reads |
| `tests/trace/test_rd4_models.py` | `test_rd4_the_stage1_steps_are_named_in_order` names the six steps, and the test of the shared code is new |
| `docs/redefense/RUNBOOK.md` | Both rows of the run order stay, as 15b and 15c |

Pull request 86 adds `loaded` to `run_step` on the same lines. Whichever merges second keeps both `loaded` and `seed`, inside the Stage 1 branch.
