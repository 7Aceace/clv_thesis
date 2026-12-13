# 2026-12-12 SC-1 third amendment: backend lock on Sunday 13 December, 12:00

Raised by: Ecie
Reviewer: Ayes, Andre
Branch: `docs/sc-1-third-amendment`
PR: #57
Tag: none; `backend-lock` and `defense-50` are not made yet

## What changed

The 50 percent documentation is due on Monday 14 December 2026, 10:00, and quotes recorded runs only. The third amendment:
- moves the backend lock from Monday 14 December, 22:00, to Sunday 13 December 2026, 12:00, with every backend pull request merged by 10:00 and the lock candidate checked from 10:15 on a fresh clone and on a second laptop;
- moves the recorded runs, G1 (14:00) and G2-D (19:00) from Tuesday 15 to Sunday 13 December, with every run and report on Ayes's laptop by 21:00;
- lets pull request 50 (S2.5) merge after the lock under N5 until Sunday 14:00, before any freeze on a real dataset, and pull request 52 (S2.6) until Sunday 16:00, or Monday 14 December, 22:00, at the latest. Each gets the next numbered tag. Neither may change a file that the gate pass hashes;
- adds tags instead of moving them: `backend-lock` stays where it is made, and each later merge under N5 gets `backend-lock-2`, then `backend-lock-3`;
- keeps the frontend lock (Tuesday 15 December, 22:00), the hard stop (Wednesday 16 December, 18:00), the no-change evening and the rest of the one exception.

The move is earlier, so it does not fit unfinished work to a date, but SC-1 lets only a decision of all three move a lock. The late merge of pull requests 50 and 52 does set aside the rule that unfinished work is cut, for those two only, and the record says so.

Decided on 12 December 2026: Ecie initialled; Ayes asked Ecie to enter Ayes's initials (pull request 57, comment of 12 December 2026); Andre asked Ecie to enter Andre's in the group chat (12 December 2026). It changes documents only, so it may merge after the lock it sets.

Record: [`docs/kit_v3/SC-1_Defense_Dates_Decision.md`](../kit_v3/SC-1_Defense_Dates_Decision.md), section "Third amendment of 12 December 2026".

## Checked against the code (`main` at `b59d3a0`, pull requests 50 and 52 on 12 December 2026)

- `stage2.gate.relevant_files` hashes every `.py` and `.sql` file under `core` and `stage1`, `clvpipe/__init__.py`, `stage2/__init__.py`, `fit.py`, `gate.py`, `likelihoods.py` and `config/datasets/cdnow.yaml`. Pull request 50 changes `stage2/commands.py` and adds `stage2/seasonality.py`. Pull request 52 changes `stage2/deploy.py`, `clv.py`, `forecast.py`, `holdout.py` and `research.py`. Neither touches a hashed file, so a gate pass made on `backend-lock` stays valid on a later numbered tag.
- `stage2.reporting` and `stage2.seasonality` (pull request 50) refuse a commit other than the one in the freeze row. `stage2.deploy` (pull request 52) calls `require_gate` and reads the freeze row, and does not compare commits.
- On 12 December 2026 `stage2.deploy` refuses every non-synthetic dataset until D2.8 is closed (decision H). The S2.6 times above assume that refusal is replaced by the cited rate before the pull request merges.

## Files

- `docs/kit_v3/SC-1_Defense_Dates_Decision.md`: a status line and the third amendment, with its own initials table.
- `docs/stages/stage2/DECISIONS.md`: a row for the third amendment (Decided).
- `docs/stages/stage2/HANDOVER.md`: the backend lock and the day of the recorded runs.
- `docs/notes/2026-12-07-sc-1.md`, `docs/notes/2026-12-09-sc-1-amendment.md` and `docs/notes/2026-12-11-sc-1-second-amendment.md`: a follow-up line pointing here.
- `docs/notes/2026-12-09-s2.3b.md` and `docs/notes/2026-12-09-s2.4a.md`: the day of the recorded runs, and the moved lock in the answer on SC-1.
- `docs/notes/2026-12-12-sc-1-third-amendment.md`: this note.

The lines that say what held when S2.3b and S2.4a merged are not changed; they are history.

Merge conflicts to expect: pull request 50 adds lines right after the SC-1 bullet of the Stage 2 `HANDOVER.md`, and pull request 40 changes the follow-up lines of `docs/notes/2026-12-07-sc-1.md`. Whichever merges second keeps both changes.

## Questions for the group

- Is Monday 14 December, 22:00, the right latest time for pull request 52, or should S2.6 be cut if it misses Sunday 16:00? Ayes (12 December 2026): S2.6 is a Must by Sunday 13 December, 10:00, the deadline of every backend pull request. The late path stays as the fallback for a Must that misses it; Ecie asked Ayes on pull request 57 to confirm this reading.
- The N8 notices go out with each tag, from Andre. Is a warning before the lock also wanted, for example at the check-in of Saturday 21:00? Ayes left it to Ecie. Answer: no extra warning; the check-in of Saturday 21:00 serves as the warning.
- Is the adviser told of the earlier lock, as on 7 December (N12 channel), and by whom? Ayes (12 December 2026): yes. Who tells the adviser is still open; it can go with the adviser notice of decision B.
- Decision E (S2.5 and S2.6 as Musts) changes the headings of the Stage 2 `CHECKLIST.md`. Which pull request records it? Ayes (12 December 2026): the pull request that records decision B, which Ayes opens.

## Follow-ups

- Pull request 35: G1 on Sunday 13 December, 14:00, in `CHECKLIST.md` and the G1 pack note.
- Pull request 40: the kit timeline and the defense kit take these dates; it is already in conflict in the SC-1 record and is rebased on Monday 14 December.
- Pull requests 33, 36 and 37: their lines that name the backend lock or the day of the recorded runs.
- `backend-lock` on Sunday 13 December, 12:00, and `defense-50` on Tuesday 15 December, 22:00.
