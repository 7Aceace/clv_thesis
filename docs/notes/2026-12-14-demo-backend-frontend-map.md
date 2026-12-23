# 2026-12-14 DEMO-UI Backend and frontend map, coverage audit and masterplan

Stage: demo   Driver: Ecie   Reviewer: Ayes or Andre   Branch: `feature/demo-ui`   PR: 36   Tag: none

## What changed, in plain words

One file that maps the backend to the frontend and back, with a masterplan of what is built and what is still to build, so every member and any assistant works from the same understanding of the project: `docs/stages/demo/BACKEND_FRONTEND_MAP.md`, documents only. It rides on pull request 36 instead of a separate pull request, because it describes the code of 36, which is not on `main` yet. The coverage audit below was made on 14 December 2026 from the code of 36 with `main` merged in.

## What the audit found

- The backend has no HTTP API; its entry points are the twelve commands of `python -m clvpipe` (five in Stage 1, seven in Stage 2). Stages 3 and 4 are empty packages.
- The viewer calls one backend function that does work, `stage1.pipeline.run`, and reads the Stage 1 report and, through `stage2.gate.require_gate`, the gate rows.
- Covered: `stage1 run` and `stage1 report` fully; `stage1 check` and `stage2 gate` partly. Not covered: `stage1 intake`, `stage1 crosscheck`, and the six Stage 2 model steps (`fit`, `validate`, `freeze`, `report`, `seasonality`, `deploy`). This follows UI-1 and UI-6; the plan shows Stage 2 from the report files in the terminal.
- The viewer reads 8 of the 27 tables, read-only, and none of the Stage 2 result tables.

## Pull requests 33 and 36

Checked on 14 December 2026 whether both are needed. Pull request 36 holds all four files of pull request 33: `FREEZE_EXCEPTION.md` byte for byte, `DECISIONS.md` the same but for the Pakistan paragraph of this day, and `HANDOVER.md` and `2026-12-05-demo-ui-plan.md` in their later form (the stub and "to be filled" lines replaced by the code map and the test results). Nothing of 33 is lost in 36. So 33 can be closed as superseded and 36 is the one pull request; no new pull request is needed. The `docs/kit_v3/` path 36 cites is on `main`, so 36 does not wait for pull request 40. The sign-off rows of UI-13 to UI-17 are still empty and are filled before 36 merges.

## Pull request order and reviewers

Checked on 14 December 2026 from the open pull requests and the files each one changes. Pull request 36 shares no file with any other open pull request, so it can merge first. The documents pull requests share Stage 1 and Stage 2 DECISIONS, CHECKLIST and HANDOVER files, and 62 cites 59 as not merged, so the order is 36, 40, 59, 63, 62, 61; 33 and 41 are closed. Each reviewer is the teammate already reviewing that pull request, never its author (GitFlow v2). The map's Section 5.3 holds the table, Section 5.4 the missing frontend coverage with a builder and a reviewer for each gap, Section 5.5 the readiness checklist, with an owner on every item, and Section 5.8 a members map: each member's defense parts, pull requests to fix, reviews and merges, initials, builds and laptop tasks. Pull request 59's conflict with `main` was fixed on 14 December 2026 (clean at `df64750`).

## Files

| File | Change |
|---|---|
| `docs/stages/demo/BACKEND_FRONTEND_MAP.md` | New: the map, the audit, the rules both sides keep, the masterplan (built, the defense part by part, pull request order and reviewers, missing coverage, readiness checklist, open questions, after the defense, members map), the files to give an assistant per task |
| `docs/stages/demo/HANDOVER.md` | A pointer to the map under Section 1 |

## Decisions

None. The map recommends one proposal, a read-only Stage 2 reports page in place of UI-18, which needs its own decision and three initials before any code.

## Questions for review

1. Is the order and the reviewer of each pull request in Section 5.3 of the map right?
2. Should the read-only Stage 2 reports page be proposed in place of UI-18 (decision F), built by Ecie and reviewed by Andre, or cut?
3. The two open questions of Section 5.6: the Seller upload rehearsal, and the kit's PowerShell lines.
4. Do the laptop items of the checklist belong to Ayes, as the custodian laptop runs part 7?
