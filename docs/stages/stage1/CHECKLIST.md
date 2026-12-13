# Stage 1 Checklist

This file is the repository copy of the kit document "09 Stage 1 Checklist" (`docs/CLV_Kit_Documents_PDF_and_Word/pdf/09_Stage1_Checklist.pdf`). It is also the G1 evidence pack: the N6 message cites "docs/stages/stage1/CHECKLIST.md Section D" as the evidence of the gate (NOTIFICATIONS, event N6), and Andre signs the gate line here (HANDOVER_PROTOCOL Section 5).

Tick a box only when its evidence exists. "Evidence" means a merged pull request, a passing test, a report file or a signed document. References: Stage 1 SPEC.md (SP), Master Spec (MS), WORKFLOW (WF), REAL_DATA_PROTOCOL (RD).

Changes from the kit text: the local datasets are named by their dataset IDs, `ato` and `joenel`, and never by the sellers' names. Each box has a status and an evidence line. Every box starts as pending, with its evidence empty.

## How to record evidence

Write the evidence on the line under its box, then tick the box in the same pull request.

| Kind of evidence | Format |
|---|---|
| Merged pull request | `PR <number>, merged <date>, commit <7-character hash>` |
| Passing test | `<test ID or file>: <passed>/<total> on <laptop> at backend-lock <7-character hash>, <date>`; the log stays outside the repository if it shows a home path |
| Report file of a public dataset | `public/<dataset_id>/reports/stage1_run.json` (and `.md`), relative to the data folder (`CLV_DATA_DIR`, default `~/thesis-data`); `run <run_id>`; `sha256 <first 12 hexadecimal characters>` of the report file, as the `artifact` row of kind `report_json` or `report_md` records it; `backend-lock <7-character hash>` |
| Report of a local dataset (`ato`, `joenel`) | `read on the custodian laptop by the custodian on <date>; run <run_id>`. No path and no hash, and only the figures the NDA allows, transcribed by hand (RD Section 4) |
| Signed document | `<document>, signed <date>, kept outside the repository by <owner>`. Never the document itself or its wording |
| Decision | `DECISIONS.md` Section and ID, with the date of the third set of initials |
| Gate exception | Only under "Gate exceptions" at the end of Section D, never on the evidence line of the item it excepts |

The G1 pack cites only runs and test runs made on the commit tagged `backend-lock` (SC-1, Decided 7 December 2026, pull request 38; the tag is made at the backend lock, Sunday 13 December 2026, 12:00, by the third amendment of 12 December 2026, pull request 57), or on a later numbered tag (`backend-lock-2`, `backend-lock-3`) that a fix under the one exception adds. `backend-lock` itself never moves (third amendment, "Tags are added, not moved"). Each evidence line names the tag and the commit its run used. A run on any other commit is a dry run and is not cited here.

Never write a full 64-character hash, a customer key, a username, an order ID, a home path or any customer-level value here (SD-89, CONTRIBUTING rule 1).

## A. S1.0 Groundwork (all, Monday 23 November)

### Repository and machines

- [ ] Private GitHub repository created; all three members have write access
  - Status: pending
  - Evidence:
- [ ] Branch protection on `main`: pull request required, one approval, approver is not the author, CI must pass
  - Status: pending
  - Evidence:
- [ ] Kit committed: `README.md`, `CONTRIBUTING.md`, `docs/`, `.github/`, `.githooks/`, `pyproject.toml`, `environment.yml`
  - Status: pending
  - Evidence:
- [ ] Each member ran `git config core.hooksPath .githooks` in their clone
  - Status: pending
  - Evidence:
- [ ] Each member's workstation setup is installed in their clone and nothing from it appears in `git status`
  - Status: pending
  - Evidence:
- [ ] Every development laptop runs Linux, macOS or WSL2 (MS 12)
  - Status: pending
  - Evidence:
- [ ] `conda env create -f environment.yml` works; `conda-lock.yml` produced and committed
  - Status: pending
  - Evidence:
- [ ] `python -c "import pymc_marketing; print(pymc_marketing.__version__)"` prints 1.5.0 on every laptop
  - Status: pending
  - Evidence:
- [ ] `python -c "import sqlite3; print(sqlite3.sqlite_version)"` prints 3.37.0 or newer
  - Status: pending
  - Evidence:

### Privacy boundary (MS 4.4)

- [ ] Custodian laptop has an encrypted volume (BitLocker, FileVault or LUKS)
  - Status: pending
  - Evidence:
- [ ] `~/thesis-data/public/`, `~/thesis-data/local/` and `~/thesis-secrets/` exist on the custodian laptop
  - Status: pending
  - Evidence:
- [ ] `~/thesis-data/local/CANARY.txt` exists on the custodian laptop
  - Status: pending
  - Evidence:
- [ ] Canary probes pass on every development laptop (workstation setup, Section "Canary probes")
  - Status: pending
  - Evidence:
- [ ] `~/.config/clvpipe/blocked_env` exists on every laptop (written by the workstation setup)
  - Status: pending
  - Evidence:
- [ ] Encrypted external backup drive prepared
  - Status: pending
  - Evidence:

### Public data (SP 5)

- [ ] `online_retail_II.xlsx` in `~/thesis-data/public/online_retail_ii/raw/`; SHA-256, URL and access date in the dataset config
  - Status: pending
  - Evidence:
- [ ] Pakistan CSV in `~/thesis-data/public/pakistan/raw/`; SHA-256 and the licence text from the Kaggle page recorded
  - Status: pending
  - Evidence:
- [ ] `CDNOW_sample.zip` and `CDNOW_master.zip` in `~/thesis-data/public/cdnow/raw/`; SHA-256 recorded
  - Status: pending
  - Evidence:

### Published constants

- [ ] Pareto/NBD CDNOW values re-read from the source PDF; page and table written in `config/constants/published.yaml`
  - Status: pending
  - Evidence:
- [ ] BG/NBD CDNOW values re-read from Fader, Hardie and Lee (2005); C-01 log-likelihood confirmed or corrected
  - Status: pending
  - Evidence:
- [ ] CDNOW counts (2,357 customers, 1,411 with x = 0) confirmed in the source
  - Status: pending
  - Evidence:

### People and paperwork

- [ ] NDA signed by `ato`; copy stored outside the repository
  - Status: pending
  - Evidence:
- [ ] NDA signed by `joenel` (or its date recorded as pending)
  - Status: pending
  - Evidence:
- [ ] Consent form and anonymization protocol written and signed (Section 3.3)
  - Status: pending
  - Evidence:
- [ ] Retention period agreed with each seller (D1.12)
  - Status: pending
  - Evidence:
- [ ] Each seller's preference on being named recorded (Section 3.3.4)
  - Status: pending
  - Evidence:
- [ ] Export date range used by each seller recorded (D1.4)
  - Status: pending
  - Evidence:
- [ ] Header row only (no data rows) received from `ato` and copied into `config/column_maps/shopee_order_report.yaml`
  - Status: pending
  - Evidence:
- [ ] For each money column, line or order level confirmed with the seller on one multi-line order
  - Status: pending
  - Evidence:
- [ ] Decisions D1.1 to D1.16 closed in SP 6
  - Status: pending
  - Evidence:

## B. Increments

### S1.1 Foundation

- [ ] T1.01 to T1.07 written first and failing, then passing
  - Status: pending
  - Evidence:
- [ ] `core/schema/stage1.sql` identical to `docs/stages/stage1/schema.sql`
  - Status: pending
  - Evidence:
- [ ] Import contracts in `pyproject.toml`; `lint-imports` green
  - Status: pending
  - Evidence:
- [ ] Increment note written; HANDOVER code map rows updated; tag `s1.1`
  - Status: pending
  - Evidence:

### S1.2 Synthetic export builder

- [ ] Every edge case in SP 8 present and listed in the builder's docstring
  - Status: pending
  - Evidence:
- [ ] T1.08 passes
  - Status: pending
  - Evidence:
- [ ] Increment note; tag `s1.2`
  - Status: pending
  - Evidence:

### S1.3 Intake, canonical fields, pseudonymization

- [ ] Column maps and status maps for Shopee, Online Retail II and Pakistan
  - Status: pending
  - Evidence:
- [ ] T1.09 to T1.14 pass
  - Status: pending
  - Evidence:
- [ ] Refusal messages match Table 3.3 word for word
  - Status: pending
  - Evidence:
- [ ] Increment note; tag `s1.3`
  - Status: pending
  - Evidence:

### S1.4 Cleaning rules and ledger

- [ ] R1 to R4 in order; R5 hook in place
  - Status: pending
  - Evidence:
- [ ] T1.15 passes
  - Status: pending
  - Evidence:
- [ ] Increment note; tag `s1.4`
  - Status: pending
  - Evidence:

### S1.5 Orders, occasions, complete months

- [ ] T1.16 and T1.17 pass
  - Status: pending
  - Evidence:
- [ ] Order-level money fields taken once per order
  - Status: pending
  - Evidence:
- [ ] Increment note; tag `s1.5`
  - Status: pending
  - Evidence:

### S1.6 RFM-T features

- [ ] Library path and independent path agree (T1.18)
  - Status: pending
  - Evidence:
- [ ] Worked example in HANDOVER Section 3 is a passing test
  - Status: pending
  - Evidence:
- [ ] Increment note; tag `s1.6`
  - Status: pending
  - Evidence:

### S1.7 Splits, peak window, sealing

- [ ] T1.19 to T1.22 pass
  - Status: pending
  - Evidence:
- [ ] Sealed file hash stored on the reporting split row
  - Status: pending
  - Evidence:
- [ ] `open_sealed_writer` refuses once a freeze row exists
  - Status: pending
  - Evidence:
- [ ] Increment note; tag `s1.7`
  - Status: pending
  - Evidence:

### S1.8 Public loaders

- [ ] Online Retail II: T1.23 passes; non-product codes counted (D1.11)
  - Status: pending
  - Evidence:
- [ ] `orii_bench` config and its row count in the report (D1.16)
  - Status: pending
  - Evidence:
- [ ] Pakistan: statuses listed; D1.2 mapping recorded; T1.24 passes
  - Status: pending
  - Evidence:
- [ ] CDNOW: T1.25 passes
  - Status: pending
  - Evidence:
- [ ] Increment note; tag `s1.8`
  - Status: pending
  - Evidence:

### S1.9 Runner, report, integrity suite

- [ ] `python -m clvpipe stage1 run --dataset <id>` works for `synthetic`, `online_retail_ii`, `orii_bench`, `cdnow` (and `pakistan`)
  - Status: pending
  - Evidence:
- [ ] T1.26 to T1.28 pass
  - Status: pending
  - Evidence:
- [ ] Reports contain no customer-level rows
  - Status: pending
  - Evidence:
- [ ] Increment note; tag `s1.9`
  - Status: pending
  - Evidence:

## C. Real data (custodian, RD)

- [ ] `ato` Stage 1 run in a plain terminal with the guard confirmation
  - Status: pending
  - Evidence:
- [ ] `ato` report read on the laptop; L, tier, split dates and P transcribed by hand where the NDA allows
  - Status: pending
  - Evidence:
- [ ] Table 3.7 `ato` row confirmed or flagged
  - Status: pending
  - Evidence:
- [ ] Load verified against the cleaning ledger; raw export deleted; encrypted backup confirmed
  - Status: pending
  - Evidence:

## D. Gate G1 (kit date Monday 30 November; Sunday 13 December 2026, 14:00, Ecie leads, on `backend-lock`, by the SC-1 third amendment of 12 December 2026, pull request 57)

G1 does not pass while an item of this section is open. N6 lists open items carried forward, but that does not waive a gate condition. An exception the group chooses is recorded under "Gate exceptions" below, and never as evidence of the item (Andre, comment on pull request 35).

- [ ] All items in SP 9 met
  - Status: pending
  - Evidence:
- [ ] Gate review meeting held (HANDOVER_PROTOCOL Section 5)
  - Status: pending
  - Evidence:
- [ ] Tag `s1-g1` on `main`, signed off by Andre
  - Status: pending. The tag points at the `backend-lock` commit that was tested, or at the numbered tag (`backend-lock-2`, `-3`) whose commit the cited Stage 1 runs used, if a fix under the one exception added one before them. The later commit that holds the filled pack is recorded separately, in "Gate signature" (Andre, comment on pull request 35)
  - Evidence:
- [ ] Gate notification sent (NOTIFICATIONS, event N6)
  - Status: pending
  - Evidence:

### SP 9 items, one by one

The first box of Section D holds when all eight hold.

- [ ] 1. T1.01 to T1.28 pass on the custodian laptop and one other laptop (T1.23 to T1.25 need the public files)
  - Status: pending. Planned on Sunday 13 December 2026, 10:15 to 12:00, on the lock candidate: Andre's fresh clone of `main` and Ecie's laptop run `pytest -q -m "not local_data"` on the same commit, which is then tagged `backend-lock` (SC-1 third amendment, "Checks on the lock candidate")
  - Evidence:
- [ ] 2. Stage 1 reports exist for `synthetic`, `online_retail_ii`, `orii_bench` and `cdnow` (and `pakistan` if ready), and match SP Section 5 or explain each difference
  - Status: pending; the recorded runs on `backend-lock` are planned for Sunday 13 December 2026, from 12:15, with every run and report on Ayes's laptop by 21:00 (SC-1 third amendment, pull request 57). Under decision B (SD-124, agreed by all three on 12 December 2026, recorded in pull request 59, not yet merged) the public datasets are run and cited on Andre's laptop, and `cdnow` with its gate on Ayes's, where Andre's gate table must agree. `pakistan` is run too: pull request 55, which closes SD-84, SD-85, SD-86 and SD-104, merged on 12 December 2026, before the lock, and the load of the downloaded file passes (Stage 1 HANDOVER, `stage1/loaders/pakistan.py`)
  - Evidence: the table "Recorded runs (item 2)" below
- [ ] 3. The custodian has run `ato` under REAL_DATA_PROTOCOL; its report gives L, tier, split dates and P; the dates match Table 3.7 or the table is flagged for update
  - Status: open, not run. G1 waits for it (Andre, comment on pull request 35). Pull request 37 (`DECISIONS.md` Section 18.2, `f88a87c` then; its head on 10 December 2026, `fb10af2`, follows SC-1 as amended) and Timeline v3 (pull request 40), neither merged yet, set the sequence that Andre agreed on pull request 35 on 8 December 2026: the tag `s1.9` on `dfc85fd` (created on 8 December 2026) and a dry run of `ato` on Tuesday 8 December at 21:00; the backend lock on Wednesday 9 December, 18:00; if the dry run succeeds, the recorded `ato` run on `backend-lock` on Thursday 10 December 2026 at 17:00, the G1 pack at 19:00 and the G1 sign-off at 20:00, with C2 at 21:00. If Thursday's recorded run fails, it is rerun on `backend-lock` by Friday 11 December, 21:00, and G1 is signed after it. A presentation that drops `ato` (the cut order of Timeline v3) does not waive this item (Andre, comment on pull request 35). That sequence was for Thursday: SC-1 as amended on 9 December 2026, pull request 46, moves the backend lock to Friday 11 December 2026, 22:00, and G1 to Saturday 12 December 2026, so the recorded `ato` run on `backend-lock` is on Saturday 12 December; the hours of the recorded `ato` run, the G1 pack and the sign-off on that day are not yet set, and neither is the day of a rerun if it fails (for the group, question 12). The C1 run of `ato` on `main` succeeded on 10 December 2026, after pull request 47 (Ayes, comment on pull request 35); it is the dry run, and nothing from it is cited here or in the deck. Since 12 December 2026 (SC-1 third amendment, pull request 57, Decided): the backend lock is Sunday 13 December 2026, 12:00; the recorded Stage 1 run of `ato` on `backend-lock` is on Ayes's laptop between 12:15 and 14:00, after `cdnow` and its gate, with Ecie present; G1 is signed at 14:00. A failed recorded run is fixed under the one exception the same day if it can be, with the next numbered tag; a failure not fixed by Sunday 21:00 goes into the documentation as pending and is fixed on Monday 14 December after 10:00. This answers question 12. Pull request 37's head on 12 December 2026 is `483346d`
  - Evidence:
- [ ] 4. T1.27 determinism holds on a second laptop
  - Status: pending
  - Evidence:
- [ ] 5. The canary probes pass on every laptop used for development sessions
  - Status: pending
  - Evidence:
- [ ] 6. Decisions D1.1 to D1.16 are recorded in SP Section 6; new manuscript conflicts are in the Master Spec register
  - Status: open. Each of D1.1 to D1.16 must read Closed: the choice, the date and three sets of initials (`DECISIONS.md` Section 1). On this branch 7 of 16 do; see "Item 6: decisions not yet Closed" below. The register is Master Specification Section 10; its checked-in copy lists C-01 to C-27 only, and C-35, C-37 and C-38 are not in it yet. The implementation decisions stay in `DECISIONS.md` (Andre, comment on pull request 35)
  - Evidence:
- [ ] 7. The raw `ato` export is deleted after its load is verified against the cleaning ledger, and the encrypted backup exists (Section 3.2.12 lifecycle)
  - Status: open, not run; it follows item 3, and G1 waits for it (Andre, comment on pull request 35). When the raw export is deleted stays open until the group records a deletion policy (SD-9 versus C-35, `DECISIONS.md` Section 6). Andre asks that the policy be recorded by Wednesday 9 December 2026, and that the deletion, the ledger check and the backup be verified before G1; an exception is recorded only if the group explicitly approves it (comment on pull request 35, 8 December 2026). Ayes's review of pull request 37 (8 December 2026, item 1) proposes to settle SD-9 versus C-35 through SD-119, which keeps the export until the defense, with a gate exception for this item under "Gate exceptions". SD-119 is being revised, so the row of `DECISIONS.md` Section 6 changes in pull request 37, not here, and the exception, if the group approves it, is written here after that. Update of 9 December 2026: pull request 37 (`36a15f8`) answers SD-9 versus C-35 through SD-119 and names this exception in Section 18.2. The exception for the deletion is proposed under "Gate exceptions" below (Ayes's wording, comment on pull request 35, 9 December 2026); it needs all three sets of initials before G1. The ledger check and the encrypted backup are not excepted: their evidence goes in the exception row, and this item's evidence line stays empty
  - Evidence:
- [ ] 8. Andre signs off the merged `main`, tagged `s1-g1`
  - Status: pending. The tag points at the tested `backend-lock` commit (see the tag box above)
  - Evidence:

### Item 6: decisions not yet Closed

As of `DECISIONS.md` on this branch. A row leaves this table when its decision reads Closed. Each member initials only after reviewing and agreeing with the choice (Andre, comment on pull request 35).

| Decision | Where | What is missing |
|---|---|---|
| D1.2 | Sections 8.1 and 14.1; sign-off 8.6; Shopee part amended by SD-120 (Section 19) | Only the status of the general row. The Pakistan part, the row `D1.2 (Pakistan)`, reads Closed on 12 December 2026 with SD-85 and SD-86 (Section 14.5, pull request 55, merged). The Shopee amendment, SD-120 (the undated `Order Received` counts as completed, pull request 47), holds all three sets of initials (10 Dec 2026, Section 19.2). The general D1.2 row still reads "Accepted; the Shopee part amended by SD-120", so D1.2 counts as Closed once that status is set to Closed. Pull request 60 (SD-123) merged on 13 December 2026 and declares the `joenel` range; any new `joenel` status label is a new D1.2 group decision |
| D1.4, D1.5, D1.14 | Section 11.1; sign-off 11.6 | Ayes's initials, which are in pull request 37 (`252e79c`, 10 Dec 2026) and not yet merged. They read Closed once it merges |
| D1.6, D1.8 | Section 15.1; sign-off 15.6 | Only the status: 15.6 holds three sets of initials, and the status column still reads Accepted |
| D1.11, D1.16 | Section 12.1; sign-off 12.4 | Ayes's initials, which are in pull request 37 and not yet merged. Andre gave his on pull request 35 (10 December 2026); they are entered in 12.4 after pull request 37 merges, because that pull request fills the line above them |
| D1.12 | Section 6 (open; Ecie and Andre) | The choice itself. Not initialled while any part is pending |

Closed: D1.7, D1.9 and D1.15 (Sections 2 and 7); D1.1, D1.3, D1.10 and D1.13 (Section 8.6, 10 December 2026).

### What G1 on Sunday 13 December, 14:00, waits for

As of 12 December 2026; updated 13 December 2026 after pull requests 55 and 60 merged and after Andre's review of pull request 35 at `7413640` (13 December 2026). By the rule at the top of Section D, G1 does not pass while one of these is open, unless the group records an exception under "Gate exceptions". As of this update, G1 cannot pass at 14:00 on Sunday: pull request 37 and D1.12 are open. The group chooses one of three: pull request 37 merges before 14:00 and D1.12 is recorded and initialled; G1 moves, which changes the SC-1 dates and needs a group decision; or the group records gate exceptions. Until it chooses, G1 is not signed as passable at 14:00 (Andre, review of 13 December 2026).

| Open point | What closes it | Where it stands |
|---|---|---|
| D1.4, D1.5, D1.14, D1.11, D1.16 (item 6) | Pull request 37 merged, then Andre's D1.11 and D1.16 initials entered in Section 12.4 | Pull request 37 is open, and the run plan of 12 December 2026 merges it on Monday 14 December, 14:00, after G1. G1 needs it merged before 14:00 on Sunday |
| D1.12 (item 6) | Its choice recorded by Ecie and Andre, then three sets of initials | Still open on `main` and in pull request 37 |
| D1.2 (item 6) | The status of the general D1.2 row set to Closed | The Pakistan part reads Closed (pull request 55, merged on 12 December 2026); the general row still reads Accepted |
| D1.6, D1.8 (item 6) | Their status set to Closed (question 11) | Three sets of initials already in Section 15.6 |
| The item 7 exception | SD-119 Closed, and no objection from the adviser (the exception row's conditions) | Not in effect. SD-119 reads Closed only in pull request 37. The adviser was emailed on 12 December 2026 (recorded in pull request 37); no answer is recorded. The exception takes effect only when both conditions hold, and G1 does not pass on it before then |
| The Master Specification register (item 6) | C-35, C-37 and C-38 entered in Section 10 of the checked-in Master Specification (`01_Master_Specification.docx` and `.pdf`), and that copy committed | Not done; the checked-in copy lists C-01 to C-27 only. Owner: not yet named; the group names one (question 9 of the note). Added at Andre's request (review of 13 December 2026) |
| Items 3 and 7 | The recorded `ato` Stage 1 run, the ledger check and the encrypted backup | Planned on Sunday, 12:15 to 14:00 |

### Recorded runs (item 2)

One row per public dataset of item 2, filled after the recorded runs on `backend-lock` (Sunday 13 December 2026, from 12:15, SC-1 third amendment, pull request 57), in the formats of "How to record evidence". The evidence goes in the G1 evidence pull request after the runs (Monday 14 December, after 10:00), not in this one. Empty until then. The laptop column follows decision B (pull request 59); the tag column names `backend-lock` or the numbered tag the run used.

| Dataset | Laptop | Run ID | `stage1_run.json` sha256 (12) | `stage1_run.md` sha256 (12) | Tag and commit | Matches SP Section 5, or the difference explained |
|---|---|---|---|---|---|---|
| `synthetic` | Andre | | | | | |
| `online_retail_ii` | Andre | | | | | |
| `orii_bench` | Andre | | | | | |
| `cdnow` | Ayes; Andre's gate table must agree | | | | | |
| `pakistan` | Andre | | | | | |

### Table 3.7 rows

The rows and columns of thesis Table 3.7 (PDF p. 95). Each cell is transcribed from the report cited in item 2, and for the local datasets by the custodian by hand (item 3), or the row is flagged for update. The `online_retail_ii` row is empty until its recorded run. The `joenel` row is flagged from the decision records, not from a report; its figures are those of the record cited. The `pakistan` row gives L, the tier and the windows from SD-84, and its counts are filled from the recorded `pakistan` run of item 2; it stays flagged for the manuscript conflict C-38. `synthetic`, `orii_bench` and `cdnow` are not in Table 3.7; their reports are cited in item 2 only.

| Dataset | Complete months (L), tier | Selection origin | Reporting origin | Adversarial split (P) | Report cited | Confirmed or flagged |
|---|---|---|---|---|---|---|
| `ato` | | | | | none | Open: not run (item 3). G1 waits for it |
| `joenel` | | | | | none | Flagged: not run. Pull request 60 (SD-123, initialled by all three) merged on 13 December 2026 at 10:12 and declares the range 1 November 2023 to 31 October 2026 (`joenel.yaml` on `main`); it closes SD-58. The run plan ran `joenel` on Ayes's laptop on Sunday if pull request 60 merged by 10:00; the group confirms whether it is run on Sunday or after the defense |
| `online_retail_ii` | | | | | | |
| `pakistan` | L = 25 (July 2016 to July 2018), tier `short` (SD-84) | | Calibration July 2016 to July 2017, holdout August 2017 to July 2018 (SD-84) | Undefined (T1.24; HANDOVER, `stage1/loaders/pakistan.py`) | Filled from the recorded `pakistan` run of item 2. Pull request 55 (merged on 12 December 2026) closes SD-84, SD-85, SD-86 and SD-104 and applies the status map, so the load of the downloaded file passes (R1 = 11, R2 = 273,539, Stage 1 HANDOVER) | Flagged for update: Table 3.7 gives March 2016 to August 2018 and L = 30; the downloaded file gives L = 25 (SD-84, manuscript conflict C-38) |

### Gate exceptions

An exception names the item it excepts, the reason, the group's decision with each member's initials, and the date. It does not tick the item, and the item's evidence line stays empty. The date is the date of the third set of initials; until then the exception is proposed, and G1 does not pass on it.

| Item | Exception and reason | Initials | Date |
|---|---|---|---|
| 7 (the raw `ato` export is deleted after its load is verified) | Deletion only. The raw `ato` export is kept until the defense, on the three custodian laptops, in place of Real Data Protocol Section 4, step 5 (SD-119, `DECISIONS.md` Section 18.8; pull request 37). Reason: the live upload of SD-118 needs the export at the defense, and the sellers agreed to keeping it until then in their NDAs of 8 December 2026 (18.2, third row). The rest of item 7 still holds before G1: the load is verified against the cleaning ledger, and the encrypted backup exists. Their evidence goes here, in the forms of "How to record evidence" above: ledger check: ; encrypted backup: . After the defense each member deletes the raw export, their demo folder and key, and the Seller results extract, the USB copy is wiped, and each records the date in this checklist. The exception holds only while SD-119 does: if SD-119 is not Closed by G1, or the adviser objects, the export is deleted as item 7 says and the live upload is cut. Item 7 stays unticked and its evidence line stays empty. The exception does not waive item 3 or any other G1 requirement (Andre, comment on pull request 35, 9 December 2026) | Ayes (9 Dec 2026); Ecie (9 Dec 2026); Andre, entered by Ecie at Andre's request (pull request 35, comment of 10 December 2026), on the conditions stated in this row | 10 Dec 2026 |

State of the item 7 exception's conditions on 13 December 2026, outside the initialled row above: SD-119 reads Closed in pull request 37, which is not merged; the adviser was emailed on 12 December 2026 about SD-117 to SD-119 and decision B (recorded in pull request 37), and no answer is recorded. The exception is therefore not in effect: it takes effect only when SD-119 reads Closed on `main` and the adviser's answer, with no objection, is recorded (Andre, review of 13 December 2026). See "What G1 on Sunday 13 December, 14:00, waits for".

### Gate signature

| Role | Name | Date | Result |
|---|---|---|---|
| Gate signer | Andre | | |

| Commit | Hash (7 characters) | What it is |
|---|---|---|
| Tested commit, target of the tag `s1-g1` | | The `backend-lock` commit (or the numbered tag's commit) that the recorded Stage 1 runs and the second-laptop test run used |
| Pack commit | | The later commit on `main` that holds this filled pack; it is not the tested commit |
