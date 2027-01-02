# 2026-12-29 RD-6b follow-up: the path row keeps links and counts, and lists only the steps that apply

Stage: demo (shows Stage 1)   Driver: Ecie   Reviewer: Ayes and Andre   Branch: `feature/rd-6b-speed-fix`   PR: 98   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

Status: **built**, from `main` at `11c7994` (pull request 96 in), with `main` at `0470514` (pull request 97, RD-9) merged in as `f95d3df`. It closes issues 93 and 94, both follow-ups of pull request 91 (RD-6b), before RD-6c adds the Stage 2 steps to the same row.

## What changed, in plain words

1. **The path row keeps links and counts, not files (issue 93).** The path row of the Data trace page needs, of each trace file, its step, the steps it names before and after it, and its counts. It now keeps only those (`LinksAndCounts`), in memory, never on disk and never the tables. A file is read again only when it changed: the memory of each file is kept under its path, modified time, size, inode, inode change time, run ID, dataset and role, and any difference reads the file again through `load_trace`, so every refusal of `load_trace` still holds. A refusal is kept the same way and shown again, except one where the file could not be read, which is tried again on the next draw.
2. **One click draws the page once (issue 93).** The file buttons of the index, the "Previous" and "Next" buttons of each table and the buttons to the step before and after now set what they open in `on_click`, before the page is drawn again, in place of `st.rerun()` after the page was drawn. The file opened is read as before, once, and the calls section takes that file from the draw in place of reading it a second time.
3. **The row lists only the Stage 1 steps that apply to the dataset (issue 94).** `trace/policy.py` has one test, `step_applies`, of whether the trace can show a step for a dataset at all: `export` applies to synthetic data only, `journey` not to a dataset that gives counts only, and `r5` only to a dataset with rule R5 (`cfg.r5`). `commands.applicable_stage1_steps` keeps the steps of `STAGE1_STEPS` for which it holds, in their order, and `trace_path` takes its steps from there. The refusals of `trace export`, `trace r5` and `trace journey` use the same test, with their messages unchanged. The viewer gets the policy from `policy.decide` on the dataset's main file opened read-only (`dataset_policy`), as `newest_run_id` opens it and as `trace/source.py` calls it, never from the role alone, since for a public dataset the answer depends on its freeze row and reporting split. So a public run lists no `export`, and no `journey` while it has neither a freeze row nor a reporting split; a seller run lists neither; orii_bench lists no `r5`. `STAGE1_STEPS` stays as it is.
4. **The run page is unchanged.** Point 2 of the re-review of pull request 86, drawing a trace on the run page only while its expander is open, was tried again and dropped, since six UI-21 tests failed with it (below).

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/tracepage.py` | New: `LinksAndCounts`, `links_and_counts`, `dataset_policy`, the private `_FileStamp`, `_PATH_MEMORY`, `_open_file` and `_turn_page`; `render_trace` returns the trace drawn; `trace_path` reads through `links_and_counts` and takes its steps from `commands.applicable_stage1_steps`; the index, page and neighbour buttons use `on_click`; `_calls_section` takes the file opened |
| `src/clvpipe/trace/policy.py` | New: `step_applies` |
| `src/clvpipe/trace/commands.py` | New: `applicable_stage1_steps`, and one import line for it |
| `src/clvpipe/trace/cleaning.py` | The refusals of `export` and `r5` call `policy.step_applies`; their messages are unchanged |
| `src/clvpipe/trace/features.py` | The refusal of `journey` calls `policy.step_applies`; its message is unchanged |
| `tests/demo/test_rd6b_path_memory.py` | New, issue 93; with the file gone after the draw (Andre's review of pull request 98, point 4) |
| `tests/trace/test_rd6b_steps_that_apply.py` | New, issue 94, the trace side |
| `tests/demo/test_rd6b_path_steps.py` | New, issue 94, the viewer side, with Ayes's two tests |
| `docs/stages/demo/HANDOVER.md` | Rows of `tracepage.py` and the three new test files |
| `docs/stages/demo/BACKEND_FRONTEND_MAP.md` | Update line, Data trace rows |
| `docs/notes/2026-12-29-rd-6b-speed-fix.md` | This note |

No file under `src/clvpipe/core`, `stage1` to `stage4` or `config` changes, and no package is added. `_command`, `COMMANDS`, the module docstring and the import line of `trace/commands.py` and the `functions` lists of `cleaning.py` and `features.py`, which Andre's pull request 97 changes, are left as they are.

## Choices made within the issues

| Point | Choice | Why |
|---|---|---|
| What marks a changed file | Path, modified time in nanoseconds, size, inode, inode change time, run ID, dataset and role | Stricter than issue 93 asks, which names path, time, size and run ID. A file replaced by one of the same size and time has a new inode. A rewrite in place of the same size within one tick of the clock may not be seen. The trace writer moves a new file into place, so it does not do that (Ecie, 29 December; Ayes, review of pull request 98) |
| What is kept | The step, its two links and its counts; a refusal as its reason | The path row shows nothing else. A refusal because the file could not be read is not kept, so a file whose mode is fixed is read on the next draw |
| Where | In memory, in the process | Issue 93: never on disk. A new run has new paths, so it never meets the memory of an older one |
| Which steps apply | `step_applies` in `trace/policy.py`, called by the three refusals and by `applicable_stage1_steps` | The rule stands once, so the row and the refusals cannot drift apart (Rule 3 of the brief) |
| `r5` | Applies only when `cfg.r5` | Agreed in issue 94 (Ecie, 29 December, 05:09) |
| No main file | Every Stage 1 step is listed | There is no policy to go by; the page shows no run then anyway |

## Timing (issue 93)

One click on a file of the index was timed on a made-up trace, not a real one: the 15 Stage 1 trace files of a seed-7 synthetic run, with the rows of each table repeated until the files held 105.0 MB in all, about the size Ayes measured on the real traces of Online Retail II. The page was drawn once through `streamlit.testing.v1.AppTest`, then the buttons of `r2`, `r3` and `r4` were pressed in turn, on the code of `main` at `11c7994` and on this branch at `c8fbbb9`, in one process each, on the Linux file system of WSL.

| Code | One click (median of three) | Each click | Files read by one click | First draw |
|---|---|---|---|---|
| `main`, `11c7994` | 17.51 s | 17.26, 17.51, 17.73 s | 31: each of the 15 files twice, the file opened once more | 10.08 s, 16 reads |
| This branch, `c8fbbb9` | 1.04 s | 1.04, 1.04, 0.91 s | 1: the file opened | 10.01 s, 16 reads |

For Ayes, the lines the script printed:

```text
== before: main at 11c7994
first draw of the page: 10.08 s, 16 loads
click trace_file_r2: 17.26 s, 31 loads
click trace_file_r3: 17.51 s, 31 loads
click trace_file_r4: 17.73 s, 31 loads
median of the three clicks: 17.51 s
== after: branch at c8fbbb9
first draw of the page: 10.01 s, 16 loads
click trace_file_r2: 1.04 s, 1 loads {'r2.json': 1}
click trace_file_r3: 1.04 s, 1 loads {'r3.json': 1}
click trace_file_r4: 0.91 s, 1 loads {'r4.json': 1}
median of the three clicks: 1.04 s
```

The first draw stays at about 10 s on this trace, since each file is read once to fill the memory; open the page once before presenting. These are times on one laptop and a made-up trace. The real traces of Online Retail II were not used here, and their time is still to be measured before the page is shown on them.

## Point 2 of the re-review of pull request 86: tried again and dropped

Ecie asked to try it once more, uncommitted, and to drop it if any UI-21 test failed. `step_openings` kept the expander that `st.expander` returns, with its key and `on_change="rerun"` as before, and drew the trace inside it only when `expander.open` was true. Two new tests, a closed step draws no trace and an open step draws only its own, failed on the code before and passed with it. Six UI-21 tests failed with it, which pass without it:

- `test_ui_21_run_page_counts.py`: `test_ui_21_counts_equal_the_cleaning_ledger` for seeds 7 and 11, `test_ui_21_a_whole_r4_order_shows_the_ledger_count_and_the_report_line` and `test_ui_21_a_rerun_of_the_page_shows_the_same_r4_line`, each with `R1_unattributed` found twice (`assert 2 == 1`). These are the four of commit `63006ce`, with the same cause: after a build, `AppTest` keeps a live rule row inside the empty `export` expander.
- `test_ui_21_run_page_traces.py`: `test_ui_21_each_row_opens_its_own_traces` and `test_ui_21_a_seller_run_shows_counts_only`, which read the traces inside expanders that are closed, and so now empty.

The code and the two new tests are not in this change. The point stays with its own follow-up, which first checks the page in a browser, as the RD-6b note says. The new tests are kept outside the repository, for that follow-up.

## Tests and checks

- The issue 93 tests were written first and failed on `main` (12 failed, 2 passed: the guards that a file that could not be read is read again and that a new run reads its own files), then passed with the code.
- The issue 94 tests were written first and failed on the first commit: 71 trace tests, each on the missing `step_applies` or `applicable_stage1_steps`, and 4 viewer tests (a public run listed `export`, a seller run `export` and `journey`, and a public run `journey` with and without a reporting split); Ayes's two tests and the guard that a synthetic run with no export file still reads "not run yet" passed, since they check what `main` already did. They pass with the code.
- A trial merge of this branch at `c8fbbb9` with Andre's pull request 97 at `fd8a6e3`, in a worktree outside the repository, merges with no conflict: `trace/commands.py` takes both import lines and Andre's `_command`, `COMMANDS` and docstring, and the `r5` refusal of `cleaning.py` keeps `step_applies` and its message, since pull request 97 does not change `cleaning.py` or `features.py` at that commit. On the merge, `ruff format --check .`, `ruff check .` and `lint-imports` pass, and `test_rd9_calls.py` with `test_rd6b_steps_that_apply.py` gives 91 passed. Nothing of the merge was committed or pushed.
- Andre's `2aa9da6` on pull request 97 then adds names to the `functions` lists of `read` and `r5` in `cleaning.py` and of `split` in `features.py`. A second trial merge, of this branch at `8543ccb` with pull request 97 at `2aa9da6`, has no conflict either: the `r5` refusal keeps `step_applies` and its message, and the `functions` list of `r5` takes Andre's `months.observed_dates`. On the merge, `ruff format --check .`, `ruff check .` and `lint-imports` pass, and `pytest -q -m "not local_data" tests/trace tests/demo` gives 1024 passed and 1 failed: `test_rd9_every_call_stands_under_a_step`, new in `2aa9da6`, with `DirtyTreeError`, since the worktree's `.git` file names a Windows path that Git in WSL cannot follow, so the run finds no checkout. In a clone inside WSL, with the merge committed in that clone only, `test_rd9_calls.py` gives 24 passed, that test included. Nothing of this merge was committed to the repository or pushed.
- The tests of Andre's point 4 were written first and failed on `b28f6e2`: `test_rd6b_a_file_gone_after_the_draw_shows_no_trace_file`, for an index button and for a neighbour button, each showing the tables of another step in place of "No trace file of this run" (2 failed). The guard `test_rd6b_a_name_not_chosen_for_this_run_opens_the_first_file` passed, since it checks what `main` already did. With the code, ruff and `lint-imports` pass, and `test_rd6b_path_memory.py`, `test_rd6b_path_steps.py`, `test_rd6b_path_view.py`, `test_ui_19_data_trace.py` and the two UI-21 run page files give 140 passed.
- The full run of `ruff format --check .`, `ruff check .`, `lint-imports` and `pytest -q -m "not local_data"`, and the `git diff --stat backend-lock-4` check of the closed paths, are in the pull request description.

## Ayes's review of pull request 98 (30 December 2026)

Ayes checked at `78537da` and approves with no code change, asking for one docs-only commit before the merge.

- **Checks.** `ruff format --check`, `ruff check` and `lint-imports` (7 kept) pass, and the `backend-lock-4` diff of the closed paths is empty. The RD-6b path view, UI-19 and the two UI-21 run page test files give 208 passed, and CI is green. The branch merges with pull request 97 at `2aa9da6` with no conflict. In the running viewer on synthetic data, the first "Next" in "Trace of r2" after a build keeps the trace open and turns the page, and the Data trace page draws the path row and opens a file.
- **Docs fixed in that commit.** HANDOVER: with a calls file, one click reads two files, the file opened and the calls file; `trace_path` reads the file of each Stage 1 step that applies to the dataset; the main path from export to rfmt is that of a synthetic run. This note: a rewrite in place of the same size within one tick of the clock may not be seen (after a same-size rewrite right after a read, the old result was kept 446 of 500 times), and the header names pull request 98.
- **Noted, no change.** If a file is deleted after the page is drawn, its index button now opens the first file; on `main` the open trace stayed. On a dataset with no split, the row still lists `splits`, `sealed`, `peak`, `rfmt` and `journey`, which the trace refuses; it is the same on `main`, outside what was agreed for issue 94, and no dataset the viewer offers is in that case.
- **Answers to the questions of the pull request.**
  1. The stricter memory is fine, since the extra fields only make a file be read again more often.
  2. With no main file, `trace_path` keeps listing every Stage 1 step, since the page returns before the row is drawn.
  3. Ayes times one real trace of Online Retail II on Saturday 2 January 2027, when Online Retail II is run, and adds the runbook line then. The Data trace page stays closed on that dataset until then.
  4. Ecie takes point 2 of the re-review of pull request 86 after RD-6c. If it does not fit before Monday 4 January 2027, 18:00, it waits until after the redefense.

## Merge of `main` after pull request 97 (30 December 2026)

Andre's pull request 97 (RD-9) merged into `main` as `0470514`, and `main` was merged into this branch as `f95d3df`, with no rebase. The tree of `0470514` is that of `2aa9da6`, so the merge is the second trial merge above. There is no conflict: the `export`, `r5` and `journey` refusals keep `step_applies`, and `trace/commands.py` takes both import lines. The branch differs from `main` only by its own 11 files, and CI passes on `f95d3df`.

## Andre's review of pull request 98 (30 December 2026)

Andre reviewed at `a878a77`, reading the code and docs against `main`, and found nothing that blocks the merge. Andre asks for points 1 to 4 in this pull request; the rest can be follow-ups.

1. **HANDOVER, Online Retail II.** `8543ccb` dropped the warning not to open the Data trace page on Online Retail II, together with the gap of issue 93 that it ended. The first draw still reads every file, so the warning is back, with the condition of Ayes's review: not until Ayes has timed one real trace there on Saturday 2 January 2027.
2. **HANDOVER, issue 92.** The row now says that pull request 97 closes the gap: the `splits` trace lists `splits.build_splits`.
3. **BACKEND_FRONTEND_MAP, RD-9.** The path view row said that the calls fill in when RD-9 merges, and the row of `trace calls-stage1` that it is not on `main` yet. Both now name pull request 97.
4. **A trace file deleted after the page is drawn.** Its button opened the first file with no message, so a user could read the trace of another step. Fixed in this pull request, test first: `_open_file` also keeps the run the file was chosen for (`OPEN_RUN_KEY`), and the page opens the first file only when no file was chosen for this run. A chosen file that is gone stays chosen, so `load_trace` refuses it with "No trace file of this run", as for any missing file. A name kept from another run, as after switching to a dataset with no such step, still opens the first file.
5. **A locked main file.** `dataset_policy` lets the `sqlite3` error through, which is not a `TraceFileRefused`, so the whole Data trace page is lost and not only the path row. A follow-up (below).
6. **The `_FileStamp` docstring.** It says that a file written again or given other permissions gets another stamp. On Windows `st_ctime_ns` is the creation time, so a permission change is not seen, and a rewrite of the same size within one tick of the clock can be missed. Fixed in this pull request with point 4, since point 4 changes the code in any case (Ecie, 30 December 2026): the docstring now says that a rewrite of the same size within one tick of the clock may keep the same stamp, and that on Windows a change of permissions is not seen.
7. **A dataset with no split**, there before this pull request: a follow-up (below).
8. **The Pipeline run page**, there before this pull request: a follow-up (below).

## Not in this change

- Point 2 of the re-review of pull request 86 (above). Andre's review of pull request 98, point 8, adds that the Pipeline run page still draws every trace file on each click, even in closed expanders, since the new memory covers only the path row of the Data trace page; so the run page stays slow on Online Retail II. Ecie takes it after RD-6c, as Ayes answered.
- A dataset with no split: `step_applies` does not cover it, so its path row lists `splits`, `sealed`, `peak` and `rfmt` as "not run yet", although the trace refuses them. It was so before this pull request, and no dataset the viewer offers is in that case (Ayes's and Andre's reviews of pull request 98, point 7). A follow-up, with its own issue.
- A locked main file: the `sqlite3` error of `dataset_policy` loses the whole Data trace page, not only the path row; the fix is to catch database errors around `dataset_policy` and refuse the row alone (Andre's review of pull request 98, point 5). A follow-up.
- The Stage 2 steps of the row (RD-6c).
- `PLAN.md` and `RUNBOOK.md`, which Ayes keeps; the runbook line that the Data trace page may be opened on Online Retail II once this merges is Ayes's to add, on Saturday 2 January 2027 (above).
- The first draw of the page still reads every file once; open the page once before presenting, as Ayes wrote in the review of pull request 91.