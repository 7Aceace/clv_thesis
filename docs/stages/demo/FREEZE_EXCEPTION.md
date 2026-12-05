# Decision record: FX-1 May a minimal demo UI be built after the code freeze?

Raised by: (blank)   Date: 2026-12-05   Needed by: DEMO-UI, before any code is written; the defense on Tuesday 8 December 2026

Status: **Proposed**. No code for the demo UI is written until this record holds a decision and the initials of all three members.

## Question

May one member build a minimal Streamlit demo UI for Stages 1 and 2 after the code freeze of Friday 4 December 2026, so the panel can see ingestion and its results on screen?

## Context

The timeline sets the code freeze on Friday 4 December, a hard stop for all changes on Sunday 6 December and no changes on Monday 7 December (`06_Timeline_to_Dec8_Defense.pdf`, Section 1). The kit gives no procedure for an exception to the freeze, so this record asks for one as a group decision (`26_Template_Decision_Record.pdf`).

The dashboard of the thesis is Stage 4 increment S4.6, planned for 22 February to 7 March 2027 (`16_Stage4_Specification.pdf`, Sections 3 and 4.7). The demo UI is not S4.6 and does not replace it.

## Options

| Option | What it means in code | For | Against |
|---|---|---|---|
| a. No exception | Nothing changes. The defense uses the demo script and the saved reports (`23_Defense_Kit_Dec8.pdf`, Section 3) | No risk to the freeze or to the S1.9b merge | Results stay in a terminal and a Markdown report |
| b. Exception, read-only viewer only | New files under `src/clvpipe/demo/` and `tests/demo/`, `.streamlit/config.toml`, and one import contract in `pyproject.toml`. The viewer reads a main file that a Stage 1 run already wrote | Nothing is written during the demo; low risk | Shows results, not ingestion; ingestion stays in the demo script |
| c. Exception, viewer plus upload of the synthetic export | Option b, plus an upload screen that calls `stage1.pipeline.run` for the `synthetic` dataset only | Shows ingestion working in the UI | A live run on the defense laptop; needs a clean git tree there |

Recommended: option c, with option b as the fallback if the upload screen is not ready by the deadline below, and option a as the fallback on the day.

## Conditions of the exception (options b and c)

1. **Scope.** New files only: `src/clvpipe/demo/`, `tests/demo/`, `.streamlit/config.toml`, the documents of DEMO-UI, and one new import contract in `pyproject.toml`. No change to `clvpipe.core`, `clvpipe.stage1`, `clvpipe.stage2`, the schema, the configs or any existing test.
2. **Order.** The demo depends on `fix/s1.1-key-and-cut` (pull request 30) merging first and the S1.9b runner (pull request 31, branch `feature/s1.9b-runner`) merging after it. Neither was merged on 5 December 2026. The demo pull request merges only after both, and work on it never delays them or the recorded runs.
3. **Deadline.** Merged by Sunday 6 December 2026, or dropped. Monday 7 December has no changes.
4. **Fallback.** The demo script and its fallback in `23_Defense_Kit_Dec8.pdf`, Section 3, stay as they are, whatever happens to the demo UI.
5. **Data.** Public and synthetic data only. `ato` and `joenel` are refused before any file is written, and the custodian guard is never bypassed (`CONTRIBUTING.md`, Section 1, rule 2; `src/clvpipe/core/guard.py`).
6. **Review.** A member other than the driver reviews the pull request under `19_Workflow_Increment_Loop.pdf`, Sections 4 and 6.

## Manuscript basis

Silent on a demo before Stage 4. The demo previews part of Section 3.2.13 (the dashboard) on Stage 1 and Stage 2 outputs only. No manuscript text changes.

## Decision

(blank) Option ___, decided ___ by ___.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes |  |  |  |
| Andre |  |  |  |
| Ecie |  |  |  |

Driver of DEMO-UI: (blank)   Reviewer of DEMO-UI: (blank)

## Consequences

- Code: `src/clvpipe/demo/`, `tests/demo/`, `.streamlit/config.toml`, one contract in `pyproject.toml` (`docs/stages/demo/DECISIONS.md`, UI-7).
- Manuscript: none.
- Plan: `docs/notes/2026-12-05-demo-ui-plan.md`. Decisions: `docs/stages/demo/DECISIONS.md`.
