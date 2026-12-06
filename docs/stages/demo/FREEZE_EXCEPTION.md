# Decision record: FX-1 May a minimal demo viewer be built after the code freeze?

Raised by: Ecie   Date: 2026-12-05, revised 2026-12-07   Needed by: DEMO-UI, before any code merges; the defense on Tuesday 8 December 2026 (Timeline 06, Section 1)

Status: **Proposed, agreed in the group chat, pending initials.** No code for the demo viewer merges until this record holds the initials of all three members.

## Question

May one member build and merge a minimal, read-only, synthetic-only demo viewer for Stages 1 and 2 after the code freeze, so the panel can see the progress of the pipeline on screen?

## Context

The kit sets the code freeze on Friday 4 December, 18:00, and the hard stop for everything on Sunday 6 December, 18:00 (Master Specification Section 3; Timeline 06, Section 1). Timeline 06 marks Monday 7 December "No changes". The tracker of pull request 29 aims to freeze on Monday 7 December at 12:00 and says "Wed 9 Dec works only if the defense moves, because every plan we have puts it on Tue 8 Dec." The kit gives no procedure for an exception to the freeze, so this record asks for one as a group decision (`26_Template_Decision_Record.pdf`; N5 in `21_Notifications.pdf`).

The first version of this record (5 December) set the deadline "Merged by Sunday 6 December 2026, or dropped". That deadline passed without a decision. SD-116 (branch `docs/c1-ato-at-defense`, not merged) says "no viewer or other interface is built for the day". The two records must be settled together (an amendment that makes SD-116 agree with option b is proposed to its owner).

The dashboard of the thesis is Stage 4 increment S4.6, planned for 22 February to 7 March 2027 (`16_Stage4_Specification.pdf`, Sections 3 and 4.7). The demo viewer is not S4.6, not Figure 3.8, and does not replace either.

## Options

| Option | What it means in code | For | Against |
|---|---|---|---|
| a. No exception | Nothing changes. The defense uses the demo script and the saved reports (`23_Defense_Kit_Dec8.pdf`, Section 3), and SD-116 stays as written | No risk to the freeze, the deck or G1 | Results stay in a terminal and a Markdown report |
| **b. Exception, minimal synthetic viewer (chosen in the group chat)** | New files under `src/clvpipe/demo/` and `tests/demo/`, and one import-contract change in `pyproject.toml` (UI-7). The viewer shows the Stage 1 report fields of the newest succeeded `synthetic` run, each with its field name, and the CDNOW `gate_check` table of the newest gate pass or a placeholder. One button builds the synthetic export with `tests/synthetic/shopee_like.build(seed, path)` and runs Stage 1 of `synthetic` in the demo's own data folder. There is no file upload | Shows progress on screen; a real export cannot enter; every figure names its report field | A live Stage 1 run on the defense laptop; needs a clean git tree there. The build button writes into the demo data folder, which the 5 December text of option b ("nothing is written during the demo") did not allow; see condition 5 |
| c. Exception, viewer plus upload of the synthetic export | Withdrawn on 7 December 2026: an upload under the synthetic ID skips the custodian guard, so a seller export dropped there would load without the guard (review of PR 33, finding S2) | | |

## Conditions of the exception (option b)

1. **Scope.** New files only: `src/clvpipe/demo/`, `tests/demo/`, the documents of DEMO-UI, and the UI-7 change to the sealed-file contract in `pyproject.toml`. No change to `clvpipe.core`, `clvpipe.stage1`, `clvpipe.stage2`, `stage4/app/`, the schema, the configs or any existing test.
2. **Order.** The demo depends on `fix/s1.1-key-and-cut` (pull request 30, merged 5 December 2026) and the S1.9b runner (pull request 31, merged 6 December 2026). Both are on main at `56f8bd3`. The demo pull request never delays the deck, the G1 evidence pack (pull request 35), the recorded runs or work pack C1.
3. **Deadline.** **Merged by Wednesday 9 December 2026, or dropped. UNCONFIRMED, PROPOSED, NEEDS GROUP AGREEMENT.** This date conflicts with Timeline 06 (Monday 7 December "No changes"; defense Tuesday 8 December) and with the 5 December text of this record (deadline Sunday 6 December). If the defense stays on Tuesday 8 December, a Wednesday deadline falls after the defense, and the viewer can be shown only if it merges before the defense. The group sets the date with its initials below.
4. **Fallback.** The demo script and its fallback in `23_Defense_Kit_Dec8.pdf`, Section 3, stay as they are, whatever happens to the viewer.
5. **Data.** Synthetic data only, plus the CDNOW gate table. The viewer refuses every dataset ID except `synthetic` and `cdnow` before reading its config, so `ato` and `joenel` are refused by name. It runs only with `CLV_DATA_DIR` and `CLV_SECRETS_DIR` set to its own folders, never `~/thesis-data` or `~/thesis-secrets`, and refuses a data folder that holds `local/`. The build button writes only the synthetic export and one Stage 1 run into that folder, and refuses when the export folder holds any file the builder did not write. The custodian guard is never bypassed. Runs started by the button are demo runs, never cited (UI-8).
6. **Network.** The viewer starts with `python -m clvpipe.demo`, which binds Streamlit to `127.0.0.1` with `browser.gatherUsageStats` false, and the page refuses to render otherwise.
7. **Review.** A member other than the driver reviews the pull request under `19_Workflow_Increment_Loop.pdf`, Sections 4 and 6, and every member can explain each file of `src/clvpipe/demo/` (Defense Kit Section 4, file drill).

## Manuscript basis

Silent on a demo before Stage 4. The viewer previews part of Section 3.2.13 (the dashboard) on Stage 1 and Stage 2 outputs only, and follows Sections 3.2.12 and 3.3.3 for where data lives. No manuscript text changes.

## Decision

Option b, as agreed in the meeting/group chat (date and time: not recorded). Source: meeting/group chat. Answers reported in the chat: Ayes not recorded, Andre not recorded, Ecie yes. Not yet initialled in the repository. Deadline: unconfirmed (condition 3).

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | pending initials | | |
| Andre | pending initials | | |
| Ecie | pending initials | | |

Driver of DEMO-UI: proposed Ecie, pending initials   Reviewer of DEMO-UI: proposed Andre, pending initials

## Consequences

- Code: `src/clvpipe/demo/`, `tests/demo/`, `clvpipe.demo` added to the sealed-file contract in `pyproject.toml` (`docs/stages/demo/DECISIONS.md`, UI-7).
- Records: SD-116 amended so the two records agree (`docs/stages/stage1/DECISIONS.md` Section 18, on Ace's branch, by its owner).
- Manuscript: none.
- Plan: `docs/notes/2026-12-05-demo-ui-plan.md`. Decisions: `docs/stages/demo/DECISIONS.md`.
