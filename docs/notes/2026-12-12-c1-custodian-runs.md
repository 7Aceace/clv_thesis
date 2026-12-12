# 2026-12-12 C1: custodian runs on three laptops, and S2.5 and S2.6 at the defense

Raised by: Ayes
Reviewer: Andre, Ecie
Branch: `docs/c1-custodian-runs`
PR: #59
Tag: none

## What changed

This pull request records three decisions of the group plan. It changes documents only.

- SD-124 (decision B) lets all three members run Stage 1 and Stage 2 on the seller data, each on their own laptop. Each dataset keeps one cited run: Ayes's laptop for `cdnow`, `ato` and `joenel`, Andre's for `synthetic`, `online_retail_ii`, `orii_bench` and `pakistan`. The seller runs of Andre and Ecie are check runs and are never cited. Practice, dry and check runs may be repeated at any time, also after a freeze, because the last run is moved aside whole and nothing is deleted. A recorded run is repeated only by a group decision.
- Decision E makes S2.5 and S2.6 Musts for the defense.
- Decision G fixes how the H-29 check is made: before each recorded freeze, Ayes and Ecie confirm in the group chat that no Stage 1 change is pending for the dataset.

Status: B and E are Closed. The three members agree to both in the group chat and group call of 12 December 2026, and Ayes enters the rows of Andre and Ecie. G is Proposed and waits for three sets of initials.

## Files

- `docs/stages/stage1/DECISIONS.md`: Section 22, with SD-124, what it changes in SD-119, the open items and the sign-off.
- `docs/stages/stage2/DECISIONS.md`: sections "S2.5 and S2.6 at the defense" and "The check before each recorded freeze, H-29", each with its sign-off.
- `docs/stages/stage2/CHECKLIST.md`: the headings of S2.5 and S2.6. No item is ticked or removed.
- `docs/notes/2026-12-12-c1-custodian-runs.md`: this note.

## Order of merging

Section 22 stands at the end of the Stage 1 `DECISIONS.md`, where pull request 54 adds Section 20 and pull request 58 adds Section 21, so each later merge has a conflict there. The branch that merges later takes main and keeps every section, in number order. The first commit of this branch numbers the decision SD-122; pull request 58 holds that number, so this one is SD-124. SD-124 amends SD-119, so pull request 37 merges before this one or together with it.

## Open items

1. Does the signed NDA of each seller cover full runs on three laptops, or only the viewer upload? Ayes checks before the hand-over.
2. Pull request 52 still needs the discount rate (D2.8, pull request 56), a command and a report before a real dataset can use it.

## Follow-ups

- Ayes: the adviser email, before the hand-over.
- Ayes: the declared range of `joenel` (SD-58), in its own pull request.
- Andre and Ecie: the laptop record and the guard drill on synthetic data.
- After the defense: the supervised deletion of Section 22.2, with its dates in the Stage 1 checklist.
