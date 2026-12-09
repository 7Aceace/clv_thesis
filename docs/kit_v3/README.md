# Kit version 3: defense on 16 or 17 December 2026

The defense moves from Tuesday 8 December to Wednesday 16 or Thursday 17 December 2026. This folder holds the documents that change because of it. Every other kit document stays as it is. The Markdown files here are the source; the `pdf/` and `docx/` copies are generated from them.

## Start here, in this order

1. `SC-1_Defense_Dates_Decision.md`: the new dates as one decision. **Decided on 7 December 2026 by all three members** (pull request 38).
2. The Group 3 Tracker (link in the group chat; a copy is `docs/v2_improved/Group 3 Tracker.html`): your own list of items, due times and the 21:00 checkpoints.
3. `06v3_Timeline_to_Dec16_Defense.md`: the rulebook behind the tracker. It covers the locks, what may merge after each one, the day-by-day plan, the checkpoints and the cut order.
4. `23v3_Defense_Kit_Dec16.md`: the run sheet, the demo script, the drills and the questions, for Saturday 12 December onwards.
5. `docs/stages/stage1/DECISIONS.md`, Section 18 (pull request 37): SD-116 to SD-119, what the panel may see of `ato` in part 7, and the three custodian laptops.

## What this kit replaces

| Document | Line or section | Replaced by |
|---|---|---|
| 01 Master Specification | Section 3, "Code freeze. Friday 4 December, 18:00 ... Sunday 6 December, 18:00 is the hard stop" | SC-1: backend lock Wed 9 Dec 18:00, frontend lock Fri 11 Dec 18:00, hard stop Mon 14 or Tue 15 Dec 18:00 |
| 01 Master Specification | Section 3, "Done by" dates; the gate table dates of G1 (30 Nov), G2-D (4 Dec) and G2 (20 Dec) | Timeline v3: G1 and G2-D on Thu 10 Dec; `defense-50` on Fri 11 Dec; the new date of G2 set on Sat 19 Dec. The scope and priorities of Section 3 do not change |
| 03, 04, 05 Member plans | Dates | The tracker and Timeline v3, Section 3 |
| 06 Timeline to the Dec 8 defense | The whole document | `06v3_Timeline_to_Dec16_Defense.md` |
| 21 Notifications | N8 times "4 Dec 14:00 (warning), 18:00 (freeze); 6 Dec 18:00 (hard stop)" and its message | The N8 messages below |
| 23 Defense Kit Dec 8 | The whole document | `23v3_Defense_Kit_Dec16.md` |
| Recovery Schedule (Plan A and Plan B) and the Tracker of 2 December | The whole documents | The Tracker of 7 December and Timeline v3 |
| `docs/stages/demo/` (pull request 33) | Deadline of FX-1 | The frontend lock, Fri 11 Dec 18:00 |
| 22 Real Data Protocol | For the defense only: one custodian laptop (Sections 1 and 2), and deleting the raw export after the run (Section 4, step 5) | SD-119 (`docs/stages/stage1/DECISIONS.md` Section 18, pull request 37): three custodian laptops, the raw export moved by hand on an encrypted USB drive and kept until the defense, then deleted from all three. Everything else in the Protocol stands |

Unchanged: 00 Engineering Rules, 02 Who Does What, 07 to 20 (specifications, walkthroughs, checklists, workflow, handover), 22 Real Data Protocol (except the line above), 24 to 27 (templates, dependencies and Git flow).

## How the group uses the tracker

**One source per question.** The tracker says what is due and who owns it. Timeline v3 says what is allowed. The stage DECISIONS files say what was decided. If the tracker and a document disagree, the document wins, and Ayes fixes the tracker the same day.

**Every morning.** Open the tracker, press your name under "Show", and work your list from the top. The list is sorted by due time. An item marked Late goes into the chat at once; do not save it for 21:00.

**Tick only on evidence.** An item is ticked when its result exists: the merge commit on `main`, the signed table, the report on the USB drive. "The pull request is open" ticks only the item that says "Open the pull request". A tick is shared with the whole group, so untick anything ticked by mistake.

**Every evening at 21:00 (15 minutes).** Walk the checkpoint row of the day in Timeline v3, Section 4. If the row holds, say so and stop. If it does not, apply its "If not" column there and then, and cut in the order of Section 5. Nobody negotiates a lock date at the meeting.

**Reviews in lock week.** A first review starts within 4 hours of the request, between 08:00 and 23:00. The reviewer posts "reviewing #N" when starting, so nobody waits blind.

**Changing the plan.** A due time moves only through an N5 message that all three members answer. Ayes then edits the tracker and Timeline v3 in the same hour. A lock never moves; work that misses it is cut.

**The date switch.** The tracker opens on "Defense Wed 16 Dec". When the panel confirms Thursday 17 December, everyone presses "Thu 17 Dec" once. Only rehearsal 2 with the hard stop, the no-change day and the final deck move by one day.

## N8 messages for the two locks

```text
[Lock] Backend lock at 18:00 today (Wed 9 Dec). After 18:00 only src/clvpipe/demo/, tests/demo/,
the UI-7 lines of pyproject.toml and documents merge. Pipeline fixes need an N5 with three initials.
Open pipeline PRs that will not make it: <list>.
```

```text
[Lock] Frontend lock at 18:00 today (Fri 11 Dec). After 18:00 no code merges; defense materials only
until the hard stop (<Mon 14 or Tue 15> Dec, 18:00). Demo viewer: <merged as #N / dropped>.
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
