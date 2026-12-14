# DEMO-UI handover

Status: code in review (`feature/demo-ui`, pull request 36). FX-1 option b and UI-1 to UI-9 are initialled by all three (7 December 2026), and so are SC-1 (pull request 38, merged) and the SD-116 amendment (pull request 37). SD-117 to SD-119 are initialled by all three (pull request 37, not merged). The FX-1 amendment of 8 December 2026 for seller data, UI-10, UI-11 and UI-12 are Closed, initialled by all three on 9 December 2026 (`DECISIONS.md`, Section 4, pull request 33), after the records were changed for Andre's objection to UI-11 (`6388850`, cleared in `725a1ef`); Ayes's row records a wording objection to the FX-1 "Manuscript basis". UI-13 to UI-16 are Accepted, initials of all three pending (Sections 5 to 7). The seller pages come from Ayes's reference branch (pull request 41, `bd87545`) with the fixes of its review. It merges only after pull request 33, by the frontend lock, Saturday 12 December 2026, 22:00 (SC-1, as amended on 9 December 2026), or is dropped (FX-1, condition 3).

## 1. What it is

A read-only demo viewer for the 50 percent defense on Wed 16 or Thu 17 December 2026 (day to be confirmed), with two kinds of page. The synthetic pages show the Stage 1 report of a synthetic run and the CDNOW gate table on any member's laptop. They follow three pages, after Ecie's design C (`docs/notes/2026-12-08-demo-seller-results.md`, "Layout of 9 December 2026"): "Ingestion" builds the synthetic export and takes no file, "Pipeline run" runs Stage 1 and marks each step as the pipeline logs it, and "Results report" shows the report figures with a sidebar. The seller pages run on a custodian laptop only and show `ato` or `joenel`, every customer hashed: "Seller results" reads the extract written from the recorded run (UI-10), and "Seller upload" takes the raw Seller Centre export and runs Stage 1 on it (UI-11, UI-12), the one uploader of the viewer (SD-117 to SD-119). It is not S4.6 and not Figure 3.8 (`docs/stages/demo/DECISIONS.md`, UI-1).

Which backend function each screen calls, which backend output reaches which screen, and what is built and still to build up to Stage 4: `docs/stages/demo/BACKEND_FRONTEND_MAP.md` (14 December 2026). Give it first to an assistant working on the viewer.

## 2. Code map

| File | Job | Basis |
|---|---|---|
| `src/clvpipe/demo/__init__.py` | Package docstring: what the viewer is and is not | UI-1 |
| `src/clvpipe/demo/source.py` | Refuses every dataset except `synthetic` and `cdnow` before reading its config, and the default data and secrets folders; marks the demo data folder with `.clvpipe-demo` and refuses an unmarked folder that holds `local/` (`demo_folders`, `claim_demo_folder`); reads the newest Stage 1 run and its report only when that run succeeded and the file is the one it recorded (SD-113); reads the gate rows of the pass `stage2.gate.require_gate` accepts, or refuses with its reason; loads the S1.2 builder by path; builds the synthetic export and runs Stage 1, refusing when the export folder holds a file outside the builder's `FILES`; `sample_rows` reads five consecutive rows of an export file the newest run recorded (its hash must still match) through the column map, and the `line_item` rows of the same orders with the key cut to 12 characters, and says for each row whether its order was kept, removed or sealed | UI-3 to UI-8, UI-11, UI-13 |
| `src/clvpipe/demo/figures.py` | Each figure on screen as a label and a field of the Stage 1 report; no figure is computed | UI-5 |
| `src/clvpipe/demo/app.py` | The page. "Ingestion": the build card with its one button, "Build the synthetic export". "Upload a dataset" (step 1 on every start): the public datasets on every start, `ato` and `joenel` on a custodian start only (UI-15), the one uploader and "Start"; Start with no file stays on the page and says so. "Pipeline run": builds or takes the upload, runs Stage 1 and marks six steps as the pipeline logs them, each shown running for at least 5 seconds, in rows that keep their size (`_step_rows`), then each step's value from the report and, after a synthetic run or a public upload, the "Before and after Stage 1" card with "Show 5 other rows" (UI-13); a refusal shows its reason under the failed step, the title ("Error: ...") in red and the refusal in near-black, one block at one size (`_step_error`); "Failed" is bold red text like "Done". A focused dropdown is drawn in the step bar's blue, the theme colour that `python -m clvpipe.demo` sets. "Results report": the report cards (key figures, cleaning ledger, complete months and splits, run), each figure with its `source:` line, a sidebar with links to them; the CDNOW gate and the model placeholders after a synthetic run, the customers by hash prefix after an upload. "Seller results": the extract's report and its customers by hash prefix in a static table. The customer table draws 50 rows at a time with a page number (`customer_page`), because a public upload holds tens of thousands of customers. "Back to step 1" is a text link under the title, greyed while a run goes on. Refuses to render unless the server listens on 127.0.0.1 with usage statistics off | UI-1, UI-3, UI-5, UI-6, UI-8, UI-9, UI-10, UI-11, UI-12, UI-13, UI-14, UI-15, UI-16 |
| `src/clvpipe/demo/progress.py` | Marks the steps of a run done from the existing Stage 1 log lines (logger `clvpipe.stage1`), with no number taken from them and no simulation; before a step is marked done the pipeline waits until it has been shown running for at least 5 seconds (`MIN_STEP_SECONDS`, `hold`, `end`); while the cleaning step runs it shows the five rules as sub-steps with their own state, each held running for at least 1 second (UI-17) | UI-5; UI-14; 3.3.5, UI-17 |
| `src/clvpipe/demo/__main__.py` | Starts Streamlit on 127.0.0.1 with usage statistics off; accepts `--server.port=<n>` only; `extract --dataset <id> --to <folder>` writes the seller extract | UI-9, UI-10 |
| `src/clvpipe/demo/local.py` | Writes the hashed extract of a local dataset after the custodian guard (`write_extract`), and reads it back for the page, refusing any other shape (`read_extract`); takes a raw upload of a local dataset into the demo folder after the guard and runs Stage 1 on it (`ingest_upload`), and shows that run hashed (`seller_view`); refuses an upload whose `Order.completed.<first>_<last>` file names leave a day of the declared range uncovered (`check_upload_coverage`) | UI-10, UI-11, UI-12, SD-117, SD-118 |
| `src/clvpipe/demo/public.py` | Takes the published file of a public dataset (`online_retail_ii` or `pakistan`; Pakistan offered since 14 December 2026, SD-86 being in) into the demo folder after checking its name and the SHA-256 its config pins, with no guard, and runs Stage 1 on it (`ingest_public`); shows that run by hash prefix (`public_view`); `offered` lists what the page offers and `WAITING` says why a dataset is held back; after the run, five rows of the uploaded file and the lines of the same orders and stock codes, streaming a workbook sheet up to those rows only, or a CSV twice and never whole, skipping its comma-only records (`sample_rows`, `streamed_window`, `_csv_window`) | UI-15, UI-16 |
| `tests/demo/test_ui_3_refused_datasets.py` | Other datasets refused before their config is read; a foreign file refuses the build, also inside `fixtures/`; the builder loads by path without changing `sys.path`; no upload widget on the synthetic steps (the one uploader is on the Seller upload page, UI-11) | UI-3, UI-11 |
| `tests/demo/test_ui_3_run_progress.py` | The steps follow the log lines; a real build ends them in order | UI-5 |
| `tests/demo/test_ui_4_demo_folders.py` | The demo's own folders required; the defaults refused; an unmarked folder that holds `local/` refused, a marked one may hold it | UI-4, UI-11 |
| `tests/demo/test_ui_5_viewer.py` | The page through `streamlit.testing.v1.AppTest`: both steps, every figure equal to its report field, no customer key or 64-character hash on screen, the main file unchanged by viewing, the server-option refusal; the gate rows of the accepted pass, and a refused gate shown with its reason | UI-5 to UI-9 |
| `tests/demo/test_ui_10_seller_extract.py` | The extract holds the report and one prefixed row per customer, no full key, owner-only; a local dataset meets the guard before any file; gate datasets and foreign targets refused; the page refuses other shapes and shows prefixes only | UI-10, SD-117 |
| `tests/demo/test_ui_11_seller_upload.py` | The upload is written owner-only into the demo raw folder; Stage 1 hashes every buyer with the demo key; the view holds prefixes only; the guard refuses before anything is written; only `ato` and `joenel`, only export files; a real data folder is refused; one uploader, on the Seller upload page; the customer table is static and in prefix order; file names that leave a gap, start late, end early, fall outside the declared range or are not Seller Centre names are refused before anything is written | UI-11, UI-12, SD-118 |
| `tests/demo/test_ui_13_before_after.py` | The same pick gives the same five rows; only the six chosen export columns and no planted personal value; the rows below are the main file's lines of those orders with a 12-character key and no 64-character hash; each row's outcome matches the main file and the cutoff, and 60 picks reach all three; the rows match the export file; the sample opens no sealed file, only read-only connections, and changes no file; a changed export refuses; the card on the page and its button; no card after an upload | UI-13 |
| `tests/demo/test_ui_14_step_hold.py` | A fast step waits for the rest of its 5 seconds, a slow one does not; each step is timed from the end of the one before; a done step is not held again; the handler waits before the step is marked done | UI-14 |
| `tests/demo/test_ui_15_public_upload.py` | Other IDs are refused before their config is read; a wrong name, a wrong hash, two files or none write nothing; the page offers the public datasets without the guard and the seller ones only with it; a real Online Retail II upload (`public_data`, `slow`) | UI-15 |
| `tests/demo/test_ui_16_public_sample.py` | The streamed rows are five consecutive rows of the shown columns, on both sheets up to the last row; a missing column or a CSV is refused; the card after a public upload reads the workbook once per pick; a seller upload still shows no raw row | UI-16 |
| `tests/demo/test_ui_17_run_page.py` | The rules wait before cleaning, are done after it, and while it runs each logged rule is done and the next runs, held 1 second; Done, Waiting and Failed are plain text, Running keeps its pill | UI-17 |
| `tests/demo/conftest.py` | Sets the step wait to 0 for every demo test | UI-14 |
| `pyproject.toml` | `clvpipe.demo` in the sealed-file contract; "no pipeline package imports the demo viewer" | UI-7 |

The synthetic pages read only the `run` and `artifact` rows of the synthetic main file, the report JSON of the newest run, for the before-and-after card (UI-13) five rows of an export file that run read and the `line_item` and `split` rows of the main file for those orders, and, after `require_gate` accepts a pass, the `gate_check` rows of that pass, all through read-only connections. The build button writes, inside `public/synthetic/` of the demo folder, the export, the main file, the sealed file (through `stage1.splits`), the dataset key and the reports (FX-1, condition 5).

The Seller results page reads `extracts/<id>.json` of the demo folder and nothing else (UI-10). The Seller upload page writes the uploaded export into `local/<id>/raw/` of the demo folder and runs Stage 1 on it (`stage1.pipeline.run`), which writes there the main file, the sealed file (through `stage1.splits`) and the reports, and the demo key into the demo secrets folder. The page then reads the `run`, `artifact` and `customer_calib` rows of that main file and the report JSON of its newest run, through a read-only connection (`seller_view`). A public upload (UI-15) does the same in `public/<id>/raw/` of the demo folder, after checking the file against its pinned hash, and the page reads the same rows (`public_view`). No page opens a sealed file: only `stage1.splits` writes it, and the post-run check of Stage 1 hashes its bytes (UI-7, SD-112).

## 3. How to run

Requirements: a clean Git checkout of `defense-50` installed with `pip install -e .` (a Stage 1 run refuses outside a checkout, `core.registry.git_state`); the CDNOW file in the demo folder for the gate panel. The synthetic steps run on any member's laptop; the Seller results page runs on Ayes's laptop, which holds the recorded run, and the Seller upload page on any of the three members' custodian laptops (SD-119), each with the network off (UI-10, UI-11).

On a custodian laptop, every time the seller pages are used (FX-1, condition 6 as amended):

1. The network is off for the whole time the viewer runs.
2. The upload is made in a private browser window with no extensions and no sync.
3. The viewer is stopped with Ctrl+C in its terminal as soon as the demo ends, because the guard's confirmation lasts for the whole process (`core/guard.py`).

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

Press "Build the synthetic export"; the "Pipeline run" page runs Stage 1, about 30 seconds with the 5-second hold of each step (UI-14). When it ends, press "Open results report". A dirty working tree refuses the build unless `CLV_DEMO_ALLOW_DIRTY=1` is set; the run row then records the tree as dirty (UI-8). Runs started here, and the demo folder's gate run, are demo runs and are never cited.

Seller results (Ayes's laptop, which holds the recorded run, network off; SD-117, UI-10). Stage 1 of the seller dataset has run under the Real Data Protocol. In Ayes's plain terminal, with the real data folder:

```text
export CLV_CUSTODIAN=1              # this terminal only
python -m clvpipe.demo extract --dataset ato --to ~/clv-demo-data
```

Type the dataset ID at the guard. Then start the viewer as above, with `CLV_DATA_DIR=~/clv-demo-data`, and open "Seller results" from step 2. Delete `~/clv-demo-data/extracts/` after the defense.

On Windows, "owner-only" (`0o600`, `0o700`) is not applied: a file or folder takes the permissions of the folder it is in. Keep the demo folders under your own user profile (for example `C:/Users/<you>/clv-demo-data`), which only your account can read, and keep the laptop's disk encryption on (SD-119). Stop the viewer with Ctrl+C in its terminal when the demo ends; until then the guard stays open for that viewer.

Seller upload (any member's custodian laptop, network off; SD-118, SD-119, UI-11). The raw export reaches the laptop on an encrypted USB drive handed over in person, never through a cloud drive, chat or email. FX-1 condition 6, as amended, applies every time: the network stays off while the viewer runs; the upload is made in a private browser window with no extensions and no sync; and the viewer is stopped with Ctrl+C as soon as the demo ends. In that member's plain terminal, opened from the operating system with editor integrations and automation tools closed, with the demo's own folders, never `~/thesis-data` or `~/thesis-secrets`:

```text
export CLV_CUSTODIAN=1 CLV_DATA_DIR=~/clv-demo-data CLV_SECRETS_DIR=~/clv-demo-secrets
python -m clvpipe.demo              # opens on "Upload a dataset" (CLV_CUSTODIAN=1)
```

Choose `ato`, add every monthly Seller Centre export (`Order.completed.<YYYYMMDD>_<YYYYMMDD>.xlsx`, from the declared start to the declared end of `config/datasets/ato.yaml`, none missing; UI-12 checks the dates in the file names, not the rows inside the files), press "Start", and type `ato` at the guard in the terminal. When the run ends, press "Open results report". The run uses the demo folder's own key, so its hash prefixes differ from the recorded run; its counts match the recorded run when the files are the same. Each laptop has its own demo key, so the same buyer has a different prefix on each laptop; compare prefixes on one laptop only. After the defense, each member deletes the raw export, `~/clv-demo-data/local/` and `~/clv-demo-secrets/` on their laptop, the USB copy is wiped, and the dates go in the Stage 1 CHECKLIST (SD-119).

Public upload (any member's laptop, no guard; UI-15). Download the published file named in `config/datasets/online_retail_ii.yaml` (`online_retail_II.xlsx`, UCI) and start the viewer as above, without `CLV_CUSTODIAN`. Press "Upload a dataset" in step 1, choose `online_retail_ii`, add the file and press "Start". A file whose SHA-256 differs from the pinned one is refused before anything is written. The run takes about two minutes. Under the steps, the "Before and after Stage 1" card shows five rows of the workbook and the same lines after Stage 1 (UI-16); the rows come from the `Year 2009-2010` sheet, which holds the main file's window, and each "Show 5 other rows" takes 2 to 25 seconds, up to a minute when a pick lands after the cutoff and is picked again. About 4 picks in 10 show no after line: rows without Customer ID, removed by R1, and the page says so. Pakistan is uploaded the same way: choose `pakistan` and add `Pakistan Largest Ecommerce Dataset.csv` exactly as downloaded from Kaggle (zusmani), with the SHA-256 that `config/datasets/pakistan.yaml` pins. The run takes about a minute and a half. Its "Before and after Stage 1" card shows five records of the CSV (columns `increment_id`, `Customer ID`, `created_at`, `status`, `sku`, `qty_ordered`, `price`) and the same lines after Stage 1; the file is streamed twice and never read whole, about 4 seconds a pick on the Linux side, and a window is never taken from the 464,052 comma-only records at the end of the file. The `status` column shows why a line was removed (cancelled, refunded). Dates are read as month/day/year, as the column map reads them, so a pick after the cutoff is picked again. Identifiers are matched trimmed, as Stage 1 stores them (SD-12): the file writes some `sku` cells with a trailing space. Any member may download either file from its source: the hash check passes for every unmodified copy, and fails for a copy saved again in Excel, renamed or replaced by a newer version.

In WSL, keep `CLV_DATA_DIR` and `CLV_SECRETS_DIR` on the Linux side (for example `~/clv-demo-data`), never under `/mnt/c`: there every file shows as 777, and Stage 1 refuses to write the key.

Tests: `pytest -q tests/demo` (the real Online Retail II upload is marked `slow` and `public_data`, and skips without the file under `~/thesis-data`).

## 4. Explain-it-back

| Member | Files explained | Initials | Date |
|---|---|---|---|
| Ayes | | pending initials | |
| Andre | | pending initials | |
| Ecie | | pending initials | |
