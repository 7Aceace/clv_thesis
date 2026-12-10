# 2026-12-10 C1: Shopee "Order Received" statuses

Raised by: Ayes
Reviewer: Ecie
Branch: `fix/c1-shopee-statuses`
PR: #47
Tag: none; the recorded Ato run uses `backend-lock`

## What the intake reports

The first Ato intake (pack C1, 10.2 step 5) stops with `UnmappedStatus` (exit 3) and writes
nothing. It lists nine labels outside `config/status_maps/shopee.yaml`:
- `Order Received`;
- `Order Received, but buyer can raise return/refund until <date>`, for each date from
  2026-12-08 to 2026-12-15.

## The mapping

All nine labels go under `removed`. D1.2 counts Shopee `Completed` only. Shopee shows an order
the buyer has received as `Order Received`, alone or with the last day on which the buyer can
still raise a return or refund, so neither label is `Completed`. The review of PR #47 confirms
this meaning. Matching trims whitespace and keeps case, so each return date is a label of its
own. D1.2 does not change, and `completed` stays `["Completed"]`, as
`test_repo_shopee_status_map_removes_the_s1_2_placeholder_statuses` requires.

## Effect

- Ato: the intake passes the status check. Every rule of Stage 1 runs after it.
- Synthetic export and drill: no output changes, since neither holds these labels. The run's
  configuration hash changes because it includes the status map; nothing pins that hash.
- Joenel: no change now. Its first intake lists its own dated labels.
- Online Retail II, `orii_bench`, Pakistan, CDNOW and Stage 2: no change; each has its own map
  or none, and the Stage 2 gate hashes only the CDNOW published constants.

## Checks before merge

1. **Order months.** On the custodian laptop, with every editor integration closed, a read-only
   script reads only the status and order date columns and prints totals per label. The merge
   waits until it shows no row of the nine labels in October 2026 or earlier, the last complete
   month of the declared range (2020-07-01 to 2026-11-20). If any row falls there, the group
   decides before the merge. The labels and row counts the script prints match the intake's
   refusal, so it reads what the intake reads.
   Result: no row of the eight dated labels falls in October 2026 or earlier; they are
   November and December 2026 orders, which R5 removes in any case. Some rows of the undated
   `Order Received` label fall inside the modelled months, so the merge waits for the decision
   below.
2. **Export files.** Once the raw folder is final, a SHA-256 list of its files and the file
   count stay on the laptop, beside `raw/`. Before the recorded run on `backend-lock`, every
   file is checked against the list and the count; any mismatch stops the run. No new export
   is used before the defense, so no new dated label appears after the lock.
3. **Counts.** The row count and the months of each label stay in the C1 record on the laptop.
   The Real Data Protocol keeps figures from a local dataset off the repository and every
   external service. SD-85 lists counts because the Pakistan dataset is public.

## Open decision: the undated `Order Received` label

Some orders inside the modelled months still show `Order Received` rather than `Completed`.
- Keep it under `removed`: D1.2 as written. R2 removes these rows and the ledger counts them.
- Count it as `completed`: this changes D1.2 and the test that pins `completed`, and needs a
  DECISIONS entry with every initial.

Ecie, with the seller, explains what the label means on an older order. The group decides before
the merge and before the backend lock on Friday 11 December 2026, 22:00.

## Follow-up

An export made on another day brings labels with other dates, and each needs a line in the
map. A rule that matches the start of the label ends that, but it changes code and tests and
needs a decision, so it waits until after the defense. The Joenel load is the next export it
affects.
