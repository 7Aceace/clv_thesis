## Increment

<!-- Increment ID and title, for example: S1.3 Intake, canonical fields, pseudonymization -->

## Plan

**Files created or changed**

-

**Public functions and their signatures**

-

**Test IDs**

-

**SPEC rows implemented (quoted)**

>

## Decisions used

<!-- Decision IDs from the stage SPEC Decisions table, each with its recorded choice -->

-

## Deviations

<!-- Each difference from the SPEC or the plan, with its reason; write "None" when there is none -->

-

## Review questions (WORKFLOW Section 4)

- [ ] Does the change stay inside its increment and its stage package?
- [ ] Does every rule trace to a manuscript section, equation, table or recorded decision through a `Basis:` line?
- [ ] Do the named tests exist with their IDs, and does each fail when its rule is broken?
- [ ] Does the code read and write only the tables in the stage contract, through the connection functions in `clvpipe.core`?
- [ ] Could any path, log line, exception message or report expose a username, phone, email or address?
- [ ] Does anything open a sealed file outside `stage1.splits` and `stage2.holdout`?
- [ ] Are seeds recorded, sorts deterministic, money in the right units, and pinned versions unchanged?
- [ ] Are the checklist, the increment note and the code map honest and current?
- [ ] Do comments, docstrings and documents follow the writing rules in `CONTRIBUTING.md`?
