# Backend and frontend map, and the masterplan of what is built and what is not

As of Monday 14 December 2026, branch `feature/demo-ui` (pull request 36) at the commit that adds this file, with `main` at `528d649` merged in. Written for the three members and for any assistant given this file as context. Read it with `CONTRIBUTING.md`; where they disagree, `CONTRIBUTING.md` and the DECISIONS files win.

Update of 22 December 2026: pull request 61 (`stage2 deploy-report`, `c3f07c3`) and pull request 65 (`c172101`) merged on 15 December 2026, so `main` is at `c172101`, tagged `backend-lock-3` and `defense-50`. The merge order and tasks of Section 5 were for 15 December 2026 and are kept as written.

Update of 24 December 2026 (pull request 67, UI-18, Ayes's fourth review): the `stage2 report` row of Section 3 now says that the recorded report reaches the Stage 2 results page once pull request 67 merges. The page reads the copy `stage2/<id>.json` that `stage2-extract` writes, not the Stage 2 tables, so the table count below is unchanged. The count of covered commands under Section 3 is kept as written on 14 December 2026.

Update of 26 December 2026 (RD-6a part 2, branch `feature/rd-6a-part-2-traces`): Sections 2, 3.1 and 5.1 add the trace files on the Pipeline run page, the rules named on the before-and-after card and the "Data trace" page (UI-19; UI-21 (3) to (6)). The rest of the file is kept as written.

Update of 28 December 2026 (RD-6b, branch `feature/rd-6b-path-view`): Sections 2, 3.1 and 5.1 add the path view of the Data trace page and the calls file of `trace calls-stage1` (RD-9). The rest of the file is kept as written.

Update of 29 December 2026 (RD-6b follow-up, issues 93 and 94, branch `feature/rd-6b-speed-fix`): Sections 2 and 5.1 add that the path row keeps the links and counts of each file in memory and lists only the Stage 1 steps that apply to the dataset, by the policy of its main file. The rest of the file is kept as written.

Update of 30 December 2026 (RD-10, panel comment PC-10, pull request 102, branch `feature/rd-10-filter-sort`): Section 5.1 adds the filter and sort control of `demo/tablecontrol.py` (UI-24) on every trace table and on the customer table of the results pages. It calls no backend function and reads nothing new: it filters and sorts the rows the page already holds. The rest of the file is kept as written.

Update of 2 January 2027 (RD-6c, branch `feature/rd-6c-stage2-trace`): Sections 2, 3.1 and 5.1 add the Stage 2 steps `validate` and `deploy` on the Data trace page, each drawn from the folder of the Stage 2 run that the trace shows, and the tables a seller sees there. The rest of the file is kept as written.

Update of 1 January 2027 (first dry run, pull request 104, branch `fix/dry-run-1-ui-defects`): Section 2 adds the link to the newest run on step 1 of a frozen folder, the refusal of a build or an upload into one (UI-23 (11)), and the trace files that a step row reads only while it is open. No screen calls a new backend function but `core.db.has_freeze`, read-only, and the one open for writing that UI-23 (11) asks for. The rest of the file is kept as written.

How to use it with an assistant: give it this file first, then the files named in the row you are working on. Section 2 says which backend function a screen calls, Section 3 which screen a backend output reaches, Section 5 what is left, in which order the pull requests merge, who builds and reviews each part, and (5.8) each member's tasks.

## 1. The shape in one paragraph

There is one repository, `7Aceace/clv_thesis`, and one Python package, `clvpipe`. The backend is `clvpipe.core` (paths, config, database, guard, run records, the sealed reader), `clvpipe.stage1` (raw export to cleaned main file and sealed holdout) and `clvpipe.stage2` (gate, fits, selection, freeze, sealed-holdout scores, seasonality gap, deployment and CLV). `clvpipe.stage3` and `clvpipe.stage4` are empty packages. The backend has no HTTP API: its entry points are the twelve commands of `python -m clvpipe <stage> <step> --dataset <id>`. The frontend is the demo viewer, `clvpipe.demo`, a Streamlit page started with `python -m clvpipe.demo` on 127.0.0.1 (UI-2, UI-9). It is not the Stage 4 dashboard (S4.6, `stage4/app/`), which is not built (UI-1). The viewer calls the backend in-process, as Python functions, never through a server. `lint-imports` keeps the two apart: no backend package imports `clvpipe.demo`, and `clvpipe.demo` never imports `clvpipe.core.sealed` (`pyproject.toml`, UI-7).

## 2. Frontend to backend: what each screen calls

| Screen (`src/clvpipe/demo/app.py`) | Who may use it | Demo function | Backend it calls or reads | Writes |
|---|---|---|---|---|
| Step 1 · Ingest file: "Build synthetic dataset" | Any laptop | `source.build_and_run` | `tests/synthetic/shopee_like.py` (builder, by path), then `stage1.pipeline.run` on `synthetic` | Export, main file, sealed file, key, reports in `public/synthetic/` of the demo folder |
| Step 1 · "Open the newest run" | Any laptop, on a frozen synthetic folder with a succeeded run only (UI-22, Section 14) | `source.frozen_with_run`, then step 2 | `core.db.has_freeze` and the newest `run` row and report, read-only | Nothing |
| Step 1 · A build or an upload into a frozen folder | Refused before the export is replaced (UI-23 (11)) | `source.refuse_frozen` | `core.db.connect` once for writing, to roll back a leftover journal, then `core.db.has_freeze`, read-only | Nothing of the export |
| Step 1 · "Upload a dataset", public | Any laptop, no guard (UI-15) | `public.ingest_public` | Name and pinned SHA-256 from `config/datasets/<id>.yaml`, then `stage1.pipeline.run` on `online_retail_ii` or `pakistan` | The same, in `public/<id>/` of the demo folder |
| Step 1 · "Upload a dataset", seller | Custodian start only: plain Ubuntu tab, `CLV_CUSTODIAN=1` (UI-11, SD-118) | `local.check_upload_coverage`, `local.ingest_upload` | `core.guard.ensure_custodian` (ID typed in the terminal), then `stage1.pipeline.run` on `ato` or `joenel` | The same, in `local/<id>/` of the demo folder; the demo folder's own key |
| Step 2 · Run pipeline | After a build or upload | `progress.listening`, `progress.Progress` | Log lines of `clvpipe.stage1` (`canonical`, `clean`, `occasions`, `splits`, `report`). Numbers are taken from two only: each rule's line, `%s removed %d of %d rows`, and R4's whole-order line; after a succeeded run the report's `cleaning_ledger` and `extras.r4_orders_removed` replace them (`progress.report_counts`) (UI-5, UI-14, UI-17, UI-21) | Nothing |
| Step 2 · Trace files, written after a run | After a succeeded synthetic run only, once `progress.listening` has closed (SD-126 point 7) | `tracepage.write_run_traces`, `tracepage.stage1_steps` | `trace.source.load` once, then `trace.commands.run_step` for each step of `trace.commands.STAGE1_STEPS` that has a row of the run page (RD-1, RD-2; RD-4 for `STAGE1_STEPS`) | `reports/trace/<run_id>/<step>.json` and `.xlsx` in `public/synthetic/` of the demo folder |
| Step 2 · Each row opens its traces (UI-21 (3), (4)) | After any succeeded run; a seller run shows counts only | `tracepage.step_openings`, `tracepage.render_trace`, `tracepage.load_trace` | The trace files of the newest succeeded run under `reports/trace/<run_id>/`, those the viewer wrote or, for a public or seller run, the terminal wrote; a row reads its file only while it is open (issue 101), and the before-and-after card reads the R1 to R5 files when its sample holds a removed order (UI-21 (5)) | Nothing |
| Step 2 · "Before and after Stage 1" card | After a synthetic run or a public upload | `source.sample_rows`, `public.sample_rows`, `source.sample_of_run`, `public.streamed_window`; `tracepage.removed_by`, `tracepage.removed_words` for the rules on a removed order (UI-21 (5), (6)) | The export the run recorded (`artifact` row, hash checked), `line_item` and `split` of the main file, read-only; the removed tables of the run's R1 to R5 trace files, and `cleaning_ledger` of its report | Nothing |
| Data trace (UI-19) | After any succeeded run, from "Open data trace" on step 2 or the sidebar | `tracepage.data_trace_page`, `tracepage.newest_run_id`, `tracepage.trace_files`, `tracepage.render_trace`, `tracepage.trace_path`, `tracepage.links_and_counts`, `tracepage.dataset_policy`, `trace.commands.applicable_stage1_steps`, `tracepage.load_calls`, `tracepage.step_calls`; since RD-6c `tracepage.step_file`, `tracepage.stage2_run_id`, `tracepage.stage2_steps`, `trace.commands.applicable_stage2_steps`, `trace.models.validate_run`, `trace.results.deploy_run` | `run` rows of the main file, read-only, then the trace files of the newest succeeded run; no "Run this step" button. The path view orders the Stage 1 files by their `previous_step` and `next_step`, and under the step opened the page shows its calls from `calls_stage1.json` of the same run (RD-6b). The path row keeps the links and counts of each file in memory and reads a file again only when it changed, and it lists only the steps that apply to the dataset, by `policy.decide` on the main file opened read-only (issues 93 and 94). Since RD-6c the index and the path row add `validate` and `deploy`, each file read from the folder of the Stage 2 run that the trace shows, found on the main file opened read-only by the function the trace calls; a step with no run or no file shows its reason and the trace command as text (UI-18) | Nothing |
| Step 3 · Results report | After any run | `source.newest_report`, `public.public_view`, `local.seller_view`, `figures` | `reports/stage1_run.json` of the newest succeeded run (`run`, `artifact`); `customer_calib` for hash prefixes | Nothing |
| Step 3 · "Later stages" card: CDNOW gate | After a synthetic run | `source.gate_rows` | `stage2.gate.require_gate`, then `gate_check` rows of the accepted pass | Nothing |
| Step 3 · "Later stages" card: Forecast, Model results | Always | none | none: fixed "not built yet" tiles | Nothing |
| Seller results | Ayes's laptop (UI-10, SD-117) | `local.read_extract` | `extracts/<id>.json` of the demo folder, written beforehand by `python -m clvpipe.demo extract` | Nothing |
| Terminal: `python -m clvpipe.demo extract --dataset <id> --to <folder>` | Ayes, custodian terminal | `local.write_extract` | Guard, then `run`, `artifact`, `customer_calib` and the Stage 1 report of the recorded run, read-only | `extracts/<id>.json` |

Folders and switches: `CLV_DATA_DIR` and `CLV_SECRETS_DIR` choose the folders; the viewer refuses the defaults (`~/thesis-data`, `~/thesis-secrets`) and marks its own folder with `.clvpipe-demo` (UI-4). `CLV_CUSTODIAN=1` is the custodian start. `CLV_DEMO_ALLOW_DIRTY=1` lets a demo build run on a dirty tree and records it (UI-8). A Stage 1 run refuses outside a Git checkout (`core.registry.git_state`), so the viewer runs from a clone on the Linux side, never from a Windows worktree read through `/mnt/c`.

## 3. Backend to frontend: where each backend entry point shows up

### 3.1 Commands

| Command | Writes | In the viewer | How |
|---|---|---|---|
| `stage1 run` | Main file, sealed file, key, `reports/stage1_run.{json,md}` | **Yes** | Build, public upload, seller upload; live steps |
| `stage1 report` | Prints the report | **Yes**, nearly whole | Results report; see 3.2 for the fields left out |
| `stage1 check` | Nothing (read-only) | Partly | The same checks run at the end of every run and show as the last step; the standalone re-check is not offered |
| `stage1 intake` | Nothing but the key | No | Terminal only (a new export's labels, dates, columns) |
| `stage1 crosscheck` | Nothing | No | Terminal only |
| `stage2 gate` | `gate_check`, `gate_attempt`, `gate_pass` | Partly | The 30-row table of the accepted pass, or why there is none; running the gate is terminal only |
| `stage2 fit` | `model_fit`, `model_param`, `model_trigger`, `independence_check` | No | "Model results · not built yet" |
| `stage2 validate` | `forecast`, `validation_metric`, `classification_metric` (selection origin) | No | |
| `stage2 freeze` | `freeze`, `freeze_choice` (once per folder) | No | |
| `stage2 report` | `reports/stage2_run_<run>.{json,md}` | Yes, once pull request 67 merges (UI-18) | The recorded report, copied unchanged by the custodian with `stage2-extract`, on the Stage 2 results page; the viewer never runs the command |
| `stage2 seasonality` (S2.5) | `seasonality_gap`, `reports/stage2_seasonality_run_<run>.{json,md}` | No | |
| `stage2 deploy` (S2.6) | `forecast` (deployment), `customer_full_features`, fit files and a settings file | No | "Forecast · not built yet" |
| `stage2 deploy-report` (S2.6, pull request 61, on `main` since 15 December 2026, `c3f07c3`) | `reports/stage2_deploy_run_<run>.{json,md}` | No | |
| `trace export`, `read`, `canonical`, `hash`, `r1` to `r5` (RD-1, RD-2, on `main`) | `reports/trace/<run_id>/<step>.{json,xlsx}` | **Yes** (RD-6a part 2) | After a succeeded synthetic run the viewer calls `run_step`, the function behind the command, for each step, with the source loaded once (UI-21 (3)). Each file opens under its row of the Pipeline run page and on the Data trace page, drawn from the file alone; a file of another run is refused. For a public or seller dataset the viewer only reads files the terminal wrote |
| `trace occasions`, `splits`, `sealed`, `peak`, `rfmt`, `journey` (RD-3, on `main` since pull request 84) | The same | Since 27 December 2026 | No row of the run page opens them yet: UI-21 (3) says they open "under the step they belong to" and names no row, so the group decides which before `tracepage.RUN_STEPS` lists them. Until then they are not written after a run, and a file the terminal wrote shows on the Data trace page. The chart of `peak` is not drawn |
| `trace calls-stage1` (RD-9, pull request 97) | `reports/trace/<run_id>/calls_stage1.json` of the newest succeeded synthetic run, one table `calls` (depth, function, input, from, output, time) | Yes (RD-6b) | Under the step opened on the Data trace page, the calls of the step's own functions and the calls nested in them, with the file's notes; each `from` as written. The file is kept out of the file list. The viewer never runs the command; after every new run it is run again in the terminal, and until then the page shows the path with no calls and the command |
| `trace validate`, `trace deploy` (RD-4, RD-5, on `main`) | `reports/trace/<stage2 run_id>/<step>.{json,xlsx}`, in the folder of the Stage 2 run the trace shows | Yes (RD-6c) | On the Data trace page, drawn by `render_trace` from the file alone; the run is found by `models.validate_run` and `results.deploy_run`, the functions the trace calls, so a file of another run is refused. No counts: a line says so. Each deploy table heading carries "unvalidated deployment forecast". The viewer never runs the command or a Stage 2 step. A seller sees the `validate` metrics, classification and, after the freeze, forecast, and the two `deploy` tables, with no download. `trace gate`, `fit`, `freeze`, `report` and `seasonality` are not drawn yet |

Count: 2 of 12 commands on `main` covered fully (`stage1 run`, `stage1 report`), 2 partly (`stage1 check`, `stage2 gate`), 8 not at all. Six of the eight are the Stage 2 model steps, the material of defense parts 5 and 6, which the plan shows from the report files in the terminal (tracker, "Demo UI track").

### 3.2 Stage 1 report fields left out of the Results report

`extras.non_product_lines`, `extras.non_product_lines_kept`, `extras.rows_outside_cut`, `extras.status_map`; `dataset.role`, `dataset.loader`, `dataset.source`, `dataset.coverage_basis`, `dataset.features_disabled`. Everything else in `stage1.report.build_report` is on screen with its `source:` line (`src/clvpipe/demo/figures.py`).

### 3.3 Tables

The viewer reads 6 of the 27 tables directly (`run`, `artifact`, `customer_calib`, `line_item`, `split`, `gate_check`) and 2 more through `require_gate` (`gate_pass`, `gate_attempt`), always read-only. It never opens the sealed file or the tables only the sealed reader reaches (`holdout_orders`, `holdout_actual`), by design (UI-7). It reads none of the Stage 2 result tables.

### 3.4 Datasets

| Dataset | Role | In the viewer |
|---|---|---|
| `synthetic` | synthetic | Build button (any laptop) |
| `online_retail_ii` | benchmark | Public upload, before-and-after card (sheet `Year 2009-2010`) |
| `pakistan` | comparison | Public upload, before-and-after card from the CSV (offered since 14 December 2026, SD-86 in) |
| `ato`, `joenel` | local (seller) | Seller upload (custodian), Seller results (extract, Ayes's laptop) |
| `cdnow` | gate | Gate table only; run in the terminal (`stage1 run`, `stage2 gate`) in the demo folder |
| `orii_bench` | benchmark | Not offered |

## 4. Rules both sides keep

- One cited source per dataset: Ayes's `~/thesis-data` for `cdnow`, `ato`, `joenel`; Andre's for the public ones, except `pakistan`, recorded on Ecie's laptop (SD-124, pull request 59; review of pull request 63). Viewer runs are demo runs, never cited (UI-8).
- No customer key, name, phone, address, order ID of a seller or 64-character hash on screen; customers appear as 12-character hash prefixes (SD-117, UI-5).
- `stage2 report` and `stage2 seasonality` run only on the freeze's commit; a frozen dataset refuses Stage 1 in that folder (SD-8). The viewer never writes Stage 2 rows.
- Code changes after `backend-lock` need N5 and a numbered tag; viewer changes merge until the frontend lock `defense-50`, Tue 15 December 2026, 22:00 (SC-1 as amended, pull request 57).

## 5. Masterplan: built and to build

Short answer: the viewer covers Stage 1 end to end (build, upload, live run, before-and-after, report, seller results) and the CDNOW gate table. Stage 2 fits, forecasts, freeze and deployment are shown from the terminal. All of the UI is on pull request 36; none of it is on `main` until 36 merges.

### 5.1 Built

| UI piece | What it shows or does | Backend under it | State |
|---|---|---|---|
| Step 1 · Synthetic build | Builds the synthetic export and runs Stage 1 in the demo folder | Synthetic builder, `stage1.pipeline.run` | On #36 |
| Step 1 · Public upload (UI-15) | `online_retail_ii` and `pakistan`; file name and pinned SHA-256 checked | `config/datasets/<id>.yaml`, `stage1.pipeline.run` | On #36; Pakistan offered 14 Dec |
| Step 1 · Seller upload (UI-11) | `ato` and `joenel`, custodian start only | `core.guard.ensure_custodian`, `stage1.pipeline.run` | On #36 |
| Step 2 · Live steps (UI-14, UI-17) | The pipeline's own log lines | `progress.listening` | On #36 |
| Step 2 · Hash sub-step and rule counts (UI-21 (1), (2)) | "Hash usernames" under the reading step; "removed X of Y" on each rule row, and R4's second line | Log lines, then `cleaning_ledger` and `extras.r4_orders_removed` of the report | On `main` (RD-6a part 1, #78; #81) |
| Step 2 · Traces under the steps (UI-21 (3), (4)) | After a succeeded synthetic run the trace file of each Stage 1 step is written; each row opens its own files with counts, tables a page at a time, removed rows coloured, the withheld note and the Excel button; a failed trace shows its reason and command and the run stays succeeded | `trace.commands.run_step`, `trace.model.Trace.from_json` | RD-6a part 2 |
| Step 2 · Rules on the card (UI-21 (5), (6)) | "removed by R3 and R5" for an order found in the removed tables of the run's R1 to R5 trace files, only when all five are whole and match the ledger; otherwise "removed by R1 to R5" | The R1 to R5 trace files, `cleaning_ledger` | RD-6a part 2 |
| Data trace (UI-19) | The trace files of the newest succeeded run, any of them drawn from the file alone; a seller dataset shows counts only, with no table and no download, except the tables that `tracepage.LOCAL_TABLES` lists (since RD-6c: `rfmt` customers, `validate` metrics, classification and, after the freeze, forecast, and the two `deploy` tables) | `trace.model.Trace.from_json`, `run` rows | RD-6a part 2; RD-6c |
| Data trace, path view (RD-6b) | The Stage 1 steps in the order their files link them, with each step's first count in and out, the branches apart and "not run yet" for a step with no file; the calls of the step opened from `calls_stage1.json`, nested by depth; a seller dataset shows names, counts and links, and no calls; only the steps that apply to the dataset, so no `export` on a run that is not synthetic, no `journey` on one that gives counts only and no `r5` without rule R5 (issue 94) | The trace files and `calls_stage1.json` of the newest succeeded run; the main file, read-only, for the policy | RD-6b; issues 93 and 94; the calls come from `trace calls-stage1` (RD-9, pull request 97); Stage 2 steps in RD-6c |
| Data trace, Stage 2 (RD-6c) | `validate` and `deploy` after the Stage 1 files, each from the folder of the Stage 2 run its trace shows; "not available" with its reason, never 0; the label "unvalidated deployment forecast" in each deploy table heading; off the main path in the path row, "not run yet" before Stage 2; the reason and the trace command as text for a step with no run or no file; no run button; no calls section | The trace files of those runs; the main file, read-only, for the tier, the freeze row and the Stage 2 `run` rows | RD-6c; the other Stage 2 steps after RD-7 if time is left |
| Filter and sort (UI-24; PC-10) | One control above every trace table and above the customer table of the results pages: a filter for each column and a sort by one column, up or down, over every row the table holds before it is cut into pages; every table opens in the order of its file; the page says how many of how many rows it shows, how they are sorted and, for a table cut at `ROW_LIMIT`, over how many rows; a seller table gets it while UI-24 and Stage 1 `DECISIONS.md` Section 25.9 are Closed, with no download | None: the rows the page already holds (`demo/tablecontrol.py`) | RD-10 |
| Step 2 · Before and after Stage 1 (UI-16) | Rows of the export beside the rows Stage 1 kept; workbook or CSV | `line_item`, `split`, read-only | On #36; CSV added 14 Dec |
| Step 3 · Results report | The Stage 1 report of the run | `reports/stage1_run.json`, `run`, `artifact` | On #36 |
| Step 3 · CDNOW gate table | The gate checks of the accepted pass | `stage2.gate.require_gate`, `gate_check` | On #36 |
| Seller results (UI-10) and the `extract` command | Seller figures by 12-character hash prefix, from an extract | `customer_calib`, Stage 1 report | On #36 |
| Tests | `tests/demo`: 166 passed, 1 skipped (the slow `online_retail_ii` test) | | On #36, 14 Dec |
| Backend the UI reads | Core; Stage 1 S1.1 to S1.9b; Stage 2 S2.1 to S2.6 (D2.8 rate 7.0549 percent) | `src/clvpipe/` | On `main`, tag `backend-lock`; G1 and G2-D signed Sun 13 Dec; recorded runs on all three laptops done Sun 13 Dec |

### 5.2 The UI in the defense, part by part

From the run sheet of the defense kit (pull request 40, `docs/kit_v3/23v3_Defense_Kit_Dec16.md`).

| Part | Who, minutes | Shown in | Viewer ready? |
|---|---|---|---|
| 1 Problem and pipeline | Ayes, 3 | Slides | Not needed |
| 2 Data sources, NDA, privacy | Ecie, 3 | Slides | Not needed |
| 3 Stage 1 walkthrough, live run of `online_retail_ii` | Ayes, 5 | Terminal for the live run; viewer for one minute on the synthetic Results report | Yes on #36; needs the merge |
| 4 CDNOW gate, live | Andre, 4 | Terminal; viewer gate table after a synthetic run | Yes on #36 |
| 5 Fits, forecasts, baselines | Andre, 3 | Terminal, Stage 2 report | No: the Forecast and Model results tiles read "not built yet" |
| 6 Selection, freeze, sealed holdout | Ayes, 3 | Terminal, freeze record and Stage 2 report | No |
| 7 `ato` results | Ecie, 2 | Viewer: Seller upload live on the custodian laptop, then Seller results by hash prefix | Yes on #36; needs `CLV_CUSTODIAN=1` and Wednesday's extract |
| 8 The remaining 50 percent, timeline | Ayes, 2 | Slides | Not needed |

### 5.3 Pull requests: order, reviewer, who merges

Rules (GitFlow v2): the author never reviews their own pull request; the reviewer approves, squash-merges, tags if a tag is due, and posts N4. A branch is brought up to date by merging `main` into it, never by a rebase. After each merge, every pull request below it that shares a file merges `main` again and waits for CI.

Files shared between open pull requests, checked on 14 December 2026: `docs/stages/stage2/CHECKLIST.md` (#40, #59, #62); `docs/stages/stage2/DECISIONS.md` (#59, #61, #62); `docs/stages/stage2/HANDOVER.md` (#61, #62); `docs/stages/stage1/DECISIONS.md` (#59, #63). Pull request 36 shares no file with any of them.

| Order | Pull request | Author | Reviewer, who merges | Waits for | What is left |
|---|---|---|---|---|---|
| now | #33 DEMO-UI plan | Ecie | none: close as superseded by #36 | nothing | #36 holds all four of its files; its comments and initials stay readable on the closed pull request |
| now | #41 seller-page reference (draft) | Ayes | none: close without merging | nothing | Its content is in #36 |
| 1 | #36 DEMO-UI viewer and this map | Ecie | Andre (reviewed the code on 9 Dec) merges; Ayes reviews the seller pages (UI-10, UI-11), which run on the custodian laptop | Initials of UI-13 to UI-17 | Mark ready; merge by Tue 15 Dec 18:00, before `defense-50` at 22:00. Independent of every other pull request, so it can go first |
| 2 | #40 Kit v3 and defense kit | Ayes | Ecie (approved at `2345add`) merges | nothing; clean, CI green | The two open questions of 5.6 and the private-window line of FX-1 condition 6 in part 7, so both rehearsals follow the merged kit |
| 3 | #59 SD-124, decisions B, E, G | Ayes | Andre merges | Andre's findings | The conflict with `main` is fixed (clean at `df64750`, 14 Dec). Left: Andre's findings, a key-safe CDNOW gate comparison (P1) and H-29's scope for `synthetic` (P2). #62 cites it, and #63 records the `pakistan` run it assigns |
| 4 | #63 G1 evidence fill | Ecie | Ayes merges | #59 (same Stage 1 DECISIONS.md; its run box follows SD-124) | Ayes's review: `pakistan` was run on Ecie's laptop; evidence for the consent box; the note's status and Files table |
| 5 | #62 G2-D pack layout | Ecie | Andre (recommended merging) merges | #59, which it cites as "not merged" | Change those citations once #59 is in; Andre fills the evidence after it merges |
| 6 | #61 `stage2 deploy-report` (S2.6) | Ecie | Ayes (re-reviewed `0d0189b`) merges; Andre's initials | N5 with all three initials; #62 (same Stage 2 DECISIONS.md and HANDOVER.md) | Andre's initials on the decision, the synthetic run result, the N5 message in the note; the merge is tagged `backend-lock-2` |

Only #36 changes the viewer. #61 is a backend change after the lock; the others are documents. If #61 is not in by Tue 18:00, part 5 and part 6 still work from the reports on `main`; only the deployment report is missing.

### 5.4 Frontend coverage still missing: build or not, who builds, who reviews

From the audit in Section 3: 2 of 12 commands on `main` covered fully, 2 partly, 8 not at all.

| Gap | Backend it would show | Build before the defense? | Builder | Reviewer, initials |
|---|---|---|---|---|
| Read-only Stage 2 reports page (proposed) | `stage2 report`, `seasonality`, `deploy` and, once #61 is in, `deploy-report`: selection and freeze; fitted model; accuracy (selection origin, sealed holdout, baselines, classification); seasonality gap; deployment and CLV | Recommended, only if the decision has a UI number and three initials by Tue 15 Dec morning; else cut | Ecie (knows the viewer) | Andre reviews the figures (Stage 2 driver) and merges; Ayes initials the decision and runs the `stage2-extract` for `ato` and `joenel` on the custodian laptop |
| UI-18 fresh-run Stage 2 page (decision F) | `stage2 fit`, `validate`, `freeze` run live on `synthetic` and `online_retail_ii` | Not recommended: it fits models live, which is slow and can fail on the day; drop it if the reports page goes ahead | Ecie | Andre |
| `stage2 gate` run button | `stage2 gate` | No: part 4 runs the gate live in the terminal, the viewer already shows its table | | |
| `stage1 intake`, `stage1 crosscheck`, standalone `stage1 check` | Intake labels, cross-check, re-check | No: terminal only, as UI-1 and UI-6 intend | | |
| Stage 1 report fields of 3.2 | `extras.*`, `dataset.*` | No | | |

The reports page needs a `stage2-extract` command like the seller extract, because the recorded Stage 2 reports are outside the demo folder (UI-4): Andre's laptop holds the public ones, Ayes's the seller ones. It is a new decision amending FX-1 condition 5. If it does not merge by the frontend lock, parts 5 and 6 open `stage2_run_*`, `stage2_seasonality_run_*` and `stage2_deploy_run_*` from the terminal, as planned.

### 5.5 Readiness checklist

Every item has an owner. The laptop items fall to Ayes because part 7 runs on the custodian laptop; the group can move them.

Mon 14 Dec
- [ ] Commit and push this map on #36 (Ecie)
- [ ] Close #33 (Ecie) and #41 (Ayes)

Tue 15 Dec
- [ ] Decide the reports page in the morning: UI number and three initials, or cut (all three)
- [ ] Rehearsal 1 at 14:00, from the #36 branch: parts 3, 4 and 7 in the viewer (all three)
- [ ] Initials on UI-13 to UI-17 (all three)
- [ ] #36 marked ready (Ecie), reviewed and merged by 18:00 (Andre); #40, #59, #63, #62, #61 in the order of 5.3
- [ ] The reports page and `stage2-extract`, if decided (Ecie builds, Andre reviews), by 18:00
- [ ] Tag `defense-50` at 22:00 once a fresh clone of `main` passes the checks (Andre)

Wed 16 Dec
- [ ] Defense laptop: a Linux-side clone checked out at `defense-50`; `python -m clvpipe.demo` starts from WSL (Ayes)
- [ ] `online_retail_II.xlsx` and the Pakistan CSV on the laptop, their SHA-256 matching the pinned ones (Ayes)
- [ ] Seller results extracts for `ato` and `joenel` (Ayes): `python -m clvpipe.demo extract --dataset ato --to ~/clv-demo-data`
- [ ] Rehearsal 2 at 14:00, network off, every command timed (all three)
- [ ] Hard stop at 18:00: no changes after it (all three)

Thu 17 Dec
- [ ] Fresh demo folder, private browser window, viewer on `127.0.0.1:8501` (Ayes)

### 5.6 Open questions

- Seller upload: the kit says it is first used on the day; the tracker says rehearse it once with `ato` on Wednesday, then delete. One answer goes in both.
- The kit's commands are PowerShell lines, but the conda environment is in WSL. The kit's lines need rewriting for the WSL terminal.

### 5.7 After the defense

Stages 3 and 4 start from `main` after the defense (Stage 3 driver Ayes, reviewer Andre, gate G3 Sun 24 Jan 2027; Stage 4 driver Ecie, reviewer Ayes, gate G4 Sun 14 Mar 2027). The viewer is a defense tool; no Stage 3 or Stage 4 screen is built into it. Stage 4's seller dashboard (S4.6, `stage4/app/`) replaces it (UI-1). Sources: `docs/CLV_Kit_Documents_PDF_and_Word/pdf/13_Stage3_Specification.pdf` and `16_Stage4_Specification.pdf`.

### 5.8 Members map

| | Ayes (custodian, `7Aceace`) | Andre (`itsUrBoiNik`) | Ecie (`scwidice`) |
|---|---|---|---|
| Defense parts | 1, 3, 6, 8 (13 min) | 4, 5 (7 min) | 2, 7 (5 min) |
| Authors, to fix | #40 (open questions, private-window line); #59 (Andre's P1, P2) | none open | #36 (this map, ready for review); #63 (Ayes's three changes); #62 (#59 citations); #61 (N5 items) |
| Reviews and merges | #63; #61 and its `backend-lock-2` tag; reviews the seller pages of #36 | #36; #59; #62; the Stage 2 reports page | #40 |
| Closes | #41 | | #33 |
| Initials | UI-13 to UI-17; the reports page decision; N5 on #61 | The same | The same |
| Builds for the UI | Seller results extracts (`ato`, `joenel`), and `stage2-extract` for them if the page is in | | The Stage 2 reports page and `stage2-extract`, if decided |
| Locks and laptops | Defense laptop: clone at `defense-50`, public files with their hashes, defense-day start | Tags `defense-50`, Tue 22:00 | |
| Rehearsals | Tue 14:00, Wed 14:00 | Tue 14:00, Wed 14:00 | Tue 14:00, Wed 14:00 |
| After the defense | Stage 3 driver (G3, Sun 24 Jan 2027) | Stage 3 reviewer | Stage 4 driver (G4, Sun 14 Mar 2027); S4.6 replaces the viewer |

Part 7 is presented by Ecie but runs on Ayes's custodian laptop: the Seller upload needs Ayes's custodian ID typed in the terminal.

## 6. Files to give an assistant, by task

| Task | Give it |
|---|---|
| Any viewer change | This file; `docs/stages/demo/HANDOVER.md`, `DECISIONS.md`, `FREEZE_EXCEPTION.md`; the `src/clvpipe/demo/` module named in Section 2; its test in `tests/demo/` |
| A Stage 2 page in the viewer | Also `src/clvpipe/stage2/report.py`, `seasonality.py`, `deploy.py` (and `deploy_report.py` once #61 merges); `docs/stages/stage2/HANDOVER.md` |
| A Stage 1 change | `docs/stages/stage1/HANDOVER.md`, `DECISIONS.md`, `FRAMES.md`, `CORE_INTERFACE.md`; the `src/clvpipe/stage1/` module |
| Stage 3 or 4 planning | Section 5.7; `docs/CLV_Kit_Documents_PDF_and_Word/pdf/13_` to `18_`; `docs/stages/stage2/schema.sql` for what Stage 2 hands over |

Never give an assistant a seller export, `~/thesis-data/local/`, `~/thesis-secrets/`, a local dataset's report or a hand-copied seller figure (Real Data Protocol; `CONTRIBUTING.md`).

## 7. Keeping this file true

Update it in the same pull request as any change that adds a screen, a backend call from the viewer, a command, or closes a row of Section 5. The dates in Section 5 come from the tracker "Custodian runs and PR schedule to the 17 December demo" and the stage specifications; a moved date is changed here when the tracker changes.
