# Timeline to the 50 percent defense, version 3 (defense on Thursday 17 December 2026)

Replaces `06_Timeline_to_Dec8_Defense` for every date from Monday 7 December 2026. The scope of the defense does not change: Stages 1 and 2 of Figure 3.3 (Master Specification Section 3). Status: **decided in SC-1 on 7 December 2026 by all three members** (`SC-1_Defense_Dates_Decision.md`, pull request 38) and moved by three amendments of all three members, on 9, 11 and 12 December 2026. This version follows SC-1 as amended on 12 December 2026, and the run plan of 12 December for the tasks of each day from Sunday 13 December.

All times are Philippine time (UTC+8). The defense is on **Thursday 17 December**, fixed by the second amendment of 11 December. Every lock stays where SC-1 as amended puts it.

## 1. The dates

| When | What | Who signs |
|---|---|---|
| Mon 7 Dec, 21:00 | New dates (SC-1), the Stage 2 decisions and the DEMO-UI decisions initialled | All three |
| Sun 13 Dec, 10:00 | Every backend pull request merged. From 10:15, a fresh clone of `main` passes the four checks (Andre) and the second-laptop tests pass on the same commit (Ecie) | Andre, Ecie |
| **Sun 13 Dec, 12:00** | **Backend lock.** Tag `backend-lock` on `main`, with the N8 notice | Andre tags; all three agree |
| Sun 13 Dec, from 12:15 | Recorded runs on two laptops, each in a plain Ubuntu tab with the network off. Every run and report is on Ayes's laptop by 21:00 | Ayes, Andre |
| Sun 13 Dec, 14:00 | Gate G1 signed on `backend-lock` (Ecie leads), then the USB hand-over of the seller exports, all three present (SD-124) | All three |
| Sun 13 Dec, 19:00 | Gate G2-D signed on `backend-lock` (Andre leads) | All three |
| Mon 14 Dec, 10:00 | The 50 percent documentation is due. It quotes recorded runs only. After 10:00: the buffer for a failure not fixed on Sunday, and the evidence fill pull requests | Ayes submits |
| Tue 15 Dec, 14:00 | Dress rehearsal 1, the whole run of show, timed | All |
| **Tue 15 Dec, 22:00** | **Frontend lock.** The demo viewer is merged or dropped; no code merges after 22:00. Tag `defense-50`, with the N8 notice | Andre tags; all three agree |
| Wed 16 Dec, 14:00 | Dress rehearsal 2, network off, every command timed | All |
| **Wed 16 Dec, 18:00** | **Hard stop** for everything, materials included. Reports on the USB drive; laptops charged. No change from here until the defense | All |
| **Thu 17 Dec** | **Defense** | All |

## 2. What may change after each lock

| Period | May merge | May not merge |
|---|---|---|
| Until Sun 13 Dec, 12:00 | Everything in the increment loop (`19_Workflow_Increment_Loop`), as before. Backend pull requests merge by 10:00, so that the checks run on the commit that is tagged | |
| Backend lock to frontend lock (Sun 13 Dec, 12:00 to Tue 15 Dec, 22:00) | `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml`, and documents; a fix under the one exception below | Any other change under `src/clvpipe/core`, `stage1` to `stage4`, `config/`, both schema files, `environment.yml`, `conda-lock.yml` or an existing test |
| Frontend lock to hard stop (Tue 15 Dec, 22:00 to Wed 16 Dec, 18:00) | Defense materials only: deck, notes, report copies, documents | Any code, test or config |
| After the hard stop | Nothing | Everything |

**The one exception.** A test that fails, or a bug that a recorded run exposes, may still be fixed after a lock when all three members initial an N5 message naming the fix. The fix gets its own branch and review. After it merges, the recorded runs that the fix touches are repeated, and the merged commit gets the next numbered tag (`backend-lock-2`, then `backend-lock-3`); `backend-lock` itself never moves. Nothing else reopens a lock, and a lock date never moves to fit unfinished work: unfinished work is cut (Section 5).

**Why the recorded runs wait for the backend lock.** The gate pass stores a fingerprint of the code (`stage2.gate.require_gate`), and pull request 34 adds the research runner to it. A gate run recorded before S2.2 merges is refused afterwards, and so is one recorded before any later Stage 2 change. Dry runs before the lock find failures early; the runs that the deck and the G1 pack cite are made on `backend-lock`. This holds for `ato` too: a dry run before the lock never goes in the deck, and the recorded `ato` Stage 1 run is made on `backend-lock` on Sunday 13 December, from 12:15 (SD-116, `docs/stages/stage1/DECISIONS.md` Section 18.2, pull request 37). A failure not fixed by Sunday 21:00 goes into the documentation as pending, and is fixed on Monday 14 December after 10:00.

## 3. Day by day

Each row is one item of the run plan of 12 December (from Sunday 13) or of the Group 3 Tracker of 7 December (Monday 7 and Tuesday 8), with the same title. "Merges" means the item ends with code on `main`. Monday 7 and Tuesday 8 stay as they were planned; the lock days that SC-1 moved are replaced below.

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

### Wednesday 9 to Saturday 12 December: merge window and laptop setup

SC-1 moved the backend lock from Wednesday 9 December, 18:00, to Friday 11 December, 22:00 (9 December), to Monday 14 December, 22:00 (11 December), and to Sunday 13 December, 12:00 (12 December). The backend pull requests merge in the order of the run plan of 12 December, one at a time, each on the code its CI tested.

| Time | Who | Item |
|---|---|---|
| Sat 12, 19:00 | Ayes | Email the adviser about SD-117 to SD-119 and the runs on three laptops (SD-124); send the custodian laptop pack to Andre and Ecie. Sent on 12 December; the adviser has answered and follows the schedule (reported by Ayes on 13 December) |
| Sat 12, by 21:00 | Each | Set up WSL Ubuntu and your custodian laptop (SD-119, SD-124): full-disk encryption on, the Real Data Protocol Section 2 setup, `CLV_CUSTODIAN=1` in the terminal only, and the demo folders added to your editor and tool deny list beside `~/thesis-data/local` and `~/thesis-secrets` (Master Specification 4.4, layer 2). Pass the guard drill with a witness |
| Sat 12, 21:00 | All | Check-in: the decisions of the run plan initialled; this check-in is the warning that the backend locks tomorrow at 12:00 |

### Sunday 13 December: backend lock, recorded runs, G1, hand-over, G2-D

| Time | Who | Item |
|---|---|---|
| 10:00 | All | Every backend pull request merged, in the merge order of the run plan |
| 10:15 | Andre, Ecie | Andre: a fresh clone of `main` passes `ruff format --check .`, `ruff check .`, `lint-imports` and `pytest -q -m "not local_data"`. Ecie: the same pytest line on Ecie's laptop, on the same commit (G1 asks for T1.01 to T1.28 on a second laptop) |
| 12:00 | Andre | **Backend lock.** Tag `backend-lock`; N8 |
| 12:15 to 14:00 | Ayes, Andre, Ecie | Stage 1 on two laptops, in a plain Ubuntu tab with the network off. Ayes: `cdnow` and the gate, then `ato` and `joenel`, with Ecie present for the local Stage 1. Andre: the public datasets and the gate. The two gate tables must agree |
| 12:15 to 19:00 | Each | While a run computes, draft away from the run laptop the documentation text that needs no result |
| 14:00 | Ecie leads | G1 sign-off on `backend-lock`, then the USB hand-over, all three present, once Ayes's recorded `ato` Stage 1 run has succeeded (SD-124) |
| 14:15 to 19:00 | Ayes, Andre, Ecie | Stage 2 with seasonality and deploy. Ayes: `ato` and `joenel`. Andre: `synthetic`, `online_retail_ii` and `pakistan`. Ecie: the `ato` check run in `~/clv-local-run` |
| 18:30 to 21:00 | Andre | The `ato` check run in `~/clv-local-run`. Check runs are never cited; their counts must equal Ayes's |
| 19:00 | Andre leads | G2-D sign-off on `backend-lock` |
| 19:30 | Ayes, Ecie | Collect every report and Andre's public run folders on Ayes's laptop; copy the allowed `ato` totals by hand, with Ecie (Real Data Protocol Section 4, step 3) |
| 21:00 | All | Check-in: every run and report is on Ayes's laptop, and both check runs equal Ayes's counts. A failure not fixed by now goes into the documentation as pending. Split the documentation parts |
| 21:00 to Mon 09:00 | Each | Write the documentation parts from the recorded reports (Ayes 1, 3, 6 and 8; Andre 4 and 5; Ecie 2 and 7); Ayes merges them |

### Monday 14 December: documentation due 10:00, then documents, reviews, buffer

| Time | Who | Item |
|---|---|---|
| 10:00 | Ayes | Submit the 50 percent documentation |
| After 10:00 | Ecie, Andre | Open the G1 evidence fill pull request (Ecie) and the G2-D one (Andre): run IDs, ticks, gate tables, freeze records |
| After 10:00 | Ayes | If no recorded `ato` run succeeded on Sunday: fix the cause under the one exception (Section 2) and rerun on the next numbered tag |
| Mon 14 | All | Explain-the-code drills (Defense Kit v3, Section 4), with `seasonality.py`, `deploy.py` and `clv.py` added |
| By 21:00 | Ecie | Deck draft 2 with the Stage 2 results and the `ato` totals copied by hand from the recorded run. Every figure traced to a line in a report |
| 21:00 | All | Check-in |

### Tuesday 15 December: viewer merged, rehearsal 1, frontend lock

| Time | Who | Item |
|---|---|---|
| 12:00 | Ecie | Final deck: every figure traced to a line in a report |
| 14:00 | All | Dress rehearsal 1, the whole run of show, timed. Any demo-script line whose command is missing is removed |
| 18:00 | Ecie | The demo viewer merged, or recorded as dropped (and the fresh-run Stage 2 page, if reviewed). After this only fixes from its review |
| 21:00 | All | Check-in |
| 22:00 | Andre | **Frontend lock.** A fresh clone of `main` passes the checks; tag `defense-50`; N8. If the viewer was dropped, `defense-50` goes on the `backend-lock` commit |

### Wednesday 16 December: final setup, rehearsal 2, hard stop

| Time | Who | Item |
|---|---|---|
| Morning | Ayes | Only if the seller pages (UI-10 to UI-12) merged: write the Seller results extract of the recorded `ato` run into Ayes's demo folder, in the custodian terminal (Defense Kit v3, Section 3, "Part 7 on a custodian laptop"; SD-117) |
| Morning | Each | The laptop on `defense-50`; the demo folders ready |
| 14:00 | All | Dress rehearsal 2, network off, every command timed |
| By 18:00 | Each | On `defense-50`: build the synthetic export in the viewer, run CDNOW Stage 1 and the gate in `~/clv-demo-data`, rehearse the Seller upload of `ato` once (only if the seller pages merged), then delete that demo run and its key so the folder is fresh for Thursday |
| 18:00 | All | **Hard stop.** Reports on the USB drive; every laptop charged; offline demo checked |
| Evening | All | No changes |

### Thursday 17 December: defense

| Time | Who | Item |
|---|---|---|
| Before the panel | Each | Network off on every laptop; notifications off |
| After the panel | All | Panel comments written down the same day for the conflict register |

## 4. Checkpoints at the 21:00 meeting

| When | On track if | If not |
|---|---|---|
| Mon 7 Dec | SC-1, the Stage 2 decisions and the DEMO-UI decisions are initialled | A decision still open on Tue 8 Dec, 12:00 is settled in a call (N5). The demo viewer is dropped if its decisions are not initialled by then |
| Tue 8 Dec | S2.2 is on `main`; S2.3a, S2.3b, S2.4a and the viewer each have an open pull request; `s1.9` is tagged and the C1 dry run is done | Ecie stops the viewer and reviews Stage 2 instead. Andre and Ayes pair on whichever Stage 2 part is last |
| Sat 12 Dec | The decisions of the run plan are initialled, the adviser is emailed, and each laptop has passed the guard drill | A decision still open is settled in a call (N5) before Sunday 10:00. The lock does not move |
| Sun 13 Dec, 10:00 | Every backend pull request is merged; the fresh-clone checks and the second-laptop tests pass on the same commit | The lock does not move. A part not on `main` is cut, or merges under the one exception with the next numbered tag as SC-1 (third amendment) sets, and the deck shows what exists (Section 5) |
| Sun 13 Dec, 21:00 | Every run and report is on Ayes's laptop; both check runs equal Ayes's counts; G1 and G2-D are signed | A failure not fixed is documented as pending and fixed on Monday after 10:00. G2-D moves to Monday after 10:00 only if Stage 2 is slow. A check run that differs is a bug: stop and reproduce it on synthetic data |
| Mon 14 Dec | The documentation is submitted at 10:00; the evidence fill pull requests are open; deck draft 2 is done | Recorded runs win over the viewer review. Ayes reruns a failed `ato` run before anything else |
| Tue 15 Dec | The viewer is merged or dropped by 18:00, and `defense-50` is tagged at 22:00 | Drop the viewer; the demo script needs no viewer. Part 7 then shows the hand-copied totals only (Section 5, item 2) |
| Wed 16 Dec | Rehearsal 2 runs in the time the panel gives; the hard stop is kept at 18:00 | Cut slides, not the demo fallback |

## 5. What is cut first

In this order, and only as far as the checkpoints require:

1. The build button of the demo viewer (show a demo run built beforehand).
2. The demo viewer itself (the demo script and its fallback stay). Part 7 loses the Seller results and Seller upload pages (SD-117, SD-118) and shows the hand-copied totals only, and the raw `ato` export is not handed over to the other two laptops (SD-119). If only the seller pages (UI-10 to UI-12) miss the frontend lock, part 7 loses the same and the rest of the viewer stays.
3. The Pakistan row of the validation table (S1.8b is on `main`, but its runs are a Should).
4. C2, the `ato` Stage 2 run (show `ato` Stage 1 totals, the customers by hash prefix (SD-117) and the raw export uploaded and hashed live in the viewer (SD-118), and make no claim about Philippine sellers from Stage 2). If no recorded `ato` Stage 1 run succeeds by Monday 14 December (Sunday's run and the Monday rerun), part 7 drops the recorded `ato` figures but keeps the live upload, which shows the method only, unless the recorded run failed because of the export itself (an unmapped status, a date format), in which case the live upload of the same files fails the same way and is dropped too; the dry-run and live-upload figures never go in the deck (SD-116, SD-118).
5. S2.4b reporting-origin accuracy (show selection-origin accuracy and the freeze record, and say that the sealed holdout opens after the defense).

S2.5 (seasonality gap) and S2.6 (deployment refit and CLV) are in for the defense and merged before the backend lock (decision E of the run plan, recorded in pull request 59; the CHECKLIST headings follow in that pull request). The cut rules for Sunday's runs (a late S2.5 or S2.6, a failed gate, `joenel`) are in the run plan of 12 December. The extra days go to review time, recorded runs and rehearsal, not to new scope.

## 6. After the defense

| By | What | Driver |
|---|---|---|
| The day after the defense | Every panel comment logged in the conflict register | All |
| After the defense | Supervised: each member deletes the raw seller exports, their demo data folder and its key, `~/clv-rehearsal-data`, `~/clv-rehearsal-secrets`, `~/clv-local-run`, `~/clv-local-run-secrets`, every `set_aside/` folder of a seller, and the Seller results extract; the USB copy is wiped; each records the date in the Stage 1 CHECKLIST, as SD-119, SD-124 and the demo HANDOVER (Section 3) say (SD-117 to SD-119, SD-124; Real Data Protocol Section 6) | Each |
| Sat 19 Dec | Panel feedback sorted; a new date for gate G2, since 20 Dec is three days after the defense | All |
| G2 (date set on 19 Dec) | S2.7 (S2.5 and S2.6 are in before the defense, Section 5) | Andre |
| Sun 3 Jan 2027 | Manuscript fixes, including the Pakistan row of Table 3.7 and C-01 | All |
| Sun 24 Jan 2027 | Gate G3, Stage 3 | Ayes drives, Andre reviews |
| Sun 14 Mar 2027 | Gate G4, Stage 4 | Ecie drives, Ayes reviews |
