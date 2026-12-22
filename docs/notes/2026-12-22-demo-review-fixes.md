# 2026-12-22 DEMO-UI Answers to Andre's and Ayes's reviews of pull request 36

Stage: demo   Driver: Ecie   Reviewer: Andre (Ayes on the seller pages)   Branch: `feature/demo-ui`   PR: 36   Tag: none (`defense-50` holds no viewer; FX-1, "Dates and outcome (22 December 2026)")

## What changed, in plain words

Andre (request changes) and Ayes (do not merge as it is) reviewed `f73f46f` on 22 December 2026. Both found that the code passes its checks but three of its checks were not tested: removing any one of them left every test passing. This change adds those tests, fixes the error message and the missing docstrings they named, states what the builder seed is, and brings the documents up to date.

No pipeline code changes. Nothing under `src/clvpipe/core`, `stage1`, `stage2` or `config` is touched, so the gate pass and the recorded runs stand.

## Code and tests

| Item | Asked by | Change |
|---|---|---|
| A failed newest run must hide its report (UI-5, SD-113) | Andre, item 2; Ayes, option B | `test_ui_5_a_newest_run_that_did_not_succeed_hides_its_report` (failed, running): a made-up main file where an older run succeeded and the newest one did not, and the newest run's report file is on disk with the hash and run ID it recorded. Only the status check can refuse it. `test_ui_5_a_succeeded_newest_run_shows_its_report` shows that the same file is shown when the run succeeded |
| The same check in `local.newest_run` | Ayes, option B | `test_ui_10_newest_run_refuses_when_the_newest_run_did_not_succeed` (failed, running), with no fallback to the older run |
| The full-key check in `local.write_extract` (UI-10) | Andre, item 2; Ayes, option B | `test_ui_10_an_extract_that_would_hold_a_full_key_is_not_written`: one customer's full key is slipped into the extract; the write refuses and no `extracts/` folder is made |
| The role message in `source.dataset_config` named the role the config has, not the one it needs | Andre, item 4; Ayes, option B | It now reads "The config of synthetic has role local, not synthetic."; `test_ui_3_wrong_role_names_the_role_it_has_and_the_role_it_needs` |
| Type hints, docstrings and `Basis:` lines on `local.newest_run`, `recorded_report`, `calib_customers` | Andre, item 3 | Added; no behaviour changes |
| The functions in `test_ui_17_run_page.py` did not carry `ui_17` (WORKFLOW review question 3: tests named with their IDs) | Andre, reported | The 11 tests are renamed `test_ui_17_…`; nothing else refers to them, and no test body changes |
| The server-option test was named for UI-5, not UI-9 (WORKFLOW review question 3) | Andre, comment of 22 December 2026 on `43be55a` | Renamed `test_ui_9_page_refuses_without_local_server_options`; nothing else refers to it, and its body does not change. The module docstring now names UI-9 |
| An unexpected error said "See the terminal", but nothing is written to the terminal | Andre, comment of 22 December 2026 on `43be55a` | `app._refusal` now says "The step stopped with KeyError. Only the type of the error is shown, not its message." The message is still not shown, because it could hold a data value. Nothing is logged, for the same reason. `test_ui_5_an_unexpected_error_shows_its_type_and_not_its_message` |
| Only the synthetic banner said "not S4.6, not Figure 3.8", though UI-1 labels the whole viewer so | Ayes, comment of 22 December 2026 on `147ad0c` | The seller, public-upload and seller-upload banners end with "Not S4.6, not Figure 3.8."; `tests/demo/test_ui_1_label.py`. Ecie's check of UI-17 had covered its own five parts, not UI-1's label on every page |
| The builder seed is not recorded | Andre, item 4 ("record it, or state this in UI-3 or UI-8") | Stated, not recorded: recording it would change `core.registry`. The `source.build_and_run` docstring says so, and `DECISIONS.md`, Section 10, proposes the wording for UI-3 and UI-8, for initials |

## Documents

| File | Change | Asked by |
|---|---|---|
| `FREEZE_EXCEPTION.md` | Header and status give the frontend lock of the second SC-1 amendment, Tuesday 15 December 2026, 22:00. New section "Dates and outcome (22 December 2026)": the dates that apply; the lock passed with the viewer unmerged; condition 8 names `defense-50`, which holds no viewer; the viewer was shown at the defense from `feature/demo-stage2` (pull request 67), on Ecie's laptop from the checkout `~/clv-demo-stage2` at `9875409` (Git log and shell history), with four commits after the lock, UI-18 not initialled and `stage2-extract` run for `ato`; Andre's laptop as he reported it (the same commit, `stage2-extract` for `ato`, `joenel` and the public datasets, the `joenel` upload still held pending D4, two files of unknown origin); Ayes's laptop as Ayes reported it (two checkouts at `9875409`, `extract` and `stage2-extract` for `ato` and `joenel`, a set of runs on the default folders, `*.json` copied from drive D: into `stage2/`, raw seller exports still held in the demo data folder and in `~/clv-practice`, by file count, pending D4); that Ecie's laptop is not yet counted; the full-key check of `stage2-extract` at `9875409` that checks nothing on an error (pull request 67); a departure from conditions 3 and 8 and SC-1. The initialled conditions are not edited | Andre, item 1; Ayes, blockers 1 and 2 |
| `DECISIONS.md` | The opening paragraph names UI-17, says UI-13 to UI-17 have no initials, gives the 15 December lock and points to the outcome. UI-15 says Pakistan is offered since 14 December 2026. UI-16 names Pakistan, its columns, and how its Customer ID was checked to be a running number. New Section 10: proposed wording on the builder seed for UI-3 and UI-8 (Section 9 is left to UI-18 on pull request 67). UI-15 and UI-16 were reworded before any initials | Andre, items 4 and 5 and the UI-16 request; Ayes, document fixes |
| `DECISIONS.md`, 22 December 2026, after Ayes's comment on `147ad0c` | UI-15's "Why" marked as of 10 December 2026, with SD-86 closed on 12 December 2026 (pull request 55) and Pakistan offered since 14 December 2026. A note under Section 8 on the UI-1 label. Ayes's initials entered in Sections 5, 6, 7 and 10 at Ayes's request; Section 8 is held by Ayes until Ayes has checked the label. The opening paragraph says so | Ayes |
| `FREEZE_EXCEPTION.md`, 22 December 2026 | New section "New deadline after the passed lock (D1)": D1 of the redefense plan written for initials (the viewer kept; lock Wednesday 6 January 2027, 12:00, `redefense-lock`; what stays open and closed; condition 8; the date in Sections 5 to 8; merging reopens with the SC-1 fourth amendment). All three initials pending | Ayes |
| `DECISIONS.md`, 22 December 2026, D5 and D6 of the redefense plan | UI-19 (the Data trace page) and UI-20 (builder seed 11 in place of 7) drafted as Proposed rows, from the plan's decisions table, Section 3.1 and work packages RD-6 and RD-7. Section 2.3 lists what they change in UI-1, UI-3 (as Section 10 proposes it), UI-5 and UI-6, with one point to settle before initials: whether the per-customer forecasts of `trace deploy` are shown. Section 11 is their sign-off, all three initials pending. The seed 11 figures are the plan's, not rechecked. No code changes | The redefense plan, Ecie's work for 22 December 2026 |
| `HANDOVER.md` | Status: pull request 37 merged, UI-13 to UI-17 and Section 10 pending, the lock passed, the outcome. Section 1: three kinds of page, what the viewer writes, one uploader for both uploads. Section 3: `defense-50` holds no viewer | Ayes, document fixes |
| `docs/notes/2026-12-05-demo-ui-plan.md` | Dated corrections beside the lock date, the "Out" list, the Pakistan check of 10 December and the Pakistan paragraph | Andre, item 5; Ayes, document fixes |
| `BACKEND_FRONTEND_MAP.md` | Pull request 61 is on `main`; an update line on what `main` holds now | Ayes, document fixes |
| `src/clvpipe/demo/__init__.py` | The docstring covers the public upload and UI-1 to UI-17 | Ayes, document fixes |

The Pakistan Customer ID was checked on the published file (SHA-256 `aa1344e8dde4…`) on 22 December 2026: 584,524 rows hold a value; 11 hold the text `#N/A`; the rest are integers from 1 to 115,326, every number in that range occurs, and the first appearance of each follows file order 1, 2, 3, …. So it is a running number given in order of first purchase, not a name.

## Decisions

None made here. Ecie initialled Sections 5 to 8 and 10 of `DECISIONS.md` on 22 December 2026, after checking the five parts of UI-17 against this branch's code; Ayes's and Andre's initials are pending. The look of pull request 67 at `9875409`, shown at the defense, differs from UI-1, UI-14 and UI-17 as written, and its Section 2.2 does not yet say so for all of them (comment on pull request 36, 22 December 2026). Those rows belong on pull request 67, after D1. Proposed for initials: UI-13 to UI-17 (Sections 5 to 8, as before) and the builder-seed wording (Section 10). Open for the group: whether the viewer is kept after the passed lock, and when merging reopens (D1 of the redefense plan of 22 December 2026); whether pull request 33 closes as superseded or merges first.

## Checks (22 December 2026, WSL, on a copy of the working tree)

- `PYTHONPATH=src pytest -q tests/demo -m "not slow and not local_data"`: 175 passed (167 before, 8 new).
- Each check removed in turn, with the new tests run: the status check in `source.newest_report`, 2 fail; the status check in `local.newest_run`, 2 fail; the full-key check in `local.write_extract`, 1 fails; the old role message, 2 fail.
- `ruff format --check .` and `ruff check .` pass; `PYTHONPATH=src lint-imports`: 4 kept, 0 broken.
- After the UI-17 tests were renamed: `pytest -q tests/demo/test_ui_17_run_page.py`, 11 passed, all collected as `test_ui_17_…`; `tests/demo -m "not slow and not local_data"`, 175 passed; `ruff format --check .` and `ruff check .` pass.
- After the UI-9 rename and the new error text: `tests/demo -m "not slow and not local_data"`, 176 passed (one new test). The new UI-5 test fails with the old text put back, and fails when the error's message is added to the text. `ruff format --check .` and `ruff check .` pass; `lint-imports`: 4 kept, 0 broken.
- Ayes's check of `5e47def`, merged with `main` at `c172101` (comment of 22 December 2026): `ruff` and `lint-imports` pass; `tests/demo -m "not slow and not local_data"`, 176 passed; the slow Online Retail II test, 1 passed; with each rule removed its tests fail (`source.newest_report` 2, `local.newest_run` 2, `write_extract` 1, role message 2, error text 1); the Pakistan Customer ID figures above match.
- After the banner label: `tests/demo/test_ui_1_label.py`, 4 passed; `tests/demo -m "not slow and not local_data"`, 180 passed (4 new); with the label taken off one banner, its test fails; `ruff format --check .`, `ruff check .` and `lint-imports` (4 kept, 0 broken) pass.
- Not run by Ecie: the slow test and the full suite. Only `src/clvpipe/demo`, `tests/demo` and documents changed. The CI run of the pushed head is the record.

## Questions for review

1. Andre: the builder seed is stated, not recorded, because recording it would change `core.registry`. Is the wording in Section 10 enough?
2. Answered: Andre and Ayes reported their laptops (comments of 22 December 2026), and FX-1 records them. Ecie's own count of raw seller exports is still to be added.
3. Andre and Ayes: the `_customer_keys` fix went on pull request 67 now, at Ayes's request, not after D1. Any objection?
