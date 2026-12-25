# 2026-12-25 Issue 79: a second run's page keeps its lines when the first run ends

Stage: demo (shows Stage 1)   Driver: Ecie   Reviewer: Ayes   Branch: `fix/79-run-page-log-level`   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

Status: **built**, on `main` at `f1be210`. It fixes issue 79, raised by Andre and Ayes in the review of pull request 78 (RD-6a part 1). No decision changes: the code is brought back to UI-14, UI-17 (2) and UI-21 (2) as they read (`docs/stages/demo/DECISIONS.md`, note of 25 December 2026 in Section 12).

## What was wrong

The viewer never calls `core.logs.setup`, so `progress.listening` lowers the level of the `clvpipe.stage1` logger to INFO for a run and puts the old level back when the run ends. Every browser session of the viewer shares that logger and its level. With two runs at once, A opened first and saved the start level, and B opened while A ran and saved INFO. When A ended while B still ran, A put the start level back, and from then on B's INFO lines never reached B's handler:

- B's rule rows stopped showing "removed X of Y", against UI-21 (2), "A failed run keeps the counts it logged";
- B's steps stopped ticking, against UI-14, which marks a step done when the pipeline logs that it ended;
- when B then failed, "Failed" was marked under the step the page showed running when its lines stopped, not the step that failed, against UI-17 (2). In Ayes's repro on `9616f0f` B failed at R5 and its page showed "Hash usernames: Failed" with R1 to R5 waiting.

When B ended, it put back the INFO it saved, so the logger stayed at INFO after both runs. A run that succeeds still ended with the right figures, because the report replaces the live counts, and a single run on one tab was never affected.

## What changed

`progress.listening` now keeps the runs that listen in one record for the whole process (`_Open`: a lock, the open handlers and the level found before the first). Under the lock, the first run to open saves the level and lowers it; each run that ends removes its own handler, and only the last one puts the saved level back. The handler is still removed when the run raises. `_Handler`, `Progress` and `app.py` do not change.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/progress.py` | `_Open` and `_OPEN`; `listening` saves and puts back the level through them; its docstring, with a Basis line; the module note |
| `tests/demo/test_ui_21_run_page_counts.py` | Four new tests (one of them for both orders of ending), `test_ui_21_the_hash_ticks_before_r1` checks the drawn row, and `_run_page` records each block the page draws during the run |
| `docs/stages/demo/DECISIONS.md` | A dated note in Section 12, with no decision row and no initials |
| `docs/stages/demo/HANDOVER.md` | Rows of `progress.py` and of the test file |
| `docs/notes/2026-12-25-fix-79-run-page-log-level.md` | This note |

`docs/stages/demo/BACKEND_FRONTEND_MAP.md` does not change: its Section 2 row on `progress.listening` still holds. No file under `src/clvpipe/core`, `src/clvpipe/stage1` to `stage4`, `config`, `src/clvpipe/__init__.py`, `environment.yml` or `conda-lock.yml` changes. No package is added, removed or re-pinned.

## Tests

Two runs at once are two threads that each open `listening`, as two browser sessions are; AppTest cannot run two sessions at once. The page draws `Progress.states` and `Progress.rule_states`, so the two-run tests check those. Each test sets the logger to WARNING first, so INFO lines arrive only while the level is lowered, whatever level another test left.

| Test | What it checks | Before the fix |
|---|---|---|
| `test_ui_21_a_run_keeps_its_lines_when_another_run_ends_first` | A opens, B opens in another thread, A closes; B's hash line and R1 line still count and tick | Failed: `assert {} == {'R1_unattributed': (1, 1797)}` |
| `test_ui_21_the_level_is_back_to_its_start_after_both_runs[A]` | A closes first: the level stays INFO while B runs, and is WARNING again after both | Failed: `assert [20, 30] == [20, 20]` |
| `test_ui_21_the_level_is_back_to_its_start_after_both_runs[B]` | B closes first: the same | Passed (B put back INFO, then A the start level) |
| `test_ui_21_a_run_that_fails_after_another_ended_marks_the_step_that_failed` | After A closes, B logs its hash line and R1 to R4 and raises: cleaning and R5 are failed, reading and R1 to R4 done, and the four counts kept | Failed: the reading step was failed (`At index 1 diff: 'failed' != 'done'`) |
| `test_ui_21_a_succeeded_run_draws_the_counts_while_it_goes_on`, seeds 7 and 11 | Each rule row drawn done during the run, before the report is read, shows the count its own line logged; a row not yet done shows none | Passed: it covers a gap Ayes found, not the bug |
| `test_ui_21_the_hash_ticks_before_r1`, seeds 7 and 11 | Also checks the drawn "Hash usernames" row: waiting, then running, then done for good, first drawn done while R1 still runs | Passed: the same |

The page tests record each markdown block by wrapping `streamlit.markdown`, and take as live every block drawn before the page calls `progress.report_counts`, which it does only once the run is over. AppTest runs `app.py` as a fresh script, so a patch of a function of the `app` module would not reach it.

### Deliberate breaks

The two gap tests were checked against the faults Ayes named, each put into `app.py` for one run and taken out with `git checkout`:

| Break | Result |
|---|---|
| `show()` passes `counts=progress.counts if progress.failed else None` | `test_ui_21_a_succeeded_run_draws_the_counts_while_it_goes_on` failed on seeds 7 and 11 (`AssertionError: R1_unattributed`) |
| `_hash_row` draws "done" unless the state is "failed" | `test_ui_21_the_hash_ticks_before_r1` failed on seeds 7 and 11 (`assert 'done' == 'waiting'`) |

After the fix all eight pass.

## Not in this change

- Two runs in one demo folder still share its export folder, database, report and main file. This fix keeps each page's own log lines flowing; it does not make two builds at once in one folder safe.
- `docs/process/WORKFLOW.md`, named by CONTRIBUTING Section 8, still does not exist; the branch name follows the earlier `fix/<issue>-...` branches.

## Questions for review

1. Is a dated note in DECISIONS Section 12, with no row and no initials, the right record for a fix that brings the code back to Closed decisions?
