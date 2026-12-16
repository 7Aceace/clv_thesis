# DEMO-UI handover

Status: stub. FX-1 option b and UI-1 to UI-9 are initialled by all three (7 December 2026), and so is SC-1 (pull request 38). FX-1 is amended for seller data (SD-117 to SD-119), and UI-10 to UI-12 are added, initialled by all three on 9 December 2026 (`DECISIONS.md` Section 4). UI-13 (the before-and-after rows) and UI-14 (each step held 5 seconds) are Accepted, initials of all three pending (`DECISIONS.md` Section 5). UI-15 (the upload of a public dataset on any laptop) is Accepted, initials of all three pending (`DECISIONS.md` Section 6), and so is UI-16 (the before-and-after rows after a public upload, Section 7). This file fills in when the code pull request, pull request 36, merges.

## 1. What it is

A read-only demo viewer for the 50 percent defense. The synthetic pages show the Stage 1 report and the CDNOW gate table on any member's laptop; on a custodian laptop only, the seller pages show a hashed extract or a live upload of `ato` or `joenel` (UI-10 to UI-12, SD-117 to SD-119). It is for the defense on Wed 16 or Thu 17 December 2026 (day to be confirmed). It merges by the frontend lock, Saturday 12 December 2026, 22:00 (SC-1, as amended on 9 December 2026), or is dropped (SC-1, FX-1). Not S4.6, not Figure 3.8 (`docs/stages/demo/DECISIONS.md`, UI-1).

## 2. Code map

| File | Job | Basis |
|---|---|---|
| `src/clvpipe/demo/source.py` | Refuses other datasets and the default folders; reads the newest Stage 1 run and its report when it succeeded (SD-113) and the gate rows through `require_gate`, read-only; loads the builder by path, builds the export and runs Stage 1; `sample_rows` reads five consecutive rows of an export file the newest run read and the main file's lines of the same orders, the key cut to 12 characters | UI-3 to UI-8, UI-13 |
| `src/clvpipe/demo/figures.py` | The figures and their report fields | UI-5 |
| `src/clvpipe/demo/progress.py` | Marks the steps of a run from the Stage 1 log lines; holds each step running for at least 5 seconds while the pipeline waits; shows the five rules as sub-steps of cleaning (UI-17) | UI-5, UI-14, UI-17 |
| `src/clvpipe/demo/app.py` | The page; on Pipeline run, the steps in rows that keep their size and the "Before and after Stage 1" card | UI-1, UI-5, UI-6, UI-9, UI-13, UI-14, UI-15, UI-16, UI-17 |
| `src/clvpipe/demo/public.py` | Takes the published file of `online_retail_ii` (and `pakistan` once SD-86 is in) into the demo folder after checking its name and pinned SHA-256, with no guard, runs Stage 1 on it and shows the run by hash prefix; after the run, five rows of the workbook and the lines of the same invoices and stock codes, read up to those rows only | UI-15, UI-16 |
| `src/clvpipe/demo/__main__.py` | Starts Streamlit on 127.0.0.1 with usage statistics off | UI-9 |

## 3. How to run

Requirements: a clean Git checkout of `defense-50` installed with `pip install -e .` (a Stage 1 run refuses outside a checkout, `core.registry.git_state`); the CDNOW file in the demo folder for the gate panel. The seller pages run only on a custodian laptop (SD-119), with the viewer started from a plain terminal with `CLV_CUSTODIAN=1`.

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

Keep both demo folders on the Linux file system. Under WSL, a folder on a Windows drive (`/mnt/c/...`) shows every file as 777, and Stage 1 then refuses to write the dataset key (CONTRIBUTING Section 2); found while previewing UI-13 on 10 December 2026. A build takes about 30 seconds, because each step is held 5 seconds (UI-14).

Public upload (any laptop, no guard; UI-15): press "Upload a dataset" in step 1, choose `online_retail_ii`, add the published `online_retail_II.xlsx` and press "Start". A file whose SHA-256 differs from the one pinned in its config is refused before anything is written. The run takes about two minutes. Under the steps, the "Before and after Stage 1" card shows five rows of the workbook and the same lines after Stage 1 (UI-16); the rows come from the `Year 2009-2010` sheet, and each "Show 5 other rows" takes 2 to 25 seconds, up to a minute when a pick is made again. Pakistan is listed as not offered until SD-86 is implemented.

## 4. Explain-it-back

| Member | Files explained | Initials | Date |
|---|---|---|---|
| Ayes | | pending initials | |
| Andre | | pending initials | |
| Ecie | | pending initials | |
