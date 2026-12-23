# Defense Kit, version 3: Thursday 17 December 2026

Replaces `23_Defense_Kit_Dec8`. The defense presents Stages 1 and 2 of Figure 3.3: from raw exports to validated forecasts. This file holds the run sheet, the demo script with its fallback, the explain-the-code drills and the question bank. Sections 1, 2 and 5 keep the wording of version 2 except where a line below says otherwise. Dates follow `06v3_Timeline_to_Dec16_Defense` and SC-1 as amended on 12 December 2026.

## 1. What the group claims on the day

1. The pipeline ingests real seller exports and public benchmarks under the rules of Tables 3.3 and 3.4, pseudonymizes buyers before anything is stored, and accounts for every removed row.
2. The model code reproduces the published CDNOW estimates within 1 percent, and no other dataset can be fitted without that check passing on the same code.
3. The transaction models are selected and frozen before the reporting holdout is opened, and their reporting-origin accuracy is measured against two naive baselines.
4. Stages 3 and 4 are fully specified, with a dated plan to 14 March 2027.

Every claim points to a test or a report. Nothing is claimed that a test does not back. A claim whose part was cut (Timeline v3, Section 5) is dropped from the deck, not softened.

## 2. Run sheet (adjust to the time the panel gives)

| Part | Presenter | Minutes | Content | Evidence on screen |
|---|---|---|---|---|
| 1 | Ayes | 3 | Problem, gap, the four-stage pipeline | Master Spec Section 1 diagram |
| 2 | Ecie | 3 | Data sources, consent, NDA, the privacy boundary | Master Spec Sections 4.4 and 8; Table 3.2 |
| 3 | Ayes | 5 | Stage 1 walkthrough with the worked example; live run on Online Retail II | Stage 1 HANDOVER Section 3; Stage 1 report. If the demo viewer merged, the synthetic report in the viewer (one minute, inside the five) |
| 4 | Andre | 4 | The CDNOW gate; live run | Gate table |
| 5 | Andre | 3 | Fits, forecasts, baselines | Stage 2 report |
| 6 | Ayes | 3 | Selection, freeze, the sealed holdout, reporting accuracy | Freeze record; Stage 2 report |
| 7 | Ecie | 2 | `ato` results as SD-116 to SD-119 and the NDA allow | Totals copied by hand from the recorded run on `backend-lock`. On their own custodian laptop (all three laptops are, SD-119), the member presenting uploads the raw `ato` export in the viewer's Seller upload page and Stage 1 hashes it live (SD-118; the demo folder's own key, so the recorded run is not touched), then the Seller results page shows the customers by hash prefix (SD-117). Ayes runs `stage1 report --dataset ato` and `stage1 check --dataset ato` on Ayes's laptop, which holds the recorded run, only if the panel asks to see the source. Upload every export named `Order.completed.<first day>_<last day>.xlsx` that together cover 2020-07-01 to 2026-11-20 with no day missing, normally the monthly files from `Order.completed.20200701_20200731.xlsx` to `Order.completed.20261101_20261120.xlsx` (UI-12; `config/datasets/ato.yaml`); the page refuses a partial upload. If no recorded run succeeded, the hand-copied totals are dropped; the live upload still shows the method, unless the recorded run failed because of the export itself (an unmapped status, a date format), in which case the live upload of the same files fails the same way and is dropped too |
| 8 | Ayes | 2 | Remaining 50 percent and timeline | Timeline v3, Section 6 |
| Q&A | All | | Section 5 | |

## 3. Demo script and fallback

Run on the presenter's laptop from a clean clone of `defense-50`, with public data only and the network off. The lines below are for bash (Linux, macOS, or Git Bash on Windows). In Windows PowerShell use the PowerShell lines after them; `conda activate` there needs `conda init powershell` once, before Saturday's machine check.

```text
conda activate clv-thesis
pytest -q -m "not local_data" | tail -3                  # pass count
python -m clvpipe stage1 run --dataset online_retail_ii
python -m clvpipe stage1 report --dataset online_retail_ii
python -m clvpipe stage2 gate --dataset cdnow
python -m clvpipe stage2 report --dataset online_retail_ii   # only if S2.4b delivers this command
```

The same script in PowerShell:

```text
conda activate clv-thesis
pytest -q -m "not local_data" | Select-Object -Last 3    # pass count
python -m clvpipe stage1 run --dataset online_retail_ii
python -m clvpipe stage1 report --dataset online_retail_ii
python -m clvpipe stage2 gate --dataset cdnow
python -m clvpipe stage2 report --dataset online_retail_ii   # only if S2.4b delivers this command
```

The last line stays in the script only if `stage2 report` exists on `defense-50`. On the 8 December plan it did not exist on `main`. The timed run of dress rehearsal 1 (Tuesday 15 December) removes any line whose command is missing.

**Demo viewer (only if it merged by the frontend lock).** In a second terminal, with the demo's own folders (`docs/stages/demo/HANDOVER.md`, Section 3):

```text
export CLV_DATA_DIR=~/clv-demo-data CLV_SECRETS_DIR=~/clv-demo-secrets
python -m clvpipe.demo                                      # http://127.0.0.1:8501
```

In PowerShell:

```text
$env:CLV_DATA_DIR = "$HOME\clv-demo-data"; $env:CLV_SECRETS_DIR = "$HOME\clv-demo-secrets"
python -m clvpipe.demo                                      # http://127.0.0.1:8501
```

The viewer shows the synthetic Stage 1 report built before the day. It is labelled as a demo viewer, not the Stage 4 dashboard and not Figure 3.8. For part 7 it also runs on any of the three custodian laptops (SD-119), network off, each with its own demo data folder and key: the Seller upload page takes the raw `ato` export after the custodian guard and hashes it live (SD-118), and the Seller results page shows customers by hash prefix only (SD-117).

**Part 7 on a custodian laptop (only if the seller pages (UI-10 to UI-12) merged).** Start the viewer from a plain terminal opened from the operating system, with the demo's own folders and `CLV_CUSTODIAN=1` in that terminal only (UI-11; `docs/stages/demo/HANDOVER.md`, Section 3). Upload in a private browser window with no extensions and no sync (FX-1 condition 6). The viewer opens no browser itself; open the address it prints, normally `http://127.0.0.1:8501`, in that window. Choose `ato` in the Seller upload page and type `ato` at the guard in the terminal. Stop the viewer with Ctrl+C when part 7 ends; until then the guard stays open for it.

```text
export CLV_CUSTODIAN=1 CLV_DATA_DIR=~/clv-demo-data CLV_SECRETS_DIR=~/clv-demo-secrets   # this terminal only
python -m clvpipe.demo                                      # Seller upload, then Seller results
```

In PowerShell:

```text
$env:CLV_CUSTODIAN = "1"; $env:CLV_DATA_DIR = "$HOME\clv-demo-data"; $env:CLV_SECRETS_DIR = "$HOME\clv-demo-secrets"
python -m clvpipe.demo                                      # Seller upload, then Seller results
```

Ayes writes the Seller results extract of the recorded run once, on the morning of Wednesday 16 December, in a plain terminal with the real data folder (SD-117): `export CLV_CUSTODIAN=1`, then `python -m clvpipe.demo extract --dataset ato --to ~/clv-demo-data` (in PowerShell, `$env:CLV_CUSTODIAN = "1"` first).

**Fallback.** If anything fails live, open the saved reports from the USB copy (HANDOVER_PROTOCOL Section 6) and continue. Do not debug in front of the panel. Do not open any file under `~/thesis-data/local/` on the projector; the raw export is chosen in the Seller upload page's file dialog, from a copy outside `~/thesis-data`, and never opened on screen (SD-118). If the upload fails, switch to another member's custodian laptop, or show the Seller results page of the recorded run's extract on Ayes's laptop.

**Before the day.** Each member sets up their custodian laptop before the USB hand-over on Sunday 13 December, as the Real Data Protocol, Section 2 and SD-124 say, and adds the demo folders to their editor and tool deny list (Master Specification 4.4, layer 2). On Wednesday 16 December, by 18:00, each member rehearses part 7 on synthetic data only, and every command is timed at dress rehearsals 1 and 2. The Seller upload page takes only the real `ato` export (UI-11, UI-12), so it is first used on the day; if it refuses there, follow the Fallback paragraph above. The raw `ato` export reaches Andre's and Ecie's laptops on Sunday 13 December, on an encrypted USB drive handed over in person after Ayes's recorded `ato` Stage 1 run succeeds (SD-119, SD-124). All of this happens only if the seller pages (UI-10 to UI-12) merged.

**Rehearsal on synthetic data (Wednesday 16 December; synthetic only, network off).** The viewer runs on a custodian laptop, so the network stays off while it runs (FX-1 condition 6). The extract cannot go inside the data folder it reads, so the synthetic run is built in a rehearsal folder of its own, never `~/thesis-data` and never the demo folder:

```text
mkdir -p ~/clv-rehearsal-data ~/clv-demo-data
export CLV_DATA_DIR=~/clv-rehearsal-data CLV_SECRETS_DIR=~/clv-rehearsal-secrets
python -m clvpipe.demo                                      # press "Build the synthetic export", then Ctrl+C
python -m clvpipe.demo extract --dataset synthetic --to ~/clv-demo-data
export CLV_CUSTODIAN=1 CLV_DATA_DIR=~/clv-demo-data CLV_SECRETS_DIR=~/clv-demo-secrets
python -m clvpipe.demo                                      # open "Seller results", then Ctrl+C
```

In PowerShell:

```text
New-Item -ItemType Directory -Force "$HOME\clv-rehearsal-data", "$HOME\clv-demo-data" | Out-Null
$env:CLV_DATA_DIR = "$HOME\clv-rehearsal-data"; $env:CLV_SECRETS_DIR = "$HOME\clv-rehearsal-secrets"
python -m clvpipe.demo                                      # press "Build the synthetic export", then Ctrl+C
python -m clvpipe.demo extract --dataset synthetic --to "$HOME\clv-demo-data"
$env:CLV_CUSTODIAN = "1"; $env:CLV_DATA_DIR = "$HOME\clv-demo-data"; $env:CLV_SECRETS_DIR = "$HOME\clv-demo-secrets"
python -m clvpipe.demo                                      # open "Seller results", then Ctrl+C
```

After the rehearsal, delete the synthetic leftovers, so that the Seller results page lists only `ato` on the day:

```text
rm -rf ~/clv-rehearsal-data ~/clv-rehearsal-secrets ~/clv-demo-data/extracts/synthetic.json
```

In PowerShell:

```text
Remove-Item -Recurse -Force "$HOME\clv-rehearsal-data", "$HOME\clv-rehearsal-secrets", "$HOME\clv-demo-data\extracts\synthetic.json"
```

The guard asks for a dataset ID only for a local dataset, so it first prompts on the day. If Online Retail II Stage 1 takes more than two minutes, show the saved report and run only the gate live.

## 4. Explain-the-code drills (Monday 14 December)

1. **File drill.** Pick a file from any Stage 1 or Stage 2 code map, or from the DEMO-UI code map if the viewer merged. The member explains, without notes: what it reads, what it writes, which manuscript rule it implements, and which test fails if that rule breaks. Repeat until every member has done every file once. Initial the HANDOVER explain-it-back tables.
2. **Break-it drill.** One member changes one line on a scratch branch (the cutoff comparison in `splits.py`, the order-level voucher rule in `occasions.py`, the tolerance in `gate.py`). The others predict which test fails, then run the suite to check.
3. **Trace drill.** Follow one synthetic customer from a raw row to its forecast and its holdout count, naming every table on the way.
4. **Number drill.** Each member states from memory: L and tier for Online Retail II; the Table 3.7 `ato` dates; the CDNOW counts; the gate tolerances; the selection rule; the MBG/NBD threshold.

## 5. Question bank

### Method

| Question | Answer in brief | Where |
|---|---|---|
| Why buy-till-you-die models instead of a classifier? | Retail is non-contractual: churn is never observed, so there are no labels to train on; BTYD models infer it from purchase timing | 3.1.3, 3.1.4 |
| Why both Pareto/NBD and BG/NBD? | Similar accuracy in the literature, but different dropout assumptions; BG/NBD gives one-time buyers P(alive) = 1, Pareto/NBD does not | 3.2.4 |
| Why weeks? | The published CDNOW parameters are in weeks, so the gate can compare like with like | 3.2.5 |
| How do you know the forecasts are good, not just plausible? | Held-out months are the ground truth; MAE and RMSE are computed against them and against two baselines | 3.2.6 |
| What if the baselines win? | Then the probabilistic layer does not earn its complexity on this customer base, and the thesis reports that | 3.2.6 |
| Is twelve months of calibration enough for Online Retail II? | It is the minimum the rule allows; Online Retail II is short tier, so its selection and reporting share the same twelve months, and that is flagged beside every figure | 3.2.5 |

### Engineering

| Question | Answer in brief | Where |
|---|---|---|
| How is leakage prevented? | Separate sealed file, stored hash, freeze triggers, a read-only reader that checks both, and tests T1.21, T2.17, T2.18 | Stage 1 and 2 SPEC |
| How is the result reproducible? | Lock file, seeds, run ledger with commit and versions, determinism test T1.27 | 3.2.11 |
| Why SQLite? | One file per dataset, no server, enforced constraints and triggers, readable by pandas and Streamlit | 3.2.12 |
| How large is the test suite and what does it cover? | Count from the latest run; the HANDOVER "what the tests prove" tables map each claim to tests | HANDOVER files |

### Ethics and data

| Question | Answer in brief | Where |
|---|---|---|
| Do you hold any buyer's personal data? | Usernames are hashed with a seller-specific key at load and never stored; names, phones, emails and addresses are never read into stored tables | 3.3.1 |
| Who controls the data? | The seller is the personal information controller; the group processes under NDA and deletes on withdrawal or at the end of retention | 3.3.1, 3.3.3 |
| Where does the data go during the work? | Only the custodian's encrypted laptop and its encrypted backup. For the defense the export also sits on the other two members' encrypted laptops, moved on an encrypted USB drive by hand, and is deleted from all three after the defense | REAL_DATA_PROTOCOL; SD-119 |

### Scope

| Question | Answer in brief | Where |
|---|---|---|
| What is left? | Stage 3 segmentation and Stage 4 interpretation and dashboard, specified in full, due 24 January and 14 March | Timeline v3, Section 6 |
| What happens if `ato`'s results differ from Online Retail II? | That is the point of multiple sources: a result on both local sellers but not on Online Retail II is a candidate Philippine characteristic | 3.2.2.3 |
| Is the viewer the dashboard of Section 3.2.13? | No. It shows the Stage 1 report of synthetic data and the gate table, each figure with its report field, and for part 7 a seller's customers by hash prefix and a live upload. The dashboard is S4.6, built on the locked configuration in Stage 4 | DEMO-UI UI-1, UI-10, UI-11; Stage 4 SPEC 4.7 |
| Why did the pipeline code stop two days before the viewer code? | The backend locked first so that the recorded runs, the gate pass and both gates sit on one commit. Only the viewer, which cannot change a result, kept going for two more days | SC-1; Timeline v3, Section 2 |

## 6. Rules for the day

1. No code changes after Tuesday 15 December, 22:00, and no pipeline changes after Sunday 13 December, 12:00, except the N5 exception of Timeline v3, Section 2. Nothing changes after the hard stop (Wednesday 16 December, 18:00).
2. Every laptop used on the day on battery and charger, network off, notifications off.
3. Public data only on screen, except part 7. `ato` figures as copied by hand from the recorded run and as the NDA allows, or live from a custodian laptop, any of the three (SD-119), as SD-116 to SD-119 (pull request 37) allow: the totals, the customers by 12-character hash prefix, and a raw export uploaded and hashed live in the viewer. No raw row, username, name, phone, address or order ID reaches the screen.
4. Andre answers first on technical questions; anyone may add.
5. Write down every panel comment the same day and log it in the conflict register by the day after the defense.
