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
2. Change nothing under src/clvpipe/core, src/clvpipe/stage1, src/clvpipe/stage2 or
   config. The recorded runs depend on them. If the task seems to need it, stop and tell me.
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
git diff --stat origin/main -- src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 config
The last command must print nothing.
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

### RD-1 trace core (Ayes)

```text
Work package RD-1 of docs/redefense/PLAN.md. Create src/clvpipe/trace/ with:
- model.py: frozen dataclasses for the file format of PLAN Section 3.4, with to_json and
  from_json, and a version check. previous_step and next_step are part of it.
- policy.py: decides what may be shown. synthetic: all rows. Public datasets: rows dated
  after the reporting cutoff are withheld and counted until the dataset has a freeze row.
  role "local": counts only, no row table at all. customer_key is always cut to 12 characters.
- writers.py: the terminal table, the JSON file and the Excel file (sheets summary, before,
  removed, after; removed rows marked in "before"; at most 50,000 rows a sheet, with the full
  count in the summary). Text cells are never written as formulas.
- checks.py: compares each step's input with the output of the step before, by content, and
  compares counts with the recorded values and raises the project's integrity
  error, exit code 4, on a mismatch.
- commands.py: the COMMANDS table and "trace r1" as the first complete step.
Join COMMANDS in src/clvpipe/__main__.py and add the import contracts in pyproject.toml.
Tests in tests/trace/: r1 counts equal the ledger; a changed ledger count exits 4; the main
file's SHA-256 is the same before and after a trace; a local role never yields a row table;
no 64-character key appears in any output; a public dataset without a freeze withholds the
holdout rows; the terminal, JSON and Excel show the same counts; a text cell "=1+1" stays text.
```

### RD-2 cleaning steps (Ecie)

```text
Work package RD-2. RD-1 is on main. Add src/clvpipe/trace/cleaning.py with the steps read,
canonical, r2, r3, r4 and r5, using clean.RULES, occasions.apply_r4_orders and clean.apply_r5.
read: the raw rows per file and sheet. canonical: for the same rows, the raw column and value
beside the canonical field and value, with money in minor units and the username replaced by
the 12-character key prefix; the username itself is never written, only the word "hidden".
r2: removed rows counted by raw status label. r3: each removed row beside the copy that is
kept, split into "within one file" and "across files". r4: lines and orders separately.
r5: removed rows by month. Each step's "after" equals the next step's "before".
Tests: all counts equal cleaning_ledger on builder seeds 7 and 11; the chain test; the raw
username appears in no output.
```

### RD-3 occasions, splits, features, journey (Ayes)

```text
Work package RD-3. RD-1 is on main. Add src/clvpipe/trace/features.py with the steps
occasions, splits, rfmt and journey.
occasions: lines to order_header to orders, and the orders merged into one occasion.
splits: the three windows with dates and months, the peak-window evidence, and per table the
rows in the main file and the rows sealed. The sealed count is the total after R5 minus the
main file's count; never open the sealed file. rfmt: for five customers, their occasion dates
and values beside x, t_x, t_cal and m_x_amt from customer_calib. journey: one order removed
by each rule and one that survives, followed from the Excel row to the customer's figures;
--seed changes the pick.
Tests: main plus sealed equals the total; the shown features equal customer_calib exactly;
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

### RD-9 function calls (Ayes)

```text
Work package RD-9, PLAN Section 3.5. RD-3 and RD-4 are on main. Add src/clvpipe/trace/calls.py.
Record the pipeline's real calls with sys.setprofile while cli runs "stage1 run" on synthetic
data in a temporary data folder and secrets folder, deleted at the end. Change no pipeline file.
Keep public functions of clvpipe.stage1 that take or return a pandas table, also inside a
tuple, list or dataclass. For each: depth, name, inputs, outputs, time. Link an input to the
function that returned the same object, and hold a reference so that an id is not reused.
Mark an unlinked input "filtered in the pipeline". Print the total number of calls as well.
Show names and row counts only, never a cell value. Refuse every dataset but synthetic.
Always remove the profiler in a finally block. Before calls-stage2, measure how much slower
"stage2 fit" becomes and show me the figure; do not build it until I answer.
Tests: the ledger equals that of a normal run; r1 to r4 appear in order inside apply_rules;
each rule's input equals the input before it minus the rows removed; no cell value in the
output; the profiler is off after an error; the temporary folders are gone.
```

### RD-6 "Data trace" page (Ecie)

```text
Work package RD-6. RD-1 and pull request 67 are on main. Add one "Data trace" page to
src/clvpipe/demo/ that lists the trace files of the newest run and renders any of them from
the file alone, with no code for a specific step: title, function name, exact command, counts
(before, removed, after, recorded, match), "input from" and "output to" as links to the step
before and after, the tables with paging, the withheld note, and a
button to download the Excel file. "Run this step" is offered for Stage 1 steps of synthetic
and public datasets only, and calls the same function as the command line. For Stage 2 the
page shows the command to run in the terminal and the recorded result (UI-18).
Refuse a trace file whose run ID is not the newest succeeded run. Seller datasets show counts.
Tests with streamlit.testing.v1.AppTest: each figure on screen equals the JSON; an unknown
future step still renders; a stale file is refused; no 64-character key on screen.
```

### RD-7 demo seed and page order (Ecie)

```text
Work package RD-7. Make the viewer's build seed 11 (DEFAULT_BUILD_SEED in demo/source.py)
after UI-20 is initialled, and state on the build page that the data is made up, which seed
is used and why. Order the pages as docs/redefense/RUNBOOK.md does. No new figure.
```

### Review prompt, for any pull request

```text
Review this pull request against docs/redefense/PLAN.md Section 3.1 and CONTRIBUTING.md.
Check, with file and line: (1) nothing under core, stage1, stage2 or config changed; (2) no
rule, formula or metric is written a second time; (3) no path can show a full key, a username,
an order ID of a local dataset, or a holdout row before a freeze; (4) each test fails when its
rule is broken: break it and show me the failure; (5) the pull request text matches the diff.
List only defects you can demonstrate. Do not edit, approve or merge.
```

## 4. What the member does, not Claude

- Runs anything on `ato` or `joenel`, in a plain terminal, by hand.
- Initials decisions, approves and merges pull requests, and makes the tag.
- Reads every line of the code under their name. The panel may ask any member to explain any file.
