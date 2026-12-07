# Decision record: SC-1 New defense date, backend lock and frontend lock

Raised by: Ayes   Date: 2026-12-07   Needed by: every increment still open; Monday 7 December 2026, 21:00

Status: **Decided** on 7 December 2026: the table under "Decision" holds the initials of all three members. The dates were confirmed in the meeting (reported by Ecie, pull request 33). Answers recorded: Ecie yes; Ayes yes (7 December 2026, comment on pull request 33); Andre yes. The dates below replace those of `06_Timeline_to_Dec8_Defense`.

## Question

Which dates replace the 8 December plan, now that the defense moves to Wednesday 16 or Thursday 17 December 2026?

## Context

The kit fixes the code freeze on Friday 4 December, 18:00, the hard stop on Sunday 6 December, 18:00, and the defense on Tuesday 8 December (Master Specification Section 3; Timeline 06, Section 1; Defense Kit Section 6, rule 1). The defense now moves to the week of 14 December; the day is to be confirmed. On Monday 7 December, 15 of the 20 required parts are on `main`; S2.2 waits in pull request 34, and S2.3a, S2.3b, S2.4a and S2.4b are not started. The group prefers to lock the backend on Wednesday 9 December and the frontend on Friday 11 December.

## Options

| Option | What it means in code | For | Against |
|---|---|---|---|
| a. One freeze on Wednesday 9 December | All code, the demo viewer included, stops on Wed 9, 18:00 | One rule; the most rehearsal time | The demo viewer cannot follow Stage 2 and is likely dropped |
| **b. Backend lock Wed 9, frontend lock Fri 11 (the group's preference)** | Pipeline code stops on Wed 9, 18:00; only `src/clvpipe/demo/`, `tests/demo/` and the UI-7 lines of `pyproject.toml` may merge until Fri 11, 18:00; materials only until the hard stop | The recorded runs and both gates sit on a fixed backend while the viewer finishes; the viewer cannot change a result | Two locks to remember; Thursday holds the recorded runs, both gates, C2 and the viewer review |
| c. One freeze on Friday 11 December | All code stops on Fri 11, 18:00 | Two more days for Stage 2 | The recorded runs, G1 and G2-D move to the weekend, and a late Stage 2 change voids the gate pass two days before the rehearsal |

## Manuscript basis

Silent. The scope stays Stages 1 and 2 (Master Specification Section 3); no manuscript text changes.

## Decision

Option b, decided 2026-12-07 by Ayes, Andre, Ecie. The plan works to Wednesday 16 December; a defense on Thursday 17 December moves only rehearsal 2 with the hard stop, the no-change day and the final deck by one day. The locks do not move with the defense day.

| Date or rule | Value |
|---|---|
| Backend lock | Wednesday 9 December 2026, 18:00, tag `backend-lock` |
| Frontend lock | Friday 11 December 2026, 18:00, tag `defense-50` |
| Hard stop | Monday 14 December, 18:00 (defense on 16) or Tuesday 15 December, 18:00 (defense on 17) |
| No-change day | The day before the defense |
| N8 warnings | Wednesday 9 and Friday 11 December, 14:00 (Ayes) |

What may merge in each period:

| Period | May merge | May not merge |
|---|---|---|
| Until Wed 9 Dec, 18:00 | Everything in the increment loop (`19_Workflow_Increment_Loop`), as before | |
| Backend lock to frontend lock | `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml`, and documents | Any change under `src/clvpipe/core`, `stage1` to `stage4`, `config/`, both schema files, `environment.yml`, `conda-lock.yml` or an existing test |
| Frontend lock to hard stop | Defense materials only: deck, notes, report copies, documents | Any code, test or config |
| After the hard stop | Nothing | Everything |

**The one exception.** A test that fails, or a bug that a recorded run exposes, may still be fixed after a lock when all three members initial an N5 message naming the fix. The fix gets its own branch and review. After it merges, the recorded runs that the fix touches are repeated and the tag moves to the new commit. Nothing else reopens a lock, and a lock date never moves to fit unfinished work: unfinished work is cut.

**Why the recorded runs wait for the backend lock.** The gate pass stores a fingerprint of the code (`stage2.gate.require_gate`), and pull request 34 adds the research runner to it. A gate run recorded before S2.2 merges is refused afterwards, and so is one recorded before any later Stage 2 change. Dry runs before the lock find failures early; the runs that the deck and the G1 pack cite are made on `backend-lock`, and G1 and G2-D are signed on it on Thursday 10 December.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request | 7 Dec 2026 | none |
| Andre | Andre | 7 Dec 2026 | none |
| Ecie | Ecie | 7 Dec 2026 | none |

## Consequences

- Kit: the dates above replace those of documents 01 (Section 3, the freeze line and the gate dates of G1 and G2-D), 06, 21 (N8 times) and 23 (Section 6, rule 1). A timeline and a defense kit for the new dates (`06v3_Timeline_to_Dec16_Defense`, `23v3_Defense_Kit_Dec16` and the `README` of this folder) follow in pull request 40; until it merges they are pending. The folder `docs/kit_v3/` stays: it holds kit version 3 beside the copies in `docs/CLV_Kit_Documents_PDF_and_Word/`.
- Records: FX-1 and UI-1 to UI-9 (`docs/stages/demo/`, pull request 33) take the frontend lock as their deadline. SD-116 is amended on `docs/c1-ato-at-defense` so that it agrees with FX-1.
- Gates: G1 and G2-D are signed on Thursday 10 December on `backend-lock`. G2 keeps no date for now. The Master Specification sets it on Sunday 20 December, three or four days after the defense, and S2.5 to S2.7 take in the panel's comments first, so on Saturday 19 December the group sorts those comments and sets the new date of G2.
- Adviser: Ayes emailed the new dates and the unchanged scope (N12 channel) on Monday 7 December 2026.
- Manuscript: none.
