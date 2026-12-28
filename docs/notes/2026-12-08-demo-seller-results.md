# 2026-12-08 DEMO-UI Seller results from a hashed extract, and a raw seller upload

Stage: demo   Driver: Ayes   Reviewer: Ecie   Branch: `feature/demo-ui-local`   PR: into `feature/demo-ui`   Tag: none

Status: reference for Ecie, who builds DEMO-UI into `feature/demo-ui` (pull request 36); pull request 41 is not for merge. SD-117 to SD-119 are initialled by all three (pull request 37, not merged: Andre's rows in his own commit `8929756`, Ecie's entered by Ayes at her request and confirmed by her on pull request 37). UI-10 to UI-12 and the amendment of FX-1 conditions 5, 6 and 8 are on pull request 33: Accepted, initialled by Ecie, Ayes's initials pending, and Andre's row records an objection to UI-11 and FX-1 condition 5 (`6388850`).

## What changed, in plain words

The group decided that the panel sees the actual figures of the seller datasets, customer by customer, with customers hashed (SD-117). On Ayes's laptop, which holds the recorded run, a new command writes a hashed extract of that run, and the viewer shows it on a new "Seller results" page. The custodian guard does not change: the command passes it, and the Seller results page reads the extract only, never the raw export, the main file of a seller or the key.

## The raw upload (SD-118, UI-11)

The group decided that the defense shows the pipeline ingesting a raw seller export and hashing it inside the pipeline (SD-118), on any of the three members' laptops, each a custodian laptop for the defense (SD-119). The "Seller upload" page takes the Seller Centre export of `ato` or `joenel`. The member at the laptop starts the viewer from the plain terminal with `CLV_CUSTODIAN=1`. The browser reads the files first; the guard, unchanged, then asks for the dataset ID in that terminal, and nothing reaches the disk before it. A confirmation holds for that dataset until the viewer stops (`core/guard.py`). The dates in the file names must cover the declared range (UI-12). The files go owner-only into `local/<id>/raw/` of the demo folder, and Stage 1 runs on them: it hashes every buyer with the demo folder's own key and writes the main file, the sealed file and the report there. The page shows the report and the hash prefixes read from that main file through a read-only connection, never a raw row, and never opens the sealed file. The demo folder carries a `.clvpipe-demo` marker, and an unmarked folder that holds `local/` is refused, so an upload never writes next to the recorded runs.

## Files

| File | Change | What it holds |
|---|---|---|
| `src/clvpipe/demo/local.py` | New | `write_extract` (guard, then the newest succeeded Stage 1 run, read-only, to `extracts/<id>.json`) and `read_extract` (the fixed shape, or a refusal); `ingest_upload` and `seller_view` for the raw upload; `check_upload_coverage` for the file names of an upload (UI-12) |
| `src/clvpipe/demo/source.py` | Changed | `demo_folders` marks the demo folder and refuses an unmarked one that holds `local/` (UI-4 as amended by UI-11) |
| `tests/demo/test_ui_11_seller_upload.py` | New | UI-11, UI-12 and SD-118 |
| `tests/demo/test_ui_3_refused_datasets.py`, `test_ui_4_demo_folders.py` | Changed | No uploader on the synthetic steps; the marker rule |
| `src/clvpipe/demo/__main__.py` | Changed | `extract --dataset <id> --to <folder>`; exit codes of the refusal, class name only for any other error (SD-14) |
| `src/clvpipe/demo/app.py` | Changed | The "Seller results" page with its own banner, opened from steps 1 and 2; the "Seller upload" page with the one uploader, opened from step 1 |
| `tests/demo/test_ui_10_seller_extract.py` | New | UI-10 and SD-117 |
| Demo `HANDOVER.md` | Changed | Both kinds of page, the code map, what each page reads and writes, and the steps on each laptop |

The records are not part of this branch: UI-10 to UI-12, the changes to UI-1 to UI-9 (Section 2.1), the amendment of FX-1 and its sign-off reach `main` through pull request 33. `DECISIONS.md`, `FREEZE_EXCEPTION.md` and the plan note stay as on `feature/demo-ui` at `72ea817`.

No change to `clvpipe.core`, a stage package, the schema or the configs (FX-1, condition 1).

## What the extract holds

The Stage 1 report of the newest succeeded run (counts, dates and hash prefixes, T1.26) and, for each customer of the `selection` and `reporting` calibration splits: the first 12 characters of the keyed hash, `split_id`, `x`, `t_x` and `t_cal` in weeks, and `m_x_amt` in the dataset's currency. Nothing from the sealed file, so Rule S holds before the freeze. The command refuses to write when a full key would appear in the file, and when two customers of a split share a prefix.

## Tests

- `tests/demo` holds 81 tests (67 before UI-12), and all pass. Removing the guard call from `write_extract` or `ingest_upload` fails a test; writing full keys fails every UI-10 test.
- `pytest -q -m "not local_data"`, `ruff format --check .`, `ruff check .` and `lint-imports` pass.
- Not run on `ato`, and the live guard prompt is not tested: a development session never passes the guard (CONTRIBUTING Section 1, rule 2). The tests play a passed guard as the Stage 1 tests do. The custodian's first upload and first extract are the check.

## Decisions used

- SD-117 to SD-119 (Stage 1 `DECISIONS.md`, Sections 18.4 to 18.9, pull request 37): customer-level results of a seller dataset may be shown, hashed; a raw export may be uploaded and hashed live; each member's laptop is a custodian laptop for the defense.
- UI-10 to UI-12, the changes to UI-1, UI-3, UI-4, UI-5 and UI-8, and the amendment of FX-1 conditions 5, 6 and 8 (pull request 33). UI-3 keeps the synthetic build box without an upload; UI-4's `local/` refusal becomes the marker rule.
- SD-14, SD-41 (the guard), SD-117 (12-character customer prefixes; SD-89 covers file hashes only), D1.4 and SD-16 (coverage is the declared range), T1.26.

## Next

- Stage 2 figures per customer (fitted model, P(alive), expected purchases, CLV) join the extract once S2.3a writes `forecast` rows and the C2 run of `ato` exists.
- Kit v3 (pull request 40, `7340522` and `e4659b7`) puts the seller pages in part 7: the customers by hash prefix and a live upload on the presenting member's custodian laptop. The deck follows the kit.

## Built into `feature/demo-ui` (8 December 2026)

Ecie copied the code, tests, HANDOVER and this note from `feature/demo-ui-local` at `bd87545` into `feature/demo-ui` (pull request 36), after merging pull request 33 (`cc430d6`), whose records replace the two FX-1 amendments and Sections 4 and 5 of that branch. The fixes of the review of pull request 41:

1. The customer table is a static `st.table` in hash-prefix order, so nobody can re-sort it by spend (review item 2).
2. The upload banner says to stop the viewer when the demo ends, because the guard stays open for the process (item 3).
3. The `Basis:` lines cite SD-117 for customer prefixes; SD-89 covers file hashes only (item 4).
4. The column labels and caption follow `stage1/features.py`: weeks are 7-day periods, and `t_x` runs from the first purchase to the last (item 5).
5. HANDOVER: the status line says what is initialled and what is pending, and a Windows note explains "owner-only" (items 6 and 8).
6. UI-12: `ingest_upload` reads the first and last day from every `Order.completed.<YYYYMMDD>_<YYYYMMDD>` file name and refuses, before anything is written, a name of another form, a gap, a late start, an early end, a file outside the declared range, or two files with the same start. Coverage of a local dataset is its declared range (D1.4), so a missing monthly export would otherwise count as a complete month with no orders. The UI-11 tests now upload the two synthetic windows under Seller Centre names, and new UI-12 tests cover each refusal.

The real `ato` exports cover exactly 1 July 2020 to 20 November 2026, the range declared in `config/datasets/ato.yaml` (reported by Ecie, 8 December 2026), so the live upload is the monthly files from `Order.completed.20200701_20200731` to `Order.completed.20261101_20261120`, and `ato.yaml` stays as it is.

Later on 8 December 2026, after Ayes's review of pull request 37 (item 2): the module docstring of `local.py` said no order ID or province exists in the main file. Both do (`order_header.order_id`, `line_item.delivery_province`); the outcome holds because the extract reads `customer_calib` only. The docstring now gives that reason. The page banner was already right: it speaks of the extract.

Checks on 8 December 2026: `ruff format --check .` and `ruff check .` (ruff 0.17.6) pass. The coverage check was run by hand on 14 sets of file names. `pytest` and `lint-imports` were not run on Ecie's laptop, which has no project environment; CI is the first full run.

## This branch brought up to date (8 December 2026)

`feature/demo-ui-local` holds the code, tests, HANDOVER and this note as built into `feature/demo-ui` at `fc7e32a`, with the review fixes and UI-12 above, and no longer changes the records (Files, above). It adds the following, for Ecie to copy into pull request 36 by the frontend lock:

1. **One custodian per laptop (SD-119).** Every member's laptop is a custodian laptop, so no text speaks of the custodian's data folder or terminal as if there were one (review of pull request 37, 8 December 2026, item 9). `source.py` says "a real data folder" in the docstrings of `demo_folders` and `claim_demo_folder`, in the refusal message and in the marker file; the docstrings of `test_ui_4_demo_folders.py`, `test_ui_10_seller_extract.py` and `test_ui_11_seller_upload.py` follow. No test asserts these words.
2. **What the upload opens (Andre's objection on pull request 33, `6388850`).** The `ingest_upload` docstring, HANDOVER and this note say that the upload runs Stage 1 on the raw export, that Stage 1 writes the main file and the sealed file of the demo folder, that the page reads that main file through a read-only connection, and that no page opens the sealed file.
3. **The order of the upload and the guard (review of pull request 37, item 5).** The browser reads the files first; the guard asks before anything reaches the disk, and its confirmation holds for that dataset until the viewer stops.
4. **What UI-12 checks.** The dates in the file names, not the rows inside the files; the upload banner and HANDOVER say so.
5. **HANDOVER.** "What it is" and the code map describe both kinds of page, a paragraph says what each page reads and writes, and the status line gives the initials as they stand.

Checks on 8 December 2026, in a clean clone of this branch: with the tests of `fc7e32a` and the earlier code, 17 tests failed as expected (three tests of the static table, 13 UI-12 cases without `check_upload_coverage`, and the gap test). With the code, `pytest -q -m "not local_data"` gives 806 passed and 2 skipped (the Pakistan data is not downloaded), and `ruff format --check .`, `ruff check .` and `lint-imports` (4 kept, 0 broken) pass.

## Layout of 9 December 2026, design C (Ecie)

Layout and navigation only, after Ecie's design file "Customer Intelligence Dashboard combined layout (C)" (pages Ingestion, Pipeline run, Results report and Error state). No decision changes. The code reads and writes what it did before; the only new code paths are two callbacks, `on_built` in `source.build_and_run` and `on_written` in `local.ingest_upload`, called after the export is written so the run page can mark the first step done. The design's sample numbers are not used: every value on screen is a report field with its `source:` line (UI-5).

The flow, on both starts:

1. **Ingestion** (a normal start), or **Upload your orders** (a start with `CLV_CUSTODIAN=1`). The build card has the seed and one button, "Build the synthetic export". The upload card has the dataset, the one uploader with its Browse button in the middle, and "Start" in the middle under it. Start with no file chosen says "Choose at least one Seller Centre export file, then press Start." under the button and stays on the page.
2. **Pipeline run** builds the export, or takes the upload, and runs Stage 1. Six steps go Waiting, Running, Done or Failed when the pipeline logs that each one ended (`src/clvpipe/demo/progress.py`). The page reads the existing Stage 1 log lines, takes no number from them, and uses no timer or simulation. After the run each step shows its value from the report. A refusal marks the running step Failed and shows the red error card; a refusal before the export was written marks "Ingest file" failed in the step bar.
3. **Results report** shows the report cards: Key figures, Cleaning ledger with the rules in the words of `stage1/clean.py`, Complete months and splits, and Run. The synthetic path adds the CDNOW gate and the model results as not built yet; the upload path adds the Customers card by hash prefix and shows no gate. A sidebar links to each card.

| From the design | In the viewer | Rule it keeps |
|---|---|---|
| Dark top bar with the app name | Kept, with the pill "Demo viewer" and "Stage 1 pipeline · demo runs only" | UI-1 |
| Amber "Demo only" strip under the top bar | Kept as a strip under the top bar, with the full UI-8 banner text. "Demo only." leads it on the synthetic pages only; the seller pages carry their own banner. With the sidebar open, the strip runs to the right of the sidebar | UI-8, UI-10, UI-11 |
| Step bar: Ingest file, Run pipeline, Results report | Kept. A step is ticked only after it happened; Ingestion ticks nothing | UI-5 |
| Ingestion with a drop zone | The synthetic build card takes no file. The drop zone is on the upload page only, on a custodian start | UI-3, UI-11 |
| Pipeline run with a timed progress | Live steps from the Stage 1 log lines; no timer, no simulation; the numbers appear after the run, read from the report | UI-5; 3.3.5 |
| Results report with sample key figures, "Rows after cleaning −10.8%", "Data-quality gate passed" | Report fields only, each with its field. No percentage is computed. The only gate shown is the CDNOW gate | UI-5, UI-6 |
| Sidebar: Ingestion, Pipeline run, Results report, section links, "Last run" box | Kept as text links. The section last jumped to is marked, by CSS only. "Quality gate" is the CDNOW gate. The run box shows the run ID with its field, not "Gate passed" or a clock time. "Pipeline run" in the sidebar shows the steps of the newest run and never builds | UI-5, UI-6 |
| Forecast and Model results | Shown as "not built yet", with no value | UI-6 |
| Error state with an error code | The red card with the refusal as the pipeline words it, and no code: the pipeline has none. A local refusal names dates only, never a file | UI-11, UI-12, SD-110 |
| Fonts from Google Fonts | System fonts only | UI-9 |

Buttons: none carries an arrow.
- The main buttons (Build the synthetic export, Start, Open results report, and the upload's Browse) are filled in `#031e4a` and sit at the bottom right of their card or page; Start and Browse sit in the middle of the upload card.
- "Back to step 1" is a text link under the page title. On Pipeline run it is greyed while the run goes on, since a click would stop the run.
- "Upload a seller export", "Use the synthetic export" and "Seller results" are text links at the top right of the title:
  - "Upload a seller export" shows on a custodian start only: on any other start the guard refuses every upload.
  - "Seller results" shows only when the demo folder holds an extract.
  - None shows on Pipeline run.

Removed: "Open results report" on Ingestion. No rule asked for it, and UI-3 gives step 1 one button, "Build the synthetic export". The results open from Pipeline run, after a run.

Tests:
- `tests/demo/test_ui_3_run_progress.py` (new) checks the steps against the log lines, and a real build that ends them in order.
- `test_ui_5_viewer.py` covers:
  - one button on step 1;
  - the build on the run page;
  - nothing ticked on step 1;
  - the cards;
  - the sidebar links and run ID;
  - the sidebar Pipeline run, which never builds;
  - a refused build.
- `test_ui_11_seller_upload.py` covers:
  - the links on step 1;
  - a refused upload;
  - Start with no file;
  - a real upload through the run page;
  - the results after an upload.

In WSL, `pytest -q tests/demo` gives 99 passed, `pytest -q -m "not local_data"` gives 923 passed and 1 xfailed (the Pakistan file, which waits for D1.2), and `ruff format --check .`, `ruff check .` and `lint-imports` (4 kept, 0 broken) pass.

This layout can still change by the frontend lock, Saturday 12 December 2026, 22:00 (SC-1, as amended on 9 December 2026). A change that keeps to the rules above is a layout change and needs no new decision; a change that would show a value that is not a report field, a fit, a forecast or a segment, or take a file on the synthetic steps, needs a decision initialled by all three first.

## Dates brought to the SC-1 amendment (10 December 2026)

The SC-1 amendment of 9 December 2026 is decided: Ayes, Andre and Ecie initialled it, and pull request 46 merged it into `main`. The backend lock is Friday 11 December 2026, 22:00, and the frontend lock is Saturday 12 December 2026, 22:00; the recorded runs, G1 and G2-D move to Saturday 12 December. This note, the demo-UI plan note, `DECISIONS.md` (the status line, UI-8 and the dates under Section 3), `FREEZE_EXCEPTION.md` (Needed by, Context and conditions 2 and 3) and `HANDOVER.md` now give these dates, with no condition. The comment at the top of `src/clvpipe/demo/progress.py` names the backend lock of SC-1 instead of its old date. The dates of 7 December stay where a line records what was decided then. No code or test changes.
