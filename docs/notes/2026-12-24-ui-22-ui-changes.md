# 2026-12-24 DEMO-UI UI-22: a standing rule for small changes to the viewer (docs only)

Stage: demo   Driver: Ecie   Reviewer: Ayes   Branch: `docs/ui-22-ui-changes`   PR: 74   Tag: none (redefense lock `redefense-lock`, Wed 6 January 2027, 12:00)

## What changed, in plain words

UI-22 is proposed in `docs/stages/demo/DECISIONS.md`. Today every change to what a Closed UI decision says needs three new sets of initials, even a new word on a button. UI-22 lets a member make a change of look or wording without them, on five conditions:

1. It changes only the layout, order, colours, sizes or fixed wording of a page, or follows a new name, label or log line of the backend.
2. It was raised in a group meeting or the group chat, and the record names the date and who raised it.
3. It is recorded before it merges: one row in Section 14 of `DECISIONS.md` and the same in the increment note.
4. It merges by a pull request with one approval and green CI, no sooner than 12 hours after its author posts the link in the group chat.
5. If a member objects on that pull request, it waits and needs a decision of its own.

UI-22 never covers the source of a figure (UI-5, UI-19), the data the viewer may read and its guards (UI-3, UI-4, UI-6, UI-7, UI-10 to UI-13, UI-15, UI-16, and UI-18 once Closed), what a seller dataset may show, removing or weakening a statement a decision requires on screen (the banners of UI-1, UI-8, UI-11 and UI-15, the label "unvalidated deployment forecast", the seed sentence of UI-20), the hold times of UI-14 and UI-17 (2), any threshold or formula, any backend file, or any date of FX-1 or SC-1. It changes the text of a Closed UI decision only, never an SD, FX or SC record. It holds until the redefense lock.

No code changes in this pull request.

## Files

| File | Change |
|---|---|
| `docs/stages/demo/DECISIONS.md` | Status paragraph after the opening paragraph; row UI-22 in Section 2; Section 13, sign-off; Section 14, the log of changes under UI-22 (empty) |
| `docs/notes/2026-12-24-ui-22-ui-changes.md` | This note |

## Revision of 24 December 2026

7Aceace's review on pull request 74 (comment of 24 December 2026) agreed with the rule, confirmed the checks on `2315b86`, and asked for four text changes before initialling. All four are made, in the UI-22 row and in this note:

1. **Required wording.** "Fixed wording" covered the banners and labels, so one approval could have removed a statement another decision requires. UI-22 now leaves out removing or weakening the banner statements of UI-1, UI-8, UI-11 and UI-15 (UI-17 (5)), the label "unvalidated deployment forecast" (SD-126 point 6, UI-19) and the seed sentence of UI-20, condition (2). "It covers the text of a Closed decision only" now reads "It changes the text of a Closed UI decision only, never an SD, FX or SC record".
2. **Hold times.** The 1 second a rule is in UI-17 (2), not UI-14, so the row reads "the hold times of UI-14 and UI-17 (2)".
3. **Time to object.** Condition 4 adds "no sooner than 12 hours after its author posts the link in the group chat", so a change cannot merge before the third member sees it.
4. **Data list.** It now reads "UI-3, UI-4, UI-6, UI-7, UI-10 to UI-13, UI-15, UI-16, and UI-18 once Closed".

## Checks

- The IDs were read on 24 December 2026: UI-20 is the highest on `main` (`0c93478`), UI-18 is on pull request 67 (Section 9) and UI-21 on pull request 73 (Section 12). So this is UI-22, with Sections 13 and 14.
- The exclusions follow `CONTRIBUTING.md` Section 1 (no threshold, window, formula or constant without a recorded decision), the closed paths of D1 and SC-1, and the data decisions UI-3, UI-4, UI-6, UI-7, UI-10 to UI-13, UI-15, UI-16, UI-18 (once Closed), UI-19, SD-126 and SD-127.
- The required statements were checked in the decisions: UI-17 (5) says each banner says what UI-1, UI-8, UI-11 and UI-15 require; UI-19 gives the label "unvalidated deployment forecast"; UI-20, condition (2), gives the seed sentence. UI-14 holds a step 5 seconds, and UI-17 (2) names each rule for at least 1 second.

## Questions for review, with the answers

Answered by 7Aceace on pull request 74 (comment of 24 December 2026):

1. Should the group chat count as "raised", or only a meeting? **Yes, it counts:** it leaves a dated record.
2. Should the hold times of UI-14 and UI-17 (2) (5 seconds a step, 1 second a rule) be covered? **No, keep them out**, since they set how long a run takes on the day.
3. Should a change wait a set time after it is raised? **Yes, 12 hours** after the link is posted in the group chat (condition 4); 24 hours is long this close to the lock.
4. Should UI-22 go on after the redefense, for the Stage 4 dashboard (S4.6)? **No:** it ends at the lock, and the group decides again after 8 January.

## Merge note

Pull requests 73 (UI-21), 75 (UI-23) and this one each add a paragraph after the opening paragraph, a row after UI-20 and sections at the end of `DECISIONS.md`. The one that merges later merges `main` in and keeps both sides: the paragraphs and rows in ID order, and Sections 12 to 15 in order. Pull request 67 (UI-18, Sections 2.2 and 9) is solved the same way. UI-23 amends SD-127 with its own initials, so UI-22's "never an SD, FX or SC record" does not touch it.

## Next

Ayes and Andre initial Section 13; Ecie initials it after them, so the final text is initialled once. Once UI-22 is Closed, the first change made under it is its first row in Section 14.
