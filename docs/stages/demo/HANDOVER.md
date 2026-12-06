# DEMO-UI handover

Status: stub. The demo viewer is proposed (FX-1 option b, pending initials). This file fills in when the code pull request merges.

## 1. What it is

A read-only, synthetic-only demo viewer of the Stage 1 report and the CDNOW gate table, for the 50 percent defense. Not S4.6, not Figure 3.8 (`docs/stages/demo/DECISIONS.md`, UI-1).

## 2. Code map

| File | Job | Basis |
|---|---|---|
| `src/clvpipe/demo/source.py` | Refuses other datasets and the default folders; reads the newest succeeded report and the gate rows read-only; builds the export and runs Stage 1 | UI-3 to UI-8 |
| `src/clvpipe/demo/figures.py` | The figures and their report fields | UI-5 |
| `src/clvpipe/demo/app.py` | The page | UI-1, UI-5, UI-6, UI-9 |
| `src/clvpipe/demo/__main__.py` | Starts Streamlit on 127.0.0.1 with usage statistics off | UI-9 |

## 3. How to run

```text
conda activate clv-thesis
mkdir -p ~/clv-demo-data            # the demo's own folder, never ~/thesis-data
export CLV_DATA_DIR=~/clv-demo-data CLV_SECRETS_DIR=~/clv-demo-secrets
python -m clvpipe.demo              # open http://127.0.0.1:8501
```

## 4. Explain-it-back

| Member | Files explained | Initials | Date |
|---|---|---|---|
| Ayes | | pending initials | |
| Andre | | pending initials | |
| Ecie | | pending initials | |
