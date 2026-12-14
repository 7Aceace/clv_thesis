# 2026-12-13 G1-EVIDENCE: fill the Stage 1 checklist, phase 1

Stage: 1   Driver: Ecie (G1 lead, verification)   Reviewer: Andre, Ayes   Branch: `docs/g1-evidence-fill`   PR: from this branch   Tag: none

Status: phase 1 of 3 done. This branch fills the evidence that already exists in the repository and in the test runs on `backend-lock` (3e75d15). Phase 2 adds today's recorded runs: the item 2 table, Table 3.7, the `ato` lines that Ayes writes, the ledger and backup check, and the item 5 canary probes. Phase 3 adds what Monday's G1 meeting decides: D1.12, the register, the meeting, the tag `s1-g1` and N6. This is a documentation change only. Under the N8 freeze and SC-1's third amendment, documents may merge between the backend lock and the frontend lock.

## What changed, in plain words

`docs/stages/stage1/CHECKLIST.md` now has an evidence line for every box that can be checked today, in the formats of "How to record evidence". Each box is ticked only when its evidence exists. Every test line cites Ecie's run on 13 December 2026 at backend-lock 3e75d15: `pytest -q -m "not local_data"` gave 1046 passed with 0 skipped, and `tests/stage1` gave 549 passed. The per-range counts come from `pytest --collect-only` on the same commit. `lint-imports` on the same commit kept 3 contracts and broke none.

- **Ticked (30).** Section A "Kit committed". In Section B, every box of S1.1, S1.2, S1.3, S1.4, S1.5 and S1.7; the T1.18 box of S1.6; the Online Retail II, Pakistan and CDNOW boxes of S1.8; and the T1.26 to T1.28, no-customer-level-rows and note-and-tag boxes of S1.9. Section D item 4: T1.27, 2/2 on Ecie's laptop, which is not the custodian laptop.
- **Filled, not ticked.** Section D item 1 has Ecie's half. It waits for Andre's rerun of T1.24 at 3e75d15 with the Pakistan file present, because his full run skipped the two tests that need it.
- **Open, with the reason in the status line.**
  - S1.6 worked example: the test passes, but the repository's `HANDOVER.md` has no Section 3 to check it against.
  - S1.6 note: there is no S1.6 note in `docs/notes/`.
  - S1.8 note: there is no S1.8c (CDNOW) note.

  Each of these three needs Andre, the driver of those increments, to supply what is missing, or a group-recorded exception.
- **Pending phase 2.** The `orii_bench` row count in the report, and "`stage1 run` works" in S1.9. Both wait for the recorded runs.
- **Not filled.** In "Gate signature", the tested commit stays empty until the recorded runs show which commit they used. That is `backend-lock` unless a fix adds `backend-lock-2`.

No full hash, path, customer value or local-dataset figure is written.

## Files

| File | Change | What it holds |
|---|---|---|
| `docs/stages/stage1/CHECKLIST.md` | Changed | Phase 1 evidence lines and ticks |
| `docs/notes/2026-12-13-g1-evidence-fill.md` | New | This note |

## Next

1. Phase 2, today: the recorded runs on `backend-lock`. This covers item 2's table, item 3 (Ayes), item 5, item 7's exception row, the `orii_bench` count and S1.9's run box.
2. Andre reruns `tests/stage1/test_t1_24_pakistan.py` at 3e75d15 with the file; then item 1 is ticked.
3. Andre answers the three open S1.6 and S1.8 boxes, or the group records exceptions.
4. Phase 3, Monday 14 December after 10:00: D1.12, the register, the gate meeting, `s1-g1`, N6, and the gate signature.

## Update, 14 December 2026

- **Item 2 ticked.** The hashes and dirty flags of Andre's `synthetic`, `online_retail_ii` and `orii_bench` runs are filled. Ecie took them from the report files Andre sent, unedited; Andre confirmed them on his laptop the same day (group chat). The `pakistan` row now cites Ecie's run on `backend-lock` 3e75d15, not dirty, with Andre's agreement; Andre's run is the cross-check and agrees on every count.
- **Consent box ticked.** Each local seller signed the consent form, as Ayes reports. The forms and their date stay outside the repository, under the NDA.
- **SD-125.** Andre's initials are entered by Ecie at his request in the group chat. Ayes's initials are entered the same way, at Ayes's request. SD-125 and D1.12 read Closed on 14 December 2026, and the retention box is ticked. Item 6 still waits for the register (C-35, C-37, C-38).
- Earlier commits on this branch: the recorded runs of `cdnow`, `ato`, `joenel` and Andre's public runs (13 December 2026), and D1.12 recorded as SD-125 (13 December 2026).
