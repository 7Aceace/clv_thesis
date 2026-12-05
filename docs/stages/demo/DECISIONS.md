# Demo UI decisions (DEMO-UI)

This file records the decisions of the minimal demo UI for Stages 1 and 2 that the group may show at the defense on 8 December 2026. The UI is not the Stage 4 dashboard (S4.6, `16_Stage4_Specification.pdf`, Sections 3 and 4.7). The IDs use the prefix UI so they never take a number from the Stage 1 SD series, which was renumbered twice on 5 December 2026.

Every decision below is **Proposed**: recommended and not yet confirmed. No code for the demo UI is written until FX-1 (`docs/stages/demo/FREEZE_EXCEPTION.md`) is decided and these decisions are initialled.

| Status | Meaning |
|---|---|
| Proposed | Recommended and not yet confirmed; code waits for it |
| Accepted | Recorded by the driver; initials of the other two members pending |
| Closed | Three sets of initials in Section 3 |

## 1. Dependencies

The demo UI calls and reads what other increments deliver. It builds none of it.

| Needs | Delivered by | State on 5 December 2026 |
|---|---|---|
| `stage1.pipeline.run` and the `stage1 report` step | S1.9b, pull request 31, branch `feature/s1.9b-runner` | Open pull request, not merged |
| SD-107 and SD-108 | `fix/s1.1-key-and-cut`, pull request 30 | Not merged; must merge before S1.9b |
| A recorded Stage 1 run of `synthetic`, and of `cdnow` for the gate | The recorded runs after the S1.9b merge (`docs/stages/stage1/DECISIONS.md` Section 17.3 on the S1.9b branch) | Not run |
| `gate_check` rows from a recorded gate run | S2.1c (on main), after the open items of the S1.9b note and `fix/s2.1c-gate-run-status` | Not run |
| The synthetic export | `tests/synthetic/shopee_like.py` (S1.2) | On main |
| `reports/stage1_run.json` | `stage1/report.py` (S1.9a) | On main |

## 2. Decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| UI-1 | What is the demo UI? | A minimal Streamlit app with two screens: results (RFM and model results) and upload. It reads Stage 1 and Stage 2 outputs. It is removed or replaced when S4.6 is built | The panel sees ingestion and results on screen without the Stage 4 production track, which depends on S4.5 (`16_Stage4_Specification.pdf`, Section 3) | `src/clvpipe/demo/` | Proposed |
| UI-2 | Where does the code live? | `src/clvpipe/demo/` for the app, `tests/demo/` for its tests | Keeps `stage4/app/` free for S4.6 (`17_Stage4_Code_Walkthrough.pdf`, Section 2) | Package layout | Proposed |
| UI-3 | Which uploads are accepted? | The `synthetic` dataset only, written to `CLV_DATA_DIR/public/synthetic/raw/` and run with its existing config. Any other dataset ID is refused before a file is written; `ato` and `joenel` are never offered | A real seller export is a local dataset; it needs declared coverage and the custodian guard, which a browser app cannot pass (`src/clvpipe/core/config.py`; `src/clvpipe/core/guard.py`; `CONTRIBUTING.md` Section 1, rule 2). An Online Retail II run takes about 3 minutes, too long to show live (S1.9b note; `23_Defense_Kit_Dec8.pdf`, Section 3) | Upload screen | Proposed |
| UI-4 | Which data folder does the demo use? | Its own `CLV_DATA_DIR`, outside the repository and separate from `~/thesis-data`. Never `local/` | `core.paths.data_dir` reads the variable on every call and refuses a folder inside the repository; a separate folder keeps demo runs away from the recorded runs | Setup, How to run | Proposed |
| UI-5 | What may the screens show? | Aggregates only: counts, shares and quantiles. No customer key, hashed or not, and no customer-level row | The Stage 1 report is aggregate-only (`src/clvpipe/stage1/report.py`); this is stricter than S4.6, which lists customers by hashed key | Results screen | Proposed |
| UI-6 | What does a panel without results show? | The text "Not built yet (S2.2 to S2.4). No results." and no numbers. The model panel shows the `gate_check` table of the CDNOW main file only when a gate pass exists | Fits, forecasts, baselines and the freeze are planned, not built (`docs/stages/stage2/HANDOVER.md`, Section 2). No figure is invented | Model panel | Proposed |
| UI-7 | How is the sealed file kept closed? | The app opens main files read-only through `core.db.connect(..., readonly=True)` and never calls `paths.sealed_path`. `pyproject.toml` adds `clvpipe.demo` to the sources of the sealed-file contract and forbids `clvpipe.demo` from importing `clvpipe.stage2.holdout` | Only `stage1.splits` writes and only `stage2.holdout` reads the sealed file (`CONTRIBUTING.md` Section 1, rule 4; `pyproject.toml`) | `pyproject.toml`; `lint-imports` | Proposed |
| UI-8 | Are demo runs results of this study? | No. A run started from the upload screen is an ordinary `run` row in the demo data folder. It is never cited in the manuscript or the deck. The dirty-tree rule stays as it is, and the seed is the default of `stage1 run` | Results come from the recorded runs on main (`CONTRIBUTING.md` Section 1, rule 6) | Upload screen; defense materials | Proposed |

## 3. Sign-off

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes |  |  |  |
| Andre |  |  |  |
| Ecie |  |  |  |
