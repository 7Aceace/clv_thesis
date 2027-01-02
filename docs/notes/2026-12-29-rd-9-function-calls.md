# 2026-12-29 RD-9: the function calls of Stage 1

Stage: redefense (shows Stage 1)   Driver: Andre   Reviewer: Ayes   Branch: `feature/rd-9-function-calls`   Tag: none

Status: **`trace calls-stage1` is built, ready for review. `trace calls-stage2` is not built.** Built on `main` at `36947d9`, with `main` at `fe1a0df` (pull request 91) merged in. Work package: `docs/redefense/PLAN.md`, Section 3.5. The format of the file is the one agreed in "The calls file" of `2026-12-28-rd-6b-path-view.md` (pull request 91).

## What changed, in plain words

`python -m clvpipe trace calls-stage1 --dataset synthetic` lists the pipeline's own function calls in the order they ran. Each line gives the function, the size of the table it took, the function that made that table, and what came out.

The command does not read the calls from the finished run, because a run does not record them. It runs Stage 1 again on a copy of the same export and key, in a temporary folder, and records that replay. It then compares the replay with the finished run and writes the list only when the two are equal.

## Files

| File | Created or changed | Job |
|---|---|---|
| `src/clvpipe/trace/calls.py` | Created | The recorder, the replay, the comparison and the terminal table |
| `src/clvpipe/trace/commands.py` | Changed | One entry in `COMMANDS`. `STEPS` and `STAGE1_STEPS` are unchanged, so the viewer does not run it as a step |
| `src/clvpipe/trace/cleaning.py`, `src/clvpipe/trace/features.py` | Changed | The `read`, `r5` and `splits` traces list four more functions (issue 92) |
| `tests/trace/test_rd9_calls.py` | Created | The tests |
| `docs/redefense/RUNBOOK.md` | Changed | The command moves from part 0 to right after part 1, with the rule to run it again after every new run |
| `docs/redefense/PLAN.md` | Changed | Section 3.5: about 169,000 calls in place of 167,436 |

## Decisions and constraints

- **What is compared.** The cleaning ledger of the run, the dataset row and the seven Stage 1 tables. The run ID, `created_at`, `applied_at` and `sealed_sha256` are left out. A difference, or a replay that fails, stops with exit code 4 and writes nothing.
- **The ledger keeps earlier runs.** Only the rows of the run that built the file are compared.
- **What is listed.** Public functions of `clvpipe.stage1` that take or return a table, also inside a tuple, a list or a dataclass. Private functions and methods are left out, and the depth counts listed functions only.
- **Several input tables.** One row for each call. `input` and `from` name the tables in the same order, joined with "; ". Each input then starts with the name of its argument or field, as in `line_items 1598 rows; order_header 1023 rows`. The terminal puts each on its own line.
- **"from".** The first function that returned the same object. When none did, it reads "filtered in the pipeline". That also covers a copy made between two functions: `apply_rules` copies its table before R1, so the input of R1 has no link.
- **A rule's output** is the number of rows it marks, for example "1 marked".
- **The number of calls** counts named clvpipe functions, without generator expressions and lambdas. It varies by some tens from run to run, so no test pins it. The 167,436 of the prototype was one such count.
- **Times.** They include the recording. The PyMC-Marketing import that `features.rfm_t` makes at its first call is done before the recording starts. Otherwise that call shows the time of the import.
- **A dirty tree.** The replay always takes `--allow-dirty`, and the file records `trace_dirty`.
- **The seed** is the one of the finished run. The command ignores `--seed`.
- **Every call has a step (issue 92).** On a real calls file four calls stood under no step of the "Data trace" page. `read` now lists the loader of the dataset and `loaders.intake`, `r5` lists `months.observed_dates`, and `splits` lists `splits.build_splits`. `test_rd9_every_call_stands_under_a_step` checks every call of a real file.
- **Older trace files.** A `read`, `r5` or `splits` file written before this change keeps the old list. Write the three again with `trace read`, `trace r5` and `trace splits`.
- **Steps with no call.** `export`, `hash` and `sealed` still show no call, because their functions take and return no table.
- No file under `core`, `stage1` to `stage4` or `config` changes, so the gate pass and the recorded runs stand.

## Checked on a recorded run

On a new synthetic run with seed 11 the command listed 19 calls and ended with exit code 0. The page code of RD-6b (`tracepage.load_calls`) accepts the file, and `test_rd9_the_page_accepts_the_file` checks it.

## Stage 2: measured, not built

`stage2 fit` ran twice at the same time on the synthetic data (seed 11, Ubuntu on Andre's laptop), once plain and once with a throwaway recorder. Both saved the same 6 fits with the same parameters.

| | Plain | Recorded |
|---|---|---|
| Whole command | 1,240 s | 1,241 s |
| The two Pareto/NBD fits | about 20 min | about 20 min |
| The four other fits | about 27 s | about 61 s |

The recorder saw 12,093 calls of named clvpipe functions, and 14 of public Stage 2 functions that take or return a table. Most of the time goes into the first Pareto/NBD fit, which recording does not slow measurably.

## For the packages that follow

- **`trace calls-stage2` is cut for the redefense** (pull request 97, 30 December 2026). No comment of the panel asks for it, and `report`, `seasonality` and `deploy` read the sealed file, which a trace never opens.
