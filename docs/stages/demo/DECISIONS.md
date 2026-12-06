# Demo UI decisions (DEMO-UI)

This file records the decisions of the minimal demo viewer for Stages 1 and 2 that the group may show at the defense. The viewer is not the Stage 4 dashboard (S4.6, `16_Stage4_Specification.pdf`, Sections 3 and 4.7) and not Figure 3.8. The IDs use the prefix UI so they never take a number from the Stage 1 SD series.

Every decision below is **Proposed**: agreed in the group chat as part of FX-1 option b, not yet initialled. No code merges until FX-1 and these decisions are initialled.

| Status | Meaning |
|---|---|
| Proposed | Recommended and not yet confirmed; code waits for it |
| Accepted | Recorded by the driver; initials of the other two members pending |
| Closed | Three sets of initials in Section 3 |

## 1. Dependencies

| Needs | Delivered by | State on 7 December 2026 |
|---|---|---|
| `stage1.pipeline.run` and the `stage1 report` step | S1.9b, pull request 31 | Merged 6 December 2026 (`dfc85fd`); signed by all three (`docs/stages/stage1/DECISIONS.md` Section 17.4) |
| SD-107 and SD-108 | `fix/s1.1-key-and-cut`, pull request 30 | Merged 5 December 2026 (`7f8938c`) |
| The synthetic builder | `tests/synthetic/shopee_like.py` (S1.2), `build(seed, path)` | On main |
| `reports/stage1_run.json` and its `artifact` row | `stage1/report.py` (S1.9a) and the runner (S1.9b) | On main |
| `gate_check`, `gate_attempt`, `gate_pass` | S2.1c, pull requests 26 and 32 | On main. A recorded gate pass: unknown (Section 17.3 lists the recorded gate run as open, owner Ayes with Andre) |
| SD-116 amended | Ace's branch `docs/c1-ato-at-defense` | Not merged; amendment drafted, pending initials |
| Streamlit | `environment.yml` pins `streamlit==1.67.0` | On main; no new dependency, so no N5 package decision |

## 2. Decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| UI-1 | What is the demo viewer? | A minimal Streamlit page that shows the Stage 1 report fields of the newest succeeded `synthetic` run and the CDNOW gate table when a gate pass exists. It is labelled on screen as a demo viewer, not S4.6 and not Figure 3.8. It is removed or replaced when S4.6 is built | The panel sees progress on screen without the Stage 4 production track, which depends on S4.5 (`16_Stage4_Specification.pdf`, Section 3). It reads the main file and the report, while S4.6 reads only the production file; S4.6 is unchanged | `src/clvpipe/demo/` | Proposed |
| UI-2 | Where does the code live? | `src/clvpipe/demo/` for the viewer, `tests/demo/` for its tests. Started with `python -m clvpipe.demo` | Keeps `stage4/app/` free for S4.6 (`17_Stage4_Code_Walkthrough.pdf`, Section 2) | Package layout | Proposed |
| UI-3 | How does data enter the viewer? | No file upload. One button, "Build the synthetic export", calls `tests/synthetic/shopee_like.build(seed, path)` into `CLV_DATA_DIR/public/synthetic/raw/`, then `stage1.pipeline.run` for `synthetic`. The build refuses, before writing, when that folder holds any file the builder does not write. Only `synthetic` and `cdnow` are read; every other dataset ID, `ato` and `joenel` included, is refused before its config is read | An upload under the synthetic ID would skip the custodian guard, because the guard applies to role `local` only (`src/clvpipe/core/guard.py`, `ensure_custodian`), so a seller export dropped there would load without it (review of PR 33, S2) | Build panel | Proposed |
| UI-4 | Which data folder does the viewer use? | Its own `CLV_DATA_DIR` and `CLV_SECRETS_DIR`, both required, neither `~/thesis-data` nor `~/thesis-secrets`. A data folder holding `local/` is refused; the check reads the folder name only | `core.paths.data_dir` reads the variable on every call and refuses a folder inside the repository; a separate folder keeps demo runs away from recorded runs and from local data (REAL_DATA_PROTOCOL Section 1) | Setup, How to run | Proposed |
| UI-5 | What may the screens show? | Fields of the Stage 1 report only: `dataset`, `run`, `raw_rows`, `cleaning_ledger`, `counts`, `counts_through`, `splits`, `extras` (`stage1/report.py`, `build_report`). Each value shows its field name under it. No quantiles, no recency, frequency or monetary values, no customer key and no customer-level read. The page itself reads only the `run` and `artifact` rows, to find the newest succeeded run and check the report's SHA-256, and the report JSON | The Stage 1 report is aggregate-only (T1.26, SD-89). Every figure then traces to a report field, and no figure is computed by the viewer. This is stricter than S4.6, which lists customers by hashed key | Results page | Proposed |
| UI-6 | What does a panel without results show? | The CDNOW gate panel shows the `gate_check` rows of the newest gate pass, or "No recorded gate pass in this data folder. No results." Fitted parameters, forecasts and segments show "Not built yet. No results." No number is shown without a source | S2.2 is pull request 34, open; Stages 3 and 4 are not built. No figure is invented (thesis 3.3.5) | Model panel | Proposed |
| UI-7 | How is the sealed file kept closed? | The viewer opens main files with `core.db.connect(..., readonly=True)` and never calls `paths.sealed_path`. `pyproject.toml` adds `clvpipe.demo` to the source modules of the contract "only the split builder and the holdout reader import the sealed-file module", which forbids `clvpipe.core.sealed`. Optional second contract: no pipeline package (`clvpipe.core`, `clvpipe.stage1` to `clvpipe.stage4`) imports `clvpipe.demo` | Only `stage1.splits` writes and only `stage2.holdout` reads the sealed file (CONTRIBUTING Section 1, rule 4). `clvpipe.stage2.holdout` does not exist until S2.4a, and a contract naming it fails `lint-imports` | `pyproject.toml`; `lint-imports` | Proposed |
| UI-8 | Are demo runs results of this study? | No. A run started from the build button is an ordinary `run` row in the demo data folder, never cited in the manuscript or the deck. The run uses the config seed, as `stage1 run` does. A dirty working tree refuses unless `CLV_DEMO_ALLOW_DIRTY=1`, and the run row then records `git_dirty = 1` | Results come from the recorded runs on main (CONTRIBUTING Section 1, rule 6) | Build panel; defense materials | Proposed |
| UI-9 | Where does the page listen? | `python -m clvpipe.demo` starts Streamlit with `--server.address=127.0.0.1` and `--browser.gatherUsageStats=false`, and the page refuses to render when either option differs | The app is reachable only from the same laptop and sends no usage statistics (`16_Stage4_Specification.pdf`, Section 4.7; thesis 3.3.3). A command-line flag keeps the setting inside `src/clvpipe/demo/`, so no `.streamlit/config.toml` is needed | Launcher, page | Proposed (new) |

## 3. Sign-off

Source of the agreement: meeting/group chat (date and time: not recorded).

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | pending initials | | |
| Andre | pending initials | | |
| Ecie | pending initials | | |
