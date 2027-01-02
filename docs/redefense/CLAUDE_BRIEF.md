# Brief for a Claude session on the redefense work

How to use this file: start a session on a clean checkout, paste Section 1, then paste **one** prompt from Section 3. One session does one work package.

## 1. Paste this first, every time

```text
Read these files before you write anything:
CONTRIBUTING.md, docs/redefense/PLAN.md, docs/redefense/RUNBOOK.md,
docs/stages/stage1/HANDOVER.md, docs/stages/stage2/HANDOVER.md,
and, for UI work, docs/stages/demo/HANDOVER.md and docs/stages/demo/DECISIONS.md.

Rules that no prompt can change:
1. Use synthetic and public data only. Never run a command with --dataset ato or
   --dataset joenel. Never open ~/thesis-data/local/ or ~/thesis-secrets/. Never read a
   report of a local dataset. Never set CLV_CUSTODIAN.
2. Change nothing under src/clvpipe/core, src/clvpipe/stage1 to stage4, config,
   src/clvpipe/__init__.py, environment.yml or conda-lock.yml. The recorded runs depend on
   them. The SC-1 fourth amendment closes more paths than these, and it holds. If the task
   seems to need a closed path, stop and tell me.
3. Call the pipeline's own functions. Never write a second version of a rule, a formula or
   a metric. If a figure is not recorded or returned by the pipeline, say so.
4. Never import clvpipe.core.sealed or clvpipe.stage2.holdout from the trace or demo
   package, and never open the sealed file.
5. Write the tests first, show me that they fail, then write the code.
6. Do not add, remove or re-pin a package. Make no network calls from the code.
7. Follow the writing rules of CONTRIBUTING.md. Commit messages and pull requests carry no
   co-author lines, no "generated with" lines and no session links. The commit subject
   starts with the work package ID and has at most 72 characters.
8. Work on one branch from fresh main. Never rebase or force-push. Do not merge.

Before you code, reply with: the files you will create or change, the public functions with
their signatures, the test names, and anything in the plan that does not match the code you
read. Wait for my "go".

Before you say it is done, run these and show me the real output:
ruff format --check . && ruff check . && lint-imports && pytest -q -m "not local_data"
git diff --stat backend-lock-4 -- src/clvpipe/__init__.py src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 src/clvpipe/stage3 src/clvpipe/stage4 config environment.yml conda-lock.yml
The last command must print nothing. It compares the files on disk, so a change that is not
yet committed shows too. If a later backend tag exists, compare with that one.
```

## 2. Facts that save time

| Topic | Fact |
|---|---|
| Adding a command | Fill a `COMMANDS` dict of `(stage, step) -> CommandSpec(help, run, needs_dataset)` and join it in `src/clvpipe/__main__.py`. `core/cli.py` stays unchanged. The options are fixed: `--dataset`, `--seed`, `--allow-dirty`, `--config-dir` |
| Gate fingerprint | `stage2/gate.py`, `relevant_files()`: `clvpipe/__init__.py`, everything in `core/` and `stage1/`, and `fit.py`, `gate.py`, `likelihoods.py`, `__init__.py` of `stage2/`, and `config/datasets/cdnow.yaml` |
| Exit codes | 0 success, 2 usage or configuration, 3 refusal, 4 integrity failure, 5 unexpected |
| Reading a dataset | `config.load_dataset_config(id)`, then `loaders.get_loader(cfg)(cfg).frame` gives the canonical frame; `db.open_main(cfg, readonly=True)` opens the main file |
| R1 to R4 on lines | `clean.RULES` is a tuple of `(name, function)`; each function returns a boolean mask of the rows to remove |
| R4 on orders | `occasions.apply_r4_orders(lines, header, ledger)`, after `occasions.build_order_header(lines, frame.attrs["money_levels"])` |
| R5 | `clean.apply_r5(lines, ledger, months.complete_months(coverage, cfg.timezone))` |
| The recorded counts | Table `cleaning_ledger`, columns `rule, seq, rows_in, rows_removed, rows_out`, for the newest succeeded Stage 1 run |
| R2 by raw label | The canonical `order_status` holds only `completed` and `removed`. Join back to the raw export on `_src_file`, `_src_sheet`, `_src_row` to show `Cancelled`, `Refunded` and so on |
| Row numbers | `_src_row` is the row number that Excel shows |
| Folders | `paths.reports_dir(cfg)` is the reports folder of a dataset. The trace writes to `reports/trace/<run_id>/` inside it |
| Import contracts | `pyproject.toml`, `[tool.importlinter]`. Add `clvpipe.trace` to the sealed-file contract, and forbid `core` and the stages from importing it, as pull request 36 does for `clvpipe.demo` |
| Sealed file and imports | `stage1.splits` imports `core.sealed` under a named exception. `trace` may import `stage1.splits` only for its planning functions |
| Excel text | A cell text that starts with `=` becomes a formula in `openpyxl`. Write source text as a string cell |

## 3. One prompt per work package

### ✓ RD-1 trace core (Ayes): merged, pull request 72

`src/clvpipe/trace/` is on `main` (pull request 72). Read `docs/redefense/RD-1_PLAN.md` before any package that builds on it. To review it, use the review prompt at the end of this section.

A later step reuses these and never replaces them:

| Use | For |
|---|---|
| `trace.source.load(cfg, config_dir)` | The canonical frame, after the run, config, files and key are checked |
| `trace.cleaning.replay(source)` | The rows each of R1 to R4 read and removed |
| `trace.policy.make_table(rule, name, frame, day=..., removed=...)` | Every table that is shown. It hides holdout rows and cuts keys |
| `trace.checks.require_same_rows`, `require_recorded` | The two checks, both exit code 4 |
| `STEPS` in `trace/commands.py` | One new line for each new step |

### ✓ RD-2 cleaning steps (Ayes): merged, pull request 76

```text
Work package RD-2. RD-1 is on main. Extend src/clvpipe/trace/cleaning.py with the steps read,
canonical, hash, r2, r3, r4 and r5, using clean.RULES, occasions.apply_r4_orders and
clean.apply_r5. read: the raw rows per file and sheet. canonical: for the same rows, the raw
column and value beside the canonical field and value, with money in minor units.
export (synthetic only, panel comment PC-3): what raw/fixtures/manifest.json says was planted (seed,
dates, orders, rows per file, each planted case) beside what formats.read_export reads.
hash: the raw username from formats.read_export, the text that the loader reads from it, its
pseudonymize.normalize form, and the first 12 characters of the customer_key the loader gave
that row, joined on _src_file, _src_sheet and _src_row. Parse the cell as canonical.to_canonical
does before normalize, which takes text only: call canonical._text, which turns an integral
number into integer text, then treat a value in the column map's `empty` list as no name
(SD-104). Never call hash_usernames and never print the secret key. Counts: rows, names hashed,
empty names (they go to R1), different names, names in more than one file, spellings that share
a key. Usernames follow D2: synthetic names are shown, a public customer number is shown as the
file holds it and only up to the reporting cutoff, a seller dataset gives counts only.
r2: removed rows counted by raw status label. r3: each removed row beside the copy that is
kept, split into "within one file" and "across files". r4: lines and orders separately.
r5: removed rows by month. Each step's "after" equals the next step's "before".
SD-127 is Closed, so extend trace/policy.py: a dataset of role local may give a table only
through a function that takes its columns from one fixed list: customer_key (cut to 12), split_id,
model, horizon, x, t_x, t_cal, m_x_amt, actual, expected_txn, p_alive, expected_spend_amt, clv_amt,
clv_hdi_low_amt, clv_hdi_high_amt. Any other column raises. Rows are sorted by the cut key, never by
an amount. The actual needs a freeze row. Counts-only stays the rule for every other table. Test it
with made-up data of role local, as tests/trace/conftest.py does.
Tests: all counts equal cleaning_ledger on builder seeds 7 and 11; the chain test; on seed 11 the
hash step gives 1,796 hashed and 1 empty, 270 spellings as the file holds them and 269 names
after normalize, with one key per normalized name; a numeric ID (13085.0 reads as 13085) and a
`#N/A` cell with that column map read as the loader reads them; a raw username appears only in
the read, canonical and hash steps; a dataset with role local shows no name; no 64-character key
in any output.
```

### RD-3 occasions, splits, features, journey (Ayes)

```text
Work package RD-3. RD-1 is on main. Add src/clvpipe/trace/features.py with the steps
occasions, splits, sealed, peak, rfmt and journey.
sealed (panel comment PC-2): the split row's hash cut to 12, the result of Stage 1's own sealed_hash
check (stage1.integrity, SD-112), the kept and sealed row counts, and the freeze time or "not frozen".
peak (PC-4, PC-11): orders per month of the reporting calibration from order_header in the main file,
the average of each pair of months, the chosen pair, and peak.png made with matplotlib. Call
stage1.splits.peak_window and compare it with peak_window_basis; a difference stops with exit code 4.
occasions: lines to order_header to orders, and the orders merged into one occasion.
splits: the three windows with dates and months, the peak-window evidence, and per table the
rows in the main file and the rows sealed. The sealed count is the total after R5 minus the
main file's count; never open the sealed file. That subtraction proves nothing by itself, so
check two things that can fail, and stop with exit code 4 on a difference: line_item in the main
file holds as many rows as the replayed lines dated up to the reporting cutoff, and
n_customers_calib plus n_new_in_holdout of the reporting row of split equals the customers after
R5. Stage 1 checked the rows of the sealed file when it wrote it, and sealed checks its hash.
rfmt: for five customers, their occasion dates
and values beside x, t_x, t_cal and m_x_amt from customer_calib. journey: one order removed
by each rule and one that survives, followed from the Excel row to the customer's figures;
--seed changes the pick.
Tests: seed 11 gives the table of docs/redefense/PANEL_COMMENTS.md, Section 3; one byte added to a
copy of the sealed file makes sealed fail; on seed 11 the main file holds 1,101 lines, the replay
dates 1,101 up to the cutoff and 497 after it, and 195 plus 63 customers equal 258; a row removed
from a copy of line_item makes splits fail; the shown features equal customer_calib exactly;
the sealed file is never opened (patch the open function and assert); the journey gives the
same pick for the same seed.
```

### RD-4 gate, fit, validate, freeze (Andre)

```text
Work package RD-4. RD-1 is on main. Add src/clvpipe/trace/models.py with the steps gate, fit,
validate and freeze. Read the recorded tables only; fit nothing and compute no score.
gate: published, estimate, difference, tolerance, passed, for the pass require_gate accepts.
fit: per split and model: customers, log-likelihood, converged, the parameters, and every
start from model_fit.starts (log-likelihoods are stored as hex float strings), plus the
trigger and the independence check. validate: per customer the forecast beside y, then the
recorded MAE, RMSE and Spearman with the baselines, and the classification table.
freeze: the candidates, who is excluded and why, the rule text and the choice.
Before a step has run, print which command makes it and exit with the project's refusal code.
Tests: each printed figure equals its table row; a missing run refuses with the right command;
a non-converged fit is shown as excluded, never hidden.
```

### RD-5 report, seasonality, deploy (Andre)

```text
Work package RD-5. RD-4 is on main. Add src/clvpipe/trace/results.py with the steps report,
seasonality and deploy, from validation_metric, classification_metric, seasonality_gap,
customer_full_features and forecast. deploy shows per customer the 30-day, 90-day and
12-month expected purchases, spend and CLV, with the label "unvalidated deployment forecast".
When the spend model did not converge, show "not available" with the recorded reason, never 0.
Tests: figures equal their table rows; the null-spend case; the label is always present.
```

### ✓ RD-9 function calls (Andre): merged, pull requests 97 and 99

> Changed 30 December: `trace calls-stage2` is cut for the redefense. All three members agreed on pull request 97.

```text
Work package RD-9, PLAN Section 3.5. RD-3 and RD-5 are on main. Add src/clvpipe/trace/calls.py.
Record the pipeline's real calls with sys.setprofile while cli runs "stage1 run" on synthetic
data in a temporary data folder and secrets folder, deleted at the end. Change no pipeline file.
Keep public functions of clvpipe.stage1 that take or return a pandas table, also inside a
tuple, list or dataclass. For each: depth, name, inputs, outputs, time. Link an input to the
function that returned the same object, and hold a reference so that an id is not reused.
Mark an unlinked input "filtered in the pipeline". Print the total number of calls as well.
Show names and row counts only, never a cell value. Refuse every dataset but synthetic.
Always remove the profiler in a finally block.
Issue 92, in the same pull request: add splits.build_splits to the functions of the splits trace in
trace/features.py (Ayes agrees), and check the other Stage 1 steps for the same gap. The splits trace is
written again after it. calls-stage2 is cut for the redefense: do not build it.
Tests: the ledger equals that of a normal run; r1 to r4 appear in order inside apply_rules;
each rule's input equals the input before it minus the rows removed; no cell value in the
output; the profiler is off after an error; the temporary folders are gone; every function the pipeline
calls for a Stage 1 step stands in the functions of that step's trace, build_splits included.
```

### RD-6a run page and "Data trace" page, Stage 1 (Ecie)

✓ Part 1 is merged (pull request 78). Its prompt, for reference:

```text
Work package RD-6a part 1, PLAN Section 3.6. Pull request 67 and UI-21 are on main. Read the UI-21
row of docs/stages/demo/DECISIONS.md first, points (1) and (2): it decides where this prompt differs.
In demo/progress.py add a "Hash usernames" sub-step under the reading step, ticked by the log line
"canonical frame: %d rows, %d fields present", which the pipeline writes after it has hashed. It
reads "each username becomes a keyed hash" for every dataset and has no hold of its own. On each rule
row show "removed X of Y" from the arguments of progress.RULE_LINE while the run goes on.
When the run has succeeded, take the counts from the report's cleaning_ledger in place of the log.
R4 also removes whole orders and logs them on another line, so give R4 a second line, in the words of
UI-21 (2) for a run that goes on and for one that has succeeded. A failed run keeps the counts it
logged and shows no report figure. The page adds no numbers itself. Correct the note at the top of
progress.py, which says no number is read. Change no pipeline file.
Tests with streamlit.testing.v1.AppTest: the hash ticks before R1; a run that fails while reading
never ticks it; the counts equal cleaning_ledger on seeds 7 and 11; an R4 case with a whole order
removed shows both lines during the run and the ledger's number after it, also after a rerun of the
page; a run that fails after R4 keeps its logged counts.
```

Part 2:

```text
Work package RD-6a part 2, PLAN Section 3.6. RD-1, RD-2 and part 1 are on main, and UI-19 and
UI-21 are Closed. Read the UI-21 row of docs/stages/demo/DECISIONS.md first, points (3) to (6): it
decides where this prompt differs. Add
src/clvpipe/demo/tracepage.py with one function that renders any trace file from the file alone,
read with clvpipe.trace.model.Trace.from_json, with no code for a specific step: title, functions,
exact command, counts (before, removed, after, recorded, match), the step before and after, the
tables with paging and the rows marked "yes" in the "removed" column coloured, the withheld note,
the notes, and a button for the Excel file.
Run page: after a succeeded synthetic run, and after the progress.listening block has closed, write
the trace of every Stage 1 step in clvpipe.trace.commands.STEPS with the function the command uses.
Load the source once for all steps; if that needs a change in clvpipe.trace, show it to me first.
Each row then opens the traces that belong to it: Build opens export; reading opens read and
canonical; "Hash usernames" opens hash; each rule opens its own. "No trace file of this run" is only
for a step that has a trace command. A dataset of role local gets no Excel button and no other
download (UI-19; SD-127 point 8). If a trace fails, the run stays succeeded and the
page shows the reason and the terminal command. The before-and-after card names every rule whose
removed table holds a line of the order, in the order R1 to R5, only for an order it marks "removed by
R1 to R5", and only when all five trace files of the run exist, their "rows" counts match the ledger
and no removed row is cut or withheld. Otherwise it keeps "removed by R1 to R5", which is always so
for online_retail_ii and pakistan. Public runs show the files the terminal wrote; seller runs show
counts only.
"Data trace" page: the list of the newest run's files, each opened with the same function, with no
"Run this step" button. Refuse a file whose run ID is not the newest succeeded run.
Update docs/stages/demo/BACKEND_FRONTEND_MAP.md, Sections 2, 3.1 and 5.
Tests with AppTest: each figure on screen equals the JSON; after two runs in a row the files belong
to the second; an unknown future step renders; a stale or changed file is refused with its reason;
a failed trace leaves the run succeeded; an order that lost lines to two rules names both; a missing,
cut or withheld table keeps "removed by R1 to R5"; no 64-character key on screen; no row table for a
seller.
```

### RD-6b path view (Ecie)

```text
Work package RD-6b. RD-6a is on main. On the Data trace page add one row with every step in
order, each with its rows in and out, linked by previous_step and next_step of the files. A step
with no file reads "not run yet". Under a chosen step show the function calls of
calls_stage1.json, nested by depth, with the input, the function it came from and the output.
RD-9 writes that file; until it is on main, build on a small file of the same trace format, made
in the test. Show "filtered in the pipeline" as it is written; never fill in a link.
Tests: the order follows previous_step and next_step; a missing step; each "from" on screen
equals the file; the page renders with no calls file.
```

### ✓ Speed fix of the "Data trace" page, issues 93 and 94 (Ecie): merged, pull request 98

> New on 29 December. It merges after RD-6b and before RD-10. The branch and the commits keep the ID RD-6b.

```text
Follow-up of RD-6b, for issues 93 and 94. RD-6b is on main. Read both issues, the reviews of pull
request 91, and "Re-review of pull request 86" in docs/notes/2026-12-26-rd-6a-part-2.md. One pull request.
Issue 93, src/clvpipe/demo/tracepage.py. The path row needs the links and the counts of each file, not
its tables. Keep only those in memory, by path, modified time, size and run ID, and never on disk. A
file that changed is read and checked again, and every refusal of load_trace still holds. Set the open
file in the index button's on_click, so that one click draws the page once. The opened file itself is
read as today.
Issue 94, src/clvpipe/trace/commands.py. Add one function that says which Stage 1 steps apply to a
dataset, and use the same test where the trace commands refuse, so the rule stands in one place.
trace_path takes its steps from it. "export" applies to synthetic data only. "journey" does not apply
to a dataset that shows counts only, so to no seller. Leave STAGE1_STEPS as it is: the run page and the
tests use it. Change nothing in stage1 to stage4, core or config.
Third, only if the tests of UI-21 pass unchanged: on the run page, do not draw the trace of a step that
is closed. st.expander of the pinned Streamlit has on_change="rerun"; show me first how you use it. If a
test of UI-21 fails, leave this part out and say so in the pull request.
Measure one click before and after on a large made-up trace, and give me both times. Ayes repeats it on
the real traces of Online Retail II.
Tests, written first: one click loads each file at most once; a file changed after the first load is
read again, and refused if it no longer passes; a new run reads its own files; a public run lists no
"export"; a role local run lists no "export" and no "journey"; a synthetic run with no export.json still
reads "not run yet"; a trace folder that cannot be read shows no path (trace_path, load_calls); no arrow
follows a row that ends at a gap; the tests of UI-19 and RD-6b that click the index still pass.
```

### ✓ RD-10 filter and sort (Ecie): merged, pull request 102

> Changed 29 December: RD-10 comes before RD-6c, and a seller table follows UI-24, amounts included. The text before kept a seller table from being sorted by an amount.

```text
Work package RD-10, panel comment PC-10. RD-6a, RD-6b and the speed fix are on main. RD-6c is not, and
RD-10 does not need it. Read UI-24 in docs/stages/demo/DECISIONS.md and Section 25.9 of
docs/stages/stage1/DECISIONS.md first: they decide where this prompt differs.
Add one control, used by every customer table of the viewer: a filter per column and a sort by one
column, up or down, before the rows are cut into pages. Put it in the function that draws every trace
table (_table in demo/tracepage.py), so that the validate and deploy tables of RD-6c get it with no
new code, and use the same control for the customer tables of demo/app.py. The table itself stays
static (st.table). Every table opens in hash order.
Every dataset, role local included: every column, the amounts (m_x_amt, expected_spend_amt, clv_amt,
clv_hdi_low_amt, clv_hdi_high_amt) included. A dataset of role local gets the control only if UI-24
and Section 25.9 both read Closed on main. If one of them does not, leave the seller tables with no
control and in hash order, and say so in the pull request. Decide this in one function, not on each
page. A dataset of role local gets no download control (SD-127 point 8).
The page says how many of how many rows are shown and by what they are sorted, and computes no other
figure from the filtered rows. A trace table holds at most 50,000 rows (ROW_LIMIT, trace/policy.py).
When it is cut, the page says "Filtered and sorted over the first N of M rows only".
Use made-up data of role local only. Never run a command with --dataset ato or --dataset joenel.
Tests: the filtered rows equal a pandas filter of the file; a made-up deploy file sorts by spend and
by CLV; a missing spend or CLV sorts last and is never shown as 0; paging keeps the order; a cut table
shows the "first N of M" line; a role local table has the control only when both decisions are
Closed, and never a download.
```

### RD-6c "Data trace" page, Stage 2 (Ecie)

> Changed 2 January: RD-10 and the fixes of the first dry run (104) are on `main`. Start from `main` at `3ae5bb0` or later. The filter and sort control is in `demo/tablecontrol.py`. 104 also changed `demo/tracepage.py` (a step row draws its trace only while it is open) and `trace/commands.py` (INFO lines are held back).
>
> Changed 29 December: RD-6c comes after RD-10, builds `validate` and `deploy` only, and UI-19 says what a seller shows.

```text
Work package RD-6c. RD-5, RD-6a, RD-6b and RD-10 are on main. Show the Stage 2 trace files on the
"Data trace" page, with the function that draws the Stage 1 files, and add the Stage 2 steps to the
path view. The files of a Stage 2 step are in the folder of its own Stage 2 run.
Build validate and deploy only: PC-10 and RD-6d need them. gate, fit, freeze, report and seasonality are
a later pull request, only if time is left after RD-7. Say in trace/commands.py which Stage 2 steps apply
to a dataset, as the function of issue 94 does for Stage 1, and take the steps from it.
Stage 2 is run in the terminal, so the page shows the command and the recorded result (UI-18) and no
run button. "Not available" shows with its recorded reason, never as 0. The label "unvalidated
deployment forecast" stays on screen while a deploy table is open.
A dataset of role local follows UI-19 as it is written. It shows these tables and no other: customers
of rfmt.json; forecast of validate.json, only after the freeze; unvalidated_deployment_forecast and
unvalidated_totals of deploy.json. Every other step shows counts only, peak included, because UI-19
does not list its months. Keep the list of allowed tables in one place, by step and table name. Draw
them with st.table, with no Excel button and no other download (SD-127 point 8). The Pipeline run page
still shows counts only for a seller. Withheld rows and refused columns stay as the file has them.
Use made-up data of role local only. Never run a command with --dataset ato or --dataset joenel.
Tests: every step built renders on seeds 7 and 11; the null-spend case; the label; a role local file
shows the tables listed above and no other, no 64-character key and no download; validate shows no
customer before the freeze; the filter and sort of RD-10 work on both tables.
```

### RD-6d seller results (Ecie)

> Changed 29 December: only `validate` and `deploy` of RD-6c must be on `main`, and filter and sort follow UI-24.

```text
Work package RD-6d, PLAN Section 4.1 (D3). RD-10 is on main, RD-6c is on main at least for validate
and deploy, and SD-127 is Closed. On the "Seller results" page, for the seller chosen there, show
under the Stage 1 report: the recorded Stage 2 report from stage2/<id>.json, with the function the
"Stage 2 results" page uses; then the trace files of validate and deploy with the function of RD-6a.
Today the Stage 2 results page opens only the dataset built or uploaded in the session, so a recorded
seller report cannot be reached.
Add "python -m clvpipe.demo trace-extract --dataset <id> --to <demo data folder>", built like
stage2-extract: the custodian guard first, only the files of the newest succeeded run, refused if a
full customer key appears or a column is not on the list of SD-127, written owner-only. It needs
the Real Data Protocol review (SD-118) before a member runs it on a seller dataset; say so in the
pull request.
The label "unvalidated deployment forecast" stays on screen while deploy figures are open. Customer
tables open in hash order and use the control of RD-10, which decides if a seller table can be
filtered and sorted (UI-24; Stage 1 DECISIONS.md, Section 25.9). The page offers no download of a
seller dataset's results (SD-127 point 8).
Use made-up data of role local only. Never run a command with --dataset ato or --dataset joenel.
Tests: every figure on screen equals the file; an extra column is refused; no full key, username,
order ID or province on screen; a folder with only the Stage 1 extract still opens; the label; the
tables use the control of RD-10 and no other.
```

### RD-7 demo seed and page order (Ecie)

```text
Work package RD-7. Make the viewer's build seed 11 (DEFAULT_BUILD_SEED in demo/source.py)
after UI-20 is initialled, and state on the build page that the data is made up, which seed
is used and why. Order the pages as docs/redefense/RUNBOOK.md does. No new figure.
UI-20 has two conditions: first show me that with seed 11 the fits converge as RUNBOOK Section 5
says and that spend and CLV exist for 203 of 258 customers; if they do not, stop.
```

### Review prompt, for any pull request

```text
Review this pull request against docs/redefense/PLAN.md Section 3.1 and CONTRIBUTING.md.
Check, with file and line: (1) no path that rule 2 of Section 1 lists has changed; (2) no
rule, formula or metric is written a second time; (3) no path can show a full key, a username,
an order ID of a local dataset, or a holdout row before a freeze; (4) each test fails when its
rule is broken: break it and show me the failure; (5) the pull request text matches the diff.
List only defects you can demonstrate. Do not edit, approve or merge.
```

## 4. What the member does, not Claude

- Runs anything on `ato` or `joenel`, in a plain terminal, by hand.
- Initials decisions, approves and merges pull requests, and makes the tag.
- Reads every line of the code under their name. The panel may ask any member to explain any file.
