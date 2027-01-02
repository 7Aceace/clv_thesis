# Redefense plan: 8 January 2027

Status: **Proposed**, 22 December 2026, on `main` since 23 December (pull request 70). Checked against GitHub on Saturday 2 January, 11:45; Section 2.1 holds the state. **✓ marks what is done:** merged on `main`, or Closed in its record. It becomes the plan once Ayes, Ecie and Andre initial Section 8. The seller results (D3) were widened on 23 December, at Ayes's request. Each changed section carries a note, and Section 9 lists every finding of Ecie's review with its answer.

| Read this | For |
|---|---|
| This file | What is built, who does it, on which day, and in which order it merges |
| `PANEL_COMMENTS.md` | The 15 comments of 17 December, each with its answer, owner and date |
| `RUNBOOK.md` | Every command of the demo, what changes at each step, and the expected numbers |
| `CLAUDE_BRIEF.md` | The rules and one ready prompt per work package, to paste into a Claude session |
| `docs/full_defense/PLAN.md` | Stage 3 and Stage 4, for the 100 percent defense in January. It takes no time from this plan before the lock |

## 1. The goal

On Friday 8 January 2027 the panel can point at any number and see where it comes from. For every step that changes data or makes an output, the group shows:

1. the data **before** the step,
2. what the step **removed or changed**, and which function did it,
3. the data **after** the step,
4. the same result in the **Ubuntu terminal**, in the **UI**, and in an **Excel file**.

The hard lock for UI and backend, Stage 1 and Stage 2, is Wednesday 6 January 2027.

## 2. Where the project stands

- `main` is at `54df8ca` (2 January, 11:33), with RD-0 to RD-5, RD-6a, RD-6b, RD-9 and RD-10. Its pipeline is still that of `backend-lock-4` (`c27d35c`), and the check of Section 7 prints nothing. Stage 1 and Stage 2 (S2.1 to S2.6) are complete on it.
- **The trace on `main` runs from the export to the forecast without a gap:** `trace export`, `read`, `canonical`, `hash`, `r1` to `r5` (pull requests 72 and 76), `occasions`, `splits`, `sealed`, `peak`, `rfmt`, `journey` (84), `gate`, `fit`, `validate` and `freeze` (85), `report`, `seasonality` and `deploy` (89), in the terminal and in Excel. `trace calls-stage1` lists the function calls of Stage 1 in the order they ran (97, 99). Every `trace` command of the redefense is built.
- **The viewer is on `main`** (pull requests 36, 67, 78, 86, 91, 98 and 102). It covers Stage 1, the CDNOW gate and the recorded Stage 2 results. While Stage 1 runs, it shows the hashing step and "removed X of Y" for each rule. After a synthetic run, nine steps open on the run page, from the export to R5, with the Excel button. The "Data trace" page shows the whole path of Stage 1 on one screen. Every customer table has a filter and a sort.
- The rules R1 to R5 already run and record their counts in `cleaning_ledger`. The terminal, Excel and the viewer now show the rows of each rule, on synthetic data. For a seller, the viewer shows counts only.
- `stage2 validate`, `report`, `deploy` and `deploy-report` print a run ID or a status, not the figures. The figures sit in the database and in the report files.
- By the group's own audit (`docs/stages/demo/BACKEND_FRONTEND_MAP.md`), the viewer covers 2 of 12 commands fully, 2 partly and 8 not at all. The count is from before pull request 67. Pull request 86 lists the new pages in that file and leaves the count as it was.
- **The panel's 15 comments of 17 December are listed** in `PANEL_COMMENTS.md`, each with an owner, a date and the package that answers it. None asks for a change to a rule, formula or model. They add three `trace` commands, filter and sort controls (RD-10), the documentation (RD-11), a package for the panel (RD-12) and three decisions (D8 to D10).
- **The recorded runs of `ato` and `joenel` are done,** Stage 1 and Stage 2, and are with Andre (reported by Ayes on 27 December). Andre reports `cdnow`, `synthetic`, `online_retail_ii` and `pakistan` done on 26 December on `backend-lock-4` (pull request 85, issue 66). Only `orii_bench` has no record yet. Section 2.1 lists what still confirms the seller runs.

So the pipeline is built. What is missing is the evidence layer, which shows each step.

### 2.1 Progress on Saturday 2 January, 11:45

**11 of the 17 rows of Section 5 are merged:** RD-0 to RD-5, both parts of RD-6a, RD-6b, RD-9 and RD-10. RD-9 merged three days early, and RD-10 on time, before noon today. Left: RD-6c, RD-6d, RD-7, RD-8, RD-11 and RD-12.

**Pull requests: who reviews what.** The reviewer approves and squash-merges. The author never approves their own.

| Pull request | Author | Reviewer | State on 2 January | Next step |
|---|---|---|---|---|
| **104** nine defects of the first dry run | Ayes | **Ecie and Andre** | CI is green on `cd1ddda`. UI-25 is Closed on the branch, with all three sets of initials. 102 merged first, so the branch now has a text conflict in `DECISIONS.md` and `BACKEND_FRONTEND_MAP.md`. Both reviews are comments, and GitHub counts no approval yet | Ayes merges `main` in and keeps both sides. Ecie or Andre submits an approval as a review. Merge 12 hours after the new link in the group chat (UI-22, point 4), so late tonight at the earliest |
| **68** degenerate starts | Andre | None asked yet | A draft until after 8 January (D7) | None before the lock |
| ✓ **102** RD-10, filter and sort | Ecie | Ayes and Andre | **Merged** on 2 January, 11:33, `54df8ca` | Done |
| ✓ **103** `trace calls-stage2` is cut | Ayes | Ecie | **Merged** on 1 January, 22:55, `f7d7621` | Done |
| ✓ **99** the last tests of RD-9 | Andre | Ecie and Ayes | **Merged** on 31 December, 13:20, `a260903` | Done |
| ✓ **98** speed fix, issues 93 and 94 | Ecie | Ayes and Andre | **Merged** on 30 December, 22:14, `638a3bc` | Done |
| ✓ **97** RD-9, the function calls, with issue 92 | Andre | Ayes | **Merged** on 30 December, 19:29, `0470514` | Done |

**New decisions since 30 December**

| Decision | What it says | Record |
|---|---|---|
| ✓ `trace calls-stage2` is cut for the redefense | No comment of the panel asks for it, and SD-126 point 7 allows the temporary recorded run for Stage 1 only. `RUNBOOK.md`, Section 6, has the answer for the panel | All three, on 97. On `main` (103) |
| ✓ A date written day or month first gets no sort | A deviation from UI-24 point 1, for one kind of column. It keeps its "contains" filter | Ayes and Andre agreed on Ecie's proposal. On `main` (102) |
| ✓ UI-25, the address names the open page | A refresh keeps the page, and a new page opens at its top. During a build the address names no page | Closed on 1 January by all three. It reaches `main` with 104 |
| ✓ One pull request for nine dry-run defects | Row 20 of Section 7 asks for one each. They share 104, given the time before the lock | Ecie agreed on 104 |
| ✓ D9, the sellers' totals and peak chart in the document | The signed NDAs cover them. Checked by Ayes on 30 December | Section 26.2 of the Stage 1 `DECISIONS.md` |

**The first dry run,** UI side, by Ecie on 30 December, found 13 defects:

| Defects | State |
|---|---|
| D1 to D3, D5 to D7, D10 to D12 | Fixed in 104. D7 closes issue 101 |
| D4 a page that hangs, D8 the file clicks | Ecie tests them again. D4 points to a browser profile and not to the viewer |
| D9 the first start is slow | No change: the libraries load once |
| D13 | A question for the group, still open |

**The order of the viewer work, from 29 December.** Ecie proposed RD-6c before RD-10. Ayes answered with RD-10 first, and Ecie confirmed that order on 29 December. All of these change `demo/tracepage.py`, so each starts from `main` after the one before it is merged:

1. ✓ **RD-6b** (91), merged on 29 December.
2. ✓ **The speed fix** (98), merged on 30 December, one small pull request for issues 93 and 94. 93: the page keeps the links and counts of each trace file in memory, not its tables, and one click draws the page once. 94: the path row leaves out a step that the trace refuses for the dataset. Ayes's point 2 on 86, closed steps, is not in it. It is issue 101, and 104 fixes it. Every click on a filter draws the page again, so the fix comes before RD-10.
3. ✓ **RD-10**, filter and sort (102), merged on 2 January. The control is in the function that draws every trace table, so the tables of RD-6c get it too.
4. **RD-6c, next:** `validate` and `deploy` only on Saturday 2 January, with a seller's customer rows of `rfmt`. They hold the spend and CLV that PC-10 asks for, and RD-6d draws the same two files. The other Stage 2 steps come after RD-7, if time is left.
5. **RD-6d**, then **RD-7**.

104 and RD-6c both change `demo/tracepage.py`. RD-6c may start now: whichever merges second brings `main` in and runs the related tests again.

**Until Ayes has timed the speed fix, nobody opens the "Data trace" page on Online Retail II.** Its Stage 1 traces are about 105 MB, and before the fix the path row alone took 17 to 21 s for each draw (Ayes, 91). Ecie timed the fix on made-up files of the same size. **Ayes times it on the real ones today,** Saturday 2 January, and then adds a line to the runbook. The terminal and Excel are not affected.

**What a seller shows on the "Data trace" page.** UI-19 holds as it is written, so no new initials are needed: the customer rows of `rfmt`, of `validate` after the freeze and of `deploy`, with the totals of `deploy`. Every other step shows counts. No Excel button. The "counts only" of Section 3.6 is about the Pipeline run page. The months of `peak` stay in the terminal and in the chart, because UI-19 does not list them.

**`trace peak` is allowed on `ato` and `joenel`** since 27 December, when Section 25.8 was Closed. Its code is on `main` (84). The custodian runs it by hand. Since 30 December D9 allows the monthly totals and the chart of both sellers in the manuscript: the custodian copies the totals by hand and the chart is drawn again (SD-129, point 6). Neither goes into the repository.

**The NDAs of both sellers are signed** (Ayes, from the signed text, 27 December): `ato` on 8 December 2026, `joenel` on 25 November 2026. They cover the redefense, the orders per month, a live Stage 2 run and the 100 percent defense, with segments, suggested actions and budget ceilings. There is no update of 18 December. The five places that gave 8 December for both sellers now carry a dated correction (87).

**Done**

| Item | Result |
|---|---|
| ✓ D1 to D6, and D8 to D11 | Closed, with all three sets of initials. D8 to D10 closed on 29 December (90) |
| ✓ **40, 59, 71, 69, 70, 36, 63, 62** | Merged on 23 December. 33 and 41 are closed |
| ✓ **72** RD-1 trace core | Merged on 23 December, 21:58, `0c93478` |
| ✓ **67** Stage 2 results page | Merged on 24 December, 15:06, `cce256a`. UI-18 is Closed |
| ✓ **74** UI-22, small viewer changes | Merged on 24 December, 15:44, `f851c1c`. Closed |
| ✓ **73** UI-21, the run page | Merged on 24 December, 16:11, `6673945`. Closed |
| ✓ **76** RD-2, the export to R5 | Merged on 24 December, 17:19, `c6e89ba` |
| ✓ **78** RD-6a part 1, hashing and rule counts on the run page | Merged on 25 December, 09:33, `f1be210` |
| ✓ **81** fix of issue 79, two runs at once | Merged on 26 December, 13:58, `f59ffa0` |
| ✓ **85** RD-4, the gate to the freeze | Merged on 27 December, 10:16, `d35051d` |
| ✓ **84** RD-3, orders to customers | Merged on 27 December, 11:28, `051c5cb` |
| ✓ **75** UI-23, a live Stage 2 run | Merged on 27 December, 11:42, `01f996c`. UI-23 and Section 25.7, for the sellers' part, are Closed |
| ✓ **87** the NDA date of `joenel` | Merged on 28 December, 12:20, `30755db` |
| ✓ **80** scope of Stage 3 and 4 | Merged on 28 December, 12:32, `2074f84` |
| ✓ **86** RD-6a part 2, each step opens in the viewer | Merged on 28 December, 17:50, `2f9a967` |
| ✓ **89** RD-5, the report, seasonality and forecast | Merged on 28 December, 22:18, `94f3759` |
| ✓ **88** D2.12, the optimizer success amendment | Merged on 28 December, 19:54, `7a4e1fa`. All three sets of initials are in |
| ✓ **95** the plan of 29 December | Merged on 29 December, 13:05, `36947d9` |
| ✓ **91** RD-6b, the whole path on one screen | Merged on 29 December, 13:33, `fe1a0df` |
| ✓ **90** the records of D8 to D10 | Merged on 29 December, 15:20, `9f72f8a`. UI-24, Section 25.9, SD-129 and SD-130 are Closed |
| ✓ **96** `trace fit` names the gate run that the fits used | Merged on 29 December, 16:22, `11c7994` |
| ✓ **97** and **99** RD-9, the function calls of Stage 1 | Merged on 30 December, 19:29, `0470514`, and 31 December, 13:20, `a260903`. Issue 92 is closed |
| ✓ **98** the speed fix | Merged on 30 December, 22:14, `638a3bc`. Issues 93 and 94 are closed |
| ✓ **103** `trace calls-stage2` is cut | Merged on 1 January, 22:55, `f7d7621` |
| ✓ **102** RD-10, filter and sort | Merged on 2 January, 11:33, `54df8ca` |
| ✓ The first dry run, UI side | Done by Ecie on 30 December. 13 defects, nine of them fixed in 104 |
| ✓ The first dry run, terminal side | Done by Ayes, and sent in the group chat. Confirmed by Ayes on 2 January |
| ✓ The adviser knows the new date and the results per customer, and was asked about the UREC part (PC-5) | Reported by Ayes on 30 December |
| ✓ The three questions to both sellers (Section 2.2) | Asked. Reported by Ayes on 30 December |
| ✓ D9, the sellers' figures in the documentation | Both sellers are asked, and the signed NDAs cover it. Checked by Ayes on 30 December and recorded in Section 26.2 of the Stage 1 `DECISIONS.md` |
| ✓ F3, the sellers' permission for the 100 percent defense | Confirmed by Ayes on 27 December: the signed NDAs cover it |
| ✓ Section 25.8, the sellers' orders per month and PNG files | Closed on 27 December, with all three sets of initials. On `main` with 84 |
| ✓ Recorded runs of `cdnow`, `synthetic`, `online_retail_ii` and `pakistan` | Reported by Andre on 26 December |
| ✓ Recorded runs of `ato` and `joenel`, Stage 1 and Stage 2 | Reported by Ayes on 27 December. Andre has them |

**Open, without a pull request**

| Item | State | Who |
|---|---|---|
| The log line of each `ato` and `joenel` run | Date, commit or tag, run ID and exit code, up to `stage2 deploy`. **No figures** (SD-124, part 8) | Ayes |
| The CDNOW gate tables of Ayes and Andre agree row by row | No record yet. The recorded runs count from then on (SD-124, part 1) | Ayes and Andre |
| The check runs of `ato` and `joenel` | Their counts are compared with the recorded runs in person. No figure goes into the repository, a chat or an issue (SD-124, part 2) | Andre and Ecie |
| Recorded run of `orii_bench`, Stage 1 only | No record yet | Andre, **late**: was due Sun 27 |
| Under which row of the run page each step of RD-3 opens | Question 0 of pull request 86. Until the group decides, `occasions`, `splits`, `sealed`, `peak`, `rfmt` and `journey` run in the terminal and in Excel, and the run page does not open them | All three |
| The speed of the "Data trace" page on the real Online Retail II traces | The speed fix is on `main` (98). Until the timing, the page stays closed on this dataset | Ayes, **today** |
| The defects of the terminal dry run, if it found any | They join the list of the first dry run, each with an owner | Ayes |
| The timings of the first dry run on each laptop | Due 30 December. No record yet | Andre |
| D13 of the first dry run | A question for the group | All three, before Mon 4 Jan |
| **Issue 100**, steps that cannot run on a dataset with no split | The path row lists them as "not run yet". No dataset that the viewer offers is in that case | Ecie, after 8 January |
| Three small fixes to the run page and the "Data trace" page | Points 3 to 5 of Ayes's review of 86, in its increment note. Point 2 is issue 101, fixed in 104 | Ecie, before RD-6d |
| The sellers' conversations and letters in the appendix (PC-1, PC-8, PC-9) | Ayes reads the NDAs as covering them. SD-129 also asks for the seller's own written yes, and none is recorded. One message from each seller closes it, or all three agree that the signed NDA is that written yes | Ayes, **today** |
| The sellers' answers to the three questions | They go into the plan of Stage 3 and 4 when Ayes has them | Ayes, before S4.3 |
| The email of the code snippets (PC-14) | Moved from 28 December to **Tuesday 5 January** (Ayes, 30 December) | Ayes |
| D3.1 to D3.11 and F1, F2 and F4 to F9 | Merging 80 did not initial them. F3 is done | All three. D3 and F6 to F8 are **late**: due Wed 30 Dec, and GitHub has no record |
| The sign-off of this plan (Section 8) | Empty | All three |
| **Issue 82**, one run's pause slows another run | Two tabs only. No wrong state | Ecie |
| **Issue 77**, Windows | On Windows the viewer's seller files are not limited to their owner, and 4 viewer tests fail there. Seller files stay on the Linux side of WSL. Proposed: option 1 of the issue, a document and a test marker | All; Ecie or Andre |
| **G1** and **G2-D** evidence | Both packs are on `main`. Neither gate is signed. G2-D needs initials on decisions 1 to 4, after the check of the order of the `ato` runs, and the `joenel` deploy run ID | Andre signs G1; Ayes |

**No record yet for these.** They belong to the recorded runs. They get no ✓ until the group has a record:

| What | Needed for | Who |
|---|---|---|
| Andre's line that the panel's comments change nothing in Stage 1. Andre has done runs already, so one sentence closes it | The record of the runs | Andre |
| The 6 early `ato` files moved out of `raw/`, so that all three laptops load the same 77 | The `ato` runs. Ayes says if the recorded run loaded 77 | Each member |
| The count of the `joenel` files | The `joenel` runs | Ayes |

**What UI-22 allows.** Layout, colours and fixed wording of the viewer may change with one approval and a row in Section 14 of the demo `DECISIONS.md`, and no sooner than 12 hours after the link is posted in the group chat. It does not cover what a seller dataset shows, where a figure comes from, or a statement that a decision requires on screen.

**UI-23: a live Stage 2 run in the viewer.** Ecie proposes it as a second mode, off unless switched on, beside the recorded results. All three initialled it on 27 December, so it is Closed, and pull request 75 is on `main`. Its main terms:

| Point | Terms |
|---|---|
| What runs live | `fit`, `validate`, `freeze` and `report`. The CDNOW gate comes first, in the terminal. `seasonality` and `deploy` are shown with `trace`, from the finished run |
| Synthetic and public data | Ecie builds it and Andre reviews it, after RD-6. It merges by Monday 4 January, 18:00, or is cut |
| `ato` and `joenel` | A pull request of its own, open by Sunday 3 January. Ayes does the Real Data Protocol review, then the test on the custodian laptop on Monday 4 January, by 18:00. If any part is missing or fails, the sellers stay on the recorded results |
| Before the sellers' part | Section 25.7 of the Stage 1 `DECISIONS.md` is Closed. ✓ Done on 27 December, with the clause of each signed NDA |
| What the group cites | The recorded results only. A live run is never cited |

### 2.2 Early items for Stage 3 and 4

These four cannot wait until after the redefense, because other people or the recorded runs decide them. They take no build time.

| What | Holds up | Who, by |
|---|---|---|
| Ask both sellers: does the shop have Chat Broadcast, how many days back do its Shopee filters reach, and which profit margin may the dashboard use | S4.3, S4.4, S4.6 | ✓ Asked by Ayes (reported 30 Dec). The answers are still to be written down |
| Check that the signed NDAs also cover the date of the 100 percent defense, segments, suggested actions and budget ceilings (F3). Both are signed, and Ayes confirmed the redefense results, the orders per month (84) and a live Stage 2 run (75). Ayes confirmed these four on 27 December | Every seller run of Stage 3 and 4 | ✓ Done by Ayes, 27 Dec |
| Run the recorded runs up to `stage2 deploy` for `online_retail_ii`, `pakistan`, `ato` and `joenel` | S3.1 on real data | ✓ Reported done by Andre (26 Dec) and Ayes (27 Dec). The log line of each `stage2 deploy` is still to come |
| Initial D3.1 to D3.11, F6, F7 and F8 | S3.1 | All three, was due Wed 30 Dec. **No record yet** |

**Nothing of Stage 3 or 4 merges before `redefense-lock`.** Its first package, F-0, changes `src/clvpipe/core/`. That would end the CDNOW gate pass that the recorded runs need.

## 3. What gets built: the `trace` commands

One new read-only package, `src/clvpipe/trace/`, and one new viewer page that shows its output. RD-1, the core and `trace r1`, is on `main`; `RD-1_PLAN.md` states what it checks and shows. RD-2 added `export`, `read`, `canonical`, `hash` and `r2` to `r5`, also on `main`.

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
| For `ato` and `joenel` it shows the counts of every step, and the results: scores, and one row per customer by hash prefix (D3). It never shows a row of the export | The sellers agreed to customer-level rows; SD-117 and SD-118 keep usernames, order IDs and provinces off the screen |
| At most 50,000 rows go on one Excel sheet, and the summary gives the full count | One Excel sheet holds 1,048,576 rows, and Online Retail II has 1,067,371 |

### 3.2 The steps

> Changed 30 December: `trace calls-stage2` is cut for the redefense. All three members agreed on pull request 97.
>
> Changed 23 December: `trace hash` is a step of its own.

| Command | Shows | Pipeline function |
|---|---|---|
| `trace read` | Raw export rows as Excel holds them, per file | `formats.read_export` |
| `trace canonical` | Raw columns to canonical fields, dates, money, status map | `canonical.to_canonical` |
| `trace hash` | Username, its normalized form, the first 12 characters of its key. The same name in both files gives the same key, an empty name gives no key and goes to R1, and the username column ends here | `pseudonymize.normalize`, `pseudonymize.hash_usernames` |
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
| `trace calls-stage2` | **Cut for the redefense** (30 December). Not built | none |
| `trace stage1`, `trace stage2` | Every step of the stage in order. **Not built**: run the steps one by one | none |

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

> Changed 30 December: `trace calls-stage2` is cut for the redefense. All three members agreed on pull request 97.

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

- One Stage 1 run makes about 169,000 calls of named clvpipe functions, and the number varies from run to run. Most of them are on single cells. The view shows the 19 public calls that take or return a data table. It also prints the full number, so nothing is hidden.
- The ledger of a recorded run equals the ledger of a normal run, so recording does not change the result.
- Not every input can be linked. In the prototype 1,023 orders had no "from", because the pipeline filters the table between two functions. Such an input reads "filtered in the pipeline", never a guess.
- It runs on synthetic data only, in a temporary data folder that is deleted at the end, because it makes a new Stage 1 run. It prints names and row counts, never cell values.
- `trace calls-stage2` is not built. Each Stage 2 step has its own trace, with its tables and the functions behind it. RD-9 recorded `stage2 fit` once as a test, and the total time stayed about the same: 1,240 s plain and 1,241 s recorded (`docs/notes/2026-12-29-rd-9-function-calls.md`). Speed is not the reason for the cut: no comment of the panel asks for it, and SD-126, point 7, allows the temporary recorded run for Stage 1 only.

### 3.6 The UI

> Changed 23 December: the run page is the main view, and the "Data trace" page has no "Run this step" button. Changed 24 December: points 1 to 5 follow UI-21, which is Closed. Its text decides where the two differ.

The viewer on `main` has six pages. The redefense puts the trace inside the Pipeline run page, where the panel already watches Stage 1 run, and adds one page, "Data trace", as the index of all steps. Both draw from the trace files, so the UI never works out a figure of its own.

**On the Pipeline run page, in this order:**

1. While Stage 1 runs, a "Hash usernames" sub-step stands under the reading step. The pipeline logs `canonical frame: ...` after it has hashed, so that line ticks it. The row reads "each username becomes a keyed hash" and has no pause of its own.
2. Each rule row shows its count, for example "removed 117 of 1,796". The number comes from the line the rule logs. When the run ends, the recorded `cleaning_ledger` replaces it, because R4 also removes whole orders and logs those on a separate line. A second line under R4 shows them. A failed run keeps the counts it logged.
3. When the run succeeds, the viewer calls `clvpipe.trace.commands.run_step`, the function behind the command, for each Stage 1 step. A new run has a new run ID, so older trace files no longer count.
4. Each step then opens to show its counts, the tables before, removed and after, and the Excel button. For a seller it opens to counts only.
5. The before-and-after card names every rule that removed a line of the order, for example "removed by R3 and R5". It keeps "removed by R1 to R5" unless all five trace files of the run exist, match the ledger and leave no removed row out. **For Online Retail II and Pakistan it always keeps the short form,** because one of their removed tables is longer than the 50,000 rows of a trace file.

The viewer writes the files for synthetic data only. Online Retail II needs about 30 seconds and 1.6 GB for one step, so its files are written in the terminal before the day. On the Pipeline run page a seller run shows counts only. On the "Data trace" page it also shows the customer rows that UI-19 lists (Section 2.1). The seller results have a page of their own (RD-6d).

| Page | State | Shows | Backend it stands for |
|---|---|---|---|
| Upload a dataset | On `main` | Choosing a public dataset, or a seller one on a custodian start | `loaders.intake` |
| Ingestion | On `main` | Building the synthetic export | the builder of S1.2 |
| Pipeline run | On `main` | Stage 1 running, with R1 to R5 as sub-steps | `stage1 run` |
| **Pipeline run**, with the trace | **RD-6a** | The five points above | `stage1 run`, then `trace read` to `trace rfmt` |
| Results report | On `main` | Ledger, months, splits, CDNOW gate | `stage1 report`, `stage2 gate` |
| Seller results | On `main` | The recorded Stage 1 report and each customer's `x`, `t_x`, `t_cal`, `m_x_amt`, by hash prefix | `demo extract` |
| **Seller results**, Stage 2 | **RD-6d** | For `ato` and `joenel`: the counts of each rule, the recorded Stage 2 report, the forecast beside the actual per customer, then the deployment forecast, spend and CLV per customer and in total | `demo stage2-extract`, `trace validate`, `trace deploy` |
| Stage 2 results | On `main` | Recorded fit, validation and freeze figures. It holds no deploy figure | `stage2 report`, copied by `demo stage2-extract` |
| **Data trace**, Stage 1 | **RD-6a** | The index of the newest run's files, and any step: function, command, counts with the match, the tables before, removed and after with the removed rows coloured, the withheld note, the Excel button, links to the step before and after | `trace read` to `trace rfmt`, `trace journey` |
| **Data trace**, path view | **RD-6b** | All steps in one row, each with its rows in and out, and the function calls nested under their step | `trace calls-stage1` |
| **Data trace**, Stage 2 | **RD-6c** | The same page for Stage 2, with "not available" and its reason where a model did not converge. What it shows per customer follows SD-127 and UI-19 | `trace gate` to `trace deploy` |

- **The page needs no other package to start.** It is built on the real `r1.json` of RD-1. Each later step appears on its own when its file exists.
- **Two viewers on the day.** A frozen dataset refuses `stage1 run`, so the live folder and the finished folder each get their own viewer, on ports 8501 and 8502. Section 3 of `RUNBOOK.md` has the commands.
- **One new file.** The page and the step view go into `src/clvpipe/demo/tracepage.py`, because `app.py` already has more than 2,200 lines. `app.py` gains the link to it and the calls on the run page.
- **Why RD-6d is needed.** Tried on 23 December with made-up figures under the name `ato`: with a copy of both recorded reports in the folder, the Seller results page shows Stage 1 and nothing of Stage 2. The Stage 2 results page opens a seller's report only after a live upload of that seller in the same session.
- **One map to update.** RD-6a updates `docs/stages/demo/BACKEND_FRONTEND_MAP.md` in the same pull request, as Section 7 of that file asks.

## 4. Decisions the group makes first

All of them but D7 are Closed. D8 to D10 closed on 29 December with pull request 90: D8 is UI-24 and Section 25.9, D9 is SD-129 and D10 is SD-130. UI-25 came on 1 January, for defect D3 of the first dry run. The next free IDs are SD-131 and UI-26.

> Changed 23 December: D1 is split as pull request 36 records it, D2 to D5 are more exact, and Section 4.1 says where each is recorded and who has agreed.

| # | Question | Recommendation | Record |
|---|---|---|---|
| ✓ D1 | New dates and what may still merge | Two records: the viewer's deadline in pull request 36, and the dates and paths in pull request 69 | FX-1 deadline; SC-1 fourth amendment |
| ✓ D2 | What `trace` may show, and where it writes | Section 3.1, and Section 25 of the Stage 1 decisions | SD-126 |
| ✓ D3 | Seller data in `trace` and in the UI | **Show the sellers' results,** Stage 1 and Stage 2, for `ato` and `joenel`: counts, scores, and each customer by hash prefix with forecast, spend and CLV. No row of the export. Section 4.1 | SD-127, which widens SD-116 and SD-117 |
| ✓ D4 | SD-119 deletes the raw seller exports after the defense. How long do they stay? | Keep until the 100 percent defense, then delete, after the checks in Section 4.1 | SD-128 |
| ✓ D5 | The trace in the UI | **Closed** on 23 December, with all three sets of initials: one "Data trace" page, no "Run this step" button, no download of a seller's results | UI-19 (pull request 36) |
| ✓ D6 | Which synthetic data the demo uses | Builder seed 11 in place of 7, on Andre's two conditions, which are in the text of UI-20: RD-7 confirms the seed 11 figures on the code of the lock before the default changes, and the build page says plainly why seed 11 is used | UI-20 |
| D7 | Pull request 68 (issue 66) | Leave it out until after 8 January. The recorded `ato` and `joenel` fits all converged, so no shown result changes | Known limit |
| ✓ D8 | Filtering and sorting the sellers' customers (PC-10) | Filter and sort on every column, for the sellers too, the amounts included. A table opens in hash order. No download for a seller (SD-127 point 8). The text of 23 December kept the amounts out of the sort | UI-24, and Section 25.9 for SD-127 point 2. **Closed** (90) |
| ✓ D9 | Seller figures and conversations in the documentation and the appendix | Totals and figures only with cover from the NDA or a written yes, never a row about one customer. Conversations and letters need the written yes, with personal details covered. Never in the repository | SD-129. **Closed** (90) |
| ✓ D10 | What the panel receives of Stage 1 and Stage 2 | A `git bundle` of the locked code, the synthetic export, the public CDNOW file, and the synthetic and public reports. No file from a seller's data folder | SD-130. **Closed** (90) |
| ✓ D11 | The tag of the recorded runs of 26 December | **`backend-lock-4`.** The pipeline is the same as on `backend-lock-3`, and one tag then serves the runs and the check. All three: yes (23 December) | Stage 1 `DECISIONS.md`, Section 22.6, **Closed** |

D8 to D10 come from the panel's comments (`PANEL_COMMENTS.md`, Section 4) and closed on 29 December with pull request 90.

**If the panel asked for a change to a formula, rule or model,** and its list of 17 December does not, that is different work: it opens `stage1` or `stage2`, voids the gate pass or the recorded runs, and needs all three initials. It goes through the one exception of SC-1 (N5) and must merge by Tuesday 29 December, so that the gate and every recorded run can be repeated on 2 to 4 January.

### 4.1 D1 to D4: where they are recorded, and who has agreed

> Changed 23 December: the records exist now. If this plan and a record differ, the record holds.

| # | Record | Pull request | Ayes | Ecie | Andre |
|---|---|---|---|---|---|
| D1, viewer deadline | `docs/stages/demo/FREEZE_EXCEPTION.md`, "New deadline after the passed lock (D1)" | 36, merged | Yes | Yes | Yes |
| D1, dates and paths | `docs/kit_v3/SC-1_Defense_Dates_Decision.md`, "Fourth amendment" | 69, merged | Yes | Yes | Yes, with a sentence that is now in |
| D2 | `docs/stages/stage1/DECISIONS.md`, Section 25, SD-126 | 70, merged | Yes | Yes | Yes, both additions are in |
| D3 | Same file, SD-127 | 70, merged | Yes, the full results | Yes, the new point 5 included | Yes, with two fixes that are in |
| D4 | Same file, SD-128 | 70, merged | Yes | Yes | Yes, with two fixes that are in |

All four are closed: the initials stand in each record. Two terms were added the same day, also with three sets of initials: no download of a seller's results from the viewer (SD-127 point 8), and the sellers' trace files are deleted with the exports (SD-128 point 6).

**D1,** in short: one lock on Wednesday 6 January, 12:00. Only the trace, the viewer, their tests and documents are open. A closed path opens by the one exception of SC-1 (N5, three sets of initials): for a failed test or a bug of a recorded run, for a defect that a dry run of 30 December to 5 January exposes, and for a change that the panel asked for, merged by Tuesday 29 December. Andre asked for the last two. A fix under `core` or `stage1` voids the gate pass, so this plan proposes that from Monday 4 January a defect there is fixed only if a shown result is wrong. Any other defect is listed as a known limit.

**D2, SD-126,** in short: the trace shows synthetic rows in full, public rows up to the cutoff, and seller data as D3 says. No secret key and no full customer key is ever printed. Every output of `trace deploy` carries the label "unvalidated deployment forecast".

**D3, SD-127,** in short: not counts only. The panel sees the sellers' results, Stage 1 and Stage 2. Ayes confirmed on 23 December that the sellers' NDAs cover it, and SD-127 is closed.

| For `ato` and `joenel` | Shown | Recorded today |
|---|---|---|
| Counts of each Stage 1 step: names hashed, rows removed by R1 to R5, orders, occasions, months, splits | Yes | SD-116 |
| One row per customer: hash prefix, split, `x`, `t_x`, `t_cal`, `m_x_amt` | Yes | SD-117 |
| Stage 2 scores: parameters, convergence, the chosen model, MAE, RMSE, Spearman, the baselines, the classification table | Yes | UI-18, Closed |
| One row per customer: hash prefix, forecast beside the actual, after the freeze | **Yes, new** | Not yet |
| One row per customer: hash prefix, expected purchases for 30 days, 90 days and 12 months, `p_alive`, spend and CLV, with the label "unvalidated deployment forecast"; and the totals | **Yes, new** | Not yet |
| A row of the raw export, a username, name, phone, address, order ID or province | **Never** | SD-117, SD-118 |

- **Why the last row stays.** A seller can agree to show the shop's results. The usernames belong to the buyers, who signed nothing. The rows before and after R1 to R5 are shown on synthetic and public data, which pass through the same functions.
- Customers are listed by hash prefix, never ranked by spend or CLV, so the largest buyers do not stand out (UI-10). UI-24 and Section 25.9 are Closed since 29 December: a table still opens in hash order, and the presenter may filter and sort it on every column.
- The conditions of SD-116 stay: a custodian laptop, the network off, only the panel under its NDA and the three members in the room, no photos or recording, and each seller named as that seller prefers. `joenel` now has a declared range (SD-123), so it may be shown too.
- Results come from the recorded run, never from a live run. The copies in the viewer's folder are deleted with the export (D4).
- Every trace of a seller dataset passes the custodian guard first; RD-1 does this and a test holds it. For a seller the trace files hold counts, the customers of `rfmt`, the months of `peak`, the scores, and the forecasts of `validate` and `deploy`. RD-2 added the list of columns above to `trace/policy.py` for RD-5, and any other column is refused.
- Pakistan is treated like Online Retail II.
- Nothing per customer was to be shown before the NDA check (Ecie), and only what SD-116 and SD-117 allow if it failed (Andre). Ayes confirmed the check on 23 December.

**D4, SD-128,** in short: the exports stay until the 100 percent defense and are deleted on the first Saturday after it, and the sellers' trace files with them (point 6). Saturday 9 January was too early: Gate G4 of Stage 4 needs one production run for each seller, from a raw export.

| Check | Owner | State |
|---|---|---|
| Nothing is deleted yet | Each member, own laptop | Andre and Ecie: done. Ayes: `ato` done, `joenel` open |
| All three laptops load the same 77 `ato` files. Ayes's earlier recorded run (13 December, `~/clv-local-demo`) loaded 83, the viewer runs 77. The 6 others are January to June 2020, before the declared start, and move out of `raw/` without being deleted | Each member | No record yet |
| The NDAs cover 8 January 2027, both sellers, the forecast, spend and CLV per customer, and keeping the exports until the deletion day | Ayes, from the signed text | ✓ Done: yes, 23 Dec |
| The adviser is told of the new date and of the results per customer | Ayes | ✓ Done (reported by Ayes, 30 Dec) |
| The date of the 100 percent defense is set; it fixes the deletion day | All three | Open |

### 4.2 The three points of UI-19, settled

> Changed 23 December: UI-19 is Closed and on `main` (pull request 36), and it settles all three as proposed. The column "Now in the UI-19 draft" shows the draft before that.

| Point | Now in the UI-19 draft | Proposal | Why |
|---|---|---|---|
| Who writes the trace files | "Never by the viewer", and also a "Run this step" button that calls the command's function. That function writes files, so the two lines disagree | Drop the button. After a synthetic run the viewer calls `run_step` for each Stage 1 step. In the terminal the command does the same | It is what Ecie's review asks for, and the panel then sees the run it just watched |
| `trace validate`, forecast beside actual per customer | Off the page: option (a) of 23 December, which SD-127 replaces | Show it for synthetic, for a public dataset after its freeze, and for the sellers by hash prefix after theirs (D3) | The group wants every output in the terminal and in the UI, and the sellers' results on screen |
| `trace deploy` | Counts and the command only, which SD-127 replaces | Show the table for synthetic and for the sellers by hash prefix, labelled "unvalidated deployment forecast". All three agreed with SD-127; UI-6 and UI-10 change in pull request 36 | With the draft as it is, no page shows a forecast, spend or CLV, for any dataset |

Andre also asks that the Excel button hands out only what the page may show, and that the text says what "Run this step" writes. The proposal answers both: the button is gone, SD-126 names the viewer's writes, and an Excel file holds the same tables as the page.

The run-page changes of Section 3.6 are not in UI-19. They are UI-21, Closed on 24 December (pull request 73), which amends UI-5, UI-13, UI-16 and UI-17: the run page reads the rule counts from the log lines, names the rule on the card, opens each step to its trace, and gains the hash sub-step. The same wording goes into the note at the top of `progress.py`, which now says that no number is read from a line.

## 5. Work packages

> Changed 2 January: RD-10 is merged (102).
>
> Changed 1 January, the RD-9 row only: it is merged (97, 99).
>
> Changed 30 December: RD-9 builds `trace calls-stage1` only; `trace calls-stage2` is cut.
>
> Changed 23 December: RD-2 gains `trace hash` and the seller columns, RD-6a merges in two parts, and RD-6d is new.
>
> Changed again for the panel's comments: RD-2 gains `trace export`, RD-3 gains `trace sealed` and `trace peak`, and RD-10 to RD-12 are new.

One branch and one pull request each. ✓ means merged on `main`. Tests come first. The author never reviews their own pull request.

| ID | What | Owner | Reviewer | Files | Done when |
|---|---|---|---|---|---|
| ✓ RD-0 | Panel comments list; the records of D1 to D6 and D8 to D11 | Ayes | Ecie, Andre | `docs/` | Every comment has an owner and the step that answers it |
| ✓ RD-1 | Trace core: file format, terminal table, Excel writer, masking and holdout rules, ledger check, command table, import contract, `trace r1` as the first step | Ayes | Andre | `src/clvpipe/trace/`, `__main__.py`, `pyproject.toml`, `tests/trace/` | `trace r1` prints, writes both files, matches the ledger, and refuses on a changed count |
| ✓ RD-2 | `trace export` (PC-3), `read`, `canonical`, `hash`, `r2` to `r5`; the seller columns of D3 in `trace/policy.py` | Ayes | Ecie, who owns the cleaning code | `trace/cleaning.py` | R1 to R5 match the ledger on seeds 7 and 11 |
| ✓ RD-3 | `trace occasions`, `splits`, `sealed` (PC-2), `peak` (PC-4, PC-11), `rfmt`, `journey` | Ayes | Andre | `trace/features.py` | The main file holds the replayed rows up to the cutoff, and the reporting split's two customer counts add to the customers after R5; the sealed file is hashed and never opened as a database (SD-112); the pair averages equal `peak_window_basis` |
| ✓ RD-4 | `trace gate`, `fit`, `validate`, `freeze` | Andre | Ecie | `trace/models.py` | Every figure equals its table row |
| ✓ RD-5 | `trace report`, `seasonality`, `deploy` | Andre | Ayes | `trace/results.py` | Same, and a missing spend model shows as "not available" with its reason |
| ✓ **RD-6a**, part 1 | Run page: the hash sub-step and the count on each rule row. It needs no trace file | Ecie | Ayes | `demo/progress.py`, `demo/app.py`, `tests/demo/` | The hash ticks before R1; after the run every count equals `cleaning_ledger` |
| ✓ **RD-6a**, part 2 | Run page: each step opens to its trace, and the card names the rule. "Data trace" page, Stage 1: index, counts, tables, Excel button, exact command | Ecie | Ayes | `demo/tracepage.py`, `demo/app.py`, `tests/demo/`, the map | Any trace file renders with no step-specific code; the files belong to the run just made |
| ✓ **RD-6b** | Path view: every step in one row, and the function calls under it | Ecie | Andre | `demo/tracepage.py` | Each "from" on screen equals the file; a missing step reads "not run yet" |
| **RD-6c** | "Data trace" page, Stage 2: `validate` and `deploy`, and a seller's customer rows of `rfmt`. The other steps only if time is left after RD-7 | Ecie | Andre | `demo/tracepage.py`, `trace/commands.py` | Each Stage 2 step built renders on seeds 7 and 11; a seller shows the rows of UI-19 and no more |
| **RD-6d** | "Seller results" page: rule counts, the recorded Stage 2 report, forecast beside actual, deployment forecast, spend and CLV; the command that copies the seller's trace files | Ecie | Ayes | `demo/tracepage.py`, `demo/local.py`, `demo/app.py`, `demo/__main__.py` | On made-up data of role local, every column is on the list of D3 and every figure equals the recorded one; `demo trace-extract` has its Real Data Protocol review (SD-118) before its first run on a seller |
| **RD-7** | Demo seed, page order for the panel, wording | Ecie | Ayes | `src/clvpipe/demo/` | The page order follows `RUNBOOK.md` |
| ✓ RD-9 | `trace calls-stage1` (Section 3.5). `trace calls-stage2` is cut | Andre | Ayes | `trace/calls.py`, `trace/commands.py`; `trace/features.py` and `trace/cleaning.py` for issue 92 | The recorded run's ledger equals a normal run's; every shown input is linked or marked as filtered |
| ✓ **RD-10** | Filter and sort controls on the customer tables, the spend and CLV columns included (PC-10). One control, used by every table | Ecie | Ayes | `demo/tablecontrol.py`, `demo/tracepage.py`, `demo/app.py`, `tests/demo/` | Synthetic tables filter and sort on every column; a seller table offers what UI-24 allows, and no download |
| **RD-11** | Documentation: peak chart and monthly table, slides, code snippets, UREC, letters and conversations; the email of the snippets (PC-1, 4 to 6, 8, 9, 11, 13, 14) | Ayes: UREC, sellers, email. Andre: the rest | Ecie | The manuscript, outside the repository | Each comment points to a page of the document |
| **RD-12** | The package for the panel (PC-7, PC-15) | Andre | Ayes | `git bundle` of the lock (SD-130), reports | It installs and runs on a clean machine, and a search finds no seller data |
| RD-8 | Dry runs, timings per laptop, final runbook, deck, drills | Andre | Ecie | `docs/redefense/` | All three laptops finish the runbook from a clean clone |

UI-23 is Closed since 27 December, so its code is a package of its own (Ecie; reviewer Andre).

Ecie works on the UI only, from 23 December to the lock, apart from two reviews. That is why RD-2 goes to Ayes and RD-9 to Andre.

RD-2 to RD-5 touch different files, so they can run in parallel after RD-1. Each only adds its own lines to the `STEPS` table of `trace/commands.py`.

## 6. Schedule

> Changed 2 January, 11:45: RD-9, the speed fix and RD-10 are merged, and the fixes of the first dry run are in review (104).
>
> Changed 30 December, 10:10: 95, 91, 90 and 96 are merged, 97 and 98 are in review, and the email of the snippets moves to 5 January. Changed 29 December, 12:40: Ecie confirms the order. The speed fix covers issues 93 and 94, and RD-6c is `validate` and `deploy` only on Saturday. Changed the same day, 11:10: RD-10 comes before RD-6c, after a small speed fix, and RD-5 is merged (89). Section 2.1 has the reasons. Changed 28 December, 20:00: 84, 75, 87, 80, 86 and 88 are merged. Changed 27 December, 11:20: 84 merges before 86, Section 25.8 is Closed, and the promises made on pull request 80 have their dates below. Changed the same day, 10:25: the recorded runs of `ato` and `joenel` are done, 85 (RD-4) is merged, a day early, and UI-23 is Closed. A ✓ marks a finished day or task. RD-2 and RD-6a part 1 are merged early, so Ayes starts RD-3 and Ecie starts RD-6a part 2 on Saturday. UI-23 has its dates of 3 and 4 January. Changed 23 December: Wednesday to Monday. RD-6d takes Sunday 3 January, and RD-7 moves to Monday 4 January. RD-10 to RD-12 are added for the panel's comments.

No work: Thursday 24 December evening, all of Friday 25 December, Thursday 31 December and Friday 1 January. Wednesday 30 December is Rizal Day, a public holiday that is not on the group's list of days off, so it is planned as a light day.

| Day | Ayes: backend, Stage 1 | Ecie: UI | Andre: backend, Stage 2 | End of day |
|---|---|---|---|---|
| ✓ **Tue 22 Dec** | List the panel comments; draft D1 to D4; fix pull requests 40 and 59 | Collect the three initials on UI-13 to UI-17; bring 36 up to date with `main`; make the changes Ayes asked for in 63; draft D5, D6 | Review 36; approve 62 | Group call: agree on this plan. RD-1 is on its branch |
| ✓ **Wed 23** | Done: 69 and 70 merged; the panel comments listed; 36 checked. 63 and 62 merged; 41 closed. RD-1 opened as 72, and the two fixes from Andre's review pushed | Done: the FX-1 rows; `main` into 62, 63 and 36; Ayes's three changes in 63; UI-19, UI-6 and UI-10. 33 closed. | Done: `backend-lock-4`; D11; 69, 70 and 36 approved and merged. 72 reviewed twice, approved and merged at 21:58 | 40, 59, 71, 69, 70, 36, 63 and 62 merged; 33 and 41 closed. 72 (RD-1) merged that night |
| ✓ **Thu 24** | ✓ RD-2 built and merged (76). ✓ 67 and UI-21 checked; UI-21 and UI-22 initialled. ✓ The adviser told, and asked about PC-5. ✓ The three questions sent to the sellers | ✓ 67, 73 and 74 merged. ✓ UI-18, UI-21 and UI-22 Closed. ✓ RD-2 approved. ✓ RD-6a part 1 built (78) | ✓ 67, 73, 74, 76 and 78 reviewed. ✓ Tests for RD-4 written. **Left:** confirm the panel comments for the runs | ✓ 67, 74, 73 and 76 merged |
| Fri 25 | Off. ✓ 78 checked | Off. ✓ 78 merged; 81 opened | Off. ✓ 75 reviewed | ✓ RD-6a part 1 on `main` |
| ✓ **Sat 26** | ✓ 81 reviewed and merged. ✓ RD-3 built (84). ✓ 86 reviewed. ✓ 75 checked again | ✓ 81 merged. ✓ RD-6a part 2 built (86). ✓ 85 approved. ✓ UI-23 changed (75) | ✓ Recorded runs of `cdnow`, `synthetic`, `online_retail_ii` and `pakistan`. ✓ RD-4 built and changed (85). ✓ 84 reviewed. ✓ 83 closed | ✓ The panel sees hashing and rule counts during a run. RD-4 is approved |
| ✓ **Sun 27** | ✓ Recorded runs of `ato` and `joenel`, with Andre. ✓ Andre's two points on 84. ✓ UI-23 initialled. ✓ NDA answers for 75, and 75 merged. ✓ Changes to 80. ✓ Section 25.8 Closed | ✓ Nine changes to 86. ✓ UI-23 and Section 25.7 Closed. ✓ Section 25.8 initialled. ✓ `main` into 86, after 84. ✓ 80 approved | ✓ 85 and 84 merged. ✓ UI-23 initialled. ✓ 80 answered and approved. **No record yet:** `orii_bench`; the gate tables | ✓ Recorded runs of the sellers. ✓ RD-3 and RD-4 on `main` |
| ✓ **Mon 28** | ✓ 87, 86 and 89 checked and merged. ✓ D8 to D10 written (90). ✓ Both sellers asked about D9. The email of the snippets (PC-14) moves to Tue 5 Jan | ✓ 87 merged. ✓ 80 approved and merged. ✓ D2.12 initialled (88). ✓ RD-6b built (91) | ✓ RD-5 built and merged (89). ✓ 88 approved and merged. ✓ 90 and 91 reviewed. ✓ Ayes's points on 68 | ✓ R1 to R5 visible in the UI. ✓ 75, 80 and 89 merged |
| ✓ **Tue 29** | ✓ 90 and 95 merged. ✓ 91 checked. ✓ 96 approved and merged. ✓ 97 checked, with three points | ✓ RD-6b on `main` (91). ✓ D8 to D10 initialled. ✓ 95 approved and merged. ✓ 96 checked. ✓ The speed fix built (98) | ✓ 91 and 90 approved and merged. ✓ 96 merged. ✓ RD-9 built (97), with issue 92 | ✓ 91, 90, 95 and 96 merged. RD-9 and the speed fix are in review, both early |
| ✓ **Wed 30, light** | ✓ 97 and 98 approved and merged. ✓ D9 checked with the NDAs. ✓ First dry run, terminal, sent in the group chat | ✓ The speed fix merged (98). ✓ First dry run, UI: 13 defects. ✓ RD-10 started | ✓ RD-9 merged (97). ✓ 98 reviewed. **No record yet:** the timings | ✓ 97 and 98 merged. ✓ One list of defects. **Left:** D3.1 to D3.11 and F6 to F8 |
| ✓ Thu 31, Fri 1 Jan | Off. ✓ 99 merged. ✓ Nine dry-run defects fixed (104). ✓ `trace calls-stage2` cut (103) | Off. ✓ RD-10 built (102). ✓ 103 merged. ✓ 104 checked | Off. ✓ 99 built. ✓ 102 approved. ✓ 104 checked | ✓ UI-25 Closed |
| **Sat 2 Jan, today** | ✓ RD-10 approved. **Left:** `main` into 104; time the "Data trace" page on the real Online Retail II traces; UREC papers, letters and conversations in the appendix | ✓ RD-10 merged at 11:33. **Left:** RD-6c, `validate` and `deploy` only; approve 104 | **Left:** review RD-6c (Ecie's); approve 104 (Ayes's); Stage 2 run for the demo folder; peak chart, monthly table, slides and snippets in the document | RD-6c merged for `validate` and `deploy`. 104 merged tonight or Sunday morning. The document holds every PC item but PC-5 |
| **Sun 3** | Review RD-6d; second dry run | RD-6d merged; second dry run; if Section 25.7 is Closed, open the sellers' pull request of UI-23 | Second dry run; draft RD-8 | **Every page exists.** Runbook passes on all three laptops |
| **Mon 4** | Review RD-7; seller pages tried by hand on the custodian laptop, on the recorded runs; if Section 25.7 is Closed, the protocol review of UI-23 and then its test, by 18:00 | RD-7 merged; last UI fixes; no new page | Last fixes; review | **18:00: last feature merged. What is unfinished is cut** |
| **Tue 5** | Third dry run from a clean clone; bug fixes only; PC-5 fixed; **email the snippets to the panel (PC-14)** | Same; deck screenshots | Same; final timings | RD-8 merged; `main` is green |
| **Wed 6: LOCK** | 09:00 final check; copy the seller results into the seller folder on the custodian laptop, by hand. **Before 12:00:** the draft of F-0 is on its branch (promised on pull request 80) | Prepare the live folder and both viewers | **12:00 tag `redefense-lock`**; build and send the package of RD-12; prepare the Stage 2 demo folder | Three laptops on the tag; demo folders built and copied |
| **Thu 7** | Rehearse twice; drills on each other's code | Same | Same | No code. The deck closes at 18:00 |
| **Fri 8** | **Redefense** | **Redefense** | **Redefense** | |

### Promises on pull request 80 (Stage 3 and 4)

Recorded on 27 December, from the answers to Ecie and Andre. 80 is on `main` since 28 December. The redefense still comes first.

| Due | Promise | Who |
|---|---|---|
| **Wed 30 Dec**, late | F8, the trace of Stage 3 and 4, is initialled. It widens SD-126 and amends UI-6 and UI-19 | All three |
| **Wed 6 Jan, 12:00** | The draft of F-0 is on its branch. No branch exists yet. Ecie reviews it on 9 January. Its latest date to merge stays Thursday 14 January | Ayes |
| **Sat 9 Jan** | The entry that amends SD-122 (the `--allow-dirty` help text) is initialled, before F-0 merges | All three |
| **Tue 12 Jan** | F9, the sellers' results at the 100 percent defense: a decision widens SD-127. The sellers' permission (F3) is confirmed | All three |
| **Sat 16 Jan** | The tests of S4.1 to S4.4 run again on the clusters of G3, and every failure is fixed before S4.5 merges | Ecie |

### UI milestones

| Merged by | Package | What the panel can see from then on | Waits for |
|---|---|---|---|
| ✓ Wed 23 Dec | PR 36, **merged** | Stage 1 running, its report, the CDNOW gate | Done |
| ✓ Thu 24 Dec | PR 67, **merged** | Stage 2 results, from the recorded run | Done |
| ✓ Fri 25 Dec | RD-6a, part 1 (78), **merged** | Hashing as a step, and the count of each rule, while Stage 1 runs | Done, a day early |
| ✓ Mon 28 Dec | RD-6a, part 2 (86), **merged** | Under each step from the export to R5: before, removed and after, with the Excel button. The "Data trace" page | Done |
| ✓ Tue 29 Dec | RD-6b (91), **merged** | The whole path on one screen. The calls fill in from `trace calls-stage1` (97) | Done, a day early |
| ✓ Wed 30 Dec | Speed fix (98), **merged** | The same page, faster on large files, and only the steps that a dataset has | Done |
| ✓ Sat 2 Jan | RD-10 (102), **merged** | Filter and sort on every customer table | Done, before noon |
| Sun 3 Jan, morning | Fixes of the first dry run (104) | A refresh keeps the page, a frozen folder opens its newest run, and a new page opens at its top | `main` in the branch, one approval, and 12 hours after the link |
| Sat 2 Jan | RD-6c | The Stage 2 steps `validate` and `deploy`, with spend and CLV | Nothing. It can start now |
| Sun 3 Jan | RD-6d | The sellers' results, Stage 1 and Stage 2 | `validate` and `deploy` of RD-6c |
| Mon 4 Jan | RD-7 | Pages in the order of the demo, seed 11 | RD-6d |
| Mon 4 Jan, 18:00 | Fixes | No new page after Sunday | Dry runs |
| Mon 4 Jan, 18:00 | UI-23 | Stage 2 running live | RD-6. Sellers: the terms of Section 2.1 |

From Saturday 26 December there are 9 working days before the lock, the light Wednesday 30 December included, and the buffer is small: 2 to 4 January. RD-10 and RD-11 now use a part of it. If it runs out, Section 8 says what goes first.

## 7. Merge sequence

> Changed 2 January, 11:45: 97, 98, 99, 103 and 102 are merged. 104 is row 20a.
>
> Changed 30 December, 10:10: 95, 91, 90 and 96 are merged. RD-9 is 97 and the speed fix is 98. Changed 29 December, 11:10: 89 is merged. RD-10 (row 16b) moves before RD-6c (row 18), and the speed fix (row 16a) is new. Changed 28 December, 20:00: 84, 75, 87, 80, 86 and 88 are merged. Changed 27 December, 11:20: the order left is 84, then 86. 85 is merged and 83 is closed. The table names the author and the reviewer of every pull request. ✓ marks a finished row, and there the reviewer is the member who approved it.

Rules (GitFlow v2): branch from fresh `main`; update by merging `main`, never rebase; one approval; green CI; the reviewer squash-merges. After each merge, the next branch in the table merges `main` before its review ends.

| # | Pull request | Author | Reviewer | Needs before merge | Target |
|---|---|---|---|---|---|
| ✓ 00 | **#71** CI-1, `arviz` below 1.4. Opened by Ecie | Ecie | Ayes | **Merged** on 23 December, `c27d35c`, and tagged `backend-lock-4` by Andre | Done |
| ✓ 0 | **#69** SC-1 fourth amendment (D1) | Ayes | Andre | **Merged** on 23 December, 15:11, `3272d85` | Done |
| ✓ 1 | **#36** demo viewer | Ecie | Andre | **Merged** on 23 December, 15:56, `d17f05c` | Done |
| ✓ 2 | **#33** | Ecie | Not needed | **Closed** on 23 December, superseded by 36 | Done |
| ✓ 3 | **#40** kit v3 | Ayes | Ecie | **Merged** on 23 December, `98d19cb` | Done |
| ✓ 4 | **#59** SD-124 | Ayes | Andre | **Merged** on 23 December, 12:52, `a865ae8`, before 69 | Done |
| ✓ 5 | **#63** G1 evidence | Ecie | Ayes | **Merged** on 23 December, 16:39, `5187a34` | Done |
| ✓ 6 | **#62** G2-D pack | Ecie | Andre | **Merged** on 23 December, 16:53, `ddc32e7` | Done |
| ✓ 7 | **#70** RD-0: decisions D2 to D4 and D11, with this folder | Ayes | Andre | **Merged** on 23 December, 15:37, `0b51b71` | Done |
| ✓ 8 | **#67** Stage 2 results page | Ecie | Ayes | **Merged** on 24 December, 15:06, `cce256a` | Done |
| ✓ 9 | **#41** | Ayes | Not needed | **Closed** on 23 December, reference only | Done |
| ✓ 10 | **#72** RD-1 trace core | Ayes | Andre | **Merged** on 23 December, 21:58, `0c93478` | Done |
| ✓ 10a | **#74** UI-22 | Ecie | Andre | **Merged** on 24 December, 15:44, `f851c1c` | Done |
| ✓ 10b | **#73** UI-21 | Ecie | Ayes | **Merged** on 24 December, 16:11, `6673945` | Done |
| ✓ 11 | **#76** RD-2 cleaning rules | Ayes | Ecie | **Merged** on 24 December, 17:19, `c6e89ba` | Done |
| ✓ 12 | **#78** RD-6a part 1, run page counts and hash sub-step | Ecie | Andre | **Merged** on 25 December, 09:33, `f1be210` | Done |
| ✓ 12a | **#81** fix of issue 79 | Ecie | Ayes | **Merged** on 26 December, 13:58, `f59ffa0` | Done |
| ✓ 13 | **#85** RD-4 gate, fit, validate, freeze | Andre | Ecie | **Merged** on 27 December, 10:16, `d35051d` | Done |
| ✓ 14 | **#84** RD-3 occasions, splits, features | Ayes | Andre | **Merged** on 27 December, 11:28, `051c5cb` | Done |
| ✓ 14a | **#86** RD-6a part 2, traces on the run page, Data trace page | Ecie | Ayes | **Merged** on 28 December, 17:50, `2f9a967` | Done |
| ✓ 15 | **#89** RD-5 report, seasonality, deploy | Andre | Ayes | **Merged** on 28 December, 22:18, `94f3759` | Done |
| ✓ 15a | **#90** RD-0, records of D8 to D10, documents only | Ayes | Ecie and Andre | **Merged** on 29 December, 15:20, `9f72f8a` | Done |
| ✓ 16 | **#91** RD-6b path view | Ecie | Andre | **Merged** on 29 December, 13:33, `fe1a0df` | Done |
| ✓ 16a | **#98** Speed fix of the "Data trace" page, issues 93 and 94 | Ecie | Ayes and Andre | **Merged** on 30 December, 22:14, `638a3bc` | Done |
| ✓ 16b | **#102** RD-10 filter and sort (PC-10) | Ecie | Ayes and Andre | **Merged** on 2 January, 11:33, `54df8ca` | Done |
| ✓ 17 | **#97** RD-9 function calls of Stage 1, and its last tests in **#99** | Andre | Ayes | **Merged** on 30 December, 19:29, `0470514`, and 31 December, 13:20, `a260903` | Done |
| 18 | **RD-6c** Data trace page, Stage 2 | Ecie | **Andre** | Nothing left: 15 and 16b are merged | **Next**: Sat 2 Jan |
| 18a | **RD-6d** seller results | Ecie | **Ayes** | 18, at least `validate` and `deploy` | Sun 3 Jan |
| 19 | **RD-7** demo seed and page order | Ecie | **Ayes** | 18a | Mon 4 Jan |
| 20a | **#104** nine defects of the first dry run | Ayes | **Ecie and Andre** | `main` in the branch; one approval as a review; 12 hours after the link (UI-22) | **Next**: tonight or Sun 3 Jan |
| 20 | Other defect fixes, one pull request each | Who fixes it | Another member | A dry run that found them | Mon 4, 18:00 |
| 21 | **RD-8** final runbook | Andre | **Ecie** | 20 | Tue 5 |
| 22 | Tag `redefense-lock` | Andre | All three check | CI green; the check below | **Wed 6, 12:00** |
| ✓ | **#75** UI-23, live Stage 2, documents only | Ecie | Ayes | **Merged** on 27 December, 11:42, `01f996c`. Its code comes in pull requests of its own: Andre reviews both, and Ayes does the Real Data Protocol review of the sellers' part | Done |
| ✓ | **#87** the NDA date of `joenel`, documents only | Ecie | Ayes | **Merged** on 28 December, 12:20, `30755db` | Done |
| ✓ | **#80** scope of Stage 3 and 4, documents only | Ayes | Ecie and Andre | **Merged** on 28 December, 12:32, `2074f84` | Done |
| ✓ | **#88** Ecie's initials on D2.12, documents only | Ecie | Andre | **Merged** on 28 December, 19:54, `7a4e1fa` | Done |
| | **#83** RD-4, step names | Andre | Not needed | **Closed** on 26 December, replaced by 85 | Not merged |
| ✓ | **#95** the plan of 29 December, documents only | Ayes | Ecie | **Merged** on 29 December, 13:05, `36947d9` | Done |
| ✓ | **#103** `trace calls-stage2` is cut, documents only | Ayes | Ecie | **Merged** on 1 January, 22:55, `f7d7621` | Done |
| ✓ | **#96** `trace fit` names its gate run | Andre | Ayes and Ecie | **Merged** on 29 December, 16:22, `11c7994` | Done |
| | **#68** degenerate starts | Andre | None asked yet | Stays a draft until after 8 January (D7) |  |

- **Why this order.** From RD-1 on, each package needs the one named in its row. Rows 16 to 19 without RD-9 all change `demo/tracepage.py`, so they merge one at a time. RD-10 goes before RD-6c, because it is never cut and RD-6c may be. RD-9 changes `src/clvpipe/trace/` only, so it runs beside them. Three pull requests change `trace/commands.py`: the speed fix, RD-9 and RD-6c. The speed fix also changes `trace/cleaning.py` and `trace/features.py`, as RD-9 does for issue 92, on other lines: Ayes merged 97 and 98 in a trial with no conflict. Each one that merges after another brings `main` in first.
- **The two earlier conflicts are solved:** 71 with 62, and 63 with 70. Ecie kept both sides, in number order.
- **`main` in the open branches.** 104 needs `main` after 102: both sides of two documents stay. 68 waits until after 8 January.
- **59 merged before 69.** SC-1 lets nothing merge until 69 is on `main`, so it was a departure. All three accept it, and the text of 69 records it.
- **Never delete `feature/demo-ui`.** The demo records cite commits that exist only there, `f73f46f` among them (Andre, pull request 36).
- **67 is merged,** so the steps for its conflict with 36 are no longer needed and are taken out of this section.

**The check before the tag.** This prints nothing when the pipeline is untouched, and then the recorded runs stay valid. It is the command of the SC-1 fourth amendment:

```bash
git diff --stat backend-lock-4 HEAD -- src/clvpipe/__init__.py src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 src/clvpipe/stage3 src/clvpipe/stage4 config environment.yml conda-lock.yml
```

If it prints a file, repeat the gate and every recorded run on the new tag.

**The recorded runs use `backend-lock-4`** (D11; Stage 1 `DECISIONS.md`, Section 22.6), to which all three said yes on 23 December. The pipeline is the same as on `backend-lock-3`. Build the environment from `conda-lock.yml` on every laptop, because the gate hashes the library versions. The runs were repeated by 27 December, all but `orii_bench`. The CDNOW gate runs first on the laptops of Ayes and Andre, and the two tables must agree. Before each recorded freeze other than `synthetic`, whoever runs it posts the dataset and the tag in the group chat and waits for both "H-29 confirmed" lines. The panel comments are listed in `PANEL_COMMENTS.md`, and none changes Stage 1.

## 8. If time runs short

> Changed 30 December: `trace calls-stage2` leaves the list, because it is cut for the redefense (pull request 97).

Cut from the top. Never cut the hash step, R1 to R5, or anything that answers a comment of the panel: `trace export`, `sealed`, `peak`, and RD-10.

1. UI-23, the live Stage 2 run: its sellers' part first, then the rest. The recorded results stay.
2. RD-7 wording and page order.
3. `trace journey`. `trace calls-stage1` stays, and `trace calls-stage2` is already cut (30 December).
4. RD-6c, but not its `validate` and `deploy`: PC-10 and RD-6d need both. The results page of pull request 67 already shows the rest of Stage 2; the terminal and Excel show each step.
5. RD-6b. The step list of RD-6a already links each step to the next.

**Must exist on 8 January:** the Pipeline run page with the hash sub-step and the count of each rule; `trace calls-stage1`, `trace hash`, `trace r1` to `r5`, `occasions`, `splits`, `rfmt`, `gate`, `fit`, `validate`, `freeze`, `report` and `deploy` in the terminal and in Excel, the "Data trace" page for all Stage 1 steps, the seller results of RD-6d, and the filter and sort controls of RD-10 on synthetic data.

| Risk | Answer |
|---|---|
| A long Stage 2 command runs in front of the panel | Fit and seasonality run before the day. `RUNBOOK.md` lists which commands are live |
| The UI fails on the day | The same step runs in the terminal, and the Excel files are already on the laptop |
| Trace files cannot be written after a live run | The run itself stays valid. The page shows the reason, and the terminal command writes the files |
| A laptop fails | All three laptops hold the tag and the same demo folder |
| A Stage 1 run stops with "the report on disk belongs to another run" | Run it again. The report hides whatever looks like a Philippine mobile number, and about 1 run ID in 4,300 holds such digits. The run stops with exit code 4 and no wrong figure is shown; a new run gets a new ID. It made CI fail once on 23 December. The cause is in `core/logs.py` and `stage1/report.py`, which are closed, and a fix there voids the gate, so it waits until after 8 January |
| A late change breaks a recorded run | The `git diff` check above, and no pipeline change after 29 December |
| A buyer can be recognised on screen, or seller data reaches a Claude session | Only the columns of D3, by hash prefix. The custodian runs every seller command by hand; Claude builds and tests on made-up data |

### Sign-off

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | | | |
| Ecie | | | |
| Andre | | | |

## 9. Ecie's UI review, compared with this plan

Ecie reviewed the version of 22 December, before RD-6 was split into RD-6a, 6b and 6c. Each finding was checked on 23 December against `feature/demo-ui` (`93691ea`), `feature/demo-stage2` (`0ea016c`) and RD-1.

| # | Finding | Checked | Result here |
|---|---|---|---|
| 1 | Two places would run Stage 1, so the run page should be the main view | Holds | **Added.** Section 3.6, RD-6a. No "Run this step" |
| 2 | A live run gets a new run ID, so older traces are stale | Holds. After each of two viewer builds in a row, `run_step` made an `r1` trace of the new run and matched its ledger | **Added, with a limit:** synthetic only, because one step of Online Retail II takes about 30 s and 1.6 GB. The traces are written after the page stops listening to the log, because a trace logs the same rule lines again. One step takes about 3 s, and more than half of that is loading, so RD-6a loads the source once for all steps |
| 3 | Hashing is not a step on screen | Holds. `canonical.py:487` hashes before the line at 516 is logged. Every raw row matched its key: 1,797 rows, 1 empty name, 269 names, 109 of them in both files | **Added.** `trace hash` in RD-2, sub-step in RD-6a. The match needs the sheet name too |
| 4 | Rule rows show no count | Holds. The log line has the number | **Added, with a correction.** The R4 line leaves out whole orders removed, so the ledger replaces it after the run. It amends UI-5 as well as UI-17 |
| 5 | The card says "removed by R1 to R5" and not which rule | Holds | **Added** to RD-6a, part 2 |
| 6 | Usernames: "hidden" in RD-2, shown in UI-13 | Holds | **Added.** One rule in D2 |
| 7 | The viewer builds seed 7 until RD-7 | Holds | **Added.** `RUNBOOK.md`, Section 3 |
| 8 | The runbook never makes the Stage 2 page's file | Holds, but the command proposed is refused: the copy cannot go into the folder it reads from | **Added, with a correction.** It copies from the data folder into the live folder. `RUNBOOK.md`, Sections 2 and 3 |
| 9 | Run Stage 1 live in the UI, then the terminal on the same run | Holds | **Added.** `RUNBOOK.md`, Section 6 |
| 10 | The backend and frontend map is out of date | Holds | **Added** to RD-6a, part 2 |

**Already covered before the review was read:** every seller trace passes the custodian guard first, with a test (RD-1); Pakistan has rows up to its cutoff (RD-1); Stage 2 steps have their own package and day (RD-6c); the owners changed so that Ecie works on the UI only (RD-2 is Ayes's, RD-9 is Andre's).

**Changed since the review:** 67 is 11 commits behind 36, not 8, and now conflicts with it; UI-13 to UI-16 are closed; UI-19 and UI-20 are drafted.

**Different from the review:** the schedule does change a little. RD-6a now carries run-page work, so it merges in two parts, and the first needs no trace file. The hash sub-step then does not wait for RD-2.

**Settled since:** the three points of Section 4.2, and D3, which now shows the sellers' results (SD-127).
