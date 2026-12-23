# RD-1 plan: the trace core and `trace r1`

Status: built on 22 December 2026, ready for review on 23 December. D1, D2 and D3 of `PLAN.md` hold three sets of initials (SC-1 fourth amendment, SD-126, SD-127), so it may merge. Increment note: `docs/notes/2026-12-23-rd-1-trace-core.md`.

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
| 11 | Search the output for a full key, an email address, a mobile number and the name of a home folder | One is found | 4 |
| 12 | Write the JSON and the Excel file together, then print | One of the two cannot be replaced, for example because it is open | 3 |

Nothing is written before step 12. If step 12 fails, both files go back to what they were, and a folder that the command made is removed. So a refusal leaves no file behind, and the Excel file and the JSON are always from the same run. One case is left: if the first file cannot be put back either, the command says that the two may differ and asks to run it again.

Step 11 uses the patterns of `core.logs.redact`, the ones the terminal uses. It searches each cell as the terminal prints it, numbers included, so a number of 12 digits that starts with 639 is refused like a mobile number. It does not search the customer key prefixes, run IDs, commits and content codes, which the trace makes itself: about 1 key prefix in 21,700 looks like a mobile number by chance.

## 3. What may be shown

The list follows SD-126. It is an allow list: a case that is not on it gives counts only.

| Dataset | Shown |
|---|---|
| `synthetic` | Every row |
| `online_retail_ii`, `pakistan`, before a freeze | Rows dated up to the reporting cutoff. Later rows, and rows with no date, are counted as withheld |
| `online_retail_ii`, `pakistan`, after the freeze | Every row |
| `orii_bench` | Counts only. It reads the same file as `online_retail_ii`, so its rows can lie in that dataset's holdout |
| `ato`, `joenel` | Counts only. File names are left out too. SD-127 allows one row per customer from a fixed list of columns; RD-2 adds that list |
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
| A held or failed file leaves both old files, and a first run leaves no folder | Excel and the UI show different runs |
| An email, a mobile number or a home folder, in a cell, a name or a note, is not written | The files show what the terminal masks |
| A key prefix that looks like a mobile number is written | A valid trace is refused |
| A text cell `=1+1` stays text in Excel | A formula runs |
| Another version, an unknown field or counts that do not add up are refused | A stale or broken file is shown |
| The import contracts fail when the rule is broken | The contract does nothing |

## 7. Checks and results, 23 December 2026

Sections 2 and 6 say what is checked. This section says what was run and what came out.

**On Ayes's laptop**, commit `6ce873b`, synthetic data of seed 11, in a practice folder:

| Check | Expected | Result |
|---|---|---|
| The synthetic export is built | 887 and 910 rows | Pass |
| `stage1 run` | succeeded | Pass, run `a4cd4aa759eb` |
| `trace r1` counts | 1,797 before, 1 removed, 1,796 after, `match` | Pass |
| The removed row | Order `SYN22070701109`, Excel row 441, no buyer | Pass |
| `r1.xlsx` and `r1.json` are written | Both paths are printed | Pass |
| One byte is added to an export file | It refuses, exit code 4 | Pass |

The first 12 characters of a customer key, and the two content codes, differ from one laptop to the next, because each folder has its own secret key. The counts do not.

**The tests fail when a check is broken.** Each check was switched off in a copy of the code, and `tests/trace` was run on it. The unchanged copy passes all 71 tests.

| Check switched off | Caught by |
|---|---|
| Counts equal the ledger | `test_rd1_a_record_that_does_not_agree_stops_with_4` |
| The replay ends at the rows of `apply_rules` | `test_rd1_a_rule_that_differs_from_the_pipeline_stops` |
| The configuration is the one of the run | `test_rd1_a_record_that_does_not_agree_stops_with_4` |
| The export files are those of the run | `test_rd1_a_new_or_changed_export_stops_with_4` |
| The key exists | `test_rd1_a_missing_key_refuses_and_is_not_made` |
| The key is the one of the run | `test_rd1_another_key_stops_with_4` |
| The newest run succeeded | `test_rd1_a_record_that_does_not_agree_stops_with_4` |
| Keys are cut to 12 characters | `test_rd1_counts_equal_the_ledger`, because a full key is refused |
| Public rows stay hidden until the freeze | `test_rd1_a_public_dataset_hides_the_holdout_until_the_freeze` |
| A seller dataset gives counts only | `test_rd1_a_local_dataset_gives_counts_only` |
| No 64-character hash in an output | `test_rd1_an_output_with_a_full_key_is_not_written` |
| Excel text is never a formula | `test_rd1_excel_text_is_never_a_formula` |

**After Andre's review of pull request 72**, the same evening, `tests/trace` holds 127 tests. The two findings were reproduced first, then tested, then fixed in `writers.py`. Eleven parts of the fixes were switched off one at a time, and `tests/trace/test_rd1_writers.py` failed each time. The unchanged copy passes.

| Check, on synthetic data of seed 11 | Result |
|---|---|
| `trace r1` on the clean export | 1,797 before, 1 removed, 1,796 after, `match`, exit code 0 |
| `trace r1` with an email address planted in one SKU cell | It names `before.sku_id`, exit code 4, no folder is made |
| The search on two tables of 50,000 rows with 12 text columns | 2.5 seconds |

**Not run:** `trace r1` on `ato`, `joenel` or a public dataset's real file.
