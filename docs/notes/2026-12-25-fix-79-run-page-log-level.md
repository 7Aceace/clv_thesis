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

`progress.listening` now keeps the runs that listen in one record for the whole process (`_Open`: a lock, the open handlers and the level found before the first). Under the lock, the first run to open saves the level and lowers it; each run that ends removes its own handler, and only the last one puts the saved level back. The handler is still removed when the run raises, and it is removed by giving the logger a new list of handlers, not by `removeHandler` (below, "Change after Ayes's review"). `_Handler`, `Progress` and `app.py` do not change.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/progress.py` | `_Open` and `_OPEN`; `listening` saves and puts back the level through them, and removes its handler with a new list; its docstring, with a Basis line; the module note |
| `tests/demo/test_ui_21_run_page_counts.py` | Five new tests (one of them for both orders of ending, one from Ayes's review), `test_ui_21_the_hash_ticks_before_r1` checks the drawn row, and `_run_page` records each block the page draws during the run |
| `docs/stages/demo/DECISIONS.md` | A dated note in Section 12, with no decision row and no initials |
| `docs/stages/demo/HANDOVER.md` | Rows of `progress.py` and of the test file |
| `docs/notes/2026-12-25-fix-79-run-page-log-level.md` | This note |

`docs/stages/demo/BACKEND_FRONTEND_MAP.md` does not change: its Section 2 row on `progress.listening` still holds. No file under `src/clvpipe/core`, `src/clvpipe/stage1` to `stage4`, `config`, `src/clvpipe/__init__.py`, `environment.yml` or `conda-lock.yml` changes. No package is added, removed or re-pinned.

## Tests

Two runs at once are two browser sessions, each in its own thread. The two-run tests use two threads that open `listening`, not two AppTest sessions. The page draws `Progress.states` and `Progress.rule_states`, so the two-run tests check those. Each test sets the logger to WARNING first, so INFO lines arrive only while the level is lowered, whatever level another test left.

| Test | What it checks | Before the fix |
|---|---|---|
| `test_ui_21_a_run_keeps_its_lines_when_another_run_ends_first` | A opens, B opens in another thread, A closes; B's hash line and R1 line still count and tick | Failed: `assert {} == {'R1_unattributed': (1, 1797)}` |
| `test_ui_21_the_level_is_back_to_its_start_after_both_runs[A]` | A closes first: the level stays INFO while B runs, and is WARNING again after both | Failed: `assert [20, 30] == [20, 20]` |
| `test_ui_21_the_level_is_back_to_its_start_after_both_runs[B]` | B closes first: the same | Passed (B put back INFO, then A the start level) |
| `test_ui_21_a_run_that_fails_after_another_ended_marks_the_step_that_failed` | After A closes, B logs its hash line and R1 to R4 and raises: cleaning and R5 are failed, reading and R1 to R4 done, and the four counts kept | Failed: the reading step was failed (`At index 1 diff: 'failed' != 'done'`) |
| `test_ui_21_a_line_is_not_lost_when_another_run_ends_while_it_is_logged` | A filter on A's handler, run in B's thread while B logs a rule line, waits there until A has ended: B's line still counts. No sleep (Ayes's test, below) | Failed 40 of 40 runs on `47c1c7f`: `assert {} == {'R1_unattributed': (1, 1797)}` |
| `test_ui_21_a_succeeded_run_draws_the_counts_while_it_goes_on`, seeds 7 and 11 | Each rule row drawn done during the run, before the report is read, shows the count its own line logged; a row not yet done shows none | Passed: it covers a gap Ayes found, not the bug |
| `test_ui_21_the_hash_ticks_before_r1`, seeds 7 and 11 | Also checks the drawn "Hash usernames" row: waiting, then running, then done for good, first drawn done while R1 still runs | Passed: the same |

The page tests record each markdown block by wrapping `streamlit.markdown`, and take as live every block drawn before the page calls `progress.report_counts`, which it does only once the run is over. AppTest runs `app.py` as a fresh script, so a patch of a function of the `app` module would not reach it.

### Deliberate breaks

The two gap tests were checked against the faults Ayes named, each put into `app.py` for one run and taken out with `git checkout`:

| Break | Result |
|---|---|
| `show()` passes `counts=progress.counts if progress.failed else None` | `test_ui_21_a_succeeded_run_draws_the_counts_while_it_goes_on` failed on seeds 7 and 11 (`AssertionError: R1_unattributed`) |
| `_hash_row` draws "done" unless the state is "failed" | `test_ui_21_the_hash_ticks_before_r1` failed on seeds 7 and 11 (`assert 'done' == 'waiting'`) |

After the fix all nine pass.

## Change after Ayes's review of pull request 81, 26 December 2026

Ayes reviewed `47c1c7f` (comment of 25 December 2026) and found that a run that ends could still drop a line of the other run. `Logger.callHandlers` walks `logger.handlers` itself, with no lock, and each handler takes its own lock while it handles a record. While A's handler holds a step, B's log call waits inside it; when A then ends, `removeHandler` takes A's handler off that same list in place, the list shrinks under B's walk, and B's own handler is skipped for that line. In a two-page AppTest with a stubbed pipeline, Ayes saw B show "Hash usernames: Failed" when it had failed at R5. The race was on `main` too, but the new docstrings said a run that ends first never stops the other's lines.

`listening` now removes its handler by giving the logger a new list, `[h for h in logger.handlers if h is not handler]`, so a walk already going on keeps the old list. The new list is set under `_OPEN.lock` but not under the `logging` module's own lock; a handler that other code added to `clvpipe.stage1` at that same moment could be lost, and nothing in the viewer adds one.

Ayes's test, `test_ui_21_a_line_is_not_lost_when_another_run_ends_while_it_is_logged`, was added before the change. Its first version held A's hash line with a 0.2 s sleep while B logged, and so depended on timing: Ayes found it failed only 28 of 40 times with the `progress.py` of `47c1c7f`, so it could pass with the bug back. The second version, from Ayes's comment of 26 December 2026, replaces it and has no sleep: a filter on A's handler runs in B's thread, during B's walk of the handlers, and waits there until A has ended. Run 40 times, each time in its own pytest process, it failed 40 of 40 runs with the `progress.py` of `47c1c7f` (`assert {} == {'R1_unattributed': (1, 1797)}`) and passed 40 of 40 with the current one.

The same review corrected one sentence of this note: AppTest can run two sessions at once in two threads, so the Tests section now says that the two-run tests use two threads that open `listening`, not two AppTest sessions. It also answered the question below.

## Not in this change

- Two runs in one demo folder still share its export folder, database, report and main file. This fix keeps each page's own log lines flowing; it does not make two builds at once in one folder safe.
- One run's hold also pauses the other run's pipeline: `logging.Handler.handle` takes the handler's lock before `_Handler.emit` checks the thread, so B's log call waits out A's hold (Ayes measured 1.8 s for a 2 s hold). It is on `main` too and gives no wrong state; it is issue 82.
- `docs/process/WORKFLOW.md`, named by CONTRIBUTING Section 8, still does not exist; the branch name follows the earlier `fix/<issue>-...` branches.

## Questions for review

1. Is a dated note in DECISIONS Section 12, with no row and no initials, the right record for a fix that brings the code back to Closed decisions? Answered by Ayes on pull request 81: yes, since no decision text changes.
