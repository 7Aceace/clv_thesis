# Decision record: FX-1 May a minimal demo viewer be built after the backend lock?

Raised by: Ecie   Date: 2026-12-05, revised 2026-12-07 (twice)   Needed by: DEMO-UI, before any code merges; the frontend lock on Friday 11 December 2026, 18:00 (SC-1)

Status: **Initialled by all three on 7 December 2026.** SC-1 (pull request 38), on which option b depends, is initialled by all three too and not yet merged.

## Question

May one member build a minimal, read-only, synthetic-only demo viewer for Stages 1 and 2 after the backend lock, and merge it by the frontend lock, so the panel can see the progress of the pipeline on screen?

## Context

The kit set the code freeze on Friday 4 December, the hard stop on Sunday 6 December and the defense on Tuesday 8 December (Master Specification Section 3; Timeline 06, Section 1). This record is an exception to Defense Kit Section 6, rule 1: "No code changes after Sunday 6 December, 18:00." (`23_Defense_Kit_Dec8.pdf`). The defense is on Wed 16 or Thu 17 December 2026 (day to be confirmed). SC-1 (`docs/kit_v3/SC-1_Defense_Dates_Decision.md`, pull request 38; confirmed in the meeting, reported by Ecie, and initialled by all three on 7 December 2026) sets a backend lock on Wednesday 9 December, 18:00, and a frontend lock on Friday 11 December, 18:00; between the two, only `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml` and documents may merge (SC-1, Decision, "What may merge in each period").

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
2. **Order.** The viewer needs Stage 1 only (pull requests 30 and 31, both on `main`). It never delays Stage 2, the recorded runs, G1, G2-D, C2 or the deck: on Thursday 10 December the recorded runs and the gates come first (Timeline v3, Section 4).
3. **Deadline.** Merged by Fri 11 Dec 2026 18:00, or dropped. This deadline depends on SC-1. Checkpoints: the code pull request is open on Tuesday 8 December, 21:00, and its first review ends on Thursday 10 December, 21:00. A missed checkpoint drops the build button first, then the viewer (Timeline v3, Section 5).
4. **Fallback.** The demo script and its fallback (`23v3_Defense_Kit_Dec16`, Section 3) stay as they are, whatever happens to the viewer.
5. **Data.** Synthetic data only, plus the CDNOW gate table. The viewer refuses every dataset ID except `synthetic` and `cdnow` before reading its config, so `ato` and `joenel` are refused by name. It runs only with `CLV_DATA_DIR` and `CLV_SECRETS_DIR` set to its own folders, never `~/thesis-data` or `~/thesis-secrets`, and refuses a data folder that holds `local/`. A press of the build button writes, inside `public/synthetic/` of that folder, the export (two workbooks and `fixtures/`), the main file, the sealed holdout file (written by `stage1.splits`), the dataset key, the reports, and, when a previous main file cannot be used, its `.old-` copy (SD-111). It refuses when the export folder holds a file the builder does not write. The custodian guard is never bypassed. Runs started by the button are demo runs, never cited (UI-8).
6. **Network.** The viewer starts with `python -m clvpipe.demo`, which binds Streamlit to `127.0.0.1` with `browser.gatherUsageStats` false, and the page refuses to render otherwise.
7. **Review.** Andre reviews the pull request under `19_Workflow_Increment_Loop.pdf`, Sections 4 and 6, and every member can explain each file of `src/clvpipe/demo/` by the drills of Saturday 12 December (`23v3_Defense_Kit_Dec16`, Section 4).
8. **Machine.** The viewer runs from a clean Git checkout of `defense-50` with `pip install -e .`, because a Stage 1 run refuses outside a checkout (`core.registry.git_state`). It never runs on the custodian laptop.

## Amendment of 8 December 2026: seller results (SD-117, UI-10)

The group decided that the panel sees the actual figures of the seller datasets, customer by customer, with every customer hashed (SD-117). Conditions 5 and 8 read as above for the build button and the synthetic steps, with these additions:

- **Condition 5, data.** The "Seller results" page also shows the extract of a seller dataset that the custodian wrote with `python -m clvpipe.demo extract` (UI-10): the Stage 1 report and one row per calibration customer, each customer named by a 12-character hash prefix. The viewer never loads a local config, opens `local/` or the secrets folder, or reads the key; the custodian guard stays as it is.
- **Condition 8, machine.** To show seller results, the viewer runs on the custodian laptop, with the network off and its own demo data folder.
- **Condition 1, scope.** Still met: the change is `src/clvpipe/demo/local.py`, the page, `tests/demo/` and these documents.

Initials: `docs/stages/demo/DECISIONS.md`, Section 4.

## Second amendment of 8 December 2026: raw upload of a local dataset (SD-118, UI-11)

The group decided that the defense shows the pipeline ingesting the raw export of a seller and hashing it inside the pipeline (SD-118).

- **Condition 5, data.** The viewer also takes the raw Seller Centre export of `ato` or `joenel` on its "Seller upload" page (UI-11). The custodian guard asks for the dataset ID in the custodian's terminal before anything is written. The files go into `local/<id>/raw/` of the demo data folder, which has its own key, and Stage 1 hashes every buyer. The page shows the report and hash prefixes only. The synthetic build box still takes no file.
- **Condition 8, machine.** An upload runs on a custodian laptop only, with the network off. Each of the three members' laptops is a custodian laptop for the defense, under the Real Data Protocol's setup, with its own demo data folder and key (SD-119).
- **Condition 1, scope.** Still met: `src/clvpipe/demo/`, `tests/demo/` and these documents. `clvpipe.core`, including the guard, does not change.

Initials: `docs/stages/demo/DECISIONS.md`, Section 5.

## SD-116 amendment (applied by its owner, Ayes, in `d221125`)

In SD-116 (`docs/stages/stage1/DECISIONS.md`, Section 18, branch `docs/c1-ato-at-defense`), replace "and no viewer or other interface is built for the day" with:

> and no viewer or other interface shows `ato`. The DEMO-UI viewer (FX-1, UI-1 to UI-9) shows synthetic data and the CDNOW gate table only, refuses `ato` and `joenel` by name, and never runs on the custodian laptop

The amendment needs the initials of all three members in Section 18.3, with SD-116 itself. FX-1 and SD-116 are initialled together, or the viewer is dropped.

## Manuscript basis

Silent on a demo before Stage 4. The viewer previews part of Section 3.2.13 (the dashboard) on Stage 1 and Stage 2 outputs only, and follows Sections 3.2.12 and 3.3.3 for where data lives. No manuscript text changes.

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
- Records: SD-116 amended as above, by its owner (`d221125`, pull request 37), and initialled by all three in its Section 18.3.
- Kit: the viewer appears in part 3 of the run sheet and in Section 3 of `23v3_Defense_Kit_Dec16` only if it merges.
- Manuscript: none.
- Plan: `docs/notes/2026-12-05-demo-ui-plan.md`. Decisions: `docs/stages/demo/DECISIONS.md`.
