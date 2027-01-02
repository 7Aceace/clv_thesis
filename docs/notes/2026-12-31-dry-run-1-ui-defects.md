# 2026-12-31 First dry run: fixes of the viewer and trace defects

Stage: demo (shows Stage 1)   Driver: Ayes   Reviewer: Ecie and Andre   Branch: `fix/dry-run-1-ui-defects`   PR: 104   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

Status: **built**, from `main` at `638a3bc`. It fixes nine defects of Ecie's first dry run (UI side, 30 December 2026) and closes issue 101. UI-25 is Closed since 1 January 2027 (`docs/stages/demo/DECISIONS.md`, Section 17).

PLAN row 20 asks for one pull request per defect. The nine share this one, given the time before the lock (Ecie agrees, pull request 104, comment of 1 January 2027).

## What changed

| Defect | Change | Decision |
|---|---|---|
| D1: a build in a frozen folder replaced the export, then refused | A build, a public upload and a seller upload are refused before the export is replaced (`source.refuse_frozen`) | UI-23 (11), Closed |
| D2: a frozen folder showed only step 1 | Step 1 shows "Open the newest run" on a frozen synthetic folder with a succeeded run | UI-22, recorded in Section 14: raised by Ecie in the group chat on 30 December 2026, 17:04; it adds to "One button" of UI-3 |
| D3: a refresh went back to step 1 | The address names the open page (`?page=`) | UI-25, Closed |
| D5, D6: runbook | Row 6 loses `--dataset synthetic`; the seed 11 seasonality numbers are filled in, with the commit they come from | none needed |
| D7: a greyed page on the way back to the run page | A step row reads and draws its trace file only while it is open (issue 101), though the before-and-after card still reads the R1 to R5 files when its sample holds a removed order (UI-21 (5)); the synthetic sample is kept in the session | UI-21 (3) and UI-13 as they read |
| D10, D11: log lines above a trace | The `trace` commands hold back INFO lines; warnings and errors still show | SD-126 as it reads |
| D12: the results report opened half way down | A new page opens at its top | UI-25 (4), Closed |

Not changed: D4 (Ecie's retest puts the hang on a browser profile, not on the viewer), D8 (Ecie retests the file clicks), D9 (the libraries load once) and D13 (a question for the group). The INFO lines of the `stage1` and `stage2` commands stay, because that code is closed.

## Two defects found in the review, fixed in `121ba4d`

1. **The run page jumped to the top when a run ended.** `_step_run` emptied the live rows before it drew the finished ones. The page was then no longer than the window for a moment, and the browser moved a reader who had scrolled down to the top. The finished rows are now drawn first. In Chromium, with a window 700 pixels high, the scroll went from 425 to 0 on `75282f6`; it stays at 425 on `main` and on `121ba4d`.
2. **Ctrl+click or Shift+click on a section link took `?page=` out of the address,** so a refresh opened step 1. Such a click moves nothing in the tab, so no event put the name back. The script now leaves the address alone when Ctrl, Cmd, Shift or Alt is held. Ctrl and Shift were tried in Chromium; Cmd and Alt were not.

## Andre's review of `379a523` (1 January 2027)

**A refresh during a build showed an older run as finished.** The address named the run page as soon as it opened, so a refresh started a session that knew nothing of the build. Andre found it by reading the code. In Chromium, on a folder that held a succeeded run, it happened as he says: 1.5 seconds into a build the page showed the run before with every step done and "Open results report"; 15 seconds in, it said that the newest run is running and also that there is no run yet.

The run page now gets its name only once its run has succeeded and is on the page. At both moments a refresh opens step 1, as on `main`, and a refresh after the build keeps the run page. A build that failed leaves the page without a name too. UI-25 (3) to (5) say so. Four tests cover it (a refresh before and after the run row is written, a succeeded build, a failed one), and each fails on `379a523`.

## The last review of `851fa66` (1 January 2027)

**A click right after a build lost the page name.** The finished rows can be clicked while the sample below them is still being read. The click starts the script again, and that redraw did not name the page, so a later refresh opened step 1. In Chromium the rows could be clicked 639 ms before the name was written. The session now remembers that the name is due (`NAME_DUE`), and the redraw writes it. A build that failed or was interrupted sets nothing, so the page stays without a name. UI-25 reads as before. One test covers the click, and it fails on `851fa66`.

## Two test gaps from Ecie's review of `afb4031` (1 January 2027)

1. No test failed without the line that clears `NAME_DUE` when a new run starts. A new test covers it: a run succeeds, the reader leaves the page before it is named, and a later build fails. Without the line, the page of the failed build gets the name.
2. In the test of a refresh during a build, the last check always held, because the new session had no address. The refresh now sends the address that the page wrote during the build, so it opens the run page, and the test fails, when the page is named too early.

Only the tests change. Each was run without the code it checks, and each failed; the 40 tests of `test_dry_run_1.py` pass.

## `main` merged in with RD-10 (2 January 2027)

Pull request 102 (RD-10, UI-24) merged first, so this branch takes `main` in (`54df8ca`). `DECISIONS.md` and `BACKEND_FRONTEND_MAP.md` keep both sides; no text of UI-24 or UI-25 changes. On the run page, the filter and sort control of RD-10 stands inside a step row, so it is drawn only while that row is open. A row that is closed and opened again shows its table in the order of its file, as RD-10 says for a table that left the screen. The RD-10 note lists issue 101 as open; this pull request closes it. Twelve related test files of `tests/demo` give 340 passed on the merge, and the three lint checks pass.

## Why the four count tests of issue 101 pass now

The attempt on pull request 98 failed four tests of `test_ui_21_run_page_counts.py`, because a live rule row stayed inside a closed, empty expander. The finished rows now have a slot of their own, apart from the live rows, so no live row is left at the place of an expander. The two trace tests open the expanders that they read, as issue 101 proposes.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/source.py` | New: `refuse_frozen`, `frozen_with_run`, `export_state`; `build_and_run` refuses a frozen folder before it builds |
| `src/clvpipe/demo/public.py`, `local.py` | The uploads refuse a frozen folder before the file is replaced |
| `src/clvpipe/demo/app.py` | The link of D2, the page names and the script of D3 and D12, the kept sample, and the slot of the finished rows |
| `src/clvpipe/demo/tracepage.py` | `step_openings` draws an open step only |
| `src/clvpipe/trace/commands.py` | `_quiet` holds back the INFO lines of `QUIET_LOGGERS` |
| `tests/demo/test_dry_run_1.py` | New |
| `tests/demo/test_ui_21_run_page_traces.py` | Opens the expanders it reads; one new test for issue 101 |
| `docs/redefense/RUNBOOK.md` | Row 6 of Section 2 and the seasonality row of Section 5 |
| `docs/stages/demo/DECISIONS.md` | UI-25, Sections 2.7 and 17, and the first row of Section 14 |
| `docs/stages/demo/HANDOVER.md`, `BACKEND_FRONTEND_MAP.md` | The rows of the files above |

No file under `src/clvpipe/core`, `stage1` to `stage4` or `config` changes, and no package is added. The `backend-lock-4` diff of the closed paths is empty.

## Tests and checks

- With the change after Andre's review, `tests/demo` and `tests/trace` give 1062 passed and 5 skipped (1058 and 5 on `121ba4d`). `ruff format --check .`, `ruff check .` and `lint-imports` (7 kept) pass.
- With the fix for the click after a build, `test_dry_run_1.py`, `test_ui_21_run_page_traces.py`, `test_ui_21_run_page_counts.py` and `test_ui_13_before_after.py` give 94 passed, and the three lint checks above pass. `tests/demo` and `tests/trace` were not run whole again on the laptop; CI runs the suite. In Chromium, on that fix, a click on the first trace as soon as it is drawn keeps `?page=run`, and a refresh keeps the run page.
- The three tests added in `121ba4d` were each run without the code they check, and each failed.
- The seed 11 seasonality numbers of Section 5 of the runbook match a second run, from the export to `stage2 seasonality`.
- In Chromium, on a folder frozen by a real `stage2 freeze`: a build is refused and the seven export files keep their SHA-256; the D2 link opens the run page; a refresh keeps the run and results pages; `?page=stage2` opens the results report.
- Synthetic data and the public CDNOW sample only. No real public or seller file was uploaded into a frozen folder; the tests use stand-in files there.

## Known limits

- Back or a refresh during a build can still leave the run failed. Press neither while a run goes on.
- An address typed in another tab during a build shows the run before, until the new run has its row (UI-25 (5)).
- A frozen folder with a leftover journal shows the D2 link only after one refused build.
- After a refused public upload, that public run cannot be shown again (also on `main`).
- A sample kept in the session is checked against the recorded hash when it is read, not on each redraw. A change of an export file's name, time or size reads and checks it again.

## Left for others

RD-8 (Andre) takes the runbook lines on the private window (D4), on Back and F5 during a build, on the `trace` commands for viewer 2 before the day, and on the expected INFO lines of `stage1` and `stage2`.
