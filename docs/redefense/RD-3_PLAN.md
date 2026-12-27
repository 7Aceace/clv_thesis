# RD-3 plan: occasions, splits, sealed, peak, RFM-T and journey

Status: proposed on 26 December 2026, not built. Owner: Ayes. Reviewer: Andre. Merge due: Tuesday 29 December. Written against `main` at `f1be210`.

## 0. How to use this plan

You are the builder. One session, one work package.

1. Read, in this order: Section 1 of `docs/redefense/CLAUDE_BRIEF.md` (its rules hold in full), this file, `docs/redefense/RD-1_PLAN.md`, `docs/redefense/PLAN.md` Sections 3 and 4.1, Stage 1 `DECISIONS.md` Section 25, then every file in `src/clvpipe/trace/`.
2. The brief asks for a reply before any code. Sections 4 to 8 are that reply in draft. Check them against the code, say what does not match, and wait for Ayes's "go".
3. Write the tests of Section 8 first and show that they fail.
4. Branch `feature/rd-3-trace-features` from fresh `origin/main`. Do not commit, push or merge unless Ayes asks in that message.

Order of authority when two texts disagree: the approved thesis (`docs/ApprovedThesis.pdf`), then an initialled decision record, then `PLAN.md`, then the brief, then this file. Stop and ask when the disagreement changes what is shown.

## 1. What RD-3 is

RD-3 adds reconciled lineage for Stage 1 from the cleaned lines to the customer features. Each step states the grain of its input and output, proves that its replay equals what the recorded run wrote, and shows only what the disclosure rules allow. It changes no figure and no pipeline file.

| Step | Grain in | Grain out | Answers |
|---|---|---|---|
| `trace occasions` | one line | one order, then one customer-day | PLAN 3.2 |
| `trace splits` | one occasion | main file or sealed file | Thesis 3.2.5 |
| `trace sealed` | the sealed file | pass or fail | PC-2 |
| `trace peak` | one order | one month | PC-4, PC-11 |
| `trace rfmt` | one occasion | one customer | Thesis 3.2.3 |
| `trace journey` | one Excel row | that customer's features | PLAN 3.2 |

## 2. What the thesis requires

Numbers are those of the approved PDF. Put them in the `Basis:` lines. Older code cites "Equations 2, 3, 11 to 14" for the RFM-T fields; in the approved PDF they are Equations 24 to 27.

| Requirement | Where | What RD-3 shows |
|---|---|---|
| A purchase occasion is one customer-day; two orders on one date count once | 3.2.5 | `occasions`: the merged orders beside the one occasion |
| `x` counts repeat occasions; `t_x` runs from first to last purchase; `T` from first purchase to calibration end; `m_x` leaves out the first purchase | 3.2.3, Eq. 24 to 27 | `rfmt`: occasions beside the recorded features, the first marked |
| Time in weeks | 3.2.5 | `rfmt` notes |
| Splits use complete months only; a cutoff is the last day of a month | 3.2.5, Table 3.7 | `splits`: the windows table |
| Holdout of 12 months; calibration of at least 12; 36 months or more gives two origins, 24 to 35 gives one | 3.2.5 | `splits` |
| A customer whose first purchase is in the holdout is not scored, and the number is reported | 3.2.3, 3.2.5 | `splits`: the customers count |
| P is the pair of consecutive months, December with January included, with the highest average order count over the complete calendar years inside the reporting calibration | 3.2.5 | `peak` |
| The adversarial calibration ends the day before P, and the holdout is P alone | 3.2.5 | `splits`: the adversarial row |
| The reporting holdout is stored apart until the model is frozen | 3.2.5, 3.2.12 | `sealed`, and no holdout row anywhere |
| Matplotlib for visualization | 3.2.11 | `peak.png` |
| No username is stored; data stays local | 3.3.1, 3.3.3 | `journey` shows no username |

## 3. Facts checked on 26 December

Run on made-up data with the lock environment, at `f1be210`.

| Fact | Seed 11 | Seed 7 |
|---|---|---|
| Complete months | 2021-07 to 2024-12 (42) | same |
| After R5: lines, orders, occasions, customers | 1,598 / 1,023 / 1,004 / 258 | 1,620 / 1,010 / 987 / 264 |
| Main file: `line_item`, `order_header`, `orders` | 1,101 / 715 / 699 | 1,174 / 736 / 713 |
| Sealed, by subtraction | 497 / 308 / 305 | 446 / 274 / 274 |
| Reporting: calibration + new in holdout | 195 + 63 | 192 + 72 |
| Selection customers | 118 | 117 |
| P and its average | `11-12`, `219/2` | `11-12`, `114` |

Also checked:

- The replayed lines, orders and occasions dated up to the cutoff equal `line_item`, `order_header` and `orders` of the main file, column for column, on seed 11.
- `peak_window` on the main file's `order_header` gives the stored basis on seeds 7 and 11, and the seed 11 month table of `PANEL_COMMENTS.md` Section 3 sums to 715 orders.
- `features.rfm_t` on the main file's `orders` equals `customer_calib` exactly, both splits, both seeds.
- A matplotlib `Figure` saved with `metadata={"Software": None}` gives the same bytes twice (matplotlib 3.11.2).

## 4. Where the brief and the code differ

| # | Finding | What to do |
|---|---|---|
| 1 | The table `orders` holds **occasions**. The orders are in `order_header` | P counts `order_header` rows (D1.8), never `orders` |
| 2 | P is **undefined** for `online_retail_ii` and `pakistan`: neither reporting calibration holds a complete calendar year. `peak_window` is NULL and the basis is `{}` | `peak` and `splits` show the reason, no pair and no marked bar, and do not fail |
| 3 | The terminal prints 5 rows of a table, so it cannot print the 12-month table that PC-11 expects | Section 6, `WHOLE_TABLES` |
| 4 | `write_files` writes two files, and `peak.png` is a third that must belong to the same run | Section 6 |
| 5 | `run_step` and `Source` carry no seed, which `journey --seed` needs. The CLI already parses `--seed` | Section 6 |
| 6 | "The sealed file is never opened" cannot hold literally for `sealed`, because a hash reads its bytes. SD-126 point 1 says the trace never opens it; SD-112 allows one byte hash, inside Stage 1's check | The trace calls Stage 1's check and reads no byte itself |
| 7 | `r4` gives `next_step=None` for a dataset without R5, although `occasions` follows it | Set it to `occasions` and change the assertion in `test_rd2_a_benchmark_cut_has_no_r5` |
| 8 | A raw username may appear only in `read`, `canonical` and `hash`, and `journey` starts from raw rows | `journey` drops the username column and `read_as` |

## 5. The six steps

Common rules. Use the replay of `cleaning.py`, never a second one. Build tables only through `policy`. A failed check raises `IntegrityFailure` (exit 4) and writes no file. A step that cannot apply raises `TraceRefused` (exit 3). Turn every date into `YYYY-MM-DD` text before `make_table` and `frame_digest`: a `Timestamp` breaks both.

**The cutoff** is `calib_end` of the reporting row of `split`; with no such row it is `9999-12-31`, as in `splits._divide`.

**The main file check**, new in `checks.py`: `require_main(conn, table, frame, key)` reads the table's columns except `run_id`, ordered by `key`, and compares the rows as tuples with the replayed rows up to the cutoff. Compare tuples in Python, not digests of a pandas read: a nullable integer column comes back as float and would raise a false alarm, while `2 == 2.0` holds. Keys: `line_item` by `order_id, line_no`; `order_header` by `order_id`; `orders` by `occasion_id`.

**Chain:** `r5` (or `r4`) → `occasions` → `splits` → `rfmt` → `fit`. `sealed` and `peak` hang from `splits`, with no next step. `journey` has neither. The `output_digest` of each step equals the `input_digest` of the next. Tell Andre that `rfmt` names `fit` as its next step.

**Which dataset gets what**

| Step | `synthetic` | Public, before a freeze | Seller (`local`) | `orii_bench` |
|---|---|---|---|---|
| `occasions` | All rows | Rows up to the cutoff | Counts | Counts |
| `splits` | All tables | All tables, no row of the export | Counts | Refused: no split |
| `sealed` | Counts and notes | same | same | Refused |
| `peak` | Tables and chart | same, P undefined | Tables and chart (5.4) | Refused |
| `rfmt` | All tables | All tables | Counts and `make_local_table` | Refused |
| `journey` | Yes | Picks up to the cutoff | Refused | Refused |

CDNOW stays refused by `source.load`. A frozen public dataset is shown in full, as today.

### 5.1 `occasions`

- Input: the lines after R5 (without R5, after R4). Orders: `kept_orders` filtered to the `order_id`s of those lines, the same lines as `pipeline._clean`. Occasions: `occasions.build_occasions`.
- Checks: `require_main` for `order_header` and `orders`.
- Counts, all `merged`: `rows` 1,598 → 1,004 (this one feeds the Input and Output lines); `lines into orders` 1,598 → 1,023; `orders into occasions` 1,023 → 1,004.
- Tables: `orders` (the order headers), `merged` (only the orders of a day with two or more, beside their `occasion_id`), `occasions`.
- Notes: an order is worth its lines less the discounts the seller pays (D1.1). Money is in minor units.

### 5.2 `splits`

- Recompute with `months.coverage`, `months.months_info`, `splits.plan_windows`, `splits.peak_window` and `splits.adversarial_plan`. Ids, dates, month counts, `calib_ref` and `skipped_reason` must equal the stored rows.
- Two checks that the brief names: `line_item` of the main file holds as many rows as the replayed lines up to the cutoff; `n_customers_calib + n_new_in_holdout` of the reporting row equals the customers after R5. Then `require_main` for all three tables.
- Counts, `change="none"`, before = after R5, middle = sealed, after = main file: `occasions` (first), `orders`, `lines`, `customers`. `lines` records `(ledger rows_out of the last rule, that minus the main count, main count)`. `customers` records `(n_calib + n_new, n_new, n_calib)`. The others record nothing.
- Tables: `windows` (the stored split rows; the adversarial counts stay blank, as stored), `pairs` (as in `peak`). Date each row by `calib_start`, so the cutoff hides none.
- Notes: what the middle column means. A new customer is not sealed data; say "first purchase in the holdout, not scored".
- A sealed count goes into the trace only, never into a log line (SD-7).

### 5.3 `sealed`

- Call `integrity.check_main(cfg, conn, source.run_id, None, None)` and take the results `sealed_hash` and `rule_s`. Either one failing raises `IntegrityFailure` with its detail. Ignore the other six.
- Read the freeze time from `freeze.created_at` when `db.has_freeze(conn)`, else "not frozen".
- Put the results in `notes`, not in a table, so sellers need no new policy rule: the recorded hash as `sha256:` and 12 characters; "the file now: matches, checked by Stage 1's `sealed_hash`"; the `rule_s` detail; the freeze time.
- Counts: the kept and sealed counts of `splits`, from the same helper.
- `stage2.holdout` refuses a read before the freeze. Name that in one note. Do not import it.

### 5.4 `peak`

- Read `order_header` of the main file. The months are those of the reporting calibration. Call `splits.peak_window` and compare its basis, as `hashing.canonical_json`, and its pair, as `splits._pair_text`, with `peak_window_basis` and `peak_window`.
- Table `months`: one row per month January to December, one column per year, blank outside the calibration, 0 for a calibration month without an order. Table `pairs`: pair, stored average (`219/2`), decimal average, `chosen`.
- Counts: `orders` in the main file, outside the calibration, counted.
- Undefined P: `months` as usual, `pairs` with no row, a note with the reason.
- `peak_chart(trace) -> bytes | None` draws from the trace's own two tables, so the chart and the numbers cannot differ. Use `matplotlib.figure.Figure`, never `pyplot` (the viewer calls `run_step` in its own thread). Bars per calibration month in time order, the chosen months in a second colour, the dataset ID in the title. No table, no chart.
- Sellers get the same two tables and the chart (Ayes, 26 December; Section 10, decision 1). Both tables go through a new `policy.make_peak_table(name, frame) -> Table`, for every dataset, because they hold calibration months only and no row of the export. It is an allow list: table `months` takes `month` (a fixed tuple of English month names) and `y` plus four digits (a whole number or blank); table `pairs` takes `pair` (`MM-MM`), `average` (digits, or a fraction), `average_decimal` (a number) and `chosen` (`yes` or blank). Any other table, column or value raises, and the error names no value.
- A seller's chart has no dataset ID in its title, so the group can caption it as the seller prefers (thesis 3.3.4).
- `peak.png` is a trace file of the seller. It stays in `reports/trace/<run_id>/`, the viewer offers no download of it (SD-127 point 8), and it is deleted with the exports (SD-128 point 6; Section 25.8 of the Stage 1 `DECISIONS.md` names PNG files there).

### 5.5 `rfmt`

- For each `split_id` in the main file's `customer_calib`: `features.rfm_t` on the `orders` rows up to that split's `calib_end`. `customer_key, x, t_x, t_cal, m_x_amt` must equal `customer_calib` exactly.
- Counts, `merged`: `rows` for reporting (699 → 195) and `selection rows`, each recording the split's `n_customers_calib`.
- Five customers of the reporting split, picked by their first line in the export, never by key, because keys differ on each laptop: the first with `x=0`, `x=1`, `x=2`, a day of two or more orders, and the largest `x`. No repeats; fill a gap with the next customer in export order.
- Tables: `five` (features and why picked), `occasions` (their occasions, `counted` = "first" or "repeat"), `customers` (every `customer_calib` row, sorted by key).
- Seller: only `customers`, through `policy.make_local_table`, with the columns `customer_key, split_id, x, t_x, t_cal, m_x_amt`. No occasion and no date.
- Never show `y`. It is the holdout count, and `validate` owns it.
- Notes: `value_minor` is in minor units, `m_x_amt` in the currency, `t_x` and `t_cal` in weeks.

### 5.6 `journey`

- Six picks: one row removed by each of R1 to R5, and one surviving row. Candidates are dated up to the cutoff, sorted by file, sheet and row. Prefer a removed row whose customer has features. Prefer a survivor on a merged day with `x >= 2`, else `x >= 1`.
- Choose with `random.Random(f"{seed}:{name}").choice`. The seed is `--seed`, else `cfg.seed`. With `--seed`, add it to the trace's `command`.
- A rule with no candidate gives a note, not an error.
- Tables, each with a first column `journey`: `picked` (file, sheet, row, `order_id`, what happens), `excel` (the raw cells without the username column and `read_as`), `lines`, `order`, `occasion`, `customer`.
- R1 has no buyer, so its journey ends there. R3 names the copy that is kept (`first_copies`) and follows that one. R4 means lines and orders, as `trace r4` defines it. The rules work on lines, so say "row", not "order".

## 6. Files and signatures

| File | Change |
|---|---|
| `trace/features.py` | New. `grouped`, `split`, `sealed`, `peak`, `rfmt`, `journey`, each `(source: Source) -> Trace`; `peak_chart(trace: Trace) -> bytes \| None`. The names `grouped` and `split` avoid the modules `occasions` and `splits` |
| `trace/cleaning.py` | Make public what RD-3 reuses: `make_trace`, `show`, `clean_orders`, `first_copies`, `is_in`. Add `after_r5(source) -> pd.DataFrame`, memoised, used by `r5` and `occasions`. `r4` next step (finding 7). No change of behaviour otherwise |
| `trace/checks.py` | `require_main(conn, table: str, frame: pd.DataFrame, key: Sequence[str]) -> None` |
| `trace/source.py` | `Source.seed: int \| None = None` |
| `trace/commands.py` | Six lines in `STEPS`; `CHARTS = {"peak": features.peak_chart}`; `run_step(cfg, step, *, config_dir=None, seed=None)`; `_command` passes `args.seed` and prints the chart path |
| `trace/writers.py` | `Files.png: Path \| None = None`; `write_files(trace, folder, *, chart: bytes \| None = None)`, moved with the other two; `WHOLE_TABLES = frozenset({"windows", "months", "pairs", "picked", "five"})`, printed in full by `terminal_text` |

`trace/policy.py` gains `make_peak_table` (5.4). It is the second function, after `make_local_table`, through which a seller dataset may give a table, and it widens the RD-2 brief's "counts-only stays the rule for every other table". `model.py` and `pyproject.toml` should need no change. If `lint-imports` fails, stop and report.

**Shared with Andre.** `origin/feature/rd-4-trace-models` holds tests only (`c0115f4`). RD-4 adds to `commands.py` and `policy.py` and merges first (PLAN Section 7). Fetch before you edit, keep the `run_step` change small, and merge `main` when RD-4 lands. If the two clash, RD-3 changes, not RD-4. None of the five `WHOLE_TABLES` names is one of RD-4's tables, whose preview its tests count.

## 7. Order of work

1. `require_main` and the public helpers, with the RD-1 and RD-2 tests still green.
2. `occasions`, then `splits`.
3. `sealed`, then `peak`, then the writer changes and the chart. These two answer the panel and are never cut.
4. `rfmt`.
5. `journey` last. PLAN Section 8 cuts it second if time runs short.
6. The increment note `docs/notes/<date>-rd-3-trace-features.md`, and the real output of the six commands in `RUNBOOK.md` Section 4.

## 8. Tests

`tests/trace/test_rd3_features.py`, on the fixtures of `tests/trace/conftest.py`. Made-up data only.

| Test (`test_rd3_` + name) | Fails when |
|---|---|
| `counts_match_the_recorded_run` (seeds 7, 11) | A number of Section 3 differs |
| `merged_orders_become_one_occasion` | A customer-day gives two occasions |
| `each_step_starts_where_the_last_one_ended` | A digest of the chain differs |
| `a_changed_main_file_stops_with_4` | A row removed from `line_item`, or a value changed in `order_header`, `split` or `customer_calib`, is not noticed |
| `splits_shows_the_windows_of_the_plan` | A window differs from the stored row |
| `sealed_shows_the_match_and_the_freeze` | "not frozen" or the freeze time is wrong |
| `one_byte_added_to_the_sealed_file_stops_with_4` | It passes, or a file is written |
| `the_sealed_file_is_never_opened` | A step opens it as a database, or a step other than `sealed` opens it at all |
| `peak_gives_the_table_of_the_panel_comments` (seed 11) | A month or the 109.5 differs |
| `peak_with_no_complete_year_has_no_pair` (hand-made short export) | It fails or invents a pair |
| `the_chart_and_both_files_are_replaced_together` | One of the three is left from another run |
| `the_chart_is_the_same_bytes_twice` | It is not repeatable |
| `features_equal_customer_calib` | One value differs |
| `the_five_customers_do_not_depend_on_the_key` | Another key picks other rows |
| `the_journey_repeats_for_a_seed` | Same seed, other pick |
| `no_step_shows_a_username` | A username cell appears |
| `a_seller_gets_the_months_the_pairs_and_the_chart` | A table or the chart is missing, a holdout month is counted, or the chart title holds the dataset ID |
| `the_peak_table_refuses_anything_else` | Another table, column or value passes, or the error repeats it |
| `a_seller_gets_no_raw_row_and_no_date_outside_peak` | A date or raw row appears in another step, or `journey` is not refused |
| `a_public_dataset_shows_no_row_after_the_cutoff` (every step) | A later row appears before a freeze |
| `a_benchmark_cut_gives_occasions_only` | Another step does not refuse |
| `no_full_key_and_every_file_reads_back` | A 64-character key, or a file `from_json` refuses |

Show that each check's test fails with that check switched off, as RD-1 did.

## 9. Running it

- The tests run in WSL, distribution `Ubuntu`, with `~/miniforge3/envs/clv-lock4`.
- WSL git cannot read a Windows worktree. The test fixtures replace `git_state`, but a real `stage1 run` needs a clone in `/tmp`, made and used in one `wsl` call, because `/tmp` is wiped between calls.
- Before "done", show the real output of:

```bash
ruff format --check . && ruff check . && lint-imports && pytest -q -m "not local_data"
git diff --stat backend-lock-4 -- src/clvpipe/__init__.py src/clvpipe/core src/clvpipe/stage1 src/clvpipe/stage2 src/clvpipe/stage3 src/clvpipe/stage4 config environment.yml conda-lock.yml
```

The second command prints nothing.

## 10. Decisions for Ayes

Decision 1 is made. The other two have a default, so the build does not wait. Say so if another answer is wanted.

A seller command runs only by a member's hand, in a plain terminal. Its output is never pasted into a Claude session.

| # | Question | Default in this plan | What follows from it |
|---|---|---|---|
| 1 | May `peak` show a seller's orders per month and its chart? | **Yes, decided by Ayes on 26 December**, read as SD-127's "Counts of each Stage 1 step" | The pull request states this reading and asks Ecie and Andre to accept it, because they agreed in PR 76 to hide a seller's months in `r5`. `r5` stays as it is. D9 is still open for the manuscript: a seller's table or chart goes into the document only if the NDA or the seller's written yes covers a document, and never into the repository. Andre accepted on conditions (pull request 84, 26 December) and Ecie accepted (27 December), recorded in Section 25.8 of the Stage 1 `DECISIONS.md`. Its NDA check and its three sets of initials are done |
| 2 | May `splits` and `sealed` print sealed counts for a public dataset before its freeze? SD-7 keeps holdout counts out of the main file, the log and the Stage 1 report | **Yes**, as the brief and PLAN 3.1 ask; `r1` to `r5` already print the number of later rows | Every dataset shown on 8 January is frozen by then, so the panel sees no difference |
| 3 | Should `sealed` print a second hash that it computes itself? | **No.** Stage 1's check says whether the file matches (SD-112, SD-126 point 1) | A second read of the sealed file would need a new record |

A hash that matches shows that the sealed file has not changed since Stage 1 wrote it. It does not show that nobody read it. If the panel asks, the answer is the import contracts, the freeze guard and the review record, not the hash.

## 11. Not in RD-3

`trace stage1` (in PLAN 3.2, in no work package yet), the viewer pages (RD-6), Stage 2 steps (RD-4, RD-5), `trace calls-*` (RD-9), and any change under `core`, `stage1` to `stage4` or `config`.
