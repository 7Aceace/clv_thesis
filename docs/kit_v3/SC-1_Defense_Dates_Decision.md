# Decision record: SC-1 New defense date, backend lock and frontend lock

Raised by: Ayes   Date: 2026-12-07   Needed by: every increment still open; Monday 7 December 2026, 21:00

Status: **Decided** on 7 December 2026: the table under "Decision" holds the initials of all three members. The dates were confirmed in the meeting (reported by Ecie, pull request 33). Answers recorded: Ecie yes; Ayes yes (7 December 2026, comment on pull request 33); Andre yes. The dates below replace those of `06_Timeline_to_Dec8_Defense`.

Amendment: on 9 December 2026 Ecie proposed later locks: the backend on Friday 11 December, 22:00, and the frontend on Saturday 12 December, 22:00 (Section "Amendment of 9 December 2026", below). All three members initialled it on 9 December 2026, and it is **Decided**: its dates replace the backend lock, the frontend lock, the signing day of G1 and G2-D, and the N8 times under "Decision".

Second amendment: on 11 December 2026 Ecie proposed, with the defense fixed on Thursday 17 December 2026, the backend lock on Monday 14 December, 22:00, the frontend lock on Tuesday 15 December, 22:00, and the hard stop on Wednesday 16 December (Section "Second amendment of 11 December 2026", below). All three members initialled it on 11 December 2026 (pull request 49), and it is **Decided**: its dates replace those of the amendment of 9 December.

Third amendment: on 12 December 2026 Ecie proposed the backend lock on Sunday 13 December 2026, 12:00, with the recorded runs, G1 and G2-D on the same day, and two named, time-limited ways for S2.5 and S2.6 to merge after that lock (Section "Third amendment of 12 December 2026", below). All three members initialled it on 12 December 2026 (pull request 57), and it is **Decided**: its dates replace those of the second amendment.

Fourth amendment: on 23 December 2026 Ayes proposed, with a redefense planned for Friday 8 January 2027, one lock on Wednesday 6 January 2027, 12:00, and the paths that may change and merge again until then (Section "Fourth amendment of 23 December 2026", below). All three members initialled it on 23 December. It changes nothing until it is on `main`.

## Question

Which dates replace the 8 December plan, now that the defense moves to Wednesday 16 or Thursday 17 December 2026?

## Context

The kit fixes the code freeze on Friday 4 December, 18:00, the hard stop on Sunday 6 December, 18:00, and the defense on Tuesday 8 December (Master Specification Section 3; Timeline 06, Section 1; Defense Kit Section 6, rule 1). The defense now moves to the week of 14 December; the day is to be confirmed. On Monday 7 December, 15 of the 20 required parts are on `main`; S2.2 waits in pull request 34, and S2.3a, S2.3b, S2.4a and S2.4b are not started. The group prefers to lock the backend on Wednesday 9 December and the frontend on Friday 11 December.

## Options

| Option | What it means in code | For | Against |
|---|---|---|---|
| a. One freeze on Wednesday 9 December | All code, the demo viewer included, stops on Wed 9, 18:00 | One rule; the most rehearsal time | The demo viewer cannot follow Stage 2 and is likely dropped |
| **b. Backend lock Wed 9, frontend lock Fri 11 (the group's preference)** | Pipeline code stops on Wed 9, 18:00; only `src/clvpipe/demo/`, `tests/demo/` and the UI-7 lines of `pyproject.toml` may merge until Fri 11, 18:00; materials only until the hard stop | The recorded runs and both gates sit on a fixed backend while the viewer finishes; the viewer cannot change a result | Two locks to remember; Thursday holds the recorded runs, both gates, C2 and the viewer review |
| c. One freeze on Friday 11 December | All code stops on Fri 11, 18:00 | Two more days for Stage 2 | The recorded runs, G1 and G2-D move to the weekend, and a late Stage 2 change voids the gate pass two days before the rehearsal |

## Manuscript basis

Silent. The scope stays Stages 1 and 2 (Master Specification Section 3); no manuscript text changes.

## Decision

Option b, decided 2026-12-07 by Ayes, Andre, Ecie. The plan works to Wednesday 16 December; a defense on Thursday 17 December moves only rehearsal 2 with the hard stop, the no-change day and the final deck by one day. The locks do not move with the defense day.

| Date or rule | Value |
|---|---|
| Backend lock | Wednesday 9 December 2026, 18:00, tag `backend-lock` |
| Frontend lock | Friday 11 December 2026, 18:00, tag `defense-50` |
| Hard stop | Monday 14 December, 18:00 (defense on 16) or Tuesday 15 December, 18:00 (defense on 17) |
| No-change day | The day before the defense |
| N8 warnings | Wednesday 9 and Friday 11 December, 14:00 (Ayes) |

What may merge in each period:

| Period | May merge | May not merge |
|---|---|---|
| Until Wed 9 Dec, 18:00 | Everything in the increment loop (`19_Workflow_Increment_Loop`), as before | |
| Backend lock to frontend lock | `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml`, and documents | Any change under `src/clvpipe/core`, `stage1` to `stage4`, `config/`, both schema files, `environment.yml`, `conda-lock.yml` or an existing test |
| Frontend lock to hard stop | Defense materials only: deck, notes, report copies, documents | Any code, test or config |
| After the hard stop | Nothing | Everything |

**The one exception.** A test that fails, or a bug that a recorded run exposes, may still be fixed after a lock when all three members initial an N5 message naming the fix. The fix gets its own branch and review. After it merges, the recorded runs that the fix touches are repeated and the tag moves to the new commit. Nothing else reopens a lock, and a lock date never moves to fit unfinished work: unfinished work is cut.

**Why the recorded runs wait for the backend lock.** The gate pass stores a fingerprint of the code (`stage2.gate.require_gate`), and pull request 34 adds the research runner to it. A gate run recorded before S2.2 merges is refused afterwards, and so is one recorded before any later Stage 2 change. Dry runs before the lock find failures early; the runs that the deck and the G1 pack cite are made on `backend-lock`, and G1 and G2-D are signed on it on Thursday 10 December.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request | 7 Dec 2026 | none |
| Andre | Andre | 7 Dec 2026 | none |
| Ecie | Ecie | 7 Dec 2026 | none |

## Consequences

- Kit: the dates above replace those of documents 01 (Section 3, the freeze line and the gate dates of G1 and G2-D), 06, 21 (N8 times) and 23 (Section 6, rule 1). A timeline and a defense kit for the new dates (`06v3_Timeline_to_Dec16_Defense`, `23v3_Defense_Kit_Dec16` and the `README` of this folder) are in pull request 40. The folder `docs/kit_v3/` stays: it holds kit version 3 beside the copies in `docs/CLV_Kit_Documents_PDF_and_Word/`.
- Records: FX-1 and UI-1 to UI-9 (`docs/stages/demo/`, pull request 33) take the frontend lock as their deadline. SD-116 is amended on `docs/c1-ato-at-defense` so that it agrees with FX-1.
- Gates: G1 and G2-D are signed on Thursday 10 December on `backend-lock`. G2 keeps no date for now. The Master Specification sets it on Sunday 20 December, three or four days after the defense, and S2.5 to S2.7 take in the panel's comments first, so on Saturday 19 December the group sorts those comments and sets the new date of G2.
- Adviser: Ayes emailed the new dates and the unchanged scope (N12 channel) on Monday 7 December 2026.
- Manuscript: none.

## Amendment of 9 December 2026: later backend and frontend locks

Raised by: Ecie   Date: 2026-12-09   Needed by: Friday 11 December 2026, 22:00, the amended backend lock

Status: **Decided** on 9 December 2026: the table below holds the initials of all three members. The dates under "As amended" replace those of the Decision of 7 December; everything else in SC-1 holds.

### Question

Should the backend lock move to Friday 11 December 2026, 22:00, and the frontend lock, which closes the demo viewer, to Saturday 12 December 2026, 22:00?

### Why

The team needs more time to finish the work that is still open before the locks.

That is the case SC-1 rules out: "a lock date never moves to fit unfinished work: unfinished work is cut." This amendment sets that rule aside for these two dates only. Only a decision of all three members can do so, as it set the locks, so the amendment needs the same three initials. The rule holds again for the amended dates.

### What changes

| Date or rule | SC-1, 7 December | As amended |
|---|---|---|
| Backend lock | Wednesday 9 December, 18:00, tag `backend-lock` | Friday 11 December 2026, 22:00, tag `backend-lock` |
| Frontend lock | Friday 11 December, 18:00, tag `defense-50` | Saturday 12 December 2026, 22:00, tag `defense-50` |
| G1 and G2-D signed on `backend-lock` | Thursday 10 December | Saturday 12 December |
| N8 warnings (Ayes) | Wednesday 9 and Friday 11 December, 14:00 | Friday 11 and Saturday 12 December, 18:00 |
| Hard stop | Monday 14 December, 18:00 (defense on 16) or Tuesday 15 December, 18:00 (defense on 17) | Unchanged |
| No-change day | The day before the defense | Unchanged |

What may merge in each period, as amended:

| Period | May merge | May not merge |
|---|---|---|
| Until Fri 11 Dec, 22:00 | Everything in the increment loop (`19_Workflow_Increment_Loop`), as before | |
| Backend lock to frontend lock (Fri 11 Dec, 22:00 to Sat 12 Dec, 22:00) | `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml`, and documents | Any change under `src/clvpipe/core`, `stage1` to `stage4`, `config/`, both schema files, `environment.yml`, `conda-lock.yml` or an existing test |
| Frontend lock to hard stop | Defense materials only: deck, notes, report copies, documents | Any code, test or config |
| After the hard stop | Nothing | Everything |

The one exception of SC-1 and its rule on the recorded runs are unchanged: the runs that the deck and the G1 pack cite are made on `backend-lock`, now after Friday 11 December, 22:00.

### Consequences

- The window between the locks shrinks from two days to one: the demo viewer has until Saturday 12 December, 22:00.
- The recorded runs, G1 and G2-D move from Thursday 10 to Saturday 12 December, two days before the hard stop on Monday 14 December.
- Records that name a lock date name the amended dates: `docs/stages/stage2/DECISIONS.md` here, and FX-1 and the demo records on their own branches (pull requests 33 and 36).
- Manuscript: none.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request (pull request 46, comment of 9 December 2026) | 9 Dec 2026 | none |
| Andre | Andre, filled in by Ecie at Andre's request (group chat, 9 December 2026) | 9 Dec 2026 | none |
| Ecie | Ecie | 9 Dec 2026 | none |

## Second amendment of 11 December 2026: locks on Monday 14 and Tuesday 15 December

Raised by: Ecie   Date: 2026-12-11   Needed by: Friday 11 December 2026, 22:00, the backend lock of the first amendment

Status: **Decided** on 11 December 2026: the table below holds the initials of all three members. The dates under "As amended on 11 December" replace those of the amendment of 9 December; everything else in SC-1 holds.

### Question

The defense is on Thursday 17 December 2026. Should the backend lock move to Monday 14 December 2026, 22:00, the frontend lock to Tuesday 15 December 2026, 22:00, and the hard stop to Wednesday 16 December 2026?

### Why

The defense day is now fixed: Thursday 17 December 2026. The hard stop moves to Wednesday 16 December, and the locks move with it.

SC-1 says that "a lock date never moves to fit unfinished work: unfinished work is cut." As with the amendment of 9 December, this amendment sets that rule aside for these dates only, and so it needs the initials of all three members. The rule holds again for the dates below.

### What changes

| Date or rule | Amendment of 9 December | As amended on 11 December |
|---|---|---|
| Defense | Wednesday 16 or Thursday 17 December | Thursday 17 December 2026 |
| Backend lock | Friday 11 December, 22:00, tag `backend-lock` | Monday 14 December 2026, 22:00, tag `backend-lock` |
| Frontend lock | Saturday 12 December, 22:00, tag `defense-50` | Tuesday 15 December 2026, 22:00, tag `defense-50` |
| Recorded runs, G1 and G2-D, signed on `backend-lock` | Saturday 12 December | Tuesday 15 December 2026 |
| N8 warnings (Ayes) | Friday 11 and Saturday 12 December, 18:00 | Monday 14 and Tuesday 15 December, 18:00 |
| Hard stop | Monday 14 December, 18:00 (defense on 16) or Tuesday 15 December, 18:00 (defense on 17) | Wednesday 16 December 2026, 18:00 |
| No-change day | The day before the defense | Wednesday 16 December 2026, from the hard stop at 18:00 until the defense |

What may merge in each period, as amended:

| Period | May merge | May not merge |
|---|---|---|
| Until Mon 14 Dec, 22:00 | Everything in the increment loop (`19_Workflow_Increment_Loop`), as before | |
| Backend lock to frontend lock (Mon 14 Dec, 22:00 to Tue 15 Dec, 22:00) | `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml`, and documents | Any change under `src/clvpipe/core`, `stage1` to `stage4`, `config/`, both schema files, `environment.yml`, `conda-lock.yml` or an existing test |
| Frontend lock to hard stop (Tue 15 Dec, 22:00 to Wed 16 Dec, 18:00) | Defense materials only: deck, notes, report copies, documents | Any code, test or config |
| After the hard stop | Nothing | Everything |

The one exception of SC-1 and its rule on the recorded runs are unchanged: the runs that the deck and the G1 pack cite are made on `backend-lock`, now after Monday 14 December, 22:00.

### Consequences

- The window between the locks stays one day: the demo viewer has until Tuesday 15 December, 22:00.
- The recorded runs, G1 and G2-D move from Saturday 12 to Tuesday 15 December, the day before the hard stop. A run that fails on Tuesday leaves less than a day for the one exception and a rerun.
- The defense materials have from Tuesday 15 December, 22:00, to Wednesday 16 December, 18:00.
- Under the amendment of 9 December, the no-change day was a whole day. Here it is the evening of Wednesday 16 December, after the hard stop.
- Records that name a lock date name these dates: `docs/stages/stage2/DECISIONS.md`, the Stage 2 handover and notes here, and the G1 pack and the demo records on their own branches (pull requests 33, 35, 36 and 37).
- Manuscript: none.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request (pull request 49, comment of 11 December 2026) | 11 Dec 2026 | none |
| Andre | Andre, filled in by Ecie at Andre's request (group chat, 11 December 2026) | 11 Dec 2026 | none |
| Ecie | Ecie | 11 Dec 2026 | none |

## Third amendment of 12 December 2026: backend lock on Sunday 13 December, 12:00

Raised by: Ecie   Date: 2026-12-12   Needed by: Saturday 12 December 2026, 21:00, the check-in before the lock it sets

Status: **Decided** on 12 December 2026: the table below holds the initials of all three members. The dates under "As amended on 12 December" replace those of the second amendment of 11 December; everything else in SC-1 holds. All times are Philippine time.

### Question

Should the backend lock move from Monday 14 December, 22:00, to Sunday 13 December 2026, 12:00, with the recorded runs, G1 and G2-D on Sunday 13 December? And should S2.5 (pull request 50) and S2.6 (pull request 52) each have one named, time-limited way to merge after that lock?

### Why

The 50 percent documentation is due on Monday 14 December 2026, 10:00, and it quotes recorded runs only. Every report must therefore be on Ayes's laptop by Sunday 13 December, 21:00. Under the second amendment the recorded runs are on Tuesday 15 December, after that deadline.

The recorded runs can be the cited runs only if the backend is fixed before they start:

- The gate pass stores a hash of every Python and SQL file of `core` and `stage1`, of the gate's four Stage 2 files and of the CDNOW configuration (`stage2.gate.relevant_files`). A backend merge that touches one of them after the gate run voids the pass, and every Stage 2 fit after it is refused (`stage2.gate.require_gate`).
- The freeze row records its commit. `stage2 report` (`stage2.reporting`) and `stage2 seasonality` (`stage2.seasonality`, pull request 50) refuse any other commit. A backend merge after a freeze means freezing again in a new folder, because Stage 1 cannot rerun a frozen dataset in its folder (SD-8).

So the lock moves to Sunday noon, and Monday after 10:00 becomes a buffer for the one exception and its reruns.

This move is earlier, not later, so it does not fit unfinished work to a date. SC-1 still lets only a decision of all three members move a lock, and so this amendment needs the same three initials.

Two parts of the amendment change SC-1 rules. They are stated here so that nobody reads them as a lock that moves:

1. **Late S2.5 or S2.6.** SC-1 says that "a lock date never moves to fit unfinished work: unfinished work is cut." This amendment sets that rule aside for pull requests 50 and 52 only, under the conditions and times below. Both are Musts for the defense under decision E, and neither can be added after the freezes without freezing again. The rule holds for everything else.
2. **Tags are added, not moved.** SC-1 says that after a fix under the one exception "the tag moves to the new commit". A moved tag leaves other clones on the old commit until they fetch with force, and it hides which commit a run used. Under this amendment `backend-lock` stays where it is made, and each later merge under N5 gets the next numbered tag: `backend-lock-2`, then `backend-lock-3`. The rest of the one exception is unchanged.

### What changes

| Date or rule | Second amendment of 11 December | As amended on 12 December |
|---|---|---|
| Backend pull requests merged | Monday 14 December, before 22:00 | Sunday 13 December 2026, 10:00, in the merge order of the run plan of 12 December |
| Checks on the lock candidate | Not set | Sunday 13 December, 10:15 to 12:00: a fresh clone of `main` passes `ruff format --check .`, `ruff check .`, `lint-imports` and `pytest -q -m "not local_data"` (Andre), and the same `pytest` line passes on a second laptop on the same commit (Ecie) |
| Backend lock | Monday 14 December, 22:00, tag `backend-lock` | Sunday 13 December 2026, 12:00, tag `backend-lock` (Andre) |
| Recorded runs | Tuesday 15 December | Sunday 13 December 2026, from 12:15; every run and report on Ayes's laptop by 21:00 |
| G1 signed on `backend-lock` | Tuesday 15 December | Sunday 13 December 2026, 14:00 (Ecie leads) |
| G2-D signed on `backend-lock` | Tuesday 15 December | Sunday 13 December 2026, 19:00 (Andre leads) |
| N8 notices | Monday 14 and Tuesday 15 December, 18:00 (Ayes) | Sunday 13 December, 12:00, with the `backend-lock` tag, and Tuesday 15 December, 22:00, with the `defense-50` tag (Andre, who makes both tags) |
| A failed recorded run | Not set | Fixed under the one exception the same day if it can be. A failure not fixed by Sunday 13 December, 21:00, goes into the documentation as pending, with its error, and is fixed on Monday 14 December after 10:00 |
| Frontend lock | Tuesday 15 December 2026, 22:00, tag `defense-50` | Unchanged |
| Hard stop | Wednesday 16 December 2026, 18:00 | Unchanged |
| No-change day | Wednesday 16 December, from the hard stop until the defense | Unchanged |

What may merge in each period, as amended:

| Period | May merge | May not merge |
|---|---|---|
| Until Sun 13 Dec, 12:00 | Everything in the increment loop (`19_Workflow_Increment_Loop`), as before. Backend pull requests merge by 10:00, so that the checks run on the commit that is tagged | |
| Backend lock to frontend lock (Sun 13 Dec, 12:00 to Tue 15 Dec, 22:00) | `src/clvpipe/demo/`, `tests/demo/`, the UI-7 lines of `pyproject.toml`, and documents; pull requests 50 and 52 only as set out under "Late S2.5 or S2.6" | Any other change under `src/clvpipe/core`, `stage1` to `stage4`, `config/`, both schema files, `environment.yml`, `conda-lock.yml` or an existing test |
| Frontend lock to hard stop (Tue 15 Dec, 22:00 to Wed 16 Dec, 18:00) | Defense materials only: deck, notes, report copies, documents | Any code, test or config |
| After the hard stop | Nothing | Everything |

### Late S2.5 or S2.6

Each needs an N5 message that all three members initial, naming the pull request, and its own review as before. Each applies only while the pull request changes no file that the gate pass hashes: no file under `src/clvpipe/core` (the schema files included) or `src/clvpipe/stage1`, none of `stage2/__init__.py`, `fit.py`, `gate.py` or `likelihoods.py`, and not `config/datasets/cdnow.yaml`. Then the Sunday Stage 1 runs and gate passes stay valid on the new tag. On 12 December 2026 neither pull request 50 nor 52 changes such a file.

| Pull request | Latest merge | Tag | What runs on the new tag |
|---|---|---|---|
| 50, S2.5 seasonality gap | Sunday 13 December 2026, 14:00, before any freeze on a real dataset | Next numbered tag | Every Stage 2 step of every dataset: `fit`, `validate`, `freeze`, `report`, `seasonality`, `deploy`. Stage 1 and the gate stay on `backend-lock` |
| 52, S2.6 deployment refit and CLV | Sunday 13 December 2026, 16:00 | Next numbered tag | `stage2 deploy` only. `freeze`, `report` and `seasonality` stay on the commit of the freeze; `deploy` checks the gate pass and the freeze row, not the commit |
| 52, if it misses Sunday 16:00 | Monday 14 December 2026, 22:00, the backend lock of the second amendment | Next numbered tag | `stage2 deploy` on every frozen dataset, from Monday 10:00. The documentation shows S2.6 through T2.24 to T2.26 |

A pull request not merged by its latest time is cut for the defense, and the deck shows what its tests show.

### Consequences

- The backend pull requests open on 12 December 2026 (54, 50, 55, 53, 51 and 52) and the `joenel` configuration, which changes `config/`, merge by Sunday 13 December, 10:00. They merge one at a time, each rebased on `main` and green in CI. One not merged by then is cut, apart from pull requests 50 and 52 under "Late S2.5 or S2.6".
- Any other backend branch, such as a change to `core/cli.py` or `core/errors.py`, merges by Sunday 10:00 or waits until after the defense: after the gate run it voids the gate pass.
- The recorded runs, G1 and G2-D move from Tuesday 15 to Sunday 13 December. Each run checkout stays on its tag until its last Stage 2 step is done, so a document or viewer merge after the lock does not reach the runs.
- Monday 14 December after 10:00 holds any fix under the one exception and the runs it repeats. Tuesday 15 December no longer holds the recorded runs.
- The window between the locks grows from one day to two and a half days. The documents of the run plan merge in it: pull requests 35, 40, 33 and 37, the custodian laptops SD of decision B, and the G1 and G2-D evidence pull requests. None of them blocks a run.
- S2.5 and S2.6 are Musts for the defense under decision E, which the group initials on its own. The Stage 2 `CHECKLIST.md` headings change in the pull request that records decision E, not here.
- Records that name a lock date name these dates: `docs/stages/stage2/DECISIONS.md`, the Stage 2 handover and notes here, and the G1 pack, the kit timeline and the demo records on their own branches (pull requests 35, 40, 33, 36 and 37).
- Manuscript: none.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request (pull request 57, comment of 12 December 2026) | 12 Dec 2026 | none |
| Andre | Andre, filled in by Ecie at Andre's request (group chat, 12 December 2026) | 12 Dec 2026 | none |
| Ecie | Ecie | 12 Dec 2026 | none |

## Fourth amendment of 23 December 2026: redefense lock on Wednesday 6 January 2027, 12:00

Raised by: Ayes   Date: 2026-12-23   Needed by: Wednesday 23 December 2026 (D1 of the redefense plan)

Status: **Decided** on 23 December 2026: the table below holds the initials of all three members. Until this section is on `main`, the third amendment of 12 December stands, and nothing merges. All times are Philippine time.

### Question

A redefense is planned for Friday 8 January 2027. When does merging reopen after the hard stop of Wednesday 16 December, what may change until the redefense, and when is it locked?

### Why

The defense took place on Thursday 17 December, and a redefense is planned. The redefense plan of 22 December 2026, changed on 23 December (`docs/redefense/PLAN.md`, proposed and not on `main`), adds a read-only package `src/clvpipe/trace/` and viewer pages that show what each step removes or changes. The viewer itself is not on `main`: pull requests 36 and 67 are open. SC-1 says that nothing merges after the hard stop, so without this amendment none of that work can merge.

The amendment opens the paths that this work needs and no other. No open path is among the files that the gate pass hashes (`stage2.gate.relevant_files`), so a gate pass made on `backend-lock-4` or a later numbered backend tag stays valid, and the runs to be recorded on 26 and 27 December stay citable. The gate also hashes the library versions, so a pass is void when they change. `backend-lock-4` is the merge of pull request 71 (`c27d35c`), which holds `arviz` below 1.4.

SC-1 says that "a lock date never moves to fit unfinished work: unfinished work is cut." The dates below belong to a new defense day. The rule holds for them.

### When merging reopens

Merging reopens when the pull request that carries this section, with three sets of initials, is squash-merged into `main`. That pull request is the one merge that this amendment allows ahead of itself. It changes documents only.

It merges before every other open pull request, the document pull requests included, except pull request 71 (CI-1, the `arviz` pins). That one repaired a failing test and merged first, on 23 December 2026, under the one exception that SC-1 already holds. After this amendment:

1. Pull request 36 (the viewer) merges, once the FX-1 deadline ("New deadline after the passed lock (D1)", `docs/stages/demo/FREEZE_EXCEPTION.md`, on that branch) holds three sets of initials, and its review passes. It changes `pyproject.toml` as well as the viewer's paths, so the FX-1 initials alone do not let it merge.
2. Pull request 67 (the Stage 2 results page) merges after 36, retargeted to `main`, with its own review and initials.
3. Document pull requests (62 and 63) do not wait for 36 or 67.
4. Pull requests 33 and 41 are closed unmerged. Pull request 68 changes `stage2` and stays a draft.

Pull requests 36 and 67 follow the FX-1 deadline: they may merge until the lock of 6 January. The "Last feature" date below does not apply to them.

Pull request 40 (documents only) was merged on 23 December 2026, 10:56, after the hard stop and before this amendment. It departs from SC-1. The initials below accept that merge; Andre and Ecie each accepted it by name in the group chat on 23 December.

Pull request 59 (documents only) was merged on 23 December 2026, 12:52, also before this amendment. It is a second departure from SC-1. The initials below accept that merge too; Ayes merged it, and Andre and Ecie each accepted it by name in pull request 69 on 23 December.

### What changes

| Date or rule | SC-1 as amended on 12 December | As amended on 23 December |
|---|---|---|
| Defense | Thursday 17 December 2026 | Redefense, Friday 8 January 2027 |
| Last change to a formula, rule or model, which needs the one exception (below) | Not set | Tuesday 29 December 2026 |
| Last feature | Not set | Monday 4 January 2027, 18:00 |
| Lock | Backend Sunday 13 December, 12:00, tag `backend-lock`; frontend Tuesday 15 December, 22:00, tag `defense-50` | One lock for both: Wednesday 6 January 2027, 12:00, tag `redefense-lock` (Andre) |
| N8 notice | With each tag (Andre) | With the `redefense-lock` tag (Andre) |
| Hard stop | Wednesday 16 December, 18:00 | Thursday 7 January 2027, 18:00 |
| No-change day | Wednesday 16 December, from the hard stop | Code: from the lock. Everything: from the hard stop until the redefense |

What may merge in each period:

| Period | May merge | May not merge |
|---|---|---|
| From the merge of this amendment to Mon 4 Jan, 18:00 | The open paths below | Every closed path |
| Mon 4 Jan, 18:00 to the lock (Wed 6 Jan, 12:00) | Fixes of defects in the open paths, one pull request each; documents; pull requests 36 and 67 | Any other new page, command or feature; every closed path |
| Lock to hard stop (Wed 6 Jan, 12:00 to Thu 7 Jan, 18:00) | Defense materials only: deck, notes, report copies, documents | Any code, test or config, except under the one exception |
| After the hard stop | Nothing | Everything |

### Open and closed paths

Open until the lock, and `docs/` until the hard stop:

| Path | Limit |
|---|---|
| `src/clvpipe/trace/`, `tests/trace/` | New. The conditions under "`src/clvpipe/trace/`" below apply |
| `src/clvpipe/demo/`, `tests/demo/` | FX-1 and the demo decisions (`docs/stages/demo/`) apply |
| `docs/` | Open until the hard stop. A document does not replace an initial that a record asks for |
| `src/clvpipe/__main__.py` | Only to register the `trace` commands: the import of their `COMMANDS` table, its entry in the dispatcher call, and the docstring sentence that names them |
| `pyproject.toml` | Only import contracts (`[tool.importlinter]`). A contract or a module of a contract may be added or tightened. None is loosened or removed, and no exception (`ignore_imports`) is added. No dependency or tool setting changes |

**Everything not listed above is closed.** This includes `src/clvpipe/core/`, `src/clvpipe/stage1/` to `stage4/`, `src/clvpipe/__init__.py`, `config/`, `tests/stage1/`, `tests/stage2/`, `tests/synthetic/`, the other files under `tests/`, `environment.yml`, `conda-lock.yml`, `scripts/`, `.github/` and `.githooks/`.

A closed path opens in one way only, **the one exception of SC-1**: an N5 message that all three members initial and that names the change, with its own branch and review, and the recorded runs that it touches repeated. Under this amendment it covers three cases:

- a test that fails, or a bug that a recorded run exposes, as before;
- a defect that a dry run of the redefense plan exposes, from Wednesday 30 December to Tuesday 5 January;
- a change to a formula, rule or model that the panel asked for. It merges by Tuesday 29 December, and its N5 message sets when the gate and the recorded runs are repeated.

The exception applies to a closed path both before and after the new lock. Before the new lock, the merge gets the next numbered backend tag, as the third amendment sets. The second and third cases are Andre's addition of 23 December 2026.

This command is run before the tag. It compares with the latest numbered backend tag: write that tag in place of `backend-lock-4` once a later one exists. It prints nothing while the pipeline is unchanged:

```bash
git diff --stat backend-lock-4 HEAD -- src/clvpipe/__init__.py src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 src/clvpipe/stage3 src/clvpipe/stage4 config environment.yml conda-lock.yml
```

If it prints a file, the tag waits until the gate and every recorded run that the change touches are repeated.

### `src/clvpipe/trace/`

- No `trace` code merges before this amendment (D1), D2 (SD-126) and D3 (SD-127) are initialled. Section 4 of the redefense plan names D1 and D2 only. Its Section 4.1 also names D3, and this record follows Section 4.1.
- The "Data trace" page and every other view of the trace in the viewer merge only after UI-19 is also initialled.
- The pull request that adds the package adds it to the sealed-file contract as a source module, and adds a contract that no pipeline package imports it. It never imports `clvpipe.stage2.holdout`.
- Pull request 36 and the trace core change the same lines of `pyproject.toml`. The one that merges second merges `main` and keeps both sides.

### If something is late

The lock of 6 January holds in every case. It does not move with this amendment, with `trace/` or with the viewer.

| Late | Result |
|---|---|
| This amendment is not on `main` by Monday 28 December, 18:00 | `trace` does not merge, and the trace parts of UI-19 are cut. If the amendment merges later, the rest of the open paths still open |
| This amendment is not on `main` by the lock | Nothing merges. The redefense shows `main` as it stands, which holds no viewer |
| D2 or D3 is not initialled in time for `trace` to merge by Monday 4 January, 18:00 | `trace` does not merge. The viewer and the existing commands carry the redefense |
| UI-19 is not initialled in time | The trace views are cut. `trace` still merges and is shown in the terminal and in Excel |
| A part of `trace` or of the viewer is unfinished at its time above | It is cut, in the order of the redefense plan, Section 8, "If time runs short" |

The redefense runs from a checkout of `redefense-lock`, or of its latest numbered tag. An unmerged branch is not shown.

A fix under the one exception after the lock gets the next numbered tag, `redefense-lock-2`, then `redefense-lock-3`. No tag is moved. Records that name `redefense-lock` then mean the latest of these tags.

### Consequences

- The backend lock and the frontend lock of the third amendment stay in force for every closed path. Their tags, `backend-lock`, `backend-lock-2`, `backend-lock-3`, `backend-lock-4`, any later numbered backend tag and `defense-50`, are not moved.
- Each recorded run stays on its tag until its last Stage 2 step is done, because `stage2 report` and `stage2 seasonality` refuse a commit other than that of the freeze.
- Records that name the lock name these dates: the FX-1 deadline and `docs/stages/demo/DECISIONS.md` (pull request 36) and the redefense plan.
- The redefense plan puts pull requests 36, 40, 59, 63 and 62 ahead of the records D1 to D7 (RD-0) in its merge sequence. Under this amendment its own pull request goes first, and the plan's Section 7 changes to match.
- D4 (keeping the seller exports), D5 (the trace in the viewer), D6 (the demo seed) and D7 (pull request 68) are separate records. This amendment decides none of them.
- Adviser: Ayes tells the adviser the new date and records the day here.
- Manuscript: none.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes | 23 Dec 2026 | none |
| Andre | Andre, filled in by Ayes at Andre's request (Google Meet and group chat, 23 December 2026) | 23 Dec 2026 | none |
| Ecie | Ecie, filled in by Ayes at Ecie's request (Google Meet and group chat, 23 December 2026) | 23 Dec 2026 | none |
