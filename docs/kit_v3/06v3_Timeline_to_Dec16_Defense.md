# Timeline to the 50 percent defense, version 3 (defense on Wednesday 16 or Thursday 17 December 2026)

Replaces `06_Timeline_to_Dec8_Defense` for every date from Monday 7 December 2026. The scope of the defense does not change: Stages 1 and 2 of Figure 3.3 (Master Specification Section 3). Status: **decided in SC-1 on 7 December 2026 by all three members** (`SC-1_Defense_Dates_Decision.md`, pull request 38).

All times are Philippine time (UTC+8). The plan works to **Wednesday 16 December**, the earlier date. If the defense falls on Thursday 17 December, only the rows marked "16 / 17" move by one day; every lock stays where it is.

## 1. The dates

| When | What | Who signs |
|---|---|---|
| Mon 7 Dec, 21:00 | New dates (SC-1), the Stage 2 decisions and the DEMO-UI decisions initialled | All three |
| Wed 9 Dec, 14:00 | N8 warning: backend lock in four hours | Ayes |
| **Wed 9 Dec, 18:00** | **Backend lock.** Tag `backend-lock` on `main` | Andre tags; all three agree |
| Thu 10 Dec, 12:00 and 20:00 | Gate G2-D (12:00) and gate G1 (20:00) signed on a fresh clone of `backend-lock`. G1 follows the recorded `ato` Stage 1 run (17:00) | Andre |
| Fri 11 Dec, 14:00 | N8 warning: frontend lock in four hours | Ayes |
| **Fri 11 Dec, 18:00** | **Frontend lock.** The demo viewer is merged or dropped; no code merges after 18:00. Tag `defense-50` by 21:00, after the fresh-clone check | Andre tags; all three agree |
| Sat 12 Dec | Explain-the-code drills (Defense Kit v3, Section 4). If the seller pages (UI-10 to UI-12) merged: the three custodian laptops set up and part 7 rehearsed on synthetic data only (SD-119) | All |
| Sun 13 Dec, 14:00 | Dress rehearsal 1, timed, from the `defense-50` checkout, network off | All |
| Mon 14 Dec, 18:00 / Tue 15 Dec, 18:00 | Dress rehearsal 2, then the **hard stop** for everything, materials included | All |
| Tue 15 Dec / Wed 16 Dec | No changes. Machines charged, offline demo checked, report copies on the USB drive. If the seller pages merged: the raw `ato` export handed over on an encrypted USB drive, and Ayes's Seller results extract (SD-117, SD-119) | All |
| **Wed 16 Dec / Thu 17 Dec** | **Defense** | All |

## 2. What may change after each lock

| Period | May merge | May not merge |
|---|---|---|
| Until Wed 9 Dec, 18:00 | Everything in the increment loop (`19_Workflow_Increment_Loop`), as before | |
| Backend lock to frontend lock | `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml`, and documents | Any change under `src/clvpipe/core`, `stage1` to `stage4`, `config/`, both schema files, `environment.yml`, `conda-lock.yml` or an existing test |
| Frontend lock to hard stop | Defense materials only: deck, notes, report copies, documents | Any code, test or config |
| After the hard stop | Nothing | Everything |

**The one exception.** A test that fails, or a bug that a recorded run exposes, may still be fixed after a lock when all three members initial an N5 message naming the fix. The fix gets its own branch and review. After it merges, the recorded runs that the fix touches are repeated and the tag moves to the new commit. Nothing else reopens a lock, and a lock date never moves to fit unfinished work: unfinished work is cut (Section 5).

**Why the recorded runs wait for the backend lock.** The gate pass stores a fingerprint of the code (`stage2.gate.require_gate`), and pull request 34 adds the research runner to it. A gate run recorded before S2.2 merges is refused afterwards, and so is one recorded before any later Stage 2 change. Dry runs before the lock find failures early; the runs that the deck and the G1 pack cite are made on `backend-lock`. This holds for `ato` too: the Tuesday run is a dry run, its figures never go in the deck, and the recorded `ato` Stage 1 run is made on `backend-lock` on Thursday (SD-116, `docs/stages/stage1/DECISIONS.md` Section 18.2, pull request 37).

## 3. Day by day

Each row is one item on the Group 3 Tracker, with the same title. "Merges" means the item ends with code on `main`.

### Monday 7 December

| Time | Who | Item |
|---|---|---|
| 12:00 | All | Agree the new dates in SC-1 and initial them |
| 18:00 | Ayes | Email the adviser the new dates and the scope (channel of N12) |
| 18:00 | Ecie | Revise the DEMO-UI documents of pull request 33 to these dates and ask for initials |
| 21:00 | All | Close D2.5, D2.6, D2.7, D2.9, D2.10, D2.11, H-23 and H-25 in `docs/stages/stage2/DECISIONS.md`. S2.3 and S2.4 cannot start before this |
| 21:00 | All | Initial FX-1, UI-1 to UI-9 and the SD-116 amendment, or drop the demo viewer |
| 21:00 | Ecie | First review of S2.2 (pull request 34) |
| 21:00 | Ayes | Dry-run Stage 1 on synthetic, online_retail_ii, orii_bench and cdnow; report any failure in the chat |

### Tuesday 8 December

| Time | Who | Item |
|---|---|---|
| 12:00 | Andre | Answer the S2.2 review, merge, tag `s2.2` (merges S2.2) |
| 12:00 | Ayes | Rebase `docs/c1-ato-at-defense` on `main`, add the SD-116 amendment, open its pull request |
| 18:00 | Andre | Open the S2.3a pull request: forecasts, MAE, RMSE and both baselines (T2.12 to T2.15) |
| 18:00 | Ayes | Open the S2.4a pull request: the sealed file reader (T2.18) |
| 18:00 | Ayes | Tag `s1.9` on `dfc85fd`, the S1.9b merge commit (H-16: no run of `ato` before it) |
| 21:00 | Ayes | Open the S2.3b pull request: model choice and the freeze row (T2.16, T2.17) |
| 21:00 | Ayes | C1 dry run: `ato` Stage 1 on the custodian laptop, on `s1.9` (Real Data Protocol). Not recorded: it finds an unmapped status, the date format of the export or SD-73 before the lock |
| 21:00 | Ecie | Open the demo viewer pull request from `feature/demo-ui` |
| 21:00 | Ecie | Deck outline from the eight parts of the run sheet |
| 21:00 | All | Confirm the defense date with the adviser and the panel; switch the tracker to 16 or 17 |

### Wednesday 9 December: backend lock

| Time | Who | Item |
|---|---|---|
| 10:00 | Ayes | Review and merge S2.3a (merges S2.3a) |
| 12:00 | Andre | Open the S2.4b pull request: reporting metrics, the Stage 2 report and `stage2 report --dataset` (T2.19 to T2.21) |
| 13:00 | Andre | Review and merge S2.3b, tag `s2.3` (merges S2.3b) |
| 15:00 | Andre | Review and merge S2.4a (merges S2.4a) |
| 17:30 | Ayes | Review and merge S2.4b, tag `s2.4` (merges S2.4b) |
| 18:00 | All | **Backend lock.** Andre tags `backend-lock` |

### Thursday 10 December

| Time | Who | Item |
|---|---|---|
| 12:00 | Andre | Run T1.01 to T2.21, `lint-imports` and both `ruff` checks on a fresh clone of `backend-lock`; sign G2-D |
| 15:00 | Ayes, Andre | Recorded runs on `backend-lock`: Stage 1 of synthetic, online_retail_ii, orii_bench and cdnow; `stage1 crosscheck`; the gate; Stage 2 of online_retail_ii. Copy the reports to the USB drive |
| 17:00 | Ayes | C1 recorded run: `ato` Stage 1 on `backend-lock` on the custodian laptop, then the drill and the file-name check (SD-116). Transcribe L, tier, split dates and P by hand for the G1 pack |
| 19:00 | Ecie | G1 evidence pack (pull request 35): fill `CHECKLIST.md` from the recorded runs, the `ato` row included |
| 20:00 | Andre | Sign gate G1 on a fresh clone, tag `s1-g1` |
| 21:00 | Ayes | C2: run `ato` Stage 2 on the custodian laptop, on `backend-lock`. The gate must pass in that laptop's data folder first |
| 21:00 | Andre | First review of the demo viewer pull request |
| 21:00 | Ecie | Deck draft 1: Stage 1 and the gate, from the recorded reports |

### Friday 11 December: frontend lock

| Time | Who | Item |
|---|---|---|
| 17:00 | Andre | Review and merge the demo viewer, or record that it is dropped (merges the viewer) |
| 18:00 | All | **Frontend lock** |
| 21:00 | Andre | Fresh-clone check of `main`, tag `defense-50`. If the viewer was dropped, `defense-50` goes on the `backend-lock` commit |
| By 21:00 | Ayes | Only if Thursday's recorded `ato` Stage 1 run failed: fix the cause and rerun on `backend-lock` (a code fix goes through the one exception, Section 2); G1 is signed after it |
| 21:00 | Ayes | Copy the allowed `ato` totals by hand for the deck, from the recorded run only (Real Data Protocol Section 4, step 3) |

### Saturday 12 to the defense

| Time | Who | Item |
|---|---|---|
| Sat 12, 12:00 | Ecie | Machine check on the presenter's laptop: fresh demo folder, network off, time every command of the demo script |
| Sat 12, 12:00 | Each | Only if the seller pages (UI-10 to UI-12) merged: set up your custodian laptop (SD-119): full-disk encryption on, the Real Data Protocol Section 2 setup on a clean checkout of `defense-50`, `CLV_CUSTODIAN=1` in that terminal only, network off while a local file is open, and the demo folders added to your editor and tool deny list beside `~/thesis-data/local` and `~/thesis-secrets` (Master Specification 4.4, layer 2). Then rehearse part 7 on synthetic data only (Defense Kit v3, Section 3, "Saturday rehearsal"): a synthetic extract in the demo folder, the custodian start, the Seller results page, Ctrl+C. The Seller upload page takes only the real `ato` export (UI-11, UI-12), so it is first used on the day |
| Sat 12, 21:00 | All | Explain-the-code drills, the demo files included; initial the HANDOVER tables |
| Sat 12, 21:00 | Ecie | Deck draft 2 with the Stage 2 results and the `ato` totals |
| Sat 12, 21:00 | Each | Prepare your defense parts (Ayes 1, 3, 6, 8; Andre 4, 5; Ecie 2, 7) |
| Sun 13, 14:00 | All | Dress rehearsal 1, timed |
| Mon 14 / Tue 15, 12:00 | Ecie | Final deck: every figure traced to a line in a report |
| Mon 14 / Tue 15, 18:00 | All | Dress rehearsal 2, then the hard stop |
| Tue 15 / Wed 16, 12:00 | Ayes | Only if the seller pages merged: hand the raw `ato` export to Andre and Ecie on an encrypted USB drive, in person; never through the repository, a cloud drive, a chat, email or a shared document. It lets each of them run the live upload of part 7 on their own laptop at the defense (SD-118, SD-119). It moves as late as this so the export sits on three laptops for the fewest days |
| Tue 15 / Wed 16, 12:00 | Ayes | Only if the seller pages merged: write the Seller results extract of the recorded `ato` run into the demo folder (Defense Kit v3, Section 3, "Part 7 on a custodian laptop"; SD-117) |
| Tue 15 / Wed 16 | All | No changes. Charge, check offline, pack the USB drive |

## 4. Checkpoints at the 21:00 meeting

| When | On track if | If not |
|---|---|---|
| Mon 7 Dec | SC-1, the Stage 2 decisions and the DEMO-UI decisions are initialled | A decision still open on Tue 8 Dec, 12:00 is settled in a call (N5). The demo viewer is dropped if its decisions are not initialled by then |
| Tue 8 Dec | S2.2 is on `main`; S2.3a, S2.3b, S2.4a and the viewer each have an open pull request; `s1.9` is tagged and the C1 dry run is done | Ecie stops the viewer and reviews Stage 2 instead. Andre and Ayes pair on whichever Stage 2 part is last |
| Wed 9 Dec, 18:00 | S2.3 and S2.4 are on `main` | The lock does not move. A part not on `main` is cut, and the deck shows what exists (Section 5) |
| Thu 10 Dec | Recorded runs, the recorded `ato` Stage 1 run, G1, G2-D and C2 are done | Recorded runs win over the viewer review: Andre finishes G1 and G2-D first. If the `ato` run failed, Ayes reruns it on Friday before 21:00 and G1 is signed after it |
| Fri 11 Dec | The viewer is merged or dropped by 18:00, and `defense-50` is tagged by 21:00 | Drop the viewer; the demo script needs no viewer. Part 7 then shows the hand-copied totals only (Section 5, item 2) |
| Sun 13 Dec | Rehearsal 1 runs in the time the panel gives | Cut slides, not the demo fallback |

## 5. What is cut first

In this order, and only as far as the checkpoints require:

1. The build button of the demo viewer (show a demo run built beforehand).
2. The demo viewer itself (the demo script and its fallback stay). Part 7 loses the Seller results and Seller upload pages (SD-117, SD-118) and shows the hand-copied totals only, and the raw `ato` export is not handed over to the other two laptops (SD-119). If only the seller pages (UI-10 to UI-12) miss the frontend lock, part 7 loses the same and the rest of the viewer stays.
3. The Pakistan row of the validation table (S1.8b is on `main`, but its runs are a Should).
4. C2, the `ato` Stage 2 run (show `ato` Stage 1 totals, the customers by hash prefix (SD-117) and the raw export uploaded and hashed live in the viewer (SD-118), and make no claim about Philippine sellers from Stage 2). If no recorded `ato` Stage 1 run succeeds by Friday 11 December, 21:00, part 7 drops the recorded `ato` figures but keeps the live upload, which shows the method only, unless the recorded run failed because of the export itself (an unmapped status, a date format), in which case the live upload of the same files fails the same way and is dropped too; the dry-run and live-upload figures never go in the deck (SD-116, SD-118).
5. S2.4b reporting-origin accuracy (show selection-origin accuracy and the freeze record, and say that the sealed holdout opens after the defense).

S2.5 (seasonality gap, Should) and S2.6 (deployment refit, Could) stay after the defense. The extra week goes to review time, recorded runs and rehearsal, not to new scope.

## 6. After the defense

| By | What | Driver |
|---|---|---|
| The day after the defense | Every panel comment logged in the conflict register | All |
| After the defense | Each member deletes the raw `ato` export, their demo data folder and its key, and the Seller results extract; the USB copy is wiped; each records the date in the Stage 1 CHECKLIST, as SD-119 and the demo HANDOVER (Section 3) say (SD-117 to SD-119; Real Data Protocol Section 6) | Each |
| Sat 19 Dec | Panel feedback sorted; a new date for gate G2, since 20 Dec is three or four days after the defense | All |
| G2 (date set on 19 Dec) | S2.5, S2.6, S2.7 | Ayes (S2.5), Andre (S2.6, S2.7) |
| Sun 3 Jan 2027 | Manuscript fixes, including the Pakistan row of Table 3.7 and C-01 | All |
| Sun 24 Jan 2027 | Gate G3, Stage 3 | Ayes drives, Andre reviews |
| Sun 14 Mar 2027 | Gate G4, Stage 4 | Ecie drives, Ayes reviews |
