# 2026-12-11 Stage 1 and core follow-ups from the review of pull request 50

Raised by: Ecie (review of pull request 50, issues 2, 3 and 5 of "Issues found elsewhere")
Driver: Ayes
Reviewer: Andre (owner of S1.6 and S2.4b), Ecie
Branch: `fix/stage1-core-review-followups`
PR: #54
Tag: none

These fixes change files in `core` and `stage1`, which `gate.relevant_files` covers. A merge therefore ends the current gate pass: `stage2 gate` must run again on CDNOW, on the merged commit, before any Stage 2 run. Issue 2 also needs SD-121 initialled (CONTRIBUTING rule 1). Issues 1, 4 and 6 of the same review are on `fix/stage2-review-followups`, which keeps the gate pass.

## Issue 2: the RFM-T cross-check refuses large amounts

Checked against the code: valid. Ecie marked this one as not checked. `features.rfm_t` compared the independent and PyMC-Marketing values with an absolute 1e-9, also for `v1_amt` and `m_x_amt`, which are amounts in currency units. A float carries a rounding of about 2.2e-16 times its size, so a correct customer can fail from about 4.5 million currency units. Tests on `main`: a customer with five purchases totalling about 12.6 million PHP fails, and so do 16 of 100 random customers near 10 million PHP; none fails below 1 million.

Fix (SD-121, closed 12 December 2026): for the amounts `m_x_amt` and `v1_amt` the tolerance is `1e-9 * max(1, abs(library value))`, absolute up to 1 and relative above it. `x`, `t_x` and `t_cal` keep the absolute 1e-9. T1.18 says "agree to 1e-9" without saying how, so this is a reading of T1.18 that the group must accept before the merge.

## Issue 3: a written-once row can outlive its run's failure

Checked against the code: valid. Ecie marked this one as not checked. `selection._write_freeze` commits the freeze row in its own transaction, and `registry.run_context` marks the run `succeeded` in a later one. If that later update fails, for example because another process holds the database lock, or the process stops between the two commits, the freeze row stays (it cannot be changed or deleted) while its run says `failed` or `running`. `reporting._read_freeze` and S2.5 then refuse the dataset for good. The short tier's `freeze_choice`, written by the reporting run, has the same gap.

Fix:
- `registry.mark_succeeded(conn, run_id)` marks a running run `succeeded` inside the caller's transaction.
- `run_context` leaves a run that is already `succeeded` as it is, also when the step raises afterwards, because the rows it describes are committed.
- `selection._write_freeze` and the reporting run call it in the transaction that writes the freeze row and the choice.

## Issue 5: the Stage 1 report ignores `--config-dir`

Checked against the code: valid. The runner loads the status map from `config_dir`, but `report.write_report` checks the `status_counts` labels against `load_status_map(cfg.status_map)`, the default folder. With another configuration folder, the report can check the labels against the wrong map, or refuse after the splits were written. `write_report`, `build_report` and the extras check now take `config_dir`, and the runner passes its own.

## Tests

| Test | Shows |
|---|---|
| `test_t1_18_large_amounts_pass_the_cross_check` | Issue 2: the 12.6 million PHP customer passes |
| `test_t1_18_real_disagreements_still_fail` (2 cases) | Issue 2: 2e-9 on a small amount and 1.4e-9 relative on 7 million still fail |
| `test_t1_18_counts_and_weeks_keep_the_absolute_tolerance` (3 cases) | Issue 2: 1.5e-9 on `x`, `t_x` or `t_cal` above 1 still fails |
| `test_t1_18_a_window_near_300_weeks_keeps_the_absolute_tolerance` | Issue 2: 2e-9 on a `t_cal` of 300 weeks still fails |
| `test_s1_1_a_run_marked_succeeded_with_its_rows_keeps_that_status` | Issue 3: `run_context` makes no final update after the committed success |
| `test_s1_1_a_step_that_raises_after_its_committed_success_stays_succeeded` | Issue 3 |
| `test_s1_1_an_uncommitted_success_rolls_back_with_its_rows` | Issue 3: a success inside a transaction that rolls back is not kept |
| `test_s1_1_only_a_running_run_can_be_marked_succeeded` | Issue 3 |
| `test_t11_written_once_rows_commit_with_their_run_success` (long, short) | Issue 3: with the final update failing, the freeze and the choice name succeeded runs |
| `test_t1_26_status_counts_use_the_status_map_of_the_run_config` | Issue 5: the report reads the map from `config_dir` |
| `test_s1_9b_report_reads_the_status_map_of_the_run_config` | Issue 5: the runner passes its `config_dir` |

The tests of issues 2, 3 and 5 that run on `main` fail there and pass with the fix; the four `registry` tests need the new function.

## Review of pull request 54 (12 December 2026)

Ecie approves the three fixes at `66d2585` with three conditions. Each was checked against the code before the change.

| Condition | Checked | Change |
|---|---|---|
| 1. `mark_succeeded` can hide a failure when a step calls it too early | Valid. `run_context` keeps `succeeded` whatever the step raises afterwards. Both callers already make it their last write | The docstring says to call it only as the last write of the step, and why |
| 2. Documents | Valid. Neither `HANDOVER.md` named the new function, the `config_dir` keyword or the changed behaviour of `stage2 freeze` and `stage2 report` | Stage 1 `HANDOVER.md` (`registry.py` and `report.py` rows), Stage 1 `DECISIONS.md` Section 20.3, Stage 2 `HANDOVER.md` (`selection.py` row, which also covers `reporting.py`; tests; deviations) and Stage 2 `DECISIONS.md` (section S2.3b). `CORE_INTERFACE.md` lists every `core.registry` function, so it gains the new one |
| 3. The replaced `_mark` in `test_s1_1_a_run_marked_succeeded_with_its_rows_keeps_that_status` | Valid in part. The test passes on this branch without the replacement, as the review says. The replacement still mattered: with the check in `run_context` removed, the test failed with it and passed without it, but only through the error it raised | The test records the calls of `_mark` and asserts that there are none. With the check removed, that assertion fails |

`CROSSCHECK_TOLERANCE` now cites SD-121 without its status, because `DECISIONS.md` holds the status. The docstring then needs no change after the initials, which would end a gate pass once more.

Ecie accepts SD-121 and asks for the initials in `DECISIONS.md` Section 20.2 once the three conditions are fixed (pull request 54, 12 December 2026). They are entered with these changes, and Ayes initials it on the same day. Andre still initials it before the merge. The SD-121 row now says that the cross-check fails when the values differ by more than the tolerance; the words "fails when" were missing, and the rule is the same.

Andre finds no blocker in the `core` changes and asks for a narrower SD-121 (pull request 54, 12 December 2026). Valid: the formula ran over every compared column, so a `t_cal` of 100 weeks accepted a gap of 1e-7, while the decision said that counts and weeks keep the absolute 1e-9. The relative reading now covers `m_x_amt` and `v1_amt` only. The three cases of `test_t1_18_counts_and_weeks_keep_the_absolute_tolerance` fail on the earlier formula and pass now.

One corner stays refused: a first purchase near zero with repeats in the millions (`DECISIONS.md` Section 20.2, known limit).

The initials of Ayes and Ecie came before this change. Ayes approves the narrower text. Ecie agrees with Andre's scope in the re-review of `121b0fb`, proposes the wording that SD-121 now has, and confirms that the initials cover it. Andre agreed to the narrower text in the group call and group chat of 12 December 2026, and Ayes entered his row, so SD-121 is closed.

The same re-review asks for a test near 300 weeks, for an error message that names the reading of the column (`absolute` or `relative above 1`), and for a comment in `stage2/reporting.py` that covers both tiers. All three are done. Another branch, `claude/ecstatic-einstein-3iyuy5`, also uses SD-121; this pull request keeps the number, and that branch takes the next free one before it merges.

## Questions for the group

1. Initial SD-121, or keep the absolute 1e-9 and accept that a customer above a few million currency units stops Stage 1.
2. Merge before the backend lock (SC-1 holds the date) and run the gate again on CDNOW, or leave these fixes until after the defense.
