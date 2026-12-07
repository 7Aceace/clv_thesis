# Demo UI decisions (DEMO-UI)

This file records the decisions of the minimal demo viewer for Stages 1 and 2 that the group may show at the defense. The viewer is not the Stage 4 dashboard (S4.6, `16_Stage4_Specification.pdf`, Sections 3 and 4.7) and not Figure 3.8. The IDs use the prefix UI so they never take a number from the Stage 1 SD series.

Every decision below is **Proposed** as part of FX-1 option b, not yet initialled. No code merges until SC-1, FX-1 and these decisions are initialled. The code merges by the frontend lock, Friday 11 December 2026, 18:00, or is dropped (SC-1).

| Status | Meaning |
|---|---|
| Proposed | Recommended and not yet confirmed; code waits for it |
| Accepted | Recorded by the driver; initials of the other two members pending |
| Closed | Three sets of initials in Section 3 |

## 1. Dependencies

| Needs | Delivered by | State on 7 December 2026 |
|---|---|---|
| The window between the two locks | SC-1 (`docs/kit_v3/SC-1_Defense_Dates_Decision.md`) | Proposed, pending initials |
| `stage1.pipeline.run` and the `stage1 report` step | S1.9b, pull request 31 | Merged 6 December 2026 (`dfc85fd`); signed by all three (`docs/stages/stage1/DECISIONS.md` Section 17.4) |
| SD-107 and SD-108 | `fix/s1.1-key-and-cut`, pull request 30 | Merged 5 December 2026 (`7f8938c`) |
| The synthetic builder | `tests/synthetic/shopee_like.py` (S1.2), `build(seed, path)` | On main |
| `reports/stage1_run.json` and its `artifact` row | `stage1/report.py` (S1.9a) and the runner (S1.9b) | On main |
| `gate_check`, `gate_attempt`, `gate_pass`, `require_gate` | S2.1c, pull requests 26 and 32 | On main. The gate pass the viewer reads is the demo folder's own (UI-6), made on `backend-lock`; the recorded gate run of Section 17.3 lives in `~/thesis-data`, which UI-4 keeps out of reach |
| SD-116 amended | Ayes's branch `docs/c1-ato-at-defense` | Not merged and in conflict with main; the amendment text is in FX-1; pending initials |
| Streamlit | `environment.yml` pins `streamlit==1.67.0` | On main; no new dependency, so no N5 package decision |

## 2. Decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| UI-1 | What is the demo viewer? | A minimal Streamlit page that shows the Stage 1 report fields of the newest succeeded `synthetic` run and the CDNOW gate table when a gate pass exists. It is labelled on screen as a demo viewer, not S4.6 and not Figure 3.8. It is removed or replaced when S4.6 is built | The panel sees progress on screen without the Stage 4 production track, which depends on S4.5 (`16_Stage4_Specification.pdf`, Section 3). It reads the main file and the report, while S4.6 reads only the production file; S4.6 is unchanged | `src/clvpipe/demo/` | Proposed |
| UI-2 | Where does the code live? | `src/clvpipe/demo/` for the viewer, `tests/demo/` for its tests. Started with `python -m clvpipe.demo` | Keeps `stage4/app/` free for S4.6 (`17_Stage4_Code_Walkthrough.pdf`, Section 2) | Package layout | Proposed |
| UI-3 | How does data enter the viewer? | No file upload. One button, "Build the synthetic export", calls `build(seed, path)` of `tests/synthetic/shopee_like.py` with the config seed into `CLV_DATA_DIR/public/synthetic/raw/`, then `stage1.pipeline.run` for `synthetic`. The builder is loaded by its path under `paths.repo_root()` with `importlib.util.spec_from_file_location`, never as `import tests...`. The build refuses, before writing, when that folder holds any file outside the builder's `FILES` (two workbooks and `fixtures/`). Only `synthetic` and `cdnow` are read; every other dataset ID, `ato` and `joenel` included, is refused before its config is read | An upload under the synthetic ID would skip the custodian guard, because the guard applies to role `local` only (`src/clvpipe/core/guard.py`, `ensure_custodian`), so a seller export dropped there would load without it (review of PR 33, S2). `tests/` is not part of the installed package (`pyproject.toml`, `where = ["src"]`), and `streamlit run` puts the script's folder, not the repository root, on `sys.path`, so a plain import would fail on the demo laptop | Build panel | Proposed |
| UI-4 | Which data folder does the viewer use? | Its own `CLV_DATA_DIR` and `CLV_SECRETS_DIR`, both required, neither `~/thesis-data` nor `~/thesis-secrets`. A data folder holding `local/` is refused; the check reads the folder name only | `core.paths.data_dir` reads the variable on every call and refuses a folder inside the repository; a separate folder keeps demo runs away from recorded runs and from local data (REAL_DATA_PROTOCOL Section 1) | Setup, How to run | Proposed |
| UI-5 | What may the screens show? | Fields of the Stage 1 report only: `dataset`, `run`, `raw_rows`, `cleaning_ledger`, `counts`, `counts_through`, `splits`, `extras` (`stage1/report.py`, `build_report`). They are shown only when the newest Stage 1 run of `synthetic` succeeded and the report on disk is the one that run recorded, the rule of `stage1 report` (SD-113); otherwise the panel says "The newest Stage 1 run did not succeed. No results." Each value shows its field name under it. No quantiles, no recency, frequency or monetary values, no customer key and no customer-level read. For Stage 1 the page reads only the `run` and `artifact` rows and the report JSON; the gate panel reads what UI-6 names | A failed run leaves its own report on disk (pack 9.7), so an older succeeded run would no longer match the file, and showing it would present a failed run's numbers or an old run as current (3.3.5, SD-113). The report is aggregate-only (T1.26; H-15 and SD-90) and holds hashes as 12-character prefixes (SD-89). Every figure traces to a report field, and no figure is computed by the viewer. This is stricter than S4.6, which lists customers by hashed key | Results page | Proposed |
| UI-6 | What does a panel without results show? | The CDNOW gate panel calls `stage2.gate.require_gate()` on the demo folder and shows the `gate_check` rows of the pass it returns. When it refuses, the panel shows "No valid gate pass in this data folder: <reason>. No results." The pass is the demo folder's own, made with `stage2 gate --dataset cdnow` on `backend-lock` before the day; it is a demo run (UI-8). Fits, forecasts and segments are not shown in the viewer | `require_gate` takes the newest gate run, allows no fallback to an older pass, and checks the fingerprint of the current code and data (S2.1c decisions 1, 3, 11, 14, 22; H-19). Reading the newest pass directly would show a stale pass as current. No figure is shown without a source (thesis 3.3.5) | Model panel | Proposed |
| UI-7 | How is the sealed file kept closed? | The viewer opens main files with `core.db.connect(..., readonly=True)` and never opens a sealed file. The build button calls `stage1.pipeline.run`, in which only `stage1.splits` writes the sealed file and the post-run check hashes its bytes (SD-112). `pyproject.toml` adds `clvpipe.demo` to the source modules of the contract "only the split builder and the holdout reader import the sealed-file module". Second contract: no pipeline package (`clvpipe.core`, `clvpipe.stage1` to `clvpipe.stage4`) imports `clvpipe.demo` | Only `stage1.splits` writes and only `stage2.holdout` reads the sealed file (CONTRIBUTING Section 1, rule 4). Checked on 7 December 2026 with a stub `clvpipe.demo.source` that imports `stage1.pipeline`: 4 kept, 0 broken. With the ignored import `stage1.splits -> core.sealed` removed, the contract breaks through `demo.source -> stage1.pipeline -> stage1.splits -> core.sealed`, which shows the viewer reaches the sealed module only through the split builder. A contract naming `clvpipe.stage2.holdout` as a source fails `lint-imports` until S2.4a adds the module | `pyproject.toml`; `lint-imports` | Proposed |
| UI-8 | Are demo runs results of this study? | No. A run started from the build button, and the demo folder's gate run, are ordinary `run` rows in the demo data folder, never cited in the manuscript or the deck. The run uses the config seed, as `stage1 run` does. A dirty working tree refuses unless `CLV_DEMO_ALLOW_DIRTY=1`; the run row then records `git_dirty = 1` and the page shows "dirty tree" beside the run | The deck and the manuscript cite only the recorded runs on `backend-lock` (Timeline v3, Thursday 10 December). Every run, a demo run too, writes a `run` row with its commit and dirty flag (CONTRIBUTING Section 1, rule 6; Table 3.12) | Build panel; defense materials | Proposed |
| UI-9 | Where does the page listen? | `python -m clvpipe.demo` starts Streamlit with `--server.address=127.0.0.1` and `--browser.gatherUsageStats=false`, and the page refuses to render when either option differs. The AppTest tests set both options with `streamlit.config.set_option` and also check the refusal | The app is reachable only from the same laptop and sends no usage statistics (`16_Stage4_Specification.pdf`, Section 4.7; thesis 3.3.3). S4.7 sets the two options in `.streamlit/config.toml`; a command-line flag keeps them inside `src/clvpipe/demo/` and leaves that file for S4.6. Listed as a deviation in the plan | Launcher, page | Proposed |

## 3. Sign-off

Source of the agreement: meeting/group chat (date and time: not recorded).

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | pending initials | | |
| Andre | pending initials | | |
| Ecie | pending initials | | |
