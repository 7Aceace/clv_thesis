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
- SD-128: the seller exports stay until the redefense, then they are deleted.

Documents only. No code, test or config changes, and no seller figure is in this pull request.

## Files

- `docs/stages/stage1/DECISIONS.md`: Section 25.
- `docs/redefense/PLAN.md`: work packages, schedule, merge order, and the answers to Ecie's UI review.
- `docs/redefense/RUNBOOK.md`: every command of the demo with its expected output on synthetic data.
- `docs/redefense/CLAUDE_BRIEF.md`: one prompt per work package.

## State

- SD-126 holds three sets of initials.
- SD-127 and SD-128 wait for Andre, and for the checks of Section 25.4.

## Order of merging

- Pull request 69 (D1, the SC-1 fourth amendment) merges first. SC-1 lets nothing merge before it.
- Section 25 stands at the end of the Stage 1 `DECISIONS.md`, after Section 22 of pull request 59 and Section 24 of pull request 63. The branch that merges later takes main and keeps every section, in number order.

## Follow-ups

- The list of the panel's comments of 17 December is not in the repository yet. Ayes adds it. The recorded freezes wait for it (Ecie and Andre, pull request 59).
- UI-19 has three open points (plan, Section 4.2).
- RD-1, the trace core, is a separate pull request after D1, D2 and D3.
