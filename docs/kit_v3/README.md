# Kit version 3: defense on Thursday 17 December 2026

The defense moves from Tuesday 8 December to Thursday 17 December 2026 (SC-1, amended on 9, 11 and 12 December 2026). This folder holds the documents that change because of it. The kit is the plan as of 13 December 2026: the defense of 17 December has passed, and the dates, rows and drills below are kept as planned, not as they ran. Every other kit document stays as it is. The Markdown files here are the source; the `pdf/` and `docx/` copies are generated from them.

## Start here, in this order

1. `SC-1_Defense_Dates_Decision.md`: the new dates as one decision. **Decided on 7 December 2026 by all three members** (pull request 38) and amended by all three on 9, 11 and 12 December 2026 (pull requests 46, 49 and 57). The third amendment of 12 December is the current one: backend lock Sunday 13 December, 12:00; frontend lock Tuesday 15 December, 22:00; hard stop Wednesday 16 December, 18:00; defense Thursday 17 December.
2. The run plan of 12 December ("Custodian runs and PR schedule to the 17 December demo", link in the group chat): your own list of tasks, due times and the 21:00 check-ins from Sunday 13 December. The Group 3 Tracker of 7 December (a copy is `docs/v2_improved/Group 3 Tracker.html`) keeps its old dates and is a snapshot.
3. `06v3_Timeline_to_Dec16_Defense.md`: the rulebook behind the tracker. It covers the locks, what may merge after each one, the day-by-day plan, the checkpoints and the cut order.
4. `23v3_Defense_Kit_Dec16.md`: the run sheet, the demo script, the drills and the questions, for Monday 14 December onwards.
5. `docs/stages/stage1/DECISIONS.md`, Section 18 (pull request 37): SD-116 to SD-119, what the panel may see of `ato` in part 7, and the three custodian laptops. Section 22 (pull request 59) holds SD-124, the runs of seller data on all three laptops and the USB hand-over.

## What this kit replaces

| Document | Line or section | Replaced by |
|---|---|---|
| 01 Master Specification | Section 3, "Code freeze. Friday 4 December, 18:00 ... Sunday 6 December, 18:00 is the hard stop" | SC-1 as amended on 12 December: backend lock Sun 13 Dec 12:00, frontend lock Tue 15 Dec 22:00, hard stop Wed 16 Dec 18:00 |
| 01 Master Specification | Section 3, "Done by" dates; the gate table dates of G1 (30 Nov), G2-D (4 Dec) and G2 (20 Dec) | Timeline v3: G1 (14:00) and G2-D (19:00) on Sun 13 Dec; `defense-50` on Tue 15 Dec, 22:00; the new date of G2 set on Sat 19 Dec. The scope and priorities of Section 3 do not change |
| 03, 04, 05 Member plans | Dates | The run plan of 12 December and Timeline v3, Section 3 |
| 06 Timeline to the Dec 8 defense | The whole document | `06v3_Timeline_to_Dec16_Defense.md` |
| 21 Notifications | N8 times "4 Dec 14:00 (warning), 18:00 (freeze); 6 Dec 18:00 (hard stop)" and its message | The N8 messages below |
| 23 Defense Kit Dec 8 | The whole document | `23v3_Defense_Kit_Dec16.md` |
| Recovery Schedule (Plan A and Plan B) and the Tracker of 2 December | The whole documents | The run plan of 12 December and Timeline v3 |
| `docs/stages/demo/` (pull request 33) | Deadline of FX-1 | The frontend lock, Tue 15 Dec 22:00 |
| 22 Real Data Protocol | For the defense only: one custodian laptop (Sections 1 and 2), and deleting the raw export after the run (Section 4, step 5) | SD-119 (`docs/stages/stage1/DECISIONS.md` Section 18, pull request 37): three custodian laptops, the raw export moved by hand on an encrypted USB drive and kept until the defense, then deleted from all three. SD-124 (`docs/stages/stage1/DECISIONS.md` Section 22, pull request 59) lets all three run Stage 1 and Stage 2 on the seller data, with one recorded source for each dataset, and adds the hand-over date. Everything else in the Protocol stands |

Unchanged: 00 Engineering Rules, 02 Who Does What, 07 to 20 (specifications, walkthroughs, checklists, workflow, handover), 22 Real Data Protocol (except the line above), 24 to 27 (templates, dependencies and Git flow).

## How the group uses the tracker

Since 12 December the live list is the run plan; the tracker copy is the snapshot of 7 December. The rules below hold for whichever list the group works from.

**One source per question.** The tracker says what is due and who owns it. Timeline v3 says what is allowed. The stage DECISIONS files say what was decided. If the tracker and a document disagree, the document wins, and Ayes fixes the tracker the same day.

**Every morning.** Open the tracker, press your name under "Show", and work your list from the top. The list is sorted by due time. An item marked Late goes into the chat at once; do not save it for 21:00.

**Tick only on evidence.** An item is ticked when its result exists: the merge commit on `main`, the signed table, the report on the USB drive. "The pull request is open" ticks only the item that says "Open the pull request". A tick is shared with the whole group, so untick anything ticked by mistake.

**Every evening at 21:00 (15 minutes).** Walk the checkpoint row of the day in Timeline v3, Section 4. If the row holds, say so and stop. If it does not, apply its "If not" column there and then, and cut in the order of Section 5. Nobody negotiates a lock date at the meeting.

**Reviews in lock week.** A first review starts within 4 hours of the request, between 08:00 and 23:00. The reviewer posts "reviewing #N" when starting, so nobody waits blind.

**Changing the plan.** A due time moves only through an N5 message that all three members answer. Ayes then edits the tracker and Timeline v3 in the same hour. A lock never moves; work that misses it is cut.

**The defense date.** The defense is fixed on Thursday 17 December 2026 (SC-1, second amendment of 11 December). The date switch of the 7 December tracker is not used, and every row of Timeline v3 has one date.

## N8 messages for the two locks

Andre sends each message with its tag (SC-1, third amendment).

```text
[Lock] Backend lock at 12:00 today (Sun 13 Dec). After 12:00 only src/clvpipe/demo/, tests/demo/,
the UI-7 lines of pyproject.toml and documents merge. Pipeline fixes need an N5 with three initials
and get the next numbered tag (backend-lock-2). Open pipeline PRs that will not make it: <list>.
```

```text
[Lock] Frontend lock at 22:00 today (Tue 15 Dec). After 22:00 no code merges; defense materials only
until the hard stop (Wed 16 Dec, 18:00). Demo viewer: <merged as #N / dropped>.
```

## Regenerating the PDF and Word copies

From the repository root:

```text
cd docs/kit_v3
for f in README SC-1_Defense_Dates_Decision 06v3_Timeline_to_Dec16_Defense 23v3_Defense_Kit_Dec16; do
  pandoc "$f.md" -o "docx/$f.docx"
  soffice --headless --convert-to pdf --outdir pdf "docx/$f.docx"
done
```
