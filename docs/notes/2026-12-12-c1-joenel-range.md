# 2026-12-12 C1: the declared range of Joenel

Raised by: Ayes
Reviewer: Andre, Ecie
Branch: `feature/c1-joenel-range`
PR: #60
Tag: none

## What changed

`joenel` gets its declared range, 2023-11-01 to 2026-10-31 (SD-123), so its config loads and the custodian can run it. The range gives 36 complete months, the long tier, and the same selection and reporting holdouts as `ato`. No code under `src/` changes, and no seller data is in this pull request.

## Files

- `config/datasets/joenel.yaml`: the declared range; the comment on the empty range is removed.
- `tests/stage1/test_s1_3_intake_rules.py`: `test_repo_joenel_config_refuses_until_declared_range_is_set` is replaced by `test_repo_joenel_config_holds_the_declared_range` and `test_repo_local_config_refuses_an_empty_declared_range`. The three members agree to the replacement (Section 23.2).
- `docs/stages/stage1/DECISIONS.md`: Section 23 (SD-123), and the status of SD-58.

## Before the first run of Joenel (custodian)

- The files in `local/joenel/raw/` cover every day from 2023-11-01 to 2026-10-31. Stage 1 cannot see a missing export file, because the coverage is the declared range.
- No two files cover the same days, since overlapping exports can count an order twice.
- Files that start on or after 2026-11-01 are outside the folder. If a file runs past 2026-10-31, R5 removes its orders of November 2026 and later, and the cleaning ledger counts their lines.
- `stage1 intake` runs first. If it refuses on a status label, the label goes into the status map by a group decision, as SD-120 did for `ato`.

## Order of merging

Section 23 stands at the end of the Stage 1 `DECISIONS.md`, as do the sections of pull requests 54, 58 and 59. The branch that merges later takes main and keeps every section, in number order. The config merges before the backend lock, because the recorded runs use the lock tag.

## Follow-ups

- SD-116 (pull request 37) says only `ato` is shown to the panel and gives the empty range of `joenel` as the reason. The reason no longer holds. SD-123 does not change what the panel sees: showing `joenel` needs its own decision.
