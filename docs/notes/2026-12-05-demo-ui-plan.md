# 2026-12-05 DEMO-UI Plan for a minimal Stage 1 and Stage 2 demo viewer (revised 2026-12-07)

Stage: 1 and 2 (demo only)   Driver: Ecie (proposed, pending initials)   Reviewer: Andre (proposed, pending initials)   Branch: `docs/demo-ui-plan` (this plan); code on `feature/demo-ui`   PR: 33 (plan), code PR (blank)   Tag: none

Status: **Proposed.** FX-1 option b was agreed in the meeting/group chat (date and time: not recorded) and is not yet initialled. The deadline "merged by Wednesday 9 December 2026, or dropped" is **unconfirmed, proposed, needs group agreement**: Timeline 06 marks Monday 7 December "No changes" and puts the defense on Tuesday 8 December.

## What changes, in plain words

A small Streamlit page shows the Stage 1 report of a synthetic run, field by field, each with its field name, and the CDNOW gate table when a gate pass exists. A button builds the synthetic export and runs Stage 1 on it. There is no upload, and no real seller data can reach the page.

## Files

| File | Created or changed | Job |
|---|---|---|
| `docs/stages/demo/FREEZE_EXCEPTION.md` | Changed | FX-1: option b, the conditions, the unconfirmed deadline, sign-off pending |
| `docs/stages/demo/DECISIONS.md` | Changed | UI-1 to UI-9, current dependencies, sign-off pending |
| `docs/notes/2026-12-05-demo-ui-plan.md` | Changed | This note |
| `docs/stages/demo/HANDOVER.md` | Created | Code map and How to run (stub until the code merges) |
| `src/clvpipe/demo/__init__.py` | Created (code PR) | Package docstring: what the viewer is and is not |
| `src/clvpipe/demo/source.py` | Created (code PR) | Refusals (UI-3, UI-4), newest succeeded report, gate rows, build and run |
| `src/clvpipe/demo/figures.py` | Created (code PR) | Every shown figure as a label and a report field |
| `src/clvpipe/demo/app.py` | Created (code PR) | The Streamlit page |
| `src/clvpipe/demo/__main__.py` | Created (code PR) | `python -m clvpipe.demo`: 127.0.0.1, usage statistics off |
| `tests/demo/test_ui_3_refused_datasets.py` | Created (code PR) | UI-3 |
| `tests/demo/test_ui_4_demo_folders.py` | Created (code PR) | UI-4 |
| `tests/demo/test_ui_5_viewer.py` | Created (code PR) | UI-5 to UI-9 through `streamlit.testing.v1.AppTest` |
| `pyproject.toml` | Changed (code PR) | UI-7: `clvpipe.demo` joins the sealed-file contract, and a new contract forbids every pipeline package from importing the demo |

## Depends on

1. Pull request 30, merged 5 December 2026, and pull request 31, merged 6 December 2026. Done.
2. FX-1 and the SD-116 amendment initialled by Ayes, Andre and Ecie. Pending.
3. For the gate table: a recorded gate pass in the demo laptop's data folder. Unknown; without it the panel shows its placeholder.

## Scope

In: the results page, the build button, the model panel with placeholders, their tests, the UI-7 contract.

Out: any upload; Online Retail II, Pakistan and local datasets; a dataset picker; charts; quantiles and recency, frequency or monetary values; seller-facing text; styling of the Chapter 3 mockup; any Stage 2 figure beyond the gate table; any change to `core`, `stage1`, `stage2`, `stage4/app/`, the schema or the configs.

## Tasks

A local prototype exists outside the repository, so the remaining tasks are review, documents, the explain-it-back drill and a machine check, about 4 to 5 hours of member time (an estimate, not measured).

| # | Task | Builds | Reviews |
|---|---|---|---|
| 1 | Group decision by N5: FX-1, the deadline, the SD-116 amendment, driver and reviewer | Ecie sends, Ayes announces | All three |
| 2 | Code pull request from `feature/demo-ui`: `src/clvpipe/demo/`, `tests/demo/`, the UI-7 contract | Ecie | Andre (proposed) |
| 3 | Checks on a fresh clone: `ruff format --check .`, `ruff check .`, `lint-imports`, `pytest -q -m "not local_data"` | Ecie | |
| 4 | Explain-it-back on the demo files (Defense Kit Section 4) | All | All |
| 5 | Machine check on the presenter's laptop: fresh demo folder, build once, time it, network off | Presenter | |

## Checks

Run on 7 December 2026 on the tree of `feature/demo-ui`: main at `56f8bd3`, the documents of pull request 33 at `7d2d1df`, and the code of this note. `CLV_DATA_DIR` and `CLV_SECRETS_DIR` pointed at a new empty folder, so only synthetic data was used and every test that needs a public file skipped. Environment: WSL `clv-thesis`, Python 3.12.16, ruff 0.17.6, Streamlit 1.67.0. The CI run of the pull request is the record.

| Check | Result |
|---|---|
| `ruff format --check .` | 131 files already formatted |
| `ruff check .` | All checks passed |
| `lint-imports` | 4 kept, 0 broken (the three contracts on main, the sealed-file contract now with `clvpipe.demo`, and "no pipeline package imports the demo viewer") |
| `pytest -q -m "not local_data"` | 742 passed, 10 skipped in 3 min 21 s; the 10 skips need the Online Retail II, Pakistan or CDNOW file |
| `pytest -q tests/demo` | 25 passed |
| `python -m clvpipe.demo` without its folders | Refuses with "Set CLV_DATA_DIR to the demo's own folder. The default ~/thesis-data is not used.", exit 2 |
| `python -m clvpipe.demo --server.port=8599` | Listens on `127.0.0.1:8599` only; health "ok" |
| Build button, timed | Stage 1 run of `synthetic` succeeded in 14.3 s |

## Fallbacks

1. If the build button is cut, the viewer shows a demo run built before the defense in the demo data folder.
2. If the viewer is not merged by the deadline, the defense uses the demo script and its fallback in `23_Defense_Kit_Dec8.pdf`, Section 3, unchanged.

## Cut first

The build button, then the gate table (keep the placeholder), then the splits and status tables (keep the counts), then the viewer itself.

## Tests

Test names carry the UI prefix. The tests build the synthetic export in temporary folders and never use a public or local file.

## Decisions used

FX-1 (option b, pending initials), UI-1 to UI-9 (Proposed), SD-116 (amendment pending).

## Manuscript basis

Section 3.2.13 (dashboard), previewed on Stage 1 and Stage 2 outputs only; Sections 3.2.12 and 3.3.3 for the data folders; Section 3.3.5 for showing no figure without a source. The figures come from the Stage 1 report (`stage1/report.py`, T1.26, SD-89). Table 3.13 is cited only for its rules (one dataset per file, no raw username stored), not as the list of figures.

## Deviations from the SPEC

The viewer reads the main file and the Stage 1 report, while the S4.6 dashboard reads only the production file (`16_Stage4_Specification.pdf`, Section 4.7). UI-1 records this; S4.6 is unchanged.

## Questions for the group

1. Is the defense still on Tuesday 8 December? If yes, the deadline must fall before the defense, not on Wednesday 9 December.
2. Does the group count a demo viewer as a defense material that may merge after the freeze (Master Specification Section 3)?
3. Must the adviser approve a freeze exception, or only be told (N8)?
4. Keep the build button, or show a run built beforehand (strict option b)?
5. Which laptop runs the viewer? Recommended: not the custodian laptop that holds `~/thesis-data/local/`.
6. Will a recorded gate pass exist before the defense (`docs/stages/stage1/DECISIONS.md` Section 17.3)?
7. Who removes the `stage2 report` line from the Defense Kit demo script? That command does not exist.

## Next

FX-1, the SD-116 amendment and UI-1 to UI-9 initialled; then the code pull request from `feature/demo-ui`.
