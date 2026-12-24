# Decision record: FX-1 May a minimal demo viewer be built after the backend lock?

Raised by: Ecie   Date: 2026-12-05, revised 2026-12-07 (twice)   Needed by: DEMO-UI, before any code merges; the frontend lock on Tuesday 15 December 2026, 22:00 (SC-1, second amendment of 11 December 2026; it was Saturday 12 December 2026 under the amendment of 9 December). Passed with the viewer unmerged: Section "Dates and outcome (22 December 2026)". New deadline: Wednesday 6 January 2027, 12:00, tag `redefense-lock` (D1, initialled by all three on 23 December 2026)

Status: **Initialled by all three on 7 December 2026.** SC-1 (pull request 38), on which option b depends, is initialled by all three too and merged. Conditions 5, 6 and 8 are amended on 8 December 2026 for seller data (below): **initialled by all three** by 9 December 2026 (`DECISIONS.md`, Section 4). Condition 5 is amended again on 22 December 2026 for the public upload of UI-15 and UI-16, initialled by all three (`DECISIONS.md`, Sections 6 and 7). The question, the options and conditions 1 to 8 below are kept as initialled on 7 December 2026; where they say "synthetic-only" or "never runs on the custodian laptop", the amendment replaces them. The frontend lock of condition 3 passed on 15 December 2026 with the viewer unmerged, and the viewer was shown at the defense from an unmerged branch: Section "Dates and outcome (22 December 2026)". The new deadline of D1, Section "New deadline after the passed lock (D1)", is initialled by all three on 23 December 2026, so conditions 3 and 8 read as it says.

## Question

May one member build a minimal, read-only, synthetic-only demo viewer for Stages 1 and 2 after the backend lock, and merge it by the frontend lock, so the panel can see the progress of the pipeline on screen?

(As initialled on 7 December 2026. Since the amendment of 8 December 2026 the viewer also has seller pages, on a custodian laptop only; it is no longer synthetic-only.)

## Context

The kit set the code freeze on Friday 4 December, the hard stop on Sunday 6 December and the defense on Tuesday 8 December (Master Specification Section 3; Timeline 06, Section 1). This record is an exception to Defense Kit Section 6, rule 1: "No code changes after Sunday 6 December, 18:00." (`23_Defense_Kit_Dec8.pdf`). The defense is on Wed 16 or Thu 17 December 2026 (day to be confirmed). SC-1 (`docs/kit_v3/SC-1_Defense_Dates_Decision.md`, pull request 38; confirmed in the meeting, reported by Ecie, and initialled by all three on 7 December 2026) sets a backend lock on Wednesday 9 December, 18:00, and a frontend lock on Friday 11 December, 18:00; between the two, only `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml` and documents may merge (SC-1, Decision, "What may merge in each period"). The SC-1 amendment of 9 December 2026 (pull request 46), initialled by all three on 9 December 2026, moves the backend lock to Friday 11 December, 22:00, and the frontend lock to Saturday 12 December, 22:00.

The first two versions of this record set the deadlines "Sunday 6 December" and "Wednesday 9 December". Both belong to the 8 December plan and are withdrawn. SD-116 (branch `docs/c1-ato-at-defense`, pull request 37, not merged) said "no viewer or other interface is built for the day". Its owner replaced that text with the amendment in Section "SD-116 amendment" below, word for word (`d221125`), and all three members initialled SD-116 as amended on 7 December 2026 (Section 18.3), so the two records agree.

The dashboard of the thesis is Stage 4 increment S4.6, planned for 22 February to 7 March 2027 (Timeline 06, Section 4; `16_Stage4_Specification.pdf`, Sections 3 and 4.7). The demo viewer is not S4.6, not Figure 3.8, and does not replace either.

## Options

| Option | What it means in code | For | Against |
|---|---|---|---|
| a. No viewer | Nothing changes. The defense uses the demo script and the saved reports (`23v3_Defense_Kit_Dec16`, Section 3), and SD-116 stays as written | No risk to the locks, the deck or the gates | Results stay in a terminal and a Markdown report |
| **b. Minimal synthetic viewer, merged by the frontend lock (chosen)** | New files under `src/clvpipe/demo/` and `tests/demo/`, and one import-contract change in `pyproject.toml` (UI-7). The viewer shows the Stage 1 report fields of the newest `synthetic` run when that run succeeded, each with its field name, and the CDNOW gate table when `require_gate` accepts the demo folder's pass. One button builds the synthetic export and runs Stage 1 of `synthetic` in the demo's own data folder. There is no file upload | Shows progress on screen; a real export cannot enter; every figure names its report field; the backend is fixed while it is built | Ecie builds it in the week that also holds the G1 pack and the deck; the build button needs a clean Git checkout on the demo laptop |
| c. Viewer plus upload of the synthetic export | Withdrawn on 7 December 2026: an upload under the synthetic ID skips the custodian guard, so a seller export dropped there would load without the guard (review of pull request 33, finding S2) | | |

## Conditions of option b

1. **Scope.** New files only: `src/clvpipe/demo/`, `tests/demo/`, the documents of DEMO-UI, and the UI-7 change to the sealed-file contract in `pyproject.toml`. No change to `clvpipe.core`, `clvpipe.stage1` to `clvpipe.stage4`, `stage4/app/`, the schema, the configs or any existing test.
2. **Order.** The viewer needs Stage 1 only (pull requests 30 and 31, both on `main`). It never delays Stage 2, the recorded runs, G1, G2-D, C2 or the deck: on Saturday 12 December (SC-1, as amended on 9 December 2026) the recorded runs and the gates come first (Timeline v3, Section 4).
3. **Deadline.** Merged by Sat 12 Dec 2026 22:00, or dropped (SC-1, as amended on 9 December 2026; it was Fri 11 Dec 2026 18:00). Checkpoints: the code pull request is open on Tuesday 8 December, 21:00, and its first review ends on Thursday 10 December, 21:00. A missed checkpoint drops the build button first, then the viewer (Timeline v3, Section 5).
4. **Fallback.** The demo script and its fallback (`23v3_Defense_Kit_Dec16`, Section 3) stay as they are, whatever happens to the viewer.
5. **Data.** Synthetic data only, plus the CDNOW gate table. The viewer refuses every dataset ID except `synthetic` and `cdnow` before reading its config, so `ato` and `joenel` are refused by name. It runs only with `CLV_DATA_DIR` and `CLV_SECRETS_DIR` set to its own folders, never `~/thesis-data` or `~/thesis-secrets`, and refuses a data folder that holds `local/`. A press of the build button writes, inside `public/synthetic/` of that folder, the export (two workbooks and `fixtures/`), the main file, the sealed holdout file (written by `stage1.splits`), the dataset key, the reports, and, when a previous main file cannot be used, its `.old-` copy (SD-111). It refuses when the export folder holds a file the builder does not write. The custodian guard is never bypassed. Runs started by the button are demo runs, never cited (UI-8).
6. **Network.** The viewer starts with `python -m clvpipe.demo`, which binds Streamlit to `127.0.0.1` with `browser.gatherUsageStats` false, and the page refuses to render otherwise.
7. **Review.** Andre reviews the pull request under `19_Workflow_Increment_Loop.pdf`, Sections 4 and 6, and every member can explain each file of `src/clvpipe/demo/` by the drills of Saturday 12 December (`23v3_Defense_Kit_Dec16`, Section 4).
8. **Machine.** The viewer runs from a clean Git checkout of `defense-50` with `pip install -e .`, because a Stage 1 run refuses outside a checkout (`core.registry.git_state`). It never runs on the custodian laptop.

Conditions 5, 6 and 8 above are the text initialled on 7 December 2026, kept as history. They read as amended on 8 December 2026, in the next section. Conditions 3 and 8 also read as D1 says since 23 December 2026 (Section "New deadline after the passed lock (D1)", items 1 and 3): condition 3 sets Wednesday 6 January 2027, 12:00, `redefense-lock`, and condition 8 names a checkout of `redefense-lock` in place of `defense-50`. Condition 5 also reads as UI-19 says since all three initialled it on 23 December 2026 (`DECISIONS.md`, Section 2.3, row "FX-1, condition 5", and Section 11): "A seller page shows the Stage 1 report and each customer's first 12 characters of its keyed hash and, from the trace files of the recorded run, the Stage 2 results that SD-127 allows for that customer (UI-19), never a raw row, username, name, phone, address, order ID or province." Condition 5 also ends with the wording of UI-18 since all three initialled it on 24 December 2026 (Section "Amendment of 24 December 2026: the Stage 2 results page").

## Amendment of 8 December 2026: seller data (SD-117, SD-118, SD-119)

The group decided on 8 December 2026 that the panel sees the seller datasets customer by customer, with every customer hashed (SD-117), that the defense shows a raw seller export being loaded and hashed live (SD-118), and that each member's laptop is a custodian laptop for the defense (SD-119). The records are in `docs/stages/stage1/DECISIONS.md`, Sections 18.4 to 18.9 (pull request 37). This amendment changes conditions 5, 6 and 8 as follows. Conditions 1 to 4 and 7 stand as written. Initials are in `DECISIONS.md`, Section 4.

**Condition 5, data.** In place of "Synthetic data only, plus the CDNOW gate table. The viewer refuses every dataset ID except `synthetic` and `cdnow` before reading its config, so `ato` and `joenel` are refused by name." read:

> The viewer has two kinds of page. The synthetic pages (the build button, the results and the gate table) read `synthetic` and `cdnow` only, and refuse every other dataset ID before reading its config. The seller pages read a local dataset, `ato` or `joenel`, and nothing else: "Seller results" (UI-10) reads the extract that the custodian wrote with `python -m clvpipe.demo extract`, and "Seller upload" (UI-11) takes the raw Seller Centre export, loads it with `stage1.pipeline.run` and hashes every buyer with the demo folder's own key. Every read or write of a local dataset passes the custodian guard first (`core.guard.ensure_custodian`), unchanged.

In place of "and refuses a data folder that holds `local/`" read:

> and refuses a data folder that holds `local/` unless it carries the `.clvpipe-demo` marker, so the viewer never writes into the custodian's real data folder or next to the recorded runs.

Add at the end of condition 5:

> A seller page shows the Stage 1 report and each customer's first 12 characters of its keyed hash, never a raw row, username, name, phone, address, order ID or province. A live upload writes the raw export, a main file, a sealed holdout file and a key into the demo folder. The viewer reaches them in two ways only. `stage1.pipeline.run` reads the raw export, creates and uses the key, and writes the main file and the sealed file, as any Stage 1 run does. The Seller upload page then reads that main file read-only (`local.seller_view`, `core.db.connect(..., readonly=True)`) to show the report and the hash prefixes. The sealed file stays closed: only `stage1.splits` writes it, the post-run check hashes its bytes without opening it as a database (SD-112), and the viewer is a source module of the sealed-file contract (UI-7). Apart from writing the uploaded files into the raw folder (`local.ingest_upload`), the viewer's own code never reads the raw export or the key. It never opens the real data folder, the real key or the recorded runs. All four are deleted with the demo folder after the defense (SD-119). Upload runs are demo runs, never cited (UI-8).

**Condition 6, network.** Add:

> On a custodian laptop the network is off while the viewer runs. The upload goes through a private browser window with no extensions and no sync. After the demo the viewer is stopped, because the guard's confirmation lasts for the whole process.

**Condition 8, machine.** In place of "It never runs on the custodian laptop." read:

> The synthetic pages run on any member's laptop. The seller pages run only on a custodian laptop (SD-119), under the Real Data Protocol, Section 2, setup, with the viewer started from a plain terminal with `CLV_CUSTODIAN=1`.

## SD-116 amendment (applied by its owner, Ayes, in `d221125`)

In SD-116 (`docs/stages/stage1/DECISIONS.md`, Section 18, branch `docs/c1-ato-at-defense`), replace "and no viewer or other interface is built for the day" with:

> and no viewer or other interface shows `ato`. The DEMO-UI viewer (FX-1, UI-1 to UI-9) shows synthetic data and the CDNOW gate table only, refuses `ato` and `joenel` by name, and never runs on the custodian laptop

The amendment needs the initials of all three members in Section 18.3, with SD-116 itself. FX-1 and SD-116 are initialled together, or the viewer is dropped.

This is the SD-116 text initialled on 7 December 2026, kept as history. For the seller pages, SD-117 to SD-119 (Sections 18.4 to 18.9, pull request 37) change it: the viewer may show `ato` and `joenel`, hashed, and may run on a custodian laptop, as the amendment of 8 December 2026 above says.

## Amendment of 22 December 2026: the public upload (UI-15, UI-16)

UI-15 and UI-16 were initialled by all three on 22 December 2026 (`DECISIONS.md`, Sections 6 and 7), so condition 5, as amended on 8 December 2026, takes their wording. Conditions 1 to 4 and 6 to 8 are not changed by this amendment.

**Condition 5, data.** Add after the sentence on the seller pages:

> A third kind, the public upload of UI-15, reads the published file of `online_retail_ii` or `pakistan`, checked against the hash its config pins, on any laptop and without the guard, and shows the report and the customers by hash prefix, and, after a run, five rows of the published file and the same lines in the main file (UI-16).

Where the amended condition says "The viewer has two kinds of page", read three.

## Amendment of 24 December 2026: the Stage 2 results page (UI-18)

UI-18 was initialled by all three on 24 December 2026, on its text at `d721b77` (`DECISIONS.md`, Section 9; pull request 67), so condition 5 takes its wording. Conditions 1 to 4 and 6 to 8 are not changed by this amendment. The change to condition 3 that Section 9 proposed for 16 December 2026 passed unused and is not made; D1 sets the deadline.

**Condition 5, data.** Add at the end:

> A Stage 2 results page reads its Stage 2 figures from `stage2/<id>.json` of the demo folder only: the recorded report of the newest succeeded Stage 2 reporting run of a dataset, copied unchanged with its SHA-256 by the custodian with `python -m clvpipe.demo stage2-extract`, after the guard for a local dataset. In synthetic mode its sidebar also reads the main file and Stage 1 report of `synthetic`, as the Results report does, to mark the steps done, and shows that read's refusal when the newest Stage 1 run failed. The viewer never runs Stage 2 (UI-18).

## Dates and outcome (22 December 2026)

Written by Ecie after the reviews of pull request 36 by Andre and Ayes (22 December 2026). It changes no condition; it says which dates apply and what happened.

**Dates.** Conditions 2, 3 and 7 give the dates of the SC-1 amendment of 9 December 2026. The second SC-1 amendment (pull request 49, initialled by all three on 11 December 2026) replaced them: frontend lock Tuesday 15 December 2026, 22:00, tag `defense-50`; hard stop Wednesday 16 December, 18:00; defense Thursday 17 December. The third amendment (pull request 57, initialled by all three on 12 December 2026) moved the backend lock to Sunday 13 December, 12:00, and kept the frontend lock and the hard stop. Condition 3 therefore reads "Merged by Tue 15 Dec 2026 22:00, or dropped". Where this record or `DECISIONS.md` says Saturday 12 December, read Tuesday 15 December.

**Outcome.**

- Pull request 36 did not merge by the frontend lock. Its last commit, `f73f46f`, is dated 15 December 2026, 00:18, before the lock. `defense-50` is on `c172101`, which holds no `src/clvpipe/demo/`. Under condition 3 the viewer is dropped unless the group records a new decision with three sets of initials. That decision is open. It is proposed as D1 of the redefense plan of 22 December 2026, drafted for initials in "New deadline after the passed lock (D1)" below, which also says when merging reopens after the hard stop of SC-1.
- Condition 8 names a checkout of `defense-50`, which holds no viewer. At the defense on 17 December 2026 the viewer was shown from branch `feature/demo-stage2` (pull request 67). On Ecie's laptop it ran from the WSL checkout `~/clv-demo-stage2`, started with `PYTHONPATH=~/clv-demo-stage2/src python -m clvpipe.demo` (the shell history, last saved on 17 December 2026). The Git log of that checkout shows it at `9875409`, with no uncommitted change, from 16 December 2026, 12:58, with no later change. Andre's laptop, as he reported it on pull request 36 (comment of 22 December 2026): the viewer ran from his WSL checkout `~/clv-demo-stage2`, cloned on 16 December 2026, 15:10, at `9875409`, with no uncommitted change; his Windows checkouts held no viewer. Ayes's laptop, as Ayes reported it on pull request 36 (comment of 22 December 2026, from Git logs, shell history and file times; no data file opened): the viewer was started from two checkouts, both at `9875409` with no uncommitted change. One is `/mnt/d/Ace/Thesis/clv_thesis`, the installed package, which moved to `main` (`3e75d15`) on 16 December 2026, 13:05, and was detached at `9875409` at 15:46. The other is `~/clv-demo-stage2`, cloned on 16 December 2026, 14:50. Neither moved on 17 December. That branch holds UI-18 (Proposed, no initials) and four commits made after the frontend lock: `b9548f2`, `3bd5c4c`, `64aa7d8` and `9875409`, 16 December 2026, 01:05 to 11:13. Before the defense, `python -m clvpipe.demo stage2-extract --dataset ato` was run from the same checkout, so the Stage 2 page could show the recorded Stage 2 report of `ato`. That command and page are UI-18's. The report is aggregate-only (UI-18), so no customer row was copied, but the command had not been initialled and its Real Data Protocol review is open. On Andre's laptop, by its file times between 16 December 2026, 15:10, and 17 December 2026, 10:03, `stage2-extract` was run for `ato` (once with his real data and secrets folders), `joenel`, `online_retail_ii` and `pakistan`. A `joenel` Seller Centre export was uploaded into his demo data folder on 16 December 2026, 17:50, and `local/ato` there changed on 17 December 2026, 09:55. `local/ato.json` and `local/joenel.json` in that folder are dated 15 December 2026, 23:48, before his clone; where they came from is not established. Raw seller exports are still held on Andre's laptop, counted by file only (Andre, pull request 36, comment of 23 December 2026): in his demo data folder `~/clv-demo-data`, 36 for `joenel` and 77 for `ato`, the `ato` files written on 17 December 2026 at 09:53 by their file times; in his data folder `~/thesis-data`, 36 for `joenel` and 83 for `ato`, beside 83 Windows `Zone.Identifier` files, which the loader does not read. The raw `ato` copy in the demo data folder was left out of his comment of 22 December 2026. All four copies wait on D4 of the redefense plan and are then deleted under SD-119. On Ayes's laptop, `extract` and `stage2-extract` were run for `ato` and `joenel`, and `stage2-extract` for `online_retail_ii` and `pakistan`. One set of `stage2-extract` runs, for all four, followed `unset CLV_DATA_DIR CLV_SECRETS_DIR` with `CLV_CUSTODIAN=1`, so it used the default folders. The shell history does not show the data folder of every run. In Ayes's demo data folder, the seller copies were written on 16 December 2026, 15:48 to 15:50, and the public Stage 2 copies at 16:19. The history also shows `*.json` files copied from a folder on drive D: into that folder's `stage2/`. `local/ato` and `local/joenel` there changed on 17 December 2026, 12:06 and 12:12. Raw seller exports are still held on Ayes's laptop, counted by file only: in the demo data folder, 77 for `ato` and 36 for `joenel`; in a second copy, `~/clv-practice`, 83 for `ato` and 36 for `joenel`. Both copies wait on D4 and are then deleted under SD-119. Ecie's laptop still holds raw seller exports, counted by file only, nothing opened (Ecie, pull request 70, comment of 23 December 2026): 77 for `ato` and 36 for `joenel`; nothing is deleted. They wait on D4 and are then deleted under SD-128; the folders that hold them are shown at the supervised deletion. At `9875409`, the full-key check of `stage2-extract` (`_customer_keys` in `stage2view.py`) returns no keys on any error, so on an error it checks nothing (Andre, pull request 67, comment of 22 December 2026). Every `stage2-extract` run above went through that check. The fix is on pull request 67, in a commit after `9875409`. Showing the viewer departs from conditions 3 and 8 and from SC-1, which allows no code change between the frontend lock and the hard stop. This entry records the departure; it merges nothing.
- If the group keeps the viewer, condition 8 names the tag of the new lock in place of `defense-50`, and condition 5 takes the wording of UI-15 and UI-16 once all three initial them (done on 22 December 2026: "Amendment of 22 December 2026: the public upload") (`DECISIONS.md`, Sections 6 and 7).

## New deadline after the passed lock (D1, proposed 22 December 2026, initialled by all three on 23 December 2026)

Drafted by Ecie at Ayes's request (pull request 36, comment of 22 December 2026), from D1 of the redefense plan of 22 December 2026, "New dates and what may still merge". The plan records D1 in two places, "SC-1 fourth amendment; FX-1 deadline". This section is the FX-1 deadline only. The rest of D1 is the SC-1 fourth amendment, which Ayes drafts with D2 to D4 under RD-0 of the plan: what may change and merge in the whole repository until the lock, what stays closed, whether and how `src/clvpipe/__main__.py` opens, how `src/clvpipe/trace/` joins the import contracts, and what happens if the amendment is late. Andre's points 1 to 4 and 6 on the draft of 22 December 2026 are for that record (pull request 36, comment of 22 December 2026). Ayes proposed it on 23 December 2026, in pull request 69. This section was proposed only until all three initialled the table, on 23 December 2026. It now applies: conditions 3 and 8 read as items 1 and 3 say (note under the conditions), and the initialled text of the conditions is kept as history. Initials here decide D1 for FX-1 only. Initials on `DECISIONS.md`, Sections 5 to 8 and 10, accept their text and do not decide D1 (Ayes, same comment).

Proposed decision:

1. **The viewer is kept.** Condition 3 reads: "Merged by Wednesday 6 January 2027, 12:00, the redefense lock, tag `redefense-lock`, or dropped." Its checkpoints of 8 and 10 December 2026 are past and are not replaced. The lock holds for the viewer whether or not the SC-1 fourth amendment is on `main` by then.
2. **What "dropped" means.** At that lock, a pull request of the viewer that has not merged is closed unmerged and its branch is kept (Ayes's option A of 22 December 2026). Before the whole viewer goes, work is cut in the order of the redefense plan, Section 8, "If time runs short", from the top, and then in the order of the "Cut first" list of the plan note (`docs/notes/2026-12-05-demo-ui-plan.md`).
3. **Condition 8** names a checkout of `redefense-lock` in place of `defense-50`.
4. **Dates in `DECISIONS.md`.** Where Sections 5 to 8 say Saturday 12 December 2026 (read Tuesday 15 December 2026 under "Dates and outcome"), read Wednesday 6 January 2027, 12:00. This replaces the date only: the initials already in those sections stand and are not asked again.
5. **Merging.** Pull request 36, then pull request 67, may merge once all three have initialled this section, the SC-1 fourth amendment that reopens merging is on `main`, and each has passed its review (Ayes, pull request 36, comment of 23 December 2026). Pull request 36 also changes `pyproject.toml`, which the amendment decides, so these initials alone do not let it merge. A pull request merges only when the UI decisions it carries are Closed: UI-17 for pull request 36, UI-18 for pull request 67 (Andre, same day). Pull request 33 is closed as superseded (Ayes and Andre, 22 December 2026). For everything outside `src/clvpipe/demo/`, `tests/demo/` and the documents of DEMO-UI, the SC-1 fourth amendment decides.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request (pull request 36, comment of 23 December 2026) | 23 Dec 2026 | none |
| Andre | Andre, filled in by Ecie at Andre's request (pull request 36, comment of 23 December 2026) | 23 Dec 2026 | none |
| Ecie | Ecie | 23 Dec 2026 | none |

Deletion of the seller files, 23 December 2026. Condition 5 as amended on 8 December 2026 says that the raw export, the main file, the sealed file and the key of a seller upload "are deleted with the demo folder after the defense (SD-119)". SD-128 (Stage 1 `DECISIONS.md`, Section 25.4, pull request 70, Closed with three sets of initials on 23 December 2026) keeps the exports and the demo folders until the 100 percent defense and deletes them on the first Saturday after it, or on the last day that the NDAs cover if that is earlier. Read "after the defense (SD-119)" as "on the day that SD-128 sets". This follows a closed record and changes no condition of its own.

## Manuscript basis

Silent on a demo before Stage 4. The viewer previews part of Section 3.2.13 (the dashboard) on Stage 1 and Stage 2 outputs. For where data lives it follows Sections 3.2.12 and 3.3.3, except where SD-119 puts the raw export on three custodian laptops, where 3.2.12 keeps it "on one researcher's laptop". That is a departure from the manuscript, recorded in SD-119; Ayes emails the adviser about it and records the date and the answer in Section 18.2 (pull request 37). Keeping the export until the defense departs from Real Data Protocol Section 4, step 5, and Stage 1 SPEC Section 9, item 7, not from 3.2.12, which deletes it once the load is verified "and the dataset is frozen for analysis". (Wording of 9 December 2026, from Ayes's objection in `DECISIONS.md`, Section 4.) No manuscript text changes.

## Decision

Option b, initialled by all three on 7 December 2026; it depends on SC-1. Answers recorded: Ecie yes; Ayes yes (7 December 2026, comment on pull request 33); Andre yes (7 December 2026, asked Ecie to enter the initials). Deadline: the frontend lock (condition 3).

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request (pull request 33) | 7 Dec 2026 | none |
| Andre | Andre, filled in by Ecie at Andre's request (reported by Ecie) | 7 Dec 2026 | none |
| Ecie | Ecie | 7 Dec 2026 | none |

Driver of DEMO-UI: proposed Ecie, pending initials   Reviewer of DEMO-UI: proposed Andre, pending initials

## Consequences

- Code: `src/clvpipe/demo/`, `tests/demo/`, `clvpipe.demo` added to the sealed-file contract in `pyproject.toml` (`docs/stages/demo/DECISIONS.md`, UI-7).
- Records: SD-116 amended as above, by its owner (`d221125`, pull request 37), and initialled by all three in its Section 18.3. SD-117 to SD-119 (pull request 37) amend conditions 5, 6 and 8 (Section "Amendment of 8 December 2026"). UI-18 (pull request 67) adds to condition 5 (Section "Amendment of 24 December 2026").
- Kit: the viewer appears in part 3 of the run sheet and in Section 3 of `23v3_Defense_Kit_Dec16` only if it merges.
- Manuscript: none.
- Plan: `docs/notes/2026-12-05-demo-ui-plan.md`. Decisions: `docs/stages/demo/DECISIONS.md`.
