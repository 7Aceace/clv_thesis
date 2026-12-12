# 2026-12-12 C1: custodian runs on three laptops, and S2.5 and S2.6 at the defense

Raised by: Ayes
Reviewer: Andre, Ecie
Branch: `docs/c1-custodian-runs`
PR: to be filled in when it opens
Tag: none

## What changed

This pull request records two decisions of the group plan, as proposals. It changes documents only.

- SD-122 (decision B) lets all three members run Stage 1 and Stage 2 on the seller data, each on their own laptop. Each dataset keeps one cited run: Ayes's laptop for `cdnow`, `ato` and `joenel`, Andre's for `synthetic`, `online_retail_ii`, `orii_bench` and `pakistan`. The seller runs of Andre and Ecie are check runs and are never cited. Practice, dry and check runs may be repeated at any time, also after a freeze, because the last run is moved aside whole and nothing is deleted. A recorded run is repeated only by a group decision.
- Decision E makes S2.5 and S2.6 Musts for the defense.

Status: Proposed. No initials are in the record yet. The pull request merges only after the three members initial both tables, and SD-119 and the old priorities hold until then.

## Files

- `docs/stages/stage1/DECISIONS.md`: Section 21, with SD-122, what it changes in SD-119, the open items and the sign-off.
- `docs/stages/stage2/DECISIONS.md`: section "S2.5 and S2.6 at the defense", with its sign-off.
- `docs/stages/stage2/CHECKLIST.md`: the headings of S2.5 and S2.6. No item is ticked or removed.
- `docs/notes/2026-12-12-c1-custodian-runs.md`: this note.

## Order of merging

Section 21 stands at the end of the Stage 1 `DECISIONS.md`, where pull request 54 adds Section 20, so whichever merges second has a conflict. This branch takes main and keeps both sections, in number order. SD-122 amends SD-119, so pull request 37 merges before this one or together with it.

## Questions for the group

1. Does each member accept parts 1 to 8 of SD-122?
2. Does the signed NDA of each seller cover full runs on three laptops, or only the viewer upload? Ayes checks before the hand-over.
3. Does each member accept S2.5 and S2.6 as Musts? Pull request 52 still needs the discount rate (D2.8, pull request 56), a command and a report before a real dataset can use it.

## Follow-ups

- Ayes: the adviser email, before the hand-over.
- Ayes: the declared range of `joenel` (SD-58), in its own pull request.
- Andre and Ecie: the laptop record and the guard drill on synthetic data.
- After the defense: the supervised deletion of Section 21.2, with its dates in the Stage 1 checklist.
