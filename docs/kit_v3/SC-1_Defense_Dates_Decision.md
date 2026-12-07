# Decision record: SC-1 New defense date, backend lock and frontend lock

Raised by: Ayes   Date: 2026-12-07   Needed by: every increment still open; Monday 7 December 2026, 21:00

Status: **Proposed.** It binds once all three members initial it below. Until then the dates of `06_Timeline_to_Dec8_Defense` stand, and they have passed.

## Question

Which dates replace the 8 December plan, now that the defense moves to Wednesday 16 or Thursday 17 December 2026?

## Context

The kit fixes the code freeze on Friday 4 December, 18:00, the hard stop on Sunday 6 December, 18:00, and the defense on Tuesday 8 December (Master Specification Section 3; Timeline 06, Section 1; Defense Kit Section 6, rule 1). The defense now moves to the week of 14 December. On Monday 7 December, 15 of the 20 required parts are on `main`; S2.2 waits in pull request 34, and S2.3a, S2.3b, S2.4a and S2.4b are not started. The group prefers to lock the backend on Wednesday 9 December and the frontend on Friday 11 December.

## Options

| Option | What it means in code | For | Against |
|---|---|---|---|
| a. One freeze on Wednesday 9 December | All code, the demo viewer included, stops on Wed 9, 18:00 | One rule; the most rehearsal time | The demo viewer cannot follow Stage 2 and is likely dropped |
| **b. Backend lock Wed 9, frontend lock Fri 11 (recommended, the group's preference)** | Pipeline code stops on Wed 9, 18:00; only `src/clvpipe/demo/`, `tests/demo/` and the UI-7 lines of `pyproject.toml` may merge until Fri 11, 18:00; materials only until the hard stop | The recorded runs and both gates sit on a fixed backend while the viewer finishes; the viewer cannot change a result | Two locks to remember; Thursday holds the recorded runs, both gates, C2 and the viewer review |
| c. One freeze on Friday 11 December | All code stops on Fri 11, 18:00 | Two more days for Stage 2 | The recorded runs, G1 and G2-D move to the weekend, and a late Stage 2 change voids the gate pass two days before the rehearsal |

## Manuscript basis

Silent. The scope stays Stages 1 and 2 (Master Specification Section 3); no manuscript text changes.

## Decision

Option b, proposed. The plan works to Wednesday 16 December; Thursday 17 December moves only the final deck, rehearsal 2, the hard stop and the no-change day by one day.

| Date or rule | Value |
|---|---|
| Backend lock | Wednesday 9 December 2026, 18:00, tag `backend-lock` |
| Frontend lock | Friday 11 December 2026, 18:00, tag `defense-50` |
| Hard stop | Monday 14 December, 18:00 (defense on 16) or Tuesday 15 December, 18:00 (defense on 17) |
| No-change day | The day before the defense |
| Exception after a lock | A failing test or a bug a recorded run exposes, by an N5 message with three sets of initials (Timeline v3, Section 2) |

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | | | |
| Andre | | | |
| Ecie | | | |

## Consequences

- Kit: `06v3_Timeline_to_Dec16_Defense` and `23v3_Defense_Kit_Dec16` replace the dates of documents 01 (Section 3, the freeze line), 06, 21 (N8 times) and 23. `README.md` of this folder lists each replaced line.
- Records: FX-1 and UI-1 to UI-9 (`docs/stages/demo/`) take the frontend lock as their deadline. SD-116 needs the amendment drafted in `docs/stages/demo/FREEZE_EXCEPTION.md`.
- Gates: G1 and G2-D are signed on Thursday 10 December on `backend-lock`. G2 (20 December in the Master Specification) is set again on Saturday 19 December.
- Adviser: Ayes emails the new dates and the unchanged scope (N12 channel) on Monday 7 December.
- Manuscript: none.
