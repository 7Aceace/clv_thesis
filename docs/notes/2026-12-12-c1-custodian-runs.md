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
- Decision G fixes how the H-29 check is made: before each recorded freeze, except the freeze of `synthetic`, Ayes and Ecie confirm in the group chat that no Stage 1 change is pending for the dataset. `synthetic` is a recorded run (SD-124) but holds no seller data, so it needs no confirmation.
- The N5 of 16 December 2026 redoes the recorded runs on `backend-lock-3` (commit `c172101`). The new runs replace the old ones whatever they show, and the old runs stay in `set_aside/`. Part 1 and Section 22.2 of SD-124 name this tag. The CDNOW gate tables of Ayes and Andre must agree before any other recorded run counts, and H-29 is confirmed before each recorded freeze except `synthetic`. Ayes redoes `cdnow` first (the gate run), then `ato`, then `joenel`; Andre redoes the other four datasets. The record is Stage 1 `DECISIONS.md`, Section 22.5. Andre agreed on 16 December 2026 and Ecie on 23 December 2026; the N5 closes when the answer of each member is entered in Section 22.5, which this commit does.

Status: Closed for B, E and G. The three members agree to B and E in the group chat and group call, and to G in the group chat, all on 12 December 2026. Ayes enters the rows of Andre and Ecie.

## Files

- `docs/stages/stage1/DECISIONS.md`: Section 22, with SD-124, what it changes in SD-119, the open items and the sign-off.
- `docs/stages/stage2/DECISIONS.md`: sections "S2.5 and S2.6 at the defense" and "The check before each recorded freeze, H-29", each with its sign-off.
- `docs/stages/stage2/CHECKLIST.md`: the headings of S2.5 and S2.6. No item is ticked or removed.
- `docs/notes/2026-12-12-c1-custodian-runs.md`: this note.

## Order of merging

Pull requests 37, 54, 58 and 60 are merged. Main holds Sections 19, 20, 21 and 23 of the Stage 1 `DECISIONS.md`, and this branch adds Section 22 between Sections 21 and 23. The first commit of this branch numbers the decision SD-122; pull request 58 holds that number, so this one is SD-124. SD-124 amends SD-119 in Section 18, which main holds.

## Open items

1. Done: the NDA of each seller covers full runs on three laptops, and the adviser is told (Stage 1 `DECISIONS.md`, Section 18.2).
2. Done: pull requests 52 (S2.6) and 56 (D2.8) are merged.

## Follow-ups

- Andre and Ecie: the laptop record and the guard drill on synthetic data.
- After the defense: the supervised deletion of Section 22.2, with its dates in the Stage 1 checklist.
