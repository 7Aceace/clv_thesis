# RD-1 plan: the trace core and `trace r1`

Status: built on the working branch, 22 December 2026. It merges only after D1 and D2 of `PLAN.md` are initialled.

## 1. What it does

`python -m clvpipe trace r1 --dataset <id>` shows what rule R1 did in the recorded Stage 1 run: the rows before, the rows removed and the rows after. It prints them, writes `r1.json` for the viewer and `r1.xlsx` for the panel, and changes nothing that Stage 1 or Stage 2 recorded.

## 2. The order of one command

| # | Step | Stops when | Exit |
|---|---|---|---|
| 1 | Load the dataset config | It is not valid | 2 |
| 2 | Open the main file read-only; a local dataset passes the custodian guard first | No main file; guard refused | 2, 3 |
| 3 | Take the newest Stage 1 run | None is recorded, it failed, or it did not finish | 4 |
| 4 | Compare the configuration and seed with the run's `config_sha256` | A config or map changed since the run | 4 |
| 5 | Compare every export file with the SHA-256 the run recorded | A file changed, is missing or is new | 4 |
| 6 | Check that the dataset key exists | It is missing. The loader would otherwise create one | 3 |
| 7 | Load the canonical frame with the pipeline's own loader, then check that it holds every customer code of the run | The loader refuses, or the key was replaced | as the loader, 4 |
| 8 | Apply `clean.RULES` one by one, and `clean.apply_rules` once | The two differ in a count or in the final rows | 4 |
| 9 | Compare before, removed and after with `cleaning_ledger` | A count differs | 4 |
| 10 | Decide what may be shown, then build the tables | | |
| 11 | Write the JSON and the Excel file, then print | A 64-character hash is in the output | 4 |

Nothing is written before step 11, so a refusal leaves no file behind.

## 3. What may be shown

The list is an allow list. A case that is not on it gives counts only.

| Dataset | Shown |
|---|---|
| `synthetic` | Every row |
| `online_retail_ii`, `pakistan`, before a freeze | Rows dated up to the reporting cutoff. Later rows, and rows with no date, are counted as withheld |
| `online_retail_ii`, `pakistan`, after the freeze | Every row |
| `orii_bench` | Counts only. It reads the same file as `online_retail_ii`, so its rows can lie in that dataset's holdout |
| `ato`, `joenel` | Counts only (SD-117). File names are left out too |
| `cdnow` | Refused: it has no cleaning rules |

A customer key is always cut to its first 12 characters.

## 4. Files

| File | Holds |
|---|---|
| `src/clvpipe/trace/model.py` | `Trace`, `Count`, `Table`, `Withheld`; `to_json`, `from_json` and the version check |
| `src/clvpipe/trace/policy.py` | `decide(cfg, conn)`, `make_table(...)` |
| `src/clvpipe/trace/checks.py` | `frame_digest`, `require_same_rows`, `require_recorded` |
| `src/clvpipe/trace/source.py` | `load(cfg, config_dir)`: steps 2 to 7, once for all steps |
| `src/clvpipe/trace/cleaning.py` | `replay(source)` and `r1(source)`. RD-2 adds its steps here |
| `src/clvpipe/trace/writers.py` | `terminal_text`, `write_files` |
| `src/clvpipe/trace/commands.py` | `STEPS`, `run_step`, `COMMANDS` |
| `src/clvpipe/__main__.py` | Joins `COMMANDS` |
| `pyproject.toml` | Two import contracts: no pipeline package imports the trace; the trace never imports the sealed-file module or the holdout reader |
| `tests/trace/` | The tests of Section 6 |

No file under `core`, `stage1`, `stage2` or `config` changes, so the gate pass and the recorded runs stay valid.

## 5. Changes to the plan of 22 December

| Change | Why |
|---|---|
| `git_commit` becomes `source_commit` (the run's code) and `trace_commit` (the code that made the trace) | They can differ, and the panel should see both |
| `input_digest` and `output_digest` are added | The next step's input is compared with this step's output by content, without loading either |
| `role`, and `change` on a count, are added | The viewer needs the role; RD-3 merges orders and does not remove them |
| A step takes a loaded `Source` | Reading Online Retail II takes long, so `trace stage1` must read it once |
| The first column of `before` is `removed`, `yes` on the removed rows | The viewer and Excel can mark a row with no code for a specific step |
| R1 is titled "no order ID or no buyer" | That is what `clean.r1_unattributed` checks |

## 6. Tests

| Test | Fails when |
|---|---|
| `r1` counts equal the ledger, seeds 7 and 11 | A rule is skipped or changed |
| The removed row is the planted row, with its Excel row number | The wrong rows are shown |
| A changed ledger count, export file or configuration exits 4 and writes nothing | A check is missing |
| A missing key refuses and is not created; a replaced key exits 4 | The trace writes a key or shows other customer codes |
| The terminal shows the removed row before, and not after | The panel cannot see the change |
| The bytes of every file outside `reports/trace` stay the same | The trace writes elsewhere |
| A public dataset before a freeze shows no row after the cutoff; after it, all rows | The holdout is shown |
| A local dataset and `orii_bench` give no table, and the guard comes first | Rows are shown |
| No 64-character key in the terminal text, JSON or Excel | A key leaks |
| The terminal text, JSON and Excel hold the same counts | The three disagree |
| A text cell `=1+1` stays text in Excel | A formula runs |
| Another version, an unknown field or counts that do not add up are refused | A stale or broken file is shown |
| The import contracts fail when the rule is broken | The contract does nothing |
