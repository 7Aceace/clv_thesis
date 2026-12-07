# DEMO-UI handover

Status: code in review (`feature/demo-ui`). The demo viewer is proposed under FX-1 option b, pending initials. It merges only after pull request 33 and the SD-116 amendment.

## 1. What it is

A read-only, synthetic-only demo viewer of the Stage 1 report and the CDNOW gate table, for the 50 percent defense. It follows the two-step flow of Figure 3.8: step 1 builds the synthetic export, step 2 shows the report figures. It is not S4.6, not Figure 3.8 and not the real upload (`docs/stages/demo/DECISIONS.md`, UI-1). There is no file upload.

## 2. Code map

| File | Job | Basis |
|---|---|---|
| `src/clvpipe/demo/__init__.py` | Package docstring: what the viewer is and is not | UI-1 |
| `src/clvpipe/demo/source.py` | Refuses every dataset except `synthetic` and `cdnow` before reading its config, and the default data and secrets folders; reads the newest succeeded Stage 1 report and the gate rows read-only; builds the synthetic export and runs Stage 1, refusing when the export folder holds a file the builder does not write | UI-3 to UI-8 |
| `src/clvpipe/demo/figures.py` | Each figure on screen as a label and a field of the Stage 1 report; no figure is computed | UI-5 |
| `src/clvpipe/demo/app.py` | The page: step 1 (build box, "Open my dashboard" disabled until a run exists), step 2 (figures with their `source:` lines, ledger, status and splits tables, model panel with placeholders); refuses to render unless the server listens on 127.0.0.1 with usage statistics off | UI-1, UI-5, UI-6, UI-9 |
| `src/clvpipe/demo/__main__.py` | Starts Streamlit on 127.0.0.1 with usage statistics off; accepts `--server.port=<n>` only | UI-9 |
| `tests/demo/test_ui_3_refused_datasets.py` | Other datasets refused before their config is read; a foreign file refuses the build; no upload widget | UI-3 |
| `tests/demo/test_ui_4_demo_folders.py` | The demo's own folders required; defaults and a `local/` folder refused | UI-4 |
| `tests/demo/test_ui_5_viewer.py` | The page through `streamlit.testing.v1.AppTest`: both steps, every figure equal to its report field, no customer key or 64-character hash on screen, the main file unchanged by viewing, the server-option refusal, the gate table | UI-5 to UI-9 |
| `pyproject.toml` | `clvpipe.demo` in the sealed-file contract; "no pipeline package imports the demo viewer" | UI-7 |

The viewer reads only the `run` and `artifact` rows of the synthetic main file, the report JSON of the newest succeeded run, and the `gate_check`, `gate_attempt` and `gate_pass` rows of the CDNOW main file, all through read-only connections. It imports the S1.2 builder from `tests/synthetic/` by adding the repository's `tests` folder to `sys.path`.

## 3. How to run

```text
conda activate clv-thesis
mkdir -p ~/clv-demo-data            # the demo's own folder, never ~/thesis-data
export CLV_DATA_DIR=~/clv-demo-data CLV_SECRETS_DIR=~/clv-demo-secrets
python -m clvpipe.demo              # open http://127.0.0.1:8501
```

Press "Build the synthetic export", then "Open my dashboard". A dirty working tree refuses the build unless `CLV_DEMO_ALLOW_DIRTY=1` is set; the run row then records the tree as dirty (UI-8). Runs started here are demo runs and are never cited.

Tests: `pytest -q tests/demo` (25 tests, about 30 seconds).

## 4. Explain-it-back

| Member | Files explained | Initials | Date |
|---|---|---|---|
| Ayes | | pending initials | |
| Andre | | pending initials | |
| Ecie | | pending initials | |
