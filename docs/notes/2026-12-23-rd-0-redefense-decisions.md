# 2026-12-23 RD-0: the redefense plan and decisions D2 to D4

Raised by: Ayes
Reviewer: Andre, Ecie
Branch: `docs/redefense-decisions`
PR: #70
Tag: none

## What changed

The redefense is on Friday 8 January 2027. The panel follows the data through every step, in the terminal, in Excel and in the viewer. This pull request records what may be shown for that, and the plan of the work.

- SD-126: what the `trace` commands may show.
- SD-127: the panel sees the results of `ato` and `joenel`, by hash prefix.
- SD-128: the seller exports stay until the 100 percent defense, because Gate G4 needs a run from each raw export. They are deleted on the first Saturday after it.

Documents only. No code, test or config changes, and no seller figure is in this pull request.

## Files

- `docs/stages/stage1/DECISIONS.md`: Section 25.
- `docs/redefense/PLAN.md`: work packages, schedule, merge order, and the answers to Ecie's UI review.
- `docs/redefense/PANEL_COMMENTS.md`: the 15 comments of 17 December, with the answer, owner and date of each.
- `docs/redefense/RUNBOOK.md`: every command of the demo with its expected output on synthetic data.
- `docs/redefense/CLAUDE_BRIEF.md`: one prompt per work package.

## State

- SD-126 to SD-128 hold three sets of initials, with Andre's fixes to SD-127 and SD-128 and Ecie's term on SD-127.
- SD-126 to SD-128 are Closed. Ayes confirmed the NDA check of SD-127 on 23 December, and Ecie agrees to the wording of point 5.
- The checks of Section 25.4 are open.
- SD-127 point 8 (no download of seller results) and SD-128 point 6 (the seller trace files are deleted with the exports) were added on 23 December with three sets of initials (Section 25.6).
- D11 (Stage 1 `DECISIONS.md`, Section 22.6): all three said yes on 23 December, so the recorded runs use `backend-lock-4`.
- UI-19, UI-6 and UI-10 change to match SD-127, in pull request 36.

## Order of merging

- Pull request 71 (CI-1, the arviz pins) merges before every other one, because CI fails without it. This branch then merges `main`.
- Pull request 69 (D1, the SC-1 fourth amendment) merges next. SC-1 lets nothing else merge before it.
- Section 25 stands at the end of the Stage 1 `DECISIONS.md`, after Section 22, which is on `main` (pull request 59), and Section 24 of pull request 63. The branch that merges later takes main and keeps every section, in number order.

## Follow-ups

- Andre and Ecie confirm that no comment of the panel changes Stage 1 or Stage 2. The recorded freezes wait for that (pull request 59).
- D8 to D10 (`PANEL_COMMENTS.md`, Section 4) are open.
- The three points of plan Section 4.2 are settled by SD-127 and UI-19; UI-19 is not yet initialled (pull request 36).
- RD-1, the trace core, is a separate pull request after D1, D2 and D3.
