# 2026-12-24 DEMO-UI UI-22: a standing rule for small changes to the viewer (docs only)

Stage: demo   Driver: Ecie   Reviewer: Ayes   Branch: `docs/ui-22-ui-changes`   PR: 74   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

## What changed, in plain words

UI-22 is proposed in `docs/stages/demo/DECISIONS.md`. Today every change to what a Closed UI decision says needs three new sets of initials, even a new word on a button. UI-22 lets a member make a change of look or wording without them, on five conditions:

1. It changes only the layout, order, colours, sizes or fixed wording of a page, or follows a new name, label or log line of the backend.
2. It was raised in a group meeting or the group chat, and the record names the date and who raised it.
3. It is recorded before it merges: one row in Section 14 of `DECISIONS.md` and the same in the increment note.
4. It merges by a pull request with one approval and green CI.
5. If a member objects on that pull request, it waits and needs a decision of its own.

UI-22 never covers the source of a figure (UI-5, UI-19), the data the viewer may read and its guards, what a seller dataset may show, the hold times of UI-14, any threshold or formula, any backend file, or any date of FX-1 or SC-1. It holds until the redefense lock.

No code changes in this pull request.

## Files

| File | Change |
|---|---|
| `docs/stages/demo/DECISIONS.md` | Status paragraph after the opening paragraph; row UI-22 in Section 2; Section 13, sign-off; Section 14, the log of changes under UI-22 (empty) |
| `docs/notes/2026-12-24-ui-22-ui-changes.md` | This note |

## Checks

- The IDs were read on 24 December 2026: UI-20 is the highest on `main` (`0c93478`), UI-18 is on pull request 67 (Section 9) and UI-21 on pull request 73 (Section 12). So this is UI-22, with Sections 13 and 14.
- The exclusions follow `CONTRIBUTING.md` Section 1 (no threshold, window, formula or constant without a recorded decision), the closed paths of D1 and SC-1, and the data decisions UI-3, UI-4, UI-7, UI-10 to UI-12, UI-15, UI-19, SD-126 and SD-127.

## Questions for review

1. Should the group chat count as "raised", or only a meeting? As drafted, both count.
2. Should the hold times of UI-14 (5 seconds a step, 1 second a rule) be covered? As drafted they are not, since they set how long a run takes on the day.
3. Should a change wait a set time after it is raised, say 24 hours, so that a member who missed the meeting can object? As drafted there is no wait; the pull request review is the check.
4. Should UI-22 go on after the redefense, for the Stage 4 dashboard (S4.6)? As drafted it ends at the lock, and the group decides again after 8 January.

## Merge note

Pull request 73 (UI-21) and this one both add a paragraph after the opening paragraph, a row after UI-20 and sections at the end of `DECISIONS.md`. The one that merges second merges `main` in and keeps both sides: the paragraphs in ID order, the rows in ID order, and Sections 12, 13 and 14 in order. Pull request 67 (UI-18, Sections 2.2 and 9) is solved the same way.

## Next

Ayes and Andre initial Section 13; Ecie initials it after them, so the final text is initialled once. Once UI-22 is Closed, the first change made under it is its first row in Section 14.
