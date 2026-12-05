# 2026-12-05 DEMO-UI Plan for a minimal Stage 1 and Stage 2 demo UI

Stage: 1 and 2 (demo only)   Driver: (blank)   Reviewer: (blank)   Branch: `docs/demo-ui-plan` (this plan); code on a later branch   PR: (blank)   Tag: none

Status: **Proposed**. This note is the plan only. No code is written until FX-1 (`docs/stages/demo/FREEZE_EXCEPTION.md`) is decided and UI-1 to UI-8 (`docs/stages/demo/DECISIONS.md`) are initialled.

## What changes, in plain words

A small Streamlit app lets the panel see Stage 1 results (RFM-T summaries) and the model results that exist (the CDNOW gate table) on screen, and, if time allows, upload the synthetic export and watch Stage 1 run. It calls the existing pipeline and reads the tables it writes; it adds no pipeline logic.

## Depends on

The demo cannot merge before these, in this order:

1. `fix/s1.1-key-and-cut` (pull request 30): SD-107 and SD-108, with the initials of all three members.
2. The S1.9b runner (pull request 31, branch `feature/s1.9b-runner`): `stage1.pipeline.run` and the `stage1 report` step, with the initials on SD-109 to SD-115. The branch carries an older copy of the fix commit, so it is brought up to date with main after step 1.
3. The recorded runs on main: `synthetic` and `cdnow`, then the recorded gate run for the model panel.

Neither pull request was merged on 5 December 2026. If step 3 has not happened, the model panel shows its placeholder (UI-6).

## Scope

In: a results screen (RFM summaries, model panel), an upload screen for `synthetic` only, their tests, `.streamlit/config.toml`, one import contract.

Out: Online Retail II, Pakistan and CDNOW uploads; local datasets; a dataset picker; charts beyond tables; styling of the mockup; seller-facing text; any Stage 2 figure beyond the gate table; any change to `core`, `stage1` or `stage2`.

## Tasks

Results screen first, upload second. Estimates are for one member.

| # | Task | Estimate | Done when |
|---|---|---|---|
| R1 | Skeleton: `src/clvpipe/demo/app.py`; `.streamlit/config.toml` with `server.address = "127.0.0.1"` and `browser.gatherUsageStats = false`; the import contract of UI-7 | 1 h | `streamlit run src/clvpipe/demo/app.py` opens both screens with placeholders; `lint-imports` passes with the new contract |
| R2 | `src/clvpipe/demo/queries.py`: read-only aggregate queries over `customer_calib` and the counts of `reports/stage1_run.json` | 2.5 h | Tests on a synthetic run match the same SQL run directly; no query selects `customer_key` |
| R3 | Results screen, RFM part: customers per split, share with x = 0, quantiles of x, t_x, t_cal, m_x_amt and the conventional recency, frequency and monetary values | 1.5 h | Every figure on screen equals its SQL |
| R4 | Model panel: the `gate_check` table of the CDNOW main file when a gate pass exists; otherwise the UI-6 text | 1 h | Without a gate pass the panel shows the UI-6 text and no number; with one, the table equals `gate_check` |
| R5 | Results tests with `streamlit.testing.v1.AppTest` | 1.5 h | No 64-character hex string on any screen; the placeholder text is tested |
| U1 | Upload screen: accepts files for `synthetic` only, writes them to `CLV_DATA_DIR/public/synthetic/raw/`, calls `stage1.pipeline.run`, shows `ClvError.message` on a refusal and only the class and place of any other error | 2.5 h | An AppTest upload of the synthetic export ends in a `succeeded` run row |
| U2 | Upload tests | 1.5 h | A `.xls` file shows the Table 3.3 message; `ato` and `joenel` are refused before any file is written |
| D | Increment note, `docs/stages/demo/HANDOVER.md` (code map and How to run), the commands table in `CONTRIBUTING.md`, a timed rehearsal | 2 h | The definition of done of `19_Workflow_Increment_Loop.pdf`, Section 6, holds |

Total: about 13.5 hours.

## Fallbacks

1. If U1 is not ready by the deadline of FX-1, the demo ships R1 to R5 as a read-only viewer on a prepared synthetic run, and ingestion is shown with the demo script.
2. If the viewer is not merged, the defense uses the demo script and its fallback in `23_Defense_Kit_Dec8.pdf`, Section 3, unchanged.

## Cut first

The upload screen, then the model panel's table (keep the placeholder), then everything listed as Out.

## Tests

Test names carry the UI prefix, for example `tests/demo/test_ui_5_no_customer_key_on_screen.py`. The tests build the synthetic export in a temporary data folder with `tests/synthetic/shopee_like.build` and never use a public or local file.

## Decisions used

FX-1, UI-1 to UI-8 (all Proposed).

## Manuscript basis

Section 3.2.13 (dashboard), previewed on Stage 1 and Stage 2 outputs only; Tables 3.3 and 3.4 for the refusal messages; Section 3.2.12 for the data folder and the sealed file.

## Deviations from the SPEC

The demo UI reads the main file, while the S4.6 dashboard reads only the production file (`16_Stage4_Specification.pdf`, Section 4.7). UI-1 records this; S4.6 is unchanged.

## Questions for the group

1. Option a, b or c of FX-1?
2. Who drives and who reviews DEMO-UI?
3. Who removes the `stage2 report` line from the demo script in `23_Defense_Kit_Dec8.pdf`, Section 3? That command does not exist (`src/clvpipe/stage2/commands.py`).

## Next

FX-1 and UI-1 to UI-8 are decided and initialled; then R1.
