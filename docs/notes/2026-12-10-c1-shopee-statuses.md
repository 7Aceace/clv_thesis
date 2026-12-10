# 2026-12-10 C1: Shopee "Order Received" statuses

Raised by: Ayes
Reviewer: Ecie, Andre
Branch: `fix/c1-shopee-statuses`
PR: #47
Tag: none; the recorded Ato run uses `backend-lock`

## What the intake reports

The first Ato intake (pack C1, 10.2 step 5) stops with `UnmappedStatus` (exit 3) and writes
nothing. It lists nine labels outside `config/status_maps/shopee.yaml`:
- `Order Received`;
- `Order Received, but buyer can raise return/refund until <date>`, for each date from
  2026-12-08 to 2026-12-15.

## The mapping (SD-120)

The undated `Order Received` goes under `completed`, beside `Completed`. The eight dated labels
go under `removed`. The undated label marks a purchase whose status had not yet changed to
`Completed` when the file was exported. With a date, the label gives the last day on which the
buyer can still raise a return or refund, and D1.2 keeps such orders out. Matching trims
whitespace and keeps case, so each return date is a label of its own.

D1.2 now reads: Shopee `Completed`, and since SD-120 the undated `Order Received`.
`test_repo_shopee_status_map_removes_the_s1_2_placeholder_statuses` pins
`completed == ("Completed", "Order Received")` and checks that the dated labels stay under
`removed`.

## Decision

The first proposal keeps all nine labels under `removed`, as D1.2 reads before SD-120. The
check below finds orders with the undated label inside the modelled months, so the group
decides on pull request 47:
- Ecie (B): the undated label marks purchases not yet moved to `Completed` at export, and no
  order may count twice.
- Andre (B): keep the dated labels under `removed`; check for double counting before the
  merge; update D1.2, the status-map test and this note.
- Ayes (B).

All three answer on 10 December 2026. The record is SD-120 in Section 19 of
`docs/stages/stage1/DECISIONS.md`.

## Effect

- Ato: the intake passes the status check. Orders with the undated label count as purchases;
  the dated labels are removed by R2, and their orders fall after October 2026 in any case.
- Synthetic export and drill: no output changes, since neither holds these labels. The run's
  configuration hash changes because it includes the status map; nothing pins that hash.
- Joenel: no change now. Its first intake lists its own dated labels.
- Online Retail II, `orii_bench`, Pakistan, CDNOW and Stage 2: no change; each has its own map
  or none, and the Stage 2 gate hashes only the CDNOW published constants.

## Checks before merge

Each check runs on the custodian laptop, with every editor integration closed, through a
read-only script that reads the export files the way the intake reads them and prints totals
only. The labels and row counts it prints match the intake's refusal, so it reads what the
intake reads.

1. **Order months.** The eight dated labels hold no row in October 2026 or earlier, the last
   complete month of the declared range (2020-07-01 to 2026-11-20); they are November and
   December 2026 orders. Some rows of the undated `Order Received` label fall inside the
   modelled months, which leads to the decision above.
2. **Double counting.** No order with the undated label appears with another status, in its
   own file or in another, and none appears again in another file. Counting the label as
   completed therefore counts no order twice.
3. **Export files.** Once the raw folder is final, a SHA-256 list of its files and the file
   count stay on the laptop, beside `raw/`. Before the recorded run on `backend-lock`, every
   file is checked against the list and the count; any mismatch stops the run. No new export
   is used before the defense, so no new dated label appears after the lock.
4. **Counts.** The row count and the months of each label stay in the C1 record on the laptop.
   The Real Data Protocol keeps figures from a local dataset off the repository and every
   external service. SD-85 lists counts because the Pakistan dataset is public.

## Follow-up

An export made on another day brings labels with other dates, and each needs a line in the
map. A rule that matches the start of the label ends that, but it changes code and tests and
needs a decision, so it waits until after the defense. The Joenel load is the next export it
affects.
