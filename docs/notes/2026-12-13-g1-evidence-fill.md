# 2026-12-13 G1-EVIDENCE: fill the Stage 1 checklist

Stage: 1   Driver: Ecie (G1 lead, verification)   Reviewer: Andre, Ayes   Branch: `docs/g1-evidence-fill`   PR: from this branch   Tag: none

Status: phases 1 and 2 done; phase 3 open. Phase 1 filled the evidence that already exists in the repository and in the test runs on `backend-lock` (3e75d15). Phase 2 added the recorded runs of 13 December 2026 (the item 2 table, Table 3.7, item 3) and closed D1.12 as SD-125 on 14 December 2026. Phase 3 is what remains for the G1 meeting: the open items listed under "Next", the gate signature, the tag `s1-g1` and N6. The pack has 38 boxes ticked and 41 open. This is a documentation change only. Under the SC-1 fourth amendment (pull request 69), `docs/` stays open until the lock of Wednesday 6 January 2027, 12:00.

## What changed, in plain words

`docs/stages/stage1/CHECKLIST.md` now has an evidence line for every box that can be checked today, in the formats of "How to record evidence". Each box is ticked only when its evidence exists. Every test line cites Ecie's run on 13 December 2026 at backend-lock 3e75d15: `pytest -q -m "not local_data"` gave 1046 passed with 0 skipped, and `tests/stage1` gave 549 passed. The per-range counts come from `pytest --collect-only` on the same commit. `lint-imports` on the same commit kept 3 contracts and broke none.

- **Ticked (30).** Section A "Kit committed". In Section B, every box of S1.1, S1.2, S1.3, S1.4, S1.5 and S1.7; the T1.18 box of S1.6; the Online Retail II, Pakistan and CDNOW boxes of S1.8; and the T1.26 to T1.28, no-customer-level-rows and note-and-tag boxes of S1.9. Section D item 4: T1.27, 2/2 on Ecie's laptop, which is not the custodian laptop.
- **Filled, not ticked.** Section D item 1 has Ecie's half. It waits for Andre's rerun of T1.24 at 3e75d15 with the Pakistan file present, because his full run skipped the two tests that need it.
- **Open, with the reason in the status line.**
  - S1.6 worked example: the test passes, but the repository's `HANDOVER.md` has no Section 3 to check it against.
  - S1.6 note: there is no S1.6 note in `docs/notes/`.
  - S1.8 note: there is no S1.8c (CDNOW) note.

  Each of these three needs Andre, the driver of those increments, to supply what is missing, or a group-recorded exception.
- **Pending phase 2.** The `orii_bench` row count in the report, and "`stage1 run` works" in S1.9. Both waited for the recorded runs and are ticked in phase 2.
- **Not filled.** In "Gate signature", the tested commit stays empty until the recorded runs show which commit they used. That is `backend-lock` unless a fix adds `backend-lock-2`.

No full hash, path, customer value or local-dataset figure is written.

## Files

| File | Change | What it holds |
|---|---|---|
| `docs/stages/stage1/CHECKLIST.md` | Changed | Evidence lines and ticks of phases 1 and 2, the recorded runs table and the Table 3.7 rows |
| `docs/stages/stage1/DECISIONS.md` | Changed | Section 24, SD-125 (D1.12, retention until 30 May 2027), Closed on 14 December 2026; D1.12 removed from the open list of Section 6 |
| `docs/notes/2026-12-13-g1-evidence-fill.md` | New | This note |

## Next

Open before Andre signs G1:

1. Item 1: Andre reruns `tests/stage1/test_t1_24_pakistan.py` at 3e75d15 with the Pakistan file present; then item 1 is ticked.
2. Item 5: the canary probes on all three laptops, after each installs the workstation pack from Ayes.
3. Item 6: C-35, C-37 and C-38 entered in Master Specification Section 10 and the copy committed (owner not yet named), or a gate exception.
4. Item 7: the dates of the `ato` ledger check and of the encrypted backup, from Ayes.
5. Consent box: unticked and pending. It is ticked when the signed date and the anonymization protocol are recorded in the "Signed document" format, from Ayes. It is in Section A, so it does not hold up G1 (Ayes, review of pull request 63, 16 December 2026).
6. Section B: the S1.6 note, the S1.6 worked example and the S1.8c note, from Andre, or gate exceptions.
7. Gate signature: the tested commit (3e75d15), the meeting, Andre's signature, the merge, the tag `s1-g1` on 3e75d15 and N6.

## Update, 14 December 2026

- **Item 2 ticked.** The hashes and dirty flags of Andre's `synthetic`, `online_retail_ii` and `orii_bench` runs are filled. Ecie took them from the report files Andre sent, unedited; Andre confirmed them on his laptop the same day (group chat). The `pakistan` row now cites Ecie's run on `backend-lock` 3e75d15, not dirty, with Andre's agreement; Andre's run is the cross-check and agrees on every count.
- **Consent box ticked.** Each local seller signed the consent form, as Ayes reports. The forms and their date stay outside the repository, under the NDA. Unticked again on 23 December 2026 (below).
- **SD-125.** Andre's initials are entered by Ecie at his request in the group chat. Ayes's initials are entered the same way, at Ayes's request. SD-125 and D1.12 read Closed on 14 December 2026, and the retention box is ticked. Item 6 still waits for the register (C-35, C-37, C-38).
- Earlier commits on this branch: the recorded runs of `cdnow`, `ato`, `joenel` and Andre's public runs (13 December 2026), and D1.12 recorded as SD-125 (13 December 2026).
- **Review of pull request 63 (Ayes, 14 December 2026).** The S1.9 run box now names Ecie's laptop for `pakistan`, with Andre's run as the cross-check. This note's status line, tick count, "Next" list and Files table are brought up to date.

## Update, 23 December 2026

- **`main` merged in** at `0b51b71` (pull requests 69 and 70). The one conflict was in `DECISIONS.md`, where this branch adds Section 24 and pull request 70 added Section 25 at the same place; both are kept, 24 before 25.
- **Review of pull request 63 (Ayes, 16 December 2026), at `0d4533a`.**
  - The consent box is unticked, with the status Ayes suggested and an empty evidence line: the evidence has no signed date and nothing on the anonymization protocol. It is in Section A, so it does not hold up G1.
  - "Recorded runs (item 2)": the opening no longer says the evidence goes in a later pull request and the table is empty.
  - "Table 3.7 rows": "The `online_retail_ii` row is empty until its recorded run" is deleted.
  - This note: 38 boxes ticked and 41 open; item 5 under "Next"; the "Consent box ticked" bullet; the status line names the SC-1 fourth amendment in place of the N8 freeze.
- **Statements brought up to date after `main` moved** (Ayes, review of pull request 63, 23 December 2026). Section 24 of `DECISIONS.md` says that Section 22 is on `main`, and adds a dated note under 24.2 on SD-125 and SD-128. In the checklist, items 2 and 3 name pull requests 59 and 40 as merged, and item 7 has a dated line on SD-128 outside the initialled exception row. Both dated lines give SD-128 point 2's condition for the NDA day as SD-128 writes it (Ecie). No decision, initial or tick changes.
