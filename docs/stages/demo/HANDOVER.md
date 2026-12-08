# DEMO-UI handover

Status: code in review (`feature/demo-ui`). FX-1 option b and UI-1 to UI-9 are initialled by all three (7 December 2026), and so are SC-1 (pull request 38, merged) and the SD-116 amendment (pull request 37). The FX-1 amendment of 8 December 2026 for seller data (SD-117 to SD-119), UI-10, UI-11 and UI-12 are Accepted: Ecie has initialled them and Ayes and Andre are pending (`DECISIONS.md`, Section 4, pull request 33). The seller pages come from Ayes's reference branch (pull request 41, `bd87545`) with the fixes of its review. It merges only after pull request 33, by the frontend lock, Friday 11 December 2026, 18:00, or is dropped (FX-1, condition 3).

## 1. What it is

A read-only demo viewer of the Stage 1 report and the CDNOW gate table, synthetic on its two steps, with a "Seller results" page for the hashed extract of a seller dataset (UI-10), for the 50 percent defense on Wed 16 or Thu 17 December 2026 (day to be confirmed). It follows the two-step flow of Figure 3.8: step 1 builds the synthetic export, step 2 shows the report figures. It is not S4.6, not Figure 3.8 and not the real upload (`docs/stages/demo/DECISIONS.md`, UI-1). There is no file upload.

## 2. Code map

| File | Job | Basis |
|---|---|---|
| `src/clvpipe/demo/__init__.py` | Package docstring: what the viewer is and is not | UI-1 |
| `src/clvpipe/demo/source.py` | Refuses every dataset except `synthetic` and `cdnow` before reading its config, and the default data and secrets folders; reads the newest Stage 1 run and its report only when that run succeeded and the file is the one it recorded (SD-113); reads the gate rows of the pass `stage2.gate.require_gate` accepts, or refuses with its reason; loads the S1.2 builder by path; builds the synthetic export and runs Stage 1, refusing when the export folder holds a file outside the builder's `FILES` | UI-3 to UI-8 |
| `src/clvpipe/demo/figures.py` | Each figure on screen as a label and a field of the Stage 1 report; no figure is computed | UI-5 |
| `src/clvpipe/demo/app.py` | The page: step 1 (build box, "Open my dashboard" disabled until a run exists), step 2 (figures with their `source:` lines, ledger, status and splits tables, gate panel, model placeholders); refuses to render unless the server listens on 127.0.0.1 with usage statistics off | UI-1, UI-5, UI-6, UI-9 |
| `src/clvpipe/demo/__main__.py` | Starts Streamlit on 127.0.0.1 with usage statistics off; accepts `--server.port=<n>` only; `extract --dataset <id> --to <folder>` writes the seller extract | UI-9, UI-10 |
| `src/clvpipe/demo/local.py` | Writes the hashed extract of a local dataset after the custodian guard (`write_extract`), and reads it back for the page, refusing any other shape (`read_extract`); takes a raw upload of a local dataset into the demo folder after the guard and runs Stage 1 on it (`ingest_upload`), and shows that run hashed (`seller_view`); refuses an upload whose `Order.completed.<first>_<last>` file names leave a day of the declared range uncovered (`check_upload_coverage`) | UI-10, UI-11, UI-12, SD-117, SD-118 |
| `tests/demo/test_ui_3_refused_datasets.py` | Other datasets refused before their config is read; a foreign file refuses the build, also inside `fixtures/`; the builder loads by path without changing `sys.path`; no upload widget on the synthetic steps (the one uploader is on the Seller upload page, UI-11) | UI-3, UI-11 |
| `tests/demo/test_ui_4_demo_folders.py` | The demo's own folders required; defaults and a `local/` folder refused | UI-4 |
| `tests/demo/test_ui_5_viewer.py` | The page through `streamlit.testing.v1.AppTest`: both steps, every figure equal to its report field, no customer key or 64-character hash on screen, the main file unchanged by viewing, the server-option refusal; the gate rows of the accepted pass, and a refused gate shown with its reason | UI-5 to UI-9 |
| `tests/demo/test_ui_10_seller_extract.py` | The extract holds the report and one prefixed row per customer, no full key, owner-only; a local dataset meets the guard before any file; gate datasets and foreign targets refused; the page refuses other shapes and shows prefixes only | UI-10, SD-117 |
| `tests/demo/test_ui_11_seller_upload.py` | The upload is written owner-only into the demo raw folder; Stage 1 hashes every buyer with the demo key; the view holds prefixes only; the guard refuses before anything is written; only `ato` and `joenel`, only export files; a real data folder is refused; one uploader, on the Seller upload page; the customer table is static and in prefix order; file names that leave a gap, start late, end early, fall outside the declared range or are not Seller Centre names are refused before anything is written | UI-11, UI-12, SD-118 |
| `pyproject.toml` | `clvpipe.demo` in the sealed-file contract; "no pipeline package imports the demo viewer" | UI-7 |

The viewer reads only the `run` and `artifact` rows of the synthetic main file, the report JSON of the newest run, and, after `require_gate` accepts a pass, the `gate_check` rows of that pass, all through read-only connections. The build button writes, inside `public/synthetic/` of the demo folder, the export, the main file, the sealed file (through `stage1.splits`), the dataset key and the reports (FX-1, condition 5); the viewer never opens the sealed file.

## 3. How to run

Requirements: a clean Git checkout of `defense-50` installed with `pip install -e .` (a Stage 1 run refuses outside a checkout, `core.registry.git_state`); the CDNOW file in the demo folder for the gate panel. The synthetic steps run on any member's laptop; the Seller results page runs on Ayes's laptop, which holds the recorded run, and the Seller upload page on any of the three members' custodian laptops (SD-119), each with the network off (UI-10, UI-11).

```text
conda activate clv-thesis
cd <the clv_thesis checkout>
git status --short                  # must print nothing
mkdir -p ~/clv-demo-data            # the demo's own folder, never ~/thesis-data
export CLV_DATA_DIR=~/clv-demo-data CLV_SECRETS_DIR=~/clv-demo-secrets
# once, before the day, for the gate panel (copy the CDNOW file to public/cdnow/raw/ first)
python -m clvpipe stage1 run --dataset cdnow
python -m clvpipe stage2 gate --dataset cdnow
python -m clvpipe.demo              # open http://127.0.0.1:8501
```

Press "Build the synthetic export", then "Open my dashboard". A dirty working tree refuses the build unless `CLV_DEMO_ALLOW_DIRTY=1` is set; the run row then records the tree as dirty (UI-8). Runs started here, and the demo folder's gate run, are demo runs and are never cited.

Seller results (Ayes's laptop, which holds the recorded run, network off; SD-117, UI-10). Stage 1 of the seller dataset has run under the Real Data Protocol. In Ayes's plain terminal, with the real data folder:

```text
export CLV_CUSTODIAN=1              # this terminal only
python -m clvpipe.demo extract --dataset ato --to ~/clv-demo-data
```

Type the dataset ID at the guard. Then start the viewer as above, with `CLV_DATA_DIR=~/clv-demo-data`, and open "Seller results" from step 2. Delete `~/clv-demo-data/extracts/` after the defense.

On Windows, "owner-only" (`0o600`, `0o700`) is not applied: a file or folder takes the permissions of the folder it is in. Keep the demo folders under your own user profile (for example `C:/Users/<you>/clv-demo-data`), which only your account can read, and keep the laptop's disk encryption on (SD-119). Stop the viewer with Ctrl+C in its terminal when the demo ends; until then the guard stays open for that viewer.

Seller upload (any member's custodian laptop, network off; SD-118, SD-119, UI-11). The raw export reaches the laptop on an encrypted USB drive handed over in person, never through a cloud drive, chat or email. In that member's plain terminal, opened from the operating system with editor integrations and automation tools closed, with the demo's own folders, never `~/thesis-data` or `~/thesis-secrets`:

```text
export CLV_CUSTODIAN=1 CLV_DATA_DIR=~/clv-demo-data CLV_SECRETS_DIR=~/clv-demo-secrets
python -m clvpipe.demo              # Step 1, "Upload a seller export"
```

Choose `ato`, add every monthly Seller Centre export (`Order.completed.<YYYYMMDD>_<YYYYMMDD>.xlsx`, from the declared start to the declared end of `config/datasets/ato.yaml`, none missing; UI-12), press "Run Stage 1 on the upload", and type `ato` at the guard in the terminal. The run uses the demo folder's own key, so its hash prefixes differ from the recorded run; its counts match the recorded run when the files are the same. Each laptop has its own demo key, so the same buyer has a different prefix on each laptop; compare prefixes on one laptop only. After the defense, each member deletes the raw export, `~/clv-demo-data/local/` and `~/clv-demo-secrets/` on their laptop, the USB copy is wiped, and the dates go in the Stage 1 CHECKLIST (SD-119).

Tests: `pytest -q tests/demo`.

## 4. Explain-it-back

| Member | Files explained | Initials | Date |
|---|---|---|---|
| Ayes | | pending initials | |
| Andre | | pending initials | |
| Ecie | | pending initials | |
