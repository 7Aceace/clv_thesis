# Dependencies, Hand-offs and Git Flow

**Read with.** 02 Who Does What, 06 Timeline, 19 Workflow Increment Loop, 20 Handover Protocol. **Covers.** Stages 1 and 2, up to the code freeze on Friday 4 December 2026. **Sources.** The three member plans, the Stage 1 and Stage 2 specifications and code walkthroughs, and the Stage 1 build specification (Sections 3, 4.4, 11, 12 and 13).

This document answers two questions. Can the three tracks really run at the same time, when one member may be finishing Stage 1 while another is still early in it or already in Stage 2? And in what order does code land on `main`, so that each member pulls the right work before building on top of it?

## 1. The short answer

The tracks run in parallel. They are not independent. Twenty-nine hand-offs cross between members before 4 December, and each one is a point where one member's merged code, file or decision becomes another member's input.

| Kind | What it means | Count |
|---|---|---|
| **Wait** | The receiver cannot merge or run until the sender's tag is on `main`. | 6 |
| **Start early** | The receiver builds and tests against a written contract with a stub, then updates from `main` when the tag lands. | 4 |
| **Agree first** | The contract is incomplete, or is written only in one member's own file. Two members coding at once from what is written today would produce pieces that do not fit. | 16 |
| **Conflict** | Two kit documents put the work in an order that cannot hold. | 2 |

One sequencing rule (H-29) sits on top of these and holds across both stages.

The kit was built so that early starts work. Stage 1 increments pass in-memory frames to each other, and Stage 2 reads fixed SQLite tables. A frame whose columns and types are written down can be faked in a test, so the receiver does not have to wait. A frame that is not written down cannot be faked safely. Each member fills the gap with a different guess, and the guesses meet for the first time at integration, usually on the day of a gate.

Whether a member can be deep in Stage 2 while a teammate is early in Stage 1 depends on what the work reads.

1. **Pure functions over frames can run ahead.** Andre's likelihoods (S2.1a) and RFM-T function (S1.6), and Ecie's cleaning rules (S1.4), can be written and tested before the code that feeds them exists, provided the input frame is the agreed one.
1. **Anything that reads a main file, a freeze row or the sealed file waits.** The recorded CDNOW gate, research fits on a public dataset, selection, the sealed reader and the reporting metrics all need another member's tag on `main` first.
1. **Nothing merges before S1.1.** The package skeleton, the error classes, the database layer and the import contracts come from S1.1. Code written before it lands is updated from `main` once S1.1 is there, before review.

The three "What you need, and what others need from you" tables in the member plans do not match each other. Ayes's plan omits the cleaned line items, the occasions frame and the report writer that S1.7 and S1.9b consume; Andre's plan omits the occasions frame that S1.6 is built against; none of the three lists the loader protocol, the money rule or the Stage 2 schema file. The register in Section 3 is the complete list and replaces those tables for planning.

## 2. The map

![Figure 1. Hand-offs and merge order, 23 November to 4 December. Lanes are drivers; the middle band is `main` with a pill per tag; arrows run from a tag to the increment that needs it.](map.png)

Figure 1 places every increment on its planned day in its driver's lane. The middle band is `main`, and each pill on it marks where an increment merges.

- A **solid arrow** is a wait. The receiving branch starts after the tag.
- A **dashed arrow** is a start-early. The receiving branch already exists and updates from `main` when the tag lands.
- An **amber badge** marks a contract to agree before writing code. The number is the hand-off ID in Section 3.
- A **red arrow or badge** marks an ordering conflict (Section 5).
- **Grey boxes** are work outside git: ethics paperwork, custodian runs, gate reviews and the deck.
- An **outlined pill** is a merge with no tag of its own: one half of a split increment before its last half lands, or a Should item that merges after its tag.

Dates are the planned dates from the Timeline. When a tag lands late, every arrow that leaves it moves with it, and the order stays the same. A larger copy of the map, with the register below filtered by member and kind, is in `docs/Group 3 Dependency and Git Map.html`.

## 3. Hand-off register

| ID | From → to | What crosses | Contract written today | Kind | Needed by | Action |
|---|---|---|---|---|---|---|
| H-01 | Ayes S1.0 → all | Repository, protected `main`, hooks, environment and lock file | Stage 1 Checklist A | Wait | 23 Nov | Nothing merges until this exists |
| H-02 | All S1.0 → all | Decisions D1.1 to D1.16; D2.1 to D2.7 and D2.9 to D2.12 | Stage 1 and 2 SPEC, Section 6 | Wait | 23 Nov; 26 Nov | An open decision stops its increment (WORKFLOW 5) |
| H-03 | Ecie S1.0 → Ayes S1.3, C1 | The Ato header row | D1.1, D1.2 | Start early | S1.3: 25 Nov; C1: 30 Nov | S1.3 merges on the generic path; the Shopee column map is final only with the real header |
| H-04 | Andre S1.0 → Ayes S2.1c | `config/constants/published.yaml` with tables and pages; C-01 settled | Stage 2 SPEC 5 | Start early | 26 Nov | Harness tests use a stub table; the real gate run needs the file |
| H-05 | Ayes S1.1 → Ecie, Andre | Package skeleton, `core.errors`, `core.db`, `core.registry`, `tests/conftest.py`, import contracts, dataset config schema | Stage 1 code map; build spec 4.1 | Start early | 24 Nov | Write code before it lands, update from `main` once `s1.1` is there, and never add package `__init__.py` files on your own branch |
| H-06 | Ecie S1.2 → Ayes S1.7, S1.9b; Andre S2.2 | Synthetic export with every edge case, built from a seed | Stage 1 SPEC 8; `build(seed, path)` | Start early | 28 Nov | S1.3 does not wait for it, because its tests use `tests/helpers/files.py` |
| H-07 | Ayes S1.3 → Ecie S1.4 | Canonical frame: `customer_key` (64 lower-case hex, or None), helper columns `_src_file`, `_src_sheet`, `_src_row`; `line_no` assigned after R3 | Ayes's build spec 4.3 and 4.4 only | Agree first | 25 Nov | Put the frame contract in the repository so Ecie's tests build the same frame |
| H-08 | Ayes S1.3 → Ecie S1.8a, S1.8b; Andre S1.8c | Loader protocol in `stage1/loaders/__init__.py`: what `load(cfg)` returns | The code map gives `load(cfg)` and nothing more | Agree first | 25 Nov | State the return type in the S1.3 pull request |
| H-09 | Ecie S1.4 → Ayes S1.7 | Cleaned line-item frame, and the in-memory ledger that S1.7 writes to `cleaning_ledger` | `apply_rules(df, ledger)` and the table DDL; the ledger object is undefined | Agree first | 26 Nov | Agree the ledger object at the S1.4 plan review |
| H-10 | Ayes S1.3 ↔ Ecie S1.5 | Money rule: order-level seller discounts subtracted once in `order_header.value_minor`, and an order at 0 or less removed under R4 (SD-4) | SD-4 in Ayes's build spec; Stage 1 SPEC 4.6 says the order value is the sum of its lines | Agree first | 26 Nov | Ecie accepts or rejects SD-4 at the S1.5 plan review, and the S1.3 column map follows |
| H-11 | Ecie S1.5 → Andre S1.6, Ayes S1.7 | Order header frame, occasions frame, `MonthsInfo` | Ayes's build spec 4.4 only | Agree first | 25 Nov, because S1.6 is built two days before S1.5 | Same repository copy as H-07 |
| H-12 | Andre S1.6 → Ayes S1.7, Andre S1.8c | `rfm_t` | The kit writes `rfm_t(occasions, calib_end, holdout_end=None)`. The build spec adds `*, minor_unit_exp`, renames `customer_id` to `customer_key`, turns an empty holdout into `y = 0`, and reads `value_minor` | Agree first | 25 Nov | Settle the signature at the S1.6 review |
| H-13 | Andre S1.8c → Ayes S1.7, S2.1c | CDNOW loader output: occasions frame with keys, `MonthsInfo` with tier `gate`, and what stands in for the order header | Not written | Agree first | 27 Nov | Agree at the S1.8c plan review |
| H-14 | Ayes S1.7 → Ecie S1.9a; Andre S2.2; Ayes S2.1c | Main and sealed files: `split`, `customer_calib`, `holdout_actual`, `orders` | `schema_stage1.sql` | Wait | 28 Nov | Fixed by the schema |
| H-15 | Ecie S1.9a → Ayes S1.9b | `write_report(conn, cfg)`, aggregate only, hashes written as SD-15 | Code map; SD-15 and K-1 in Ayes's build spec only | Agree first | 29 Nov | Share SD-15 before Ecie writes the report |
| H-16 | Ayes and Ecie S1.9 → Ayes C1; Andre, Ecie G1 | Runner and report on `main`, tag `s1.9` | Stage 1 SPEC 9 | Wait | 30 Nov | The custodian runs Ato only after `s1.9` |
| H-17 | Andre S2.1a → Ayes S2.1c, S2.5 | `ll_*`, `fit_mle`, `expected_y_*`: argument order, parameter names, return types | Function names only (Stage 2 code map) | Agree first | 26 Nov | Agree at the S2.1c plan review |
| H-18 | Andre S2.1b → Ayes S2.1c | MAP fit result: parameter names, estimates, and the point where the log-likelihood is evaluated | "The agreed parameter table", not written | Agree first | 27 Nov | Same review |
| H-19 | Ayes S2.1c → Andre S2.2 onward | Where `require_gate()` lives (K-5); how two files become one code hash, and CRLF versus LF (K-6) | Open | Agree first | 28 Nov | Same review; Andre is the caller |
| H-20 | Ayes S1.7, S1.9b → the gate run by Ayes and Andre | The CDNOW main file with its `gate` rows | Two documents disagree | Conflict | 27 Nov | Section 5.1 |
| H-21 | Ayes and Andre → both | `src/clvpipe/core/schema/stage2.sql`: gate, freeze and seasonality tables (Ayes); fit, forecast and metric tables (Andre) | No owner; the file does not exist yet | Agree first | 26 Nov | Name one owner and an append order |
| H-22 | Andre S2.2, S2.3a → Ayes S2.3b | Converged status in `model_fit`; the `validation_metric` columns that `select_and_freeze` reads | Named in Ayes's S2.3b plan, not in Andre's | Agree first | 1 Dec | Agree on 1 Dec, before tests |
| H-23 | All → Ayes S2.3b; Andre S2.3a, S2.4b | Short-tier selection reads the reporting holdout, which stays sealed until a freeze exists (C-37) | Open | Conflict | 1 Dec | Section 5.2; group decision |
| H-24 | Ayes S2.3b → Andre S2.4b | The freeze row, and the T2.17 trigger on Andre's reporting metrics table | Stage 2 SPEC 4.5 | Wait | 2 Dec | Reporting metrics only after the freeze |
| H-25 | Ayes S2.4a → Andre S2.4b, S2.6; Ayes S2.5 | Sealed reader API: what `open_reporting`, `read_reporting_occasions` and `read_customer_full` return | Function names only | Agree first | 2 Dec | Agree on 2 Dec; Andre builds against a fake reader |
| H-26 | Andre S2.4b → Ecie deck | The Stage 2 report | Contents in Stage 2 SPEC 4.6; Ecie's plan also schedules a "Stage 2 report layout" for 2 Dec | Agree first | 2 Dec | SPEC 4.6 is the layout; Ecie maps its sections to slides |
| H-27 | Ayes C2 → Ecie deck | Ato Stage 2 aggregates within the NDA | REAL_DATA_PROTOCOL | Wait | 3 Dec, evening | Transcribed by hand, never sent as files |
| H-28 | Ecie S1.2 → Ayes S2.5 | Planted-peak and stationary long-tier exports for T2.23 (K-9) | Not promised by S1.2 | Agree first | 3 Dec | A builder option from Ecie, or exports built inside the test (Should) |
| H-29 | Ayes S2.3b → Stage 1 code of Ecie and Ayes | After a freeze, Stage 1 reruns are refused for that dataset (SD-8) | SD-8 | Rule | 2 Dec | Section 6 |

## 4. When each gap closes

Every "Agree first" item closes at a review that is already in the workflow. None of them needs a new meeting. What changes is that the item is named in the plan before code starts, and the answer is written down where all three members read it.

| When | Where | Hand-offs | Who agrees |
|---|---|---|---|
| Today, before more code | One Markdown file in the repository, for example `docs/contracts/frames.md`, merged as a documentation pull request | H-07, H-11, H-15 | Ayes copies build spec 4.3, 4.4 and 4.7, SD-4 and SD-15 into it; Ecie and Andre confirm |
| S1.3 pull request | Plan review | H-08, and the column-map side of H-10 | Ayes; Ecie reviews |
| S1.6 review | Code review | H-12 | Andre; Ayes reviews |
| S1.4 plan review | Plan | H-09 | Ecie; Ayes reviews |
| S1.5 plan review | Plan | H-10 | Ecie; Ayes reviews |
| S1.8c plan review | Plan | H-13 | Andre; Ayes reviews |
| 26 Nov, Stage 2 decisions and the S2.1c plan review | Meeting and plan | H-17, H-18, H-19, H-20, H-21 | Ayes and Andre |
| S1.9a plan review | Plan | H-15 check | Ecie; Andre reviews |
| By 1 Dec | N5 decision | H-23 | All three |
| 1 Dec | S2.3b plan review | H-22 | Ayes and Andre |
| 2 Dec | S2.4a plan review | H-25, H-26 | Ayes, Andre and Ecie |
| By 3 Dec, Should | S2.5 plan | H-28 | Ayes and Ecie |

## 5. The two ordering conflicts

### 5.1 The CDNOW gate reads a file that does not exist on 27 November (H-20)

**What the documents say.** The Timeline and Andre's plan say the gate needs only the CDNOW loader, the RFM-T function and the likelihood code, and that it passes on Friday 27 November. The Stage 1 build specification (Section 11) and the S2.1c plan say the gate harness reads `customer_calib` rows of split `gate` from the CDNOW main file. Under the write-once rule (SD-7), only `stage1.splits` writes those rows. S1.7 merges on Saturday 28 November and the runner that writes the CDNOW main file (S1.9b) merges on Sunday 29 November. Both readings cannot hold.

**A second effect.** `require_gate()` refuses every non-CDNOW fit until a `gate_pass` row exists for the current model code (Stage 2 SPEC 2). Andre's S2.2 fits on the synthetic export start on 28 November. If the guard sits inside every fit call, those fits are refused until 29 November at the earliest. Each later edit to `likelihoods.py` or `fit.py` changes the code hash, so the gate reruns before the next fit on a public dataset. That is the intended behaviour, and it means changes to `fit.py` during S2.2 are best batched.

**Options for the S2.1c plan review.**

1. **Prove the numbers on 27 November, record them on 29 November.** The harness keeps its comparison logic in a function that takes a calibration frame. On 27 November that frame comes from `cdnow.load` and `rfm_t(occasions, 1997-09-30, 1998-06-30)` in memory, and the comparison table is printed, not stored. On 29 November, after S1.9b, `python -m clvpipe stage2 gate --dataset cdnow` reads the main file and writes `gate_check` and `gate_pass`. The 27 November milestone still answers the question that matters, whether the likelihood code is right, and the record exists before G1 on 30 November.
1. **Move the gate milestone to 29 November.** Simpler, and it gives up two days of warning if the likelihood is wrong.
1. **Let the CDNOW loader write its own main file.** This breaks SD-7 and the single writer of the split tables, so it is listed only to be ruled out.

Whichever option the group picks, K-5 (where `require_gate()` lives) is settled in the same review, because it decides whether Andre's synthetic fits on 28 and 29 November run at all.

### 5.2 Short-tier selection needs the sealed file, and the sealed file needs the freeze (H-23, C-37)

Online Retail II has L = 24, which puts it in the short tier. Stage 2 SPEC 4.5 selects short-tier models at the reporting origin. The reporting holdout counts live in the sealed file, and `open_sealed_reader` refuses until a freeze row exists. Selection needs the sealed data and the sealed data needs the selection, so as written no freeze can be written for Online Retail II, and the 3 December milestone "selection, freeze and reporting metrics for Online Retail II" cannot be met. Ato (long tier, L = 76) and the synthetic export (at least 36 complete months) are not affected.

This needs a group decision (N5) before 1 December. Manuscript Section 3.2.6 (PDF p. 98) and Section 3.2.5 (PDF p. 96) are the two passages in tension. The S2.3b plan describes one possible shape: for the short tier, the freeze row records every candidate fit, its parameters and the fixed selection rule before the sealed file opens; the file then opens, every candidate is scored, and the rule picks the model mechanically with `flagged_same_data = 1`. The group may prefer another shape. Any shape changes T2.16 and T2.17 and both of Andre's S2.3a and S2.4b, which is why it is not an implementation detail for one member to settle.

## 6. The sequencing rule: Stage 1 is final for a dataset before its freeze (H-29)

SD-8 lets Stage 1 rerun and replace its data until a freeze exists, and refuses a rerun after it, because a changed Stage 1 after selection would invalidate the selection. A cleaning, occasion or split fix that merges after a dataset is frozen cannot reach that dataset without discarding the freeze, and the kit has no procedure for that.

Before Ayes runs S2.3b on a dataset, Ecie and Ayes confirm in the group chat that no Stage 1 change is pending for it. A Stage 1 bug found after that point is fixed on `main` for the datasets that are not yet frozen. For a frozen dataset it is recorded in the increment note, and whether to discard the freeze is a group decision (N5).

## 7. Git: how each member pushes and pulls

### 7.1 Rules for every member

The group's git rules are in the Git Rules sheet, `docs/GitFlow_v2.pdf`: branch names, the daily loop, staying current with `main`, pull requests, reviewers, tags, conflicts, and what to do when something goes wrong. Two of its rules matter most for this document. Everyone branches from `main` and updates from `main` only, and a pull request merges only when its tests pass on top of the latest `main`. Together they let increments merge in any order while the real dependencies in Section 3 still hold, because a pull request that needs unmerged code fails its tests and cannot merge.

This section keeps only what is specific to the hand-offs: the planned merge order and what each member waits for before starting.

### 7.2 Merge order on `main`

| Day | Lands on `main` | Driver | Merged by | Pulled next by |
|---|---|---|---|---|
| Mon 23 Nov | Initial commit, then branch protection | Ayes | none | Everyone clones |
| Mon 23 Nov | `published.yaml` (S1.0) | Andre | Ayes | Ayes for S2.1c |
| Tue 24 Nov | `s1.1` | Ayes | Andre | Ecie (S1.2, S1.4); Andre (S2.1a, S1.6) |
| Wed 25 Nov | `s1.2` | Ecie | Ayes | Ayes (S1.7); Andre (S2.2) |
| Wed 25 Nov | `s1.3` | Ayes | Ecie | Ecie (S1.4 update, S1.8a); Andre (S1.8c) |
| Wed 25 Nov | `s1.6` | Andre | Ayes | Ayes (S1.7); Andre (S1.8c) |
| Wed 25 Nov | S2.1a, untagged | Andre | Ayes | Ayes (S2.1c) |
| Thu 26 Nov | S1.8c, untagged | Andre | Ayes | Ayes (S1.7 gate split) |
| Thu 26 Nov, morning | `s1.4` | Ecie | Ayes | Ecie (S1.5); Ayes (S1.7 update) |
| Fri 27 Nov | `s1.5` | Ecie | Ayes | Ayes (S1.7 update) |
| Fri 27 Nov | S1.8a, then `s1.8` (S1.8c is already in) | Ecie | Ayes | Ayes (S1.9b) |
| Fri 27 Nov | `s2.1` (S2.1b and S2.1c), subject to Section 5.1 | Andre, Ayes | each other | Andre (S2.2) |
| Sat 28 Nov | `s1.7` | Ayes | Ecie | Ecie (S1.9a); Andre (S2.2) |
| Sat 28 Nov | S1.8b, untagged (Should; `s1.8` does not wait for it) | Ecie | Ayes | Ayes (S1.9b) |
| Sun 29 Nov | `s1.9` (S1.9a and S1.9b) | Ecie, Ayes | Andre | Ayes (C1); Andre (S2.2 on public data) |
| Mon 30 Nov | `s1-g1` | Gate G1 | Andre signs | Everyone |
| Tue 1 Dec | `s2.2` | Andre | Ayes | Ayes (S2.3b update); Andre (S2.3a) |
| Wed 2 Dec | `s2.3` (S2.3a and S2.3b) | Andre, Ayes | each other | Ayes (S2.4a); Andre (S2.4b) |
| Thu 3 Dec | `s2.4` (S2.4a and S2.4b) | Ayes, Andre | each other | Ayes (C2, S2.5); Ecie (deck) |
| Fri 4 Dec, 18:00 | `defense-50` | All | Andre signs G2-D | Everyone |

### 7.3 Before you start an increment, pull these

**Ayes**

| Increment | Wait for | Update from `main` when it lands | Agree first |
|---|---|---|---|
| S1.1 | S1.0 | none | D1.7, D1.9 |
| S1.3 | `s1.1` | Ato header row (outside git) | H-08, H-10 |
| S2.1c | `s1.1`, `published.yaml` | S2.1a, S2.1b | H-17, H-18, H-19, H-21; conflict H-20 |
| S1.7 | `s1.6` | `s1.2`, `s1.4`, `s1.5`, S1.8c | H-09, H-11, H-12, H-13 |
| S1.9b | `s1.7`, `s1.8` | S1.9a, S1.8b | H-15 |
| C1 | `s1.9` | none | none |
| S2.3b | `s2.2` | S2.3a | H-22; conflict H-23 |
| S2.4a | `s2.3` | none | H-25 |
| S2.5 | `s2.4` | none | H-28 |

**Ecie**

| Increment | Wait for | Update from `main` when it lands | Agree first |
|---|---|---|---|
| S1.2 | S1.0 | `s1.1` | none |
| S1.4 | `s1.1` | `s1.3` | H-07, H-09 |
| S1.5 | `s1.4` | none | H-10, H-11 |
| S1.8a, S1.8b | `s1.3` | none | H-08 |
| S1.9a | `s1.7` | none | H-15 |
| Stage 2 tables in the deck | `s2.4`, and the C2 aggregates | none | H-26 |

**Andre**

| Increment | Wait for | Update from `main` when it lands | Agree first |
|---|---|---|---|
| `published.yaml` | S1.0 | none | C-01 |
| S2.1a | nothing to write; `s1.1` to merge | `s1.1` | H-17 |
| S1.6 | `s1.1` | none | H-11, H-12 |
| S1.8c | `s1.6` | `s1.3` | H-08, H-13 |
| S2.1b | S2.1a merged | none | H-18 |
| S2.2 | `s2.1` with a recorded gate; `s1.7`; `s1.9` for public data | `s1.2` | H-19, H-21 |
| S2.3a | `s2.2` | none | H-22; conflict H-23 |
| S2.4b | `s2.3` (the freeze) | S2.4a | H-24, H-25, H-26 |

### 7.4 Review is a hidden dependency

A pull request waits when its reviewer is busy. Under the kit's reviewer assignments, Ayes merges twelve pull requests before the defense (S1.2, S1.4, S1.5, S1.6, the three S1.8 loaders, S2.1a, S2.1b, S2.2, S2.3a and S2.4b) on top of the most production code in the group. Andre merges seven (S1.1, S1.9a, S1.9b, S2.1c, S2.3b, S2.4a and S2.5). Ecie merges two (S1.3 and S1.7).

The Timeline already names Ecie as second reviewer on Track A and C merges, and she carries the spare capacity. Moving the first review of S1.6, S1.8c and S2.1a to Ecie would take three merges off the busiest member in the week the gate is due. Changing a reviewer is a group decision.

### 7.5 Files that more than one member edits

| File | Who edits it | How to avoid a conflict |
|---|---|---|
| Stage HANDOVER code map and handover record, stage CHECKLIST | Every driver, in step 9 of every increment | Edit only your own rows and update from `main` right before merge. These Markdown files are not in the repository yet (K-11), so S1.0 decides where they live |
| `src/clvpipe/core/schema/stage2.sql` | Ayes (gate, freeze, seasonality), Andre (fits, forecasts, metrics) | One owner (H-21); each increment appends its own block under a comment carrying its ID |
| `src/clvpipe/core/errors.py` | Ayes (S1.1), and anyone adding a refusal, such as the gate refusal in S2.1c | Add new classes at the end and name them at plan review |
| `config/datasets/*.yaml` | Ayes (schema in S1.1; `ato`, `joenel`, synthetic in S1.3), Ecie (`online_retail_ii`, `orii_bench`, `pakistan`), Andre (`cdnow`) | One file per dataset, and nobody edits another member's file |
| `config/status_maps/shopee.yaml` | Ayes (S1.3, and C1 step 5); Ecie confirms meanings | Changes only through a pull request from a development session |
| `stage1/commands.py`, `stage2/commands.py`, `clvpipe/__main__.py` | Ayes (S1.1 stub, S1.9b, S2.1c), Andre (Stage 2 steps) | One registration line per step, appended |
| `pyproject.toml`, `environment.yml`, `conda-lock.yml` | Ayes (S1.0, S1.1); any later dependency change | A dependency change needs an N5 decision (CONTRIBUTING 7) |

## 8. Line endings and platforms

CONTRIBUTING Section 2 and Stage 1 Checklist A expect every development laptop to run Linux, macOS or WSL2. If any member works on native Windows instead, two things break when the pieces are combined. The gate's code hash differs between a CRLF and an LF checkout of the same commit (K-6), so a gate passed on one laptop fails `require_gate()` on another. And `conda-lock.yml` resolves per platform, so a lock made on Linux does not install on Windows. The fix belongs in S1.0: work inside WSL2 as the checklist asks, or commit a `.gitattributes` holding `* text=auto eol=lf`, lock for every platform in use, and hash the model files after normalizing line endings.

## 9. What each member reads before the next line of code

| Member | Hand-offs |
|---|---|
| Ayes | H-07, H-08, H-10, H-11 and H-15 (share the contracts), then H-19 to H-23 |
| Ecie | H-07, H-09, H-10, H-11, H-15, H-26, H-28, H-29 |
| Andre | H-11, H-12, H-13, H-17 to H-23, H-25 |
