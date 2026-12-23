# 2026-12-23 RD-1: the trace core and `trace r1`

Stage: redefense (shows Stage 1)   Driver: Ayes   Reviewer: Andre   Branch: `feature/rd-1-trace-core`   Tag: none

Status: **built; the two findings and the follow-up of Andre's review of pull request 72 are fixed.** Built on 22 December 2026, brought up to date with `main` at `ddc32e7` on 23 December. Plan: `docs/redefense/RD-1_PLAN.md`.

## What changed, in plain words

The panel asked to see how the data moves through each step. `python -m clvpipe trace r1 --dataset <id>` shows it for cleaning rule R1: the rows before, the rows removed and the rows after. It prints them in the terminal and writes the same tables to `r1.xlsx` for the panel and `r1.json` for the viewer.

The command does not hold a second version of R1. It loads the export with the pipeline's own loader, applies the functions of `stage1.clean`, and compares the counts with what the recorded run wrote in `cleaning_ledger`. If the configuration, an export file, the key or a count is not the one of the run, it stops with an error and writes nothing.

R1 is the first step. RD-2 to RD-5 and RD-9 add the others on the same base: one function and one line in `STEPS` for each.

## Files

| File | Created or changed | Job |
|---|---|---|
| `src/clvpipe/trace/model.py` | Created | The trace file: its fields, its version and its checks |
| `src/clvpipe/trace/source.py` | Created | Proves that the run can be shown, then loads its frame |
| `src/clvpipe/trace/cleaning.py` | Created | Replays R1 to R4 and builds the trace of R1 |
| `src/clvpipe/trace/checks.py` | Created | The two checks that stop with exit code 4 |
| `src/clvpipe/trace/policy.py` | Created | What each dataset may show |
| `src/clvpipe/trace/writers.py` | Created | The terminal text, the JSON file and the Excel file |
| `src/clvpipe/trace/commands.py` | Created | The `STEPS` table and the command |
| `src/clvpipe/trace/__init__.py` | Created | Names the package |
| `src/clvpipe/__main__.py` | Changed | Joins the trace commands |
| `pyproject.toml` | Changed | `clvpipe.trace` in the sealed-file contract, and two new import contracts |
| `tests/trace/` | Created | 127 tests |
| `docs/redefense/RD-1_PLAN.md` | Created | The order of the command, what may be shown, the tests |
| `docs/redefense/PLAN.md` | Changed | The state of the pull requests on 23 December |
| `docs/full_defense/` | Created | The proposed plan for Stage 3 and Stage 4, with its merge map |

## Decisions and constraints

- SC-1 fourth amendment (D1), SD-126 (D2) and SD-127 (D3) hold three sets of initials, so the trace may merge.
- SD-126: rows of synthetic data are shown in full, public rows up to the reporting cutoff until the freeze, and `orii_bench` as counts only. A customer key is cut to 12 characters.
- For `ato` and `joenel` RD-1 shows counts only. SD-127 allows more; RD-2 adds its list of columns.
- No file under `core`, `stage1`, `stage2` or `config` changes, so the gate pass and the recorded runs stand.
- `pyproject.toml` met pull request 36 on the same lines. Both sides are kept.

## Changes after Andre's review of pull request 72, 23 December 2026

| Finding | Fix |
|---|---|
| A failed write could leave a new `r1.xlsx` beside an old `r1.json`, or an empty folder | Both files change or neither does. A folder that the command made is removed |
| The files kept an email address or a mobile number that the terminal masks | The files are refused with exit code 4, and the message names the table and column, not the value |
| A numeric cell that the terminal masks was still written (follow-up of the second review) | Numbers are searched as the terminal prints them |

The search differs from the suggestion in two points. It reads the values, not the serialized JSON, because JSON doubles the backslashes of a Windows path and the pattern then misses it. It skips the customer key prefixes and the run IDs, because about 1 prefix in 21,700 looks like a mobile number, which would refuse about 1 valid trace in 5 with 5,000 customers.

## Tests

| Check | Result |
|---|---|
| `ruff format --check .`, `ruff check .` | Pass |
| `lint-imports` | 6 contracts kept, 0 broken |
| `pytest`, the marker of CI, slow tests included | 1,367 passed, 127 of them in `tests/trace` |
| Twelve checks, then eleven parts of the two fixes, switched off one at a time, in a copy | `tests/trace` fails each time; the unchanged copy passes |
| `git diff --stat backend-lock-4` on the closed paths (SC-1 fourth amendment) | Prints nothing |
| `trace r1` by Ayes on their own laptop, synthetic data, seed 11 | 1,797 before, 1 removed, 1,796 after, `match`; a changed export gives exit code 4 |

`RD-1_PLAN.md`, Section 7, gives the detail.

## Not in this change

- The other steps (RD-2 to RD-5, RD-9) and the "Data trace" page (RD-6a).
- A run on `ato` or `joenel`. The custodian tries it by hand, with the recorded runs.
