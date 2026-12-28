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
- [x] Kit committed: `README.md`, `CONTRIBUTING.md`, `docs/`, `.github/`, `.githooks/`, `pyproject.toml`, `environment.yml`
  - Status: done
  - Evidence: commit 1036f12, 24 Nov 2026 (S1.0: hooks, CI workflow, environment and pyproject); every listed file and folder is on `main` at 528d649, 13 Dec 2026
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
  - Status: pending: the consent form is signed by each local seller, as Ayes reports; the signed date and the anonymization protocol are not recorded
  - Evidence:
- [x] Retention period agreed with each seller (D1.12)
  - Status: done: SD-125 reads Closed on 14 December 2026 (`DECISIONS.md` Section 24.2)
  - Evidence: `DECISIONS.md` Section 24, SD-125: kept until 30 May 2027 at the latest, agreed with each seller in the signed consent forms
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

- [x] T1.01 to T1.07 written first and failing, then passing
  - Status: done
  - Evidence: PR 2, merged 25 Nov 2026, commit 62fa653; written first and shown failing before the code (`docs/notes/2026-11-24-s1.1.md`); T1.01 to T1.07: 43/43 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] `core/schema/stage1.sql` identical to `docs/stages/stage1/schema.sql`
  - Status: done
  - Evidence: byte-for-byte identical (`cmp`) at backend-lock 3e75d15 and on `main` at 528d649, 13 Dec 2026; T1.02 passes within T1.01 to T1.07, 43/43 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Import contracts in `pyproject.toml`; `lint-imports` green
  - Status: done
  - Evidence: PR 2, merged 25 Nov 2026, commit 62fa653; `lint-imports`: 3 contracts kept, 0 broken on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Increment note written; HANDOVER code map rows updated; tag `s1.1`
  - Status: done
  - Evidence: note `docs/notes/2026-11-24-s1.1.md`; `HANDOVER.md` Section 2, code map; tag `s1.1` on 62fa653 (PR 2)

### S1.2 Synthetic export builder

- [x] Every edge case in SP 8 present and listed in the builder's docstring
  - Status: done
  - Evidence: PR 10, merged 28 Nov 2026, commit c72c1e1; every SP 8 case is listed in the builder's docstring and in `EDGE_CASES` (`docs/notes/2026-11-26-s1.2.md`); T1.08 checks them: 19/19 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] T1.08 passes
  - Status: done
  - Evidence: T1.08: 19/19 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Increment note; tag `s1.2`
  - Status: done
  - Evidence: note `docs/notes/2026-11-26-s1.2.md`; tag `s1.2` on c72c1e1 (PR 10)

### S1.3 Intake, canonical fields, pseudonymization

- [x] Column maps and status maps for Shopee, Online Retail II and Pakistan
  - Status: done
  - Evidence: `config/column_maps/` (`shopee_order_report`, `online_retail_ii`, `pakistan`) and `config/status_maps/` (`shopee`, `online_retail_ii`, `pakistan`); PR 6, merged 30 Nov 2026, commit 4e825e6; the Pakistan maps by PR 55, merged 12 Dec 2026, commit 68f1533
- [x] T1.09 to T1.14 pass
  - Status: done
  - Evidence: T1.09 to T1.14: 115/115 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Refusal messages match Table 3.3 word for word
  - Status: done
  - Evidence: the five T1.09 refusal tests compare each Table 3.3 refusal with its text (`docs/notes/2026-11-25-s1.3.md`); T1.09: 14/14 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Increment note; tag `s1.3`
  - Status: done
  - Evidence: note `docs/notes/2026-11-25-s1.3.md`; tag `s1.3` on 4e825e6 (PR 6)

### S1.4 Cleaning rules and ledger

- [x] R1 to R4 in order; R5 hook in place
  - Status: done
  - Evidence: PR 15, merged 1 Dec 2026, commit b0d879d; T1.15, with `test_t1_15_r5_hook_removes_rows_outside_complete_months`: 24/24 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] T1.15 passes
  - Status: done
  - Evidence: T1.15: 24/24 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Increment note; tag `s1.4`
  - Status: done
  - Evidence: note `docs/notes/2026-11-28-s1.4.md`; tag `s1.4` on b0d879d (PR 15)

### S1.5 Orders, occasions, complete months

- [x] T1.16 and T1.17 pass
  - Status: done
  - Evidence: T1.16 and T1.17: 59/59 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Order-level money fields taken once per order
  - Status: done
  - Evidence: PR 16, merged 1 Dec 2026, commit 8ce4e6f; `test_t1_16_an_order_level_voucher_repeated_on_three_lines_counts_once` passes within T1.16 and T1.17, 59/59 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Increment note; tag `s1.5`
  - Status: done
  - Evidence: note `docs/notes/2026-11-30-s1.5.md`; tag `s1.5` on 8ce4e6f (PR 16)

### S1.6 RFM-T features

- [x] Library path and independent path agree (T1.18)
  - Status: done
  - Evidence: PR 11, merged 29 Nov 2026, commit ef0f9fc; `test_t1_18_independent_matches_library` passes within T1.18: 14/14 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [ ] Worked example in HANDOVER Section 3 is a passing test
  - Status: open: the test passes, but the repository's `HANDOVER.md` holds only Section 2 (the code map), so there is no Section 3 to check it against. Andre (S1.6) names the worked example the test follows, or the group records where it lives
  - Evidence: `test_t1_18_worked_example` passes within T1.18, 14/14 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [ ] Increment note; tag `s1.6`
  - Status: open: the tag exists; `docs/notes/` holds no S1.6 note. Andre (S1.6) writes it, or the group records an exception
  - Evidence: tag `s1.6` on ef0f9fc (PR 11)

### S1.7 Splits, peak window, sealing

- [x] T1.19 to T1.22 pass
  - Status: done
  - Evidence: T1.19 to T1.22: 23/23 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Sealed file hash stored on the reporting split row
  - Status: done
  - Evidence: PR 25, merged 3 Dec 2026, commit e7c9e07; `test_t1_21_sealed_hash_matches_split_row` passes within T1.19 to T1.22, 23/23 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] `open_sealed_writer` refuses once a freeze row exists
  - Status: done
  - Evidence: `test_t1_21_sealed_writer_refuses_after_freeze` passes within T1.19 to T1.22, 23/23 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Increment note; tag `s1.7`
  - Status: done
  - Evidence: note `docs/notes/2026-11-30-s1.7.md`; tag `s1.7` on e7c9e07 (PR 25)

### S1.8 Public loaders

- [x] Online Retail II: T1.23 passes; non-product codes counted (D1.11)
  - Status: done
  - Evidence: PR 18, merged 2 Dec 2026, commit 8a00a75; T1.23, with `test_t1_23_non_product_lines_are_counted_and_kept`: 8/8 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026, public file present; D1.11 Closed (`DECISIONS.md` Section 6)
- [x] `orii_bench` config and its row count in the report (D1.16)
  - Status: done
  - Evidence: `config/datasets/orii_bench.yaml` (PR 18); D1.16 Closed (`DECISIONS.md` Section 6); the report of run `140afed90e7941d88025a96828caedee` (Andre's laptop, backend-lock 3e75d15) gives 541,910 raw rows beside the 541,909 Kumar cites; see "Recorded runs (item 2)"
- [x] Pakistan: statuses listed; D1.2 mapping recorded; T1.24 passes
  - Status: done
  - Evidence: statuses listed by PR 21, merged 5 Dec 2026, commit 9a52bab; D1.2 (Pakistan) mapping Closed 12 Dec 2026 (`DECISIONS.md` Section 14.5, SD-85 and SD-86), applied by PR 55, merged 12 Dec 2026, commit 68f1533; T1.24: 20/20 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026, public file present
- [x] CDNOW: T1.25 passes
  - Status: done
  - Evidence: PR 13, merged 30 Nov 2026, commit 4e3310d; T1.25: 10/10 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026, public files present
- [ ] Increment note; tag `s1.8`
  - Status: open: the tag and the S1.8a and S1.8b notes exist; `docs/notes/` holds no S1.8c (CDNOW, PR 13) note. Andre (S1.8c) writes it, or the group records an exception
  - Evidence: tag `s1.8` on 8a00a75 (PR 18, S1.8a); notes `docs/notes/2026-12-01-s1.8a.md`, `2026-12-02-s1.8b.md` and `2026-12-12-s1.8b-pakistan-maps.md`

### S1.9 Runner, report, integrity suite

- [x] `python -m clvpipe stage1 run --dataset <id>` works for `synthetic`, `online_retail_ii`, `orii_bench`, `cdnow` (and `pakistan`)
  - Status: done
  - Evidence: the five recorded runs at backend-lock 3e75d15: `synthetic`, `online_retail_ii` and `orii_bench` on Andre's laptop, `pakistan` on Ecie's laptop (Andre's run is the cross-check), `cdnow` on Ayes's laptop; run IDs in "Recorded runs (item 2)"
- [x] T1.26 to T1.28 pass
  - Status: done
  - Evidence: T1.26 to T1.28: 80/80 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Reports contain no customer-level rows
  - Status: done
  - Evidence: `test_t1_26_report_has_no_customer_level_row` passes within T1.26 to T1.28, 80/80 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] Increment note; tag `s1.9`
  - Status: done
  - Evidence: notes `docs/notes/2026-12-02-s1.9a.md` (PR 22, merged 3 Dec 2026, commit 6f2598a) and `docs/notes/2026-12-05-s1.9b.md`; tag `s1.9` on dfc85fd (PR 31)

## C. Real data (custodian, RD)

- [x] `ato` Stage 1 run in a plain terminal with the guard confirmation
  - Status: done
  - Evidence: run by the custodian on the custodian laptop on 13 Dec 2026, at backend-lock 3e75d15, not dirty; run `96237e1175fa42919366125c6cbc41ac`. Figures transcribed by Ecie from the custodian's report on 13 Dec 2026, as the NDA allows (Ayes, 13 Dec 2026); no path, no hash, no counts. The guard runs before any file of a local dataset opens and refuses a non-interactive terminal or an unconfirmed dataset ID (SP Section 4.1), so the run exists only if it passed
- [x] `ato` report read on the laptop; L, tier, split dates and P transcribed by hand where the NDA allows
  - Status: done
  - Evidence: run by the custodian on the custodian laptop on 13 Dec 2026, at backend-lock 3e75d15, not dirty; run `96237e1175fa42919366125c6cbc41ac`. Figures transcribed by Ecie from the custodian's report on 13 Dec 2026, as the NDA allows (Ayes, 13 Dec 2026); no path, no hash, no counts. L = 76, tier `long`; selection, reporting and adversarial splits and P in "Table 3.7 rows"
- [x] Table 3.7 `ato` row confirmed or flagged
  - Status: done: confirmed
  - Evidence: run `96237e1175fa42919366125c6cbc41ac`: L = 76 with October 2026 as the last complete month, tier `long`, P reported, which is SP Section 5's acceptance for the Table 3.7 dates; see "Table 3.7 rows"
- [ ] Load verified against the cleaning ledger; raw export deleted; encrypted backup confirmed
  - Status: pending: the dates of the ledger check and of the encrypted backup, from Ayes. The deletion is excepted until the defense (item 7, "Gate exceptions")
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
  - Status: pending. Planned on Sunday 13 December 2026, 10:15 to 12:00, on the lock candidate: Andre's fresh clone of `main` and Ecie's laptop run `pytest -q -m "not local_data"` on the same commit, which is then tagged `backend-lock` (SC-1 third amendment, "Checks on the lock candidate"). On 13 December 2026 Ecie's laptop passed; Andre's run on the same commit passed 1,044 with the two T1.24 tests that need the Pakistan file skipped, so the box waits for his rerun of `tests/stage1/test_t1_24_pakistan.py` at backend-lock 3e75d15 with the file present
  - Evidence: `pytest -q -m "not local_data"`: 1046/1046 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026 (0 skipped); `tests/stage1`: 549/549 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [x] 2. Stage 1 reports exist for `synthetic`, `online_retail_ii`, `orii_bench` and `cdnow` (and `pakistan` if ready), and match SP Section 5 or explain each difference
  - Status: done on 14 December 2026: every row of "Recorded runs (item 2)" holds its run, both hashes and the tag, not dirty, on `backend-lock` 3e75d15, and each matches SP Section 5 or explains the difference. History: the recorded runs on `backend-lock` were planned for Sunday 13 December 2026, from 12:15, with every run and report on Ayes's laptop by 21:00 (SC-1 third amendment, pull request 57). Under decision B (SD-124, agreed by all three on 12 December 2026, recorded in pull request 59, merged on 23 December 2026) the public datasets are run and cited on Andre's laptop, and `cdnow` with its gate on Ayes's, where Andre's gate table must agree. `pakistan` is run too: pull request 55, which closes SD-84, SD-85, SD-86 and SD-104, merged on 12 December 2026, before the lock, and the load of the downloaded file passes (Stage 1 HANDOVER, `stage1/loaders/pakistan.py`)
  - Evidence: the table "Recorded runs (item 2)" below
- [x] 3. The custodian has run `ato` under REAL_DATA_PROTOCOL; its report gives L, tier, split dates and P; the dates match Table 3.7 or the table is flagged for update
  - Status: done on 13 December 2026: the recorded run on `backend-lock`; the evidence is below and in "Table 3.7 rows". History: open, not run. G1 waits for it (Andre, comment on pull request 35). Pull request 37 (`DECISIONS.md` Section 18.2, `f88a87c` then; its head on 10 December 2026, `fb10af2`, follows SC-1 as amended) and Timeline v3 (pull request 40), merged on 13 and 23 December 2026, set the sequence that Andre agreed on pull request 35 on 8 December 2026: the tag `s1.9` on `dfc85fd` (created on 8 December 2026) and a dry run of `ato` on Tuesday 8 December at 21:00; the backend lock on Wednesday 9 December, 18:00; if the dry run succeeds, the recorded `ato` run on `backend-lock` on Thursday 10 December 2026 at 17:00, the G1 pack at 19:00 and the G1 sign-off at 20:00, with C2 at 21:00. If Thursday's recorded run fails, it is rerun on `backend-lock` by Friday 11 December, 21:00, and G1 is signed after it. A presentation that drops `ato` (the cut order of Timeline v3) does not waive this item (Andre, comment on pull request 35). That sequence was for Thursday: SC-1 as amended on 9 December 2026, pull request 46, moves the backend lock to Friday 11 December 2026, 22:00, and G1 to Saturday 12 December 2026, so the recorded `ato` run on `backend-lock` is on Saturday 12 December; the hours of the recorded `ato` run, the G1 pack and the sign-off on that day are not yet set, and neither is the day of a rerun if it fails (for the group, question 12). The C1 run of `ato` on `main` succeeded on 10 December 2026, after pull request 47 (Ayes, comment on pull request 35); it is the dry run, and nothing from it is cited here or in the deck. Since 12 December 2026 (SC-1 third amendment, pull request 57, Decided): the backend lock is Sunday 13 December 2026, 12:00; the recorded Stage 1 run of `ato` on `backend-lock` is on Ayes's laptop between 12:15 and 14:00, after `cdnow` and its gate, with Ecie present; G1 is signed at 14:00. A failed recorded run is fixed under the one exception the same day if it can be, with the next numbered tag; a failure not fixed by Sunday 21:00 goes into the documentation as pending and is fixed on Monday 14 December after 10:00. This answers question 12. Pull request 37's head on 12 December 2026 is `483346d`
  - Evidence: run by the custodian on the custodian laptop on 13 Dec 2026, at backend-lock 3e75d15, not dirty; run `96237e1175fa42919366125c6cbc41ac`. Figures transcribed by Ecie from the custodian's report on 13 Dec 2026, as the NDA allows (Ayes, 13 Dec 2026); no path, no hash, no counts. L = 76, tier `long`, split dates and P in "Table 3.7 rows"; the dates match Table 3.7 (SP Section 5)
- [x] 4. T1.27 determinism holds on a second laptop
  - Status: done
  - Evidence: T1.27 (`tests/stage1/test_t1_27_determinism.py`): 2/2 on Ecie's laptop at backend-lock 3e75d15, 13 Dec 2026
- [ ] 5. The canary probes pass on every laptop used for development sessions
  - Status: pending
  - Evidence:
- [ ] 6. Decisions D1.1 to D1.16 are recorded in SP Section 6; new manuscript conflicts are in the Master Spec register
  - Status: open. Each of D1.1 to D1.16 must read Closed: the choice, the date and three sets of initials (`DECISIONS.md` Section 1). On this branch all 16 do; D1.12 closed on 14 December 2026 (SD-125). The register is Master Specification Section 10; its checked-in copy lists C-01 to C-27 only, and C-35, C-37 and C-38 are not in it yet. The implementation decisions stay in `DECISIONS.md` (Andre, comment on pull request 35)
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
| None | D1.12 reads Closed on 14 December 2026 (Section 24, SD-125) | |

Closed: D1.7, D1.9 and D1.15 (Sections 2 and 7); D1.1, D1.3, D1.10 and D1.13 (Section 8.6, 10 December 2026); D1.2 (Section 8.6), D1.6 and D1.8 (Section 15.6), whose statuses were set to Closed on 13 December 2026 at Andre's request (comment on pull request 35), each already holding three sets of initials; D1.4, D1.5 and D1.14 (Section 11.6) and D1.11 and D1.16 (Section 12.4), with pull request 37, merged on 13 December 2026; D1.12 (Section 24, SD-125) on 14 December 2026. Any new `joenel` status label is a new D1.2 group decision.

### What G1 on Sunday 13 December, 14:00, waits for

As of 12 December 2026; updated 13 December 2026 after pull requests 55 and 60 merged and after Andre's review of pull request 35 at `7413640` (13 December 2026). By the rule at the top of Section D, G1 does not pass while one of these is open, unless the group records an exception under "Gate exceptions". As of this update, G1 cannot pass at 14:00 on Sunday: pull request 37 and D1.12 are open. The group chooses one of three: pull request 37 merges before 14:00 and D1.12 is recorded and initialled; G1 moves, which changes the SC-1 dates and needs a group decision; or the group records gate exceptions. Until it chooses, G1 is not signed as passable at 14:00 (Andre, review of 13 December 2026). Andre's answer of 13 December 2026 on pull request 35: the first way, with pull request 37 moved ahead of pull requests 40 and 33, subject to review and passing CI; if the G1 requirements are not met by 14:00, G1 moves to Monday 14 December after 10:00 through N5, and is not signed as passed on Sunday. Ayes agreed (comment of 13 December 2026), and pull request 37 merged on 13 December 2026 at 12:41, so D1.4, D1.5, D1.14, D1.11 and D1.16 read Closed and the item 7 exception is in effect. D1.12 and the register are still open, so by N5 of 13 December 2026, initialled by all three that day, G1 moves to Monday 14 December after 10:00 and is not signed on Sunday: Ecie; Ayes and Andre, entered by Ecie at their request (Ayes, comment on pull request 35; Andre, at his request). The recorded runs, the USB hand-over and the 21:00 check-in stay on Sunday, and G1 still cites runs on `backend-lock`.

| Open point | What closes it | Where it stands |
|---|---|---|
| D1.12 (item 6) | Its choice recorded by Ecie and Andre, then three sets of initials | Choice recorded as SD-125 (`DECISIONS.md` Section 24): kept until 30 May 2027 at the latest. Ecie initialled on 13 December 2026; Andre and Ayes on 14 December 2026, each entered by Ecie at their request in the group chat. Closed on 14 December 2026 |
| The item 7 exception | SD-119 Closed, and no objection from the adviser (the exception row's conditions) | In effect since 13 December 2026: SD-119 reads Closed on `main` (pull request 37, merged at 12:41), and Ayes reports that the adviser answered by email with no objection (`DECISIONS.md` Section 18.2; the answer stays outside the repository). Item 7 stays unticked; the ledger check and the encrypted backup are still required |
| The Master Specification register (item 6) | C-35, C-37 and C-38 entered in Section 10 of the checked-in Master Specification (`01_Master_Specification.docx` and `.pdf`), and that copy committed | Not done; the checked-in copy lists C-01 to C-27 only. Owner: not yet named; the group names one (question 9 of the note). Added at Andre's request (review of 13 December 2026) |
| Items 3 and 7 | The recorded `ato` Stage 1 run, the ledger check and the encrypted backup | Item 3 done: run `96237e1175fa42919366125c6cbc41ac` on `backend-lock`, 13 December 2026. Item 7: the dates of the ledger check and of the encrypted backup, from Ayes |

### Recorded runs (item 2)

One row per public dataset of item 2, filled from the recorded runs on `backend-lock` of 13 December 2026, in the formats of "How to record evidence". The laptop column follows decision B (pull request 59); the tag column names `backend-lock` or the numbered tag the run used.

| Dataset | Laptop | Run ID | `stage1_run.json` sha256 (12) | `stage1_run.md` sha256 (12) | Tag and commit | Matches SP Section 5, or the difference explained |
|---|---|---|---|---|---|---|
| `synthetic` | Andre | `bfb8577c3976497d8432478521989ce7` | `1d56d99df560` | `ba47d2192ed7` | `backend-lock` 3e75d15, not dirty; configuration `e8a97e7bd587` | SP Section 5 sets no acceptance numbers for it. The run builds every split: L = 42, tier `long`; 1,834 raw rows, 1,620 after R5; selection, reporting and adversarial splits; P = (Nov, Dec) |
| `online_retail_ii` | Andre | `74c13701acf34ff2852b438bcce97d56` | `ea8ce05f2e9a` | `32516e4c0a65` | `backend-lock` 3e75d15, not dirty; configuration `dc1344a43494` | Matches: 1,067,371 raw rows (T1.23); L = 24, tier `short`; calibration 2009-12-01 to 2010-11-30, holdout 2010-12-01 to 2011-11-30 |
| `orii_bench` | Andre | `140afed90e7941d88025a96828caedee` | `b971858cb10b` | `67aff502b5ea` | `backend-lock` 3e75d15, not dirty; configuration `5a5686f5ca0a` | Matches: cut 2010-12-01 to 2011-12-09, R5 off, no split; raw row count 541,910 beside the 541,909 Kumar cites. The difference is explained: the "Year 2010-2011" sheet holds one row more (S1.8a note, SD-79) |
| `cdnow` | Ayes; Andre's gate table must agree | `db103c9f32fb4c49a4f03f310c31a7ae`, 13 Dec 2026 | `63fdbb2395f5` | `ea6cbafed5e8` | `backend-lock` 3e75d15, not dirty; configuration `faf91543adac` | Matches: gate split, calibration 1997-01-01 to 1997-09-30, holdout 1997-10-01 to 1998-06-30; 2,357 customers in calibration, 1,411 with x = 0 (share 0.5986), as published. Andre's cross-check: run `ffaac54882d04808b9c0d608037eb67f`, `backend-lock` 3e75d15, configuration `faf91543adac`; his gate table agrees: 2,357 customers in calibration, 1,411 with x = 0. The sealed hashes differ (Ayes `0800e4f72d41`, Andre `c2f7e8d14bdb`), as they must: each laptop pseudonymizes the CDNOW IDs under its own random dataset key (`core/keys.py`), so the sealed file's bytes differ |
| `pakistan` | Ecie; Andre's run must agree (agreed by Andre, 14 Dec 2026) | `521e0c4718d74c829d0733efaecc6b5f`, 13 Dec 2026 | `90d8a5dd5728` | `2d15d1fd9e7b` | `backend-lock` 3e75d15, not dirty; configuration `14f9fb47ec6e` | Matches the corrected row, not Table 3.7: first and last dates 2016-07-01 and 2018-08-28, L = 25, tier `short` (SD-84; Table 3.7 flagged, C-38). R1 removes 11 rows and R2 273,539, as in the Stage 1 HANDOVER. Andre's cross-check: run `f67f85363e034c5daaa3431bb47da41d`, `backend-lock` 3e75d15, configuration `14f9fb47ec6e`; his report agrees on every count (584,524 raw rows; 40,377 customers in calibration, 29,468 with x = 0, 38,153 new in holdout). The sealed hashes differ (Ecie `22073af37e3e`, Andre `c4a8668cde18`), for the reason given in the `cdnow` row |

The hashes and dirty flags of Andre's rows (`synthetic`, `online_retail_ii`, `orii_bench`) were taken by Ecie on 14 December 2026 from the report files Andre sent, unedited; Andre confirmed them on his laptop on 14 December 2026 (group chat). The `pakistan` row cites Ecie's run, which Andre agreed to on 14 December 2026; his run is the cross-check.

### Table 3.7 rows

The rows and columns of thesis Table 3.7 (PDF p. 95). Each cell is transcribed from the report cited in item 2, and for the local datasets by the custodian by hand (item 3), or the row is flagged for update. The `joenel` row is flagged from the decision records, not from a report; its figures are those of the record cited. The `pakistan` row gives L, the tier and the windows from SD-84, and its counts are filled from the recorded `pakistan` run of item 2; it stays flagged for the manuscript conflict C-38. `synthetic`, `orii_bench` and `cdnow` are not in Table 3.7; their reports are cited in item 2 only.

| Dataset | Complete months (L), tier | Selection origin | Reporting origin | Adversarial split (P) | Report cited | Confirmed or flagged |
|---|---|---|---|---|---|---|
| `ato` | L = 76 (July 2020 to October 2026, declared range), tier `long` | Calibration 2020-07-01 to 2024-10-31, holdout 2024-11-01 to 2025-10-31 | Calibration 2020-07-01 to 2025-10-31, holdout 2025-11-01 to 2026-10-31 | P = (Nov, Dec); adversarial calibration 2020-07-01 to 2025-10-31, holdout 2025-11-01 to 2025-12-31 | Run `96237e1175fa42919366125c6cbc41ac`, run by the custodian on the custodian laptop, 13 Dec 2026, backend-lock 3e75d15 (item 3) | Confirmed: L = 76 with October 2026 as the last complete month, as SP Section 5 states |
| `joenel` | L = 36 (November 2023 to October 2026, declared range, SD-123), tier `long` | Calibration 2023-11-01 to 2024-10-31, holdout 2024-11-01 to 2025-10-31 | Calibration 2023-11-01 to 2025-10-31, holdout 2025-11-01 to 2026-10-31 | P = (Jul, Aug); adversarial calibration 2023-11-01 to 2026-06-30, holdout 2026-07-01 to 2026-08-31 | Run `fe3fc51f93fa4619ba9095516518a1bb`, run by the custodian on the custodian laptop, 13 Dec 2026, backend-lock 3e75d15 | Computed at load, as SP Section 5 asks: matches SD-123 (36 complete months; holdouts November 2024 to October 2025 and November 2025 to October 2026). Flagged for update until Table 3.7's `joenel` row is checked against these values |
| `online_retail_ii` | L = 24 (December 2009 to November 2011), tier `short` | None: the short tier has no selection split | Calibration 2009-12-01 to 2010-11-30, holdout 2010-12-01 to 2011-11-30 | None: the adversarial split is for local and synthetic datasets only | Item 2, run `74c13701acf34ff2852b438bcce97d56` | Confirmed: matches the SP Section 5 acceptance numbers |
| `pakistan` | L = 25 (July 2016 to July 2018), tier `short` (SD-84) | | Calibration July 2016 to July 2017, holdout August 2017 to July 2018 (SD-84) | Undefined (T1.24; HANDOVER, `stage1/loaders/pakistan.py`) | Item 2, run `521e0c4718d74c829d0733efaecc6b5f` (Andre's run `f67f85363e034c5daaa3431bb47da41d` agrees): 584,524 raw rows; R1 = 11, R2 = 273,539; 40,377 customers in calibration, 29,468 with x = 0, 38,153 new in holdout. Pull request 55 (merged on 12 December 2026) closes SD-84, SD-85, SD-86 and SD-104 and applies the status map, so the load of the downloaded file passes (R1 = 11, R2 = 273,539, Stage 1 HANDOVER) | Flagged for update: Table 3.7 gives March 2016 to August 2018 and L = 30; the downloaded file gives L = 25 (SD-84, manuscript conflict C-38) |

### Gate exceptions

An exception names the item it excepts, the reason, the group's decision with each member's initials, and the date. It does not tick the item, and the item's evidence line stays empty. The date is the date of the third set of initials; until then the exception is proposed, and G1 does not pass on it.

| Item | Exception and reason | Initials | Date |
|---|---|---|---|
| 7 (the raw `ato` export is deleted after its load is verified) | Deletion only. The raw `ato` export is kept until the defense, on the three custodian laptops, in place of Real Data Protocol Section 4, step 5 (SD-119, `DECISIONS.md` Section 18.8; pull request 37). Reason: the live upload of SD-118 needs the export at the defense, and the sellers agreed to keeping it until then in their NDAs of 8 December 2026 (18.2, third row). The rest of item 7 still holds before G1: the load is verified against the cleaning ledger, and the encrypted backup exists. Their evidence goes here, in the forms of "How to record evidence" above: ledger check: ; encrypted backup: . After the defense each member deletes the raw export, their demo folder and key, and the Seller results extract, the USB copy is wiped, and each records the date in this checklist. The exception holds only while SD-119 does: if SD-119 is not Closed by G1, or the adviser objects, the export is deleted as item 7 says and the live upload is cut. Item 7 stays unticked and its evidence line stays empty. The exception does not waive item 3 or any other G1 requirement (Andre, comment on pull request 35, 9 December 2026) | Ayes (9 Dec 2026); Ecie (9 Dec 2026); Andre, entered by Ecie at Andre's request (pull request 35, comment of 10 December 2026), on the conditions stated in this row | 10 Dec 2026 |

State of the item 7 exception's conditions on 13 December 2026, outside the initialled row above: both hold. SD-119 reads Closed on `main` (pull request 37, merged on 13 December 2026 at 12:41), and Ayes reports that the adviser answered by email and is in step with the schedule, with no objection (`DECISIONS.md` Section 18.2; the answer stays outside the repository and is not quoted). The exception is therefore in effect. It does not tick item 7: the ledger check and the encrypted backup are still required, and their evidence goes in the exception row. See "What G1 on Sunday 13 December, 14:00, waits for".

State of the item 7 exception on 23 December 2026, outside the initialled row above: the defense took place on 17 December 2026, and SD-128 (`DECISIONS.md` Section 25.4, pull request 70) amends SD-119. The raw `ato` export is now kept until the 100 percent defense, and deleted on the first Saturday after it, or, if the NDAs end first and no extension is signed, on the last day they cover. The row above is unchanged and records the decision of 10 December 2026. The ledger check and the encrypted backup are still required, and item 7 stays unticked with its evidence line empty.

Correction of 28 December 2026, outside the initialled row above: the row speaks of the sellers' "NDAs of 8 December 2026". `ato` signed its NDA & Research Informed Consent on 8 December 2026, and `joenel` signed its own on 25 November 2026, not on 8 December 2026 (Ayes, from the signed text, pull request 75, [comment of 27 December 2026](https://github.com/7Aceace/clv_thesis/pull/75#issuecomment-8109879155)). Stage 1 `DECISIONS.md`, Section 25.7, term 1, names the clauses. The exception is unchanged.

### Gate signature

| Role | Name | Date | Result |
|---|---|---|---|
| Gate signer | Andre | | |

| Commit | Hash (7 characters) | What it is |
|---|---|---|
| Tested commit, target of the tag `s1-g1` | | The `backend-lock` commit (or the numbered tag's commit) that the recorded Stage 1 runs and the second-laptop test run used |
| Pack commit | | The later commit on `main` that holds this filled pack; it is not the tested commit |
