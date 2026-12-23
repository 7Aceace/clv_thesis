# Stage 2 Checklist

This file is the repository copy of the kit document "12 Stage 2 Checklist". Tick a box only when its evidence exists on `main`. References: Stage 2 SPEC.md (SP), Master Spec (MS), REAL_DATA_PROTOCOL (RD).

## A. Before S2.1

- [x] config/constants/published.yaml holds every CDNOW value with its table and page (Stage 1 checklist A)
- [ ] D2.1, D2.2 closed in SP 6
- [ ] Each likelihood formula in SP 4.1 checked against its source PDF by Andre and one other member

## B. Increments

### S2.1 Independent likelihoods and the CDNOW gate (Must, 27 Nov)

- [ ] T2.01 to T2.06 written first, then passing
- [ ] python -m clvpipe stage2 gate --dataset cdnow prints the full table with pass marks
- [ ] The six other defense tables, customer_full_features, and r_hat and ess_bulk in model_param are in stage2.sql before S1.9b saves the CDNOW file for the recorded gate run (firm condition of the deviation from G7; R1)
- [ ] gate_pass row written with the code hash and commit
- [ ] T2.28 passes, and the BTYDplus result is stored in config/constants/btydplus_cdnow.txt (moved from S2.7, G1 and G3)
- [ ] Increment note; HANDOVER code map updated; tag s2.1

### S2.2 Research fits (Must, 1 Dec)

- [ ] D2.3, D2.4, D2.12 closed
- [ ] Shared near-tie selector is used by gate MAP, MLE and research fits, with regression cases for a converged lower-LL start (D2.12; T2.03, T2.04 and T2.11)
- [ ] Fits for online_retail_ii (and pakistan if ready) with converged status recorded
- [ ] MBG/NBD trigger recorded before the first fit of each dataset
- [ ] Independence check stored per split
- [ ] T2.07 to T2.11 pass
- [ ] T2.11 selection-exclusion regression added in S2.3b
- [ ] Increment note; tag s2.2

### S2.3 Forecasts, selection-origin validation, freeze (Must, 2 Dec)

- [ ] D2.5, D2.6, D2.7, D2.9, D2.10 closed
- [ ] T2.12 to T2.17 pass
- [ ] T2.11 verifies S2.3b excludes a fit with no converged start
- [ ] Freeze rows exist for every dataset run so far
- [ ] Increment note; tag s2.3

### S2.4 Reporting-origin validation (Must, 3 Dec)

- [ ] D2.11 closed
- [ ] T2.18 passes: the sealed reader `stage2.holdout` (S2.4a)
- [ ] H-25 agreed: Andre's initials on decisions 1 to 4 of S2.4a (pull request 45, 9 Dec)
- [ ] T2.18 to T2.21 pass
- [ ] Stage 2 reports written for every dataset with a freeze
- [ ] Increment note; tag s2.4

### S2.5 Adversarial split and seasonality gap (Must for the defense, before the backend lock)

- [ ] T2.22, T2.23 pass
- [ ] Synthetic planted-peak result in the Stage 2 report
- [ ] Increment note; tag s2.5

### S2.6 Deployment refit and CLV (Must for the defense, before the backend lock; Must for G2)

- [x] D2.8 closed with a cited discount-rate source
- [ ] customer_full_features gets rows only after the freeze row exists, and a trigger refuses earlier rows (Rule S; R2)
- [ ] DECISIONS.md records whether a too-short dataset and orii_bench need the copy in customer_full_features (condition of Andre and Ecie on R2)
- [ ] T2.24 to T2.26 pass
- [ ] Every deployment figure labelled “unvalidated deployment forecast”
- [ ] Increment note; tag s2.6

### S2.7 MCMC intervals and cross-checks (after the defense)

- [ ] T2.27 passes
- [ ] R-hat and ESS recorded for every MCMC fit
- [ ] BTYDplus comparison CSV of Online Retail II stored under reports/
- [ ] Increment note; tag s2.7

## C. Real data (custodian, RD)

- [ ] ato Stage 2 fit and validate run in a plain terminal after G1
- [ ] Ato freeze record read on the laptop; reporting-origin table transcribed by hand where the NDA allows
- [ ] ato seasonality gap run after S2.5 merges

## D. Gate G2-D (kit date Friday 4 December, 18:00; to be signed by Andre, who leads, on `backend-lock`; planned for Sunday 13 December 2026, 19:00, by the SC-1 third amendment of 12 December 2026, pull request 57, and moved because the evidence was completed on 15 and 16 December 2026; the signing date goes here when the gate signature is filled)

G2-D is the defense subset of Gate G2 (Stage 2 SPEC Section 8). It covers Stage 2 only: the Stage 1 records it builds on are G1's (`docs/stages/stage1/CHECKLIST.md` Section D). G2-D does not pass while an item of this section is open. An exception the group chooses is recorded under "Gate exceptions" below, and never as the evidence of the item it excepts. If Stage 2 runs slowly on Sunday, G2-D moves to Monday 14 December after 10:00 (Timeline v3, pull request 40), through N5.

This section is the G2-D evidence pack, laid out like the G1 pack (pull request 35). The recorded evidence below is incomplete; unfilled fields and unchecked boxes remain open.

### How to record evidence

Write the evidence on the line under its box, then tick the box in the same pull request.

| Kind of evidence | Format |
|---|---|
| Passing test | `<test IDs or file>: <passed>/<total> on <laptop> at backend-lock <7-character hash>, <date>`; the log stays outside the repository if it shows a home path |
| CDNOW gate pass | `cdnow gate run <run_id>, attempt <attempt_id>, gate_pass written <created_at>; gate_attempt.git_commit <7-character hash> (backend-lock); <laptop>`. The two gate tables of Sunday (Ayes and Andre) must agree; name both runs |
| Freeze record of a public or synthetic dataset | `<dataset_id>: freeze run <run_id>, tier <long or short>, selected_on <selection or reporting>, git_commit <7-character hash>`; for the short tier also `freeze_choice run <run_id>` |
| Stage 2 report of a public or synthetic dataset | `<role folder>/<dataset_id>/reports/stage2_run_<run_id>.json` (and `.md`), relative to the data folder (`CLV_DATA_DIR`, default `~/thesis-data`); `sha256 <first 12 hexadecimal characters>` of the report file, as the `artifact` row of kind `report_json` or `report_md` records it; `backend-lock <7-character hash>` |
| Freeze record or report of a local dataset (`ato`, `joenel`) | `read on the custodian laptop by the custodian on <date>; run <run_id>`. No path and no hash, and only the figures the NDA allows, transcribed by hand (RD Section 4) |
| Gate exception | Only under "Gate exceptions" at the end of this section, never on the evidence line of the item it excepts |

G2-D cites only runs and test runs made on the commit tagged `backend-lock` (`3e75d15`), or on a later numbered tag (`backend-lock-2`, `backend-lock-3`) that a merge under the one exception or under "Late S2.5 or S2.6" adds (SC-1 third amendment). `backend-lock` itself never moves. Each evidence line names the tag and the commit its run used. A run on any other commit is a dry run, and a check run (SD-124) is never cited.

Stage 2 SPEC Section 8 says "`gate_pass` exists for the code tagged `defense-50`". The SC-1 third amendment moves the signing of G2-D onto `backend-lock`, before `defense-50` exists (Tuesday 15 December, 22:00). Between the two tags the SC-1 third amendment lets only `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml` and documents change. Two merges under the N5 of 15 December 2026 were added on numbered tags: pull request 61 (S2.6 deploy report, `backend-lock-2`, `c3f07c3`) and pull request 65 (S2.2 MAP convergence, `backend-lock-3`, `c172101`). They change `src/clvpipe/stage2/commands.py`, `stage2/deploy_report.py`, `stage2/research.py` and three test files. None of these files, and none of the files the amendment allows, is in the gate pass's hash (`stage2.gate.relevant_files`: the Python and SQL files of `core` and `stage1`, `clvpipe/__init__.py`, `stage2/__init__.py`, `fit.py`, `gate.py`, `likelihoods.py` and `config/datasets/cdnow.yaml`), so a pass on `backend-lock` holds for `defense-50` (`c172101`). The `defense-50` box below checks that.

- [ ] All items in SP 8 (G2-D) met on a fresh clone
  - Status: pending
  - Evidence:
- [ ] Gate review meeting held (HANDOVER_PROTOCOL Section 5)
  - Status: held on 13 December 2026; box unticked until the group ticks it with the rest of the evidence
  - Evidence: gate review meeting on 13 December 2026, attended by all three members (Ayes, Andre, Ecie). The minutes are not shown here because they cover NDA material; the date is confirmed by Ayes in the pull request 62 review of 15 December 2026
- [ ] Tag `defense-50` on `main`, and `stage2 gate` still passes on it (no gate-hashed file changed since `backend-lock`)
  - Status: done on 16 December 2026, after the frontend lock of Tuesday 15 December 2026, 22:00 (SC-1 third amendment); box unticked until the group ticks it
  - Evidence: `defense-50` is `c172101` on `main` (the same commit as `backend-lock-3`), tagged and pushed by Andre on 16 December 2026, with `backend-lock-2` (`c3f07c3`, pull request 61) and `backend-lock-3` (`c172101`, pull request 65, N5 of 15 December 2026). On a clean checkout of `defense-50` on Andre's laptop (WSL Ubuntu-24.04), `stage2.gate.require_gate` returns the recorded pass: attempt 1, run `e083b5c3ad24443fbddcd72583bae022`, `gate_attempt.git_commit` `3e75d15`. The fingerprint saved with that pass still matches, so no gate-hashed file changed since `backend-lock`; pull requests 61 and 65 change only files outside the hash. Checked with `require_gate`, which only reads, not with a new `stage2 gate` run
- [ ] Code-freeze notification sent (NOTIFICATIONS, event N8)
  - Status: both notices sent (`backend-lock` on 13 December 2026, `defense-50` on 16 December 2026); box unticked until the group ticks it.
  - Evidence: Andre sent the `backend-lock` N8 on 13 December 2026 at 12:45 PM: "`backend-lock` is `3e75d1536023cea820138bd013b229dfb18993e3`. No merges to main without N5. Run laptops: fetch tags and check out `backend-lock`." Andre sent the `defense-50` N8 on 16 December 2026 at 11:12 AM: "`defense-50` is `c1721015b9c0006c49fb91b9458691ee7cfd7889`", with `backend-lock-2` (`c3f07c3`) and `backend-lock-3` (`c172101`), and the `require_gate` result above.

### SP 8 (G2-D) items, one by one

The first box of this section holds when all four hold.

- [ ] 1. T2.01 to T2.21 pass on a fresh clone (T2.01 and T2.05 with the CDNOW file present)
  - Status: evidence complete, box unticked until the group ticks it. The 15 December 2026 run on Andre's laptop ("Individual results" below) shows T2.01 to T2.21 passed on a fresh clone at `backend-lock` `3e75d15` with the CDNOW file present; the 13 and 14 December full-suite runs support it
  - Evidence: two laptops passed 1,046 tests with no skips on `backend-lock` `3e75d15`: Ecie's on 13 December 2026 and Andre's on 14 December 2026 (the rerun below). One run was on Ecie's laptop, in a clean fresh clone in WSL at `3e75d15`: `pytest -q -m "not local_data"` reported 1,046 passed, 0 failed, 0 skipped and 42 library warnings in 12 min 28 s; `tests/stage1` reported 549 passed, 0 skipped in 6 min 47 s. The result was shared on 13 December 2026 at 12:08 PM. Ruff format, Ruff check and lint-imports also passed on Andre's laptop. Ecie's run used `-q`, so its individual results are not recorded; see "Individual results" below.
  - Rerun: on 14 December 2026, on Andre's laptop (shared in the group chat at 6:23 PM), a fresh clone at `backend-lock` `3e75d15` reported 1,046 passed and 42 warnings in 17 min 14 s. The supplied individual results include `test_t2_01_published_cdnow_loglikelihoods`, `test_t2_03_fit_mle_selects_lower_converged_start_within_near_tie` and `test_t2_05_cdnow_gate_passes_and_writes_gate_pass`, all passed. For the other individual results, see "Individual results" below.
  - Individual results: `tests/stage2 -m "not local_data" -v -k test_t2_`: 216/216 on Andre's laptop (WSL Ubuntu-24.04, new clone, clean tree) at backend-lock `3e75d15`, 15 Dec 2026, with the CDNOW file present; 0 failed, 0 skipped, 42 library warnings, 2 min 46 s. Every T2 number from T2.01 to T2.21 has at least one test in it, and all 136 of them passed (T2.01 1, T2.02 16, T2.03 11, T2.04 2, T2.05 33, T2.06 5, T2.07 2, T2.08 2, T2.09 3, T2.10 4, T2.11 8, T2.12 2, T2.13 1, T2.14 1, T2.15 4, T2.16 15, T2.17 5, T2.18 5, T2.19 9, T2.20 1, T2.21 6). Run by Andre. The log stays on that laptop because it shows a home path
- [ ] 2. `gate_pass` exists for the tagged code
  - Status: pending. The recorded `cdnow` gate runs on `backend-lock`, Sunday 13 December 2026, from 12:15: Ayes's run and Andre's; the two gate tables must agree. Cited for `backend-lock` (see the note above on `defense-50`)
  - Evidence: the table "Recorded gate runs (item 2)" below. Andre: cdnow gate run `e083b5c3ad24443fbddcd72583bae022`, attempt 1, gate_pass written 2026-12-13T06:02:13Z; gate_attempt.git_commit `3e75d15` (backend-lock); Andre (WSL Ubuntu-24.04). Ayes: cdnow gate run `dfc9754ebbd34e67b9da576a3920608b`, attempt 2, gate_pass written 2026-12-13T05:34:04Z; gate_attempt.git_commit `3e75d15` (backend-lock); Ayes, 30 of 30 passed
- [ ] 3. Selection, freeze and reporting metrics exist for `online_retail_ii` and, run by the custodian, for `ato`
  - Status: pending. Stage 2 on Sunday 13 December 2026, 14:15 to 19:00: Andre runs `online_retail_ii` (with `synthetic` and `pakistan`); Ayes, as custodian, runs `ato` (and `joenel`). The `ato` figures are read on the custodian laptop only
  - Evidence: the table "Recorded Stage 2 runs (items 3 and 4)" below
- [ ] 4. The Stage 2 report for each dataset is in its `reports/` folder
  - Status: pending. One `stage2_run_<run_id>.json` and `.md` per dataset with a freeze, written by `stage2 report`
  - Evidence: the table "Recorded Stage 2 runs (items 3 and 4)" below

### Recorded gate runs (item 2)

| Laptop | Gate run ID | Attempt ID | `gate_pass` created at | `gate_attempt.git_commit` (7) | Tables agree |
|---|---|---|---|---|---|
| Ayes | `dfc9754ebbd34e67b9da576a3920608b` | 2 | 2026-12-13T05:34:04Z | `3e75d15` | yes (see below) |
| Andre | `e083b5c3ad24443fbddcd72583bae022` | 1 | 2026-12-13T06:02:13Z | `3e75d15` | yes (see below) |

Both recorded runs passed 30 of 30 numbers. Source for Ayes's run: its `stage2 gate` output, "CDNOW gate passed: 30 of 30 numbers, run `dfc9754ebbd34e67b9da576a3920608b`", shared on 15 December 2026; its attempt ID, `gate_pass` time and commit were read from the `gate_attempt`, `gate_pass` and `run` tables of Ayes's CDNOW file (Ayes, pull request 62 comment of 15 December 2026). Source for Andre's run: the `gate_check` table of `public/cdnow/cdnow.sqlite` on Andre's laptop (WSL Ubuntu-24.04) holds 30 rows for run `e083b5c3ad24443fbddcd72583bae022`, all with `passed = 1` (6 fits: `pareto_nbd` and `bg_nbd`, each by `map`, `mle` and `btydplus`; 5 numbers each), read on 15 December 2026.

Other gate attempts in Ayes's CDNOW file, not cited: attempt 1, run `b50b2aff77844b9e86531296d673c28f` on `7d7287b` (10 December 2026, before the lock), a dry run; attempt 3, run `84cf1720378a427ca4cb430c0e1eb545` on `3e75d15`, `gate_pass` written 2026-12-13T08:56:28Z, a later pass on `backend-lock` (earlier entered as an "Ace" row; Ace and Ayes are the same member). The group cites attempt 2, Ayes's first pass on `backend-lock` and the run Andre's table comparison used (Ecie and Andre, pull request 62, 15 and 16 December 2026).

Tables agree: the two runs give the same pass mark on all 30 numbers. The `map` and `btydplus` estimates are identical to 6 decimals, and so are all 6 log-likelihoods. The other 8 `mle` estimates differ by at most about 0.015% (Pareto/NBD `beta`), against a tolerance of 1%.

### Recorded Stage 2 runs (items 3 and 4)

One row per dataset with a freeze, filled after the recorded runs on `backend-lock`, in the formats of "How to record evidence". `orii_bench` has no row: it has no split (`split: false`, SD-20), so it has no freeze. The laptop column follows decision B (SD-124, pull request 59). The `ato` and `joenel` rows hold no path and no hash; their figures are read on the custodian laptop. The NDA allows their tier and selected model (Ayes, pull request 62 review of 15 December 2026).

| Dataset | Laptop | Tier | Freeze run ID | Selected on | Selected model | Reporting run ID | `stage2_run_*.json` sha256 (12) | `stage2_run_*.md` sha256 (12) | Tag and commit |
|---|---|---|---|---|---|---|---|---|---|
| `synthetic` | Andre | long | `513c363866a64121bfc3dcce71ac87a2` | selection | `pareto_nbd` | `678a114f31e74e2dbc78a60ee1c7a8f5` | `e1dd8f6cb4fb` | `be579fa72999` | `backend-lock` `3e75d15` |
| `online_retail_ii` (item 3) | Andre | short | `1677916a9bdf4ab9bc67493c238cda09` | reporting | `bg_nbd` | `ac5a93a7b83040b8a1116682f05625ea` (also `freeze_choice`) | `4ca5c802e13e` | `24986262359f` | `backend-lock` `3e75d15` |
| `pakistan` | Andre | short | `2738b7c3de68499cb6bd2d48c020aa63` | reporting | `mbg_nbd` | `ae01f41eab5a4a9399ffe37a9f689192` (also `freeze_choice`) | `332137b92e40` | `91150824a64d` | `backend-lock` `3e75d15` |
| `ato` (item 3) | Ayes (custodian) | long | `1a50c78b1cff4dde941a3044549fb387` | selection | `mbg_nbd` | `6ac89c5836b44b859f39917e28c10989` | read on the custodian laptop by the custodian on 13 Dec 2026; run `6ac89c5836b44b859f39917e28c10989` | read on the custodian laptop by the custodian on 13 Dec 2026; run `6ac89c5836b44b859f39917e28c10989` | `backend-lock` `3e75d15` |
| `joenel` | Ayes (custodian) | long | `744a0612641746da8c47c51569dc96ea` | selection | `pareto_nbd` | `5cacdd46786e42f4a2981c20f5879a38` | read on the custodian laptop by the custodian on 13 Dec 2026; run `5cacdd46786e42f4a2981c20f5879a38` | read on the custodian laptop by the custodian on 13 Dec 2026; run `5cacdd46786e42f4a2981c20f5879a38` | `backend-lock` `3e75d15` |

`selected_on` is `selection` for the long tier and `reporting` for the short tier (H-23). A short-tier row names its `freeze_choice` run in the Reporting run ID cell.

Public report paths are `public/<dataset_id>/reports/stage2_run_<reporting_run_id>.json` and `.md`, relative to `CLV_DATA_DIR`.

Fit runs: `online_retail_ii` `ac4b117f6aa14db78756133404410fd7`; `ato` `f69887b83a744d568c927ef58b2b4887`; `joenel` `8c542311577e4e5e84ddfb564cbf27c5`. For `online_retail_ii`, the frozen rule selects at the reporting origin, and selection and scoring use the same data.

### Also run on Sunday, cited for G2, not G2-D items

S2.5 and S2.6 are Musts for the defense (decision E, SD-124), but G2-D does not ask for them; Gate G2 does (items 2 and 3). Their runs are recorded here so that the deck and the documentation can cite them. Filling this table is not a G2-D condition.

| Dataset | Seasonality run ID (`stage2_seasonality_run_*`) | Deploy run ID | Tag and commit |
|---|---|---|---|
| `synthetic` | `2dfe17f04a9f4f7487a703882c1f4826` | | `backend-lock` `3e75d15` |
| `online_retail_ii` | not run: short tier, L = 24 (T6, T8) | `7626a7c0988e49bbb6f6ec834c0f348d` | `backend-lock` `3e75d15` |
| `pakistan` | not run: short tier (T6, T8) | | |
| `ato` | `15161fddf1e742bab3abbd227c12e582` | `048a0e36782c484492b470dd3ab715d6` | `backend-lock` `3e75d15` |
| `joenel` | `4ec060ff2e1446dfb371c4e4827237d1` | not run: no deployment folder on the custodian laptop (Ayes, 15 December 2026); Ayes runs it on `backend-lock` `3e75d15` | `backend-lock` `3e75d15` (seasonality) |

The `online_retail_ii` and `ato` deployment forecasts are unvalidated.

### What G2-D waits for

As of 15 December 2026: the layout of 13 December plus the recorded evidence entered on 14 and 15 December 2026.

| Open point | What closes it | Where it stands |
|---|---|---|
| Items 1 to 4 | The recorded runs on `backend-lock` and their evidence | Some results are recorded above; required evidence fields remain open |
| Order of the `ato` Stage 2 run and G1 | Section C says the `ato` Stage 2 fit and validate run "after G1". G1 moved to Monday 14 December after 10:00 (N5 of 13 December 2026, `docs/stages/stage1/CHECKLIST.md` Section D), while the recorded runs stay on Sunday | Proposed as decision 4 of the "G2-D evidence pack" section of `DECISIONS.md` (14 December 2026): "after G1" means "after the recorded Stage 1 `ato` run". Awaits all three initials; Ayes initials after confirming on the custodian laptop that the `ato` Stage 2 freeze run started after the recorded Stage 1 `ato` run |
| `defense-50` | The tag at the frontend lock, and the gate check on it | Tuesday 15 December 2026, 22:00 |

### Gate exceptions

An exception names the item it excepts, the reason, the group's decision with each member's initials, and the date. It does not tick the item, and the item's evidence line stays empty. The date is the date of the third set of initials; until then the exception is proposed, and G2-D does not pass on it.

| Item | Exception and reason | Initials | Date |
|---|---|---|---|
| none yet | | | |

### Gate signature

| Role | Name | Date | Result |
|---|---|---|---|
| Gate signer | Andre | | |

| Commit | Hash (7 characters) | What it is |
|---|---|---|
| Tested commit | | The `backend-lock` commit (or the numbered tag's commit) that the recorded Stage 2 runs and the fresh-clone test run used |
| Pack commit | | The later commit on `main` that holds this filled pack; it is not the tested commit |

## E. Gate G2 (Sunday 20 December)

- [ ] All items in SP 8 (G2) met
- [ ] Tag s2-g2 on main, signed off by Andre
- [ ] Gate notification sent (NOTIFICATIONS, event N6)
