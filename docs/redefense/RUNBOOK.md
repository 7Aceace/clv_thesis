# Demo runbook: every step, in the terminal and in the UI

Status: **Draft**, 22 December 2026, changed on 23 December 2026: Sections 2, 3, 4 and 6 after Ecie's UI review, and Section 8 for the seller results. Changed on 2 January 2027: Sections 2, 3 and 9 after the first dry run. The commands marked **exists** were run on `main` (`c172101`) on 22 December, on synthetic data. Every `trace` command of Section 2 is on `main`.

Three rules for the day:

1. Synthetic data is made up. Say so each time it is on screen. No synthetic number is a result of the study.
2. The study's results come from the recorded runs of the real datasets, never from a live run.
3. Slow commands run before the day. The panel sees the recorded output.

## 1. Set up the demo folder

Use Ubuntu (WSL 2) and keep both folders on the Linux side, not under `/mnt/c`.

```bash
conda activate clv-thesis
cd ~/clv-thesis                       # your clean checkout
git fetch --tags && git switch --detach redefense-lock
pip install -e . --no-deps
git status --short                    # must print nothing

export CLV_DATA_DIR=~/clv-redefense-data
export CLV_SECRETS_DIR=~/clv-redefense-secrets
export PYTHONWARNINGS=ignore          # hides library warnings on screen
mkdir -p "$CLV_DATA_DIR/public/cdnow/raw" "$CLV_SECRETS_DIR"
cp ~/thesis-data/public/cdnow/raw/CDNOW_sample.txt "$CLV_DATA_DIR/public/cdnow/raw/"
```

Never use `~/thesis-data` or `~/thesis-secrets` for the demo. Until the tag exists, use `main`.

Build the synthetic Shopee export, two Excel files (seed 11, decision D6):

```bash
python -c "
import os, pathlib, sys
sys.path.insert(0, 'tests/synthetic')
import shopee_like
raw = pathlib.Path(os.environ['CLV_DATA_DIR']) / 'public/synthetic/raw'
print(shopee_like.build(11, raw)['n_rows'])"
```

It prints `{'a': 887, 'b': 910, 'csv': 1731}`. The two workbooks hold 887 + 910 = 1,797 rows. The `.csv` copy is a test fixture and is not loaded.

Then set up the live folder of Section 2. The brackets keep the two `export` lines of the data folder in force for what follows:

```bash
(
  export CLV_DATA_DIR=~/clv-redefense-live
  export CLV_SECRETS_DIR=~/clv-redefense-live-secrets
  mkdir -p "$CLV_DATA_DIR/public/cdnow/raw" "$CLV_SECRETS_DIR"
  cp ~/thesis-data/public/cdnow/raw/CDNOW_sample.txt "$CLV_DATA_DIR/public/cdnow/raw/"
  python -m clvpipe stage1 run --dataset cdnow     # step 1
  python -m clvpipe stage2 gate --dataset cdnow    # step 2, prints 30 of 30
)
```

If a `cp` of the CDNOW file finds nothing under `~/thesis-data`, copy the same public file from the `public/cdnow/raw` folder of the data folder that holds it.

## 2. Run order and time

Times are from a cloud machine. Each member writes down the times of their own laptop in the first dry run.

| # | Command | Time | On the day | State |
|---|---|---|---|---|
| 1 | `python -m clvpipe stage1 run --dataset cdnow` | under 25 s with 2 | Before | exists |
| 2 | `python -m clvpipe stage2 gate --dataset cdnow` | (with 1) | Live | exists |
| 3 | `python -m clvpipe stage1 intake --dataset synthetic` | 1 s | Live | exists |
| 4 | `python -m clvpipe stage1 run --dataset synthetic` | 4 to 7 s | Live | exists |
| 5 | `python -m clvpipe stage1 check --dataset synthetic` | seconds | Live | exists |
| 6 | `python -m clvpipe stage1 crosscheck` (it checks every public dataset and takes no `--dataset`) | seconds | Live | exists |
| 7 | `python -m clvpipe stage1 report --dataset synthetic` | seconds | Live | exists |
| 8 | `python -m clvpipe stage2 fit --dataset synthetic` | **about 5 min** | **Before** | exists |
| 9 | `python -m clvpipe stage2 validate --dataset synthetic` | 3 s | Before | exists |
| 10 | `python -m clvpipe stage2 freeze --dataset synthetic` | 3 s | Before | exists |
| 11 | `python -m clvpipe stage2 report --dataset synthetic` | 3 s | Before | exists |
| 11b | `python -m clvpipe.demo stage2-extract --dataset synthetic --to ~/clv-redefense-live` | seconds | Before | exists |
| 12 | `python -m clvpipe stage2 seasonality --dataset synthetic` | **about 12 min** (seed 7) | **Before** | exists |
| 13 | `python -m clvpipe stage2 deploy --dataset synthetic` | **about 4 min** | **Before** | exists |
| 14 | `python -m clvpipe stage2 deploy-report --dataset synthetic` | 1 s | Before | exists |
| 15 | `python -m clvpipe trace r1 --dataset synthetic` | 1.7 s | Live | RD-1 |
| 15b | `python -m clvpipe trace <step> --dataset synthetic`: `export`, `read`, `canonical`, `hash`, `r2` to `r5`, `occasions`, `splits`, `sealed`, `peak`, `rfmt`, `journey` | seconds each | Live | RD-2 and RD-3 |
| 15c | `python -m clvpipe trace gate --dataset cdnow`, then `trace fit`, `validate` and `freeze` with `--dataset synthetic` | not timed yet | Live | RD-4, pull request 85 |
| 15d | `python -m clvpipe trace report --dataset synthetic`, then `trace seasonality` and `trace deploy` | about 2 s each (seed 7) | Live | RD-5 |
| 15e | `python -m clvpipe trace calls-stage1 --dataset synthetic` | about 10 s, 28 s the first time (seed 11, Ubuntu on Andre's laptop) | Live, right after step 4 | RD-9 |

### Times per laptop

First dry run, seed 11, in seconds. Both runs were on 30 December: Ecie's on `11c7994`, Andre's on `0470514` in Ubuntu (WSL 2). Ecie did not time the other rows.

| Steps | Ayes | Ecie | Andre |
|---|---|---|---|
| 1 and 2, CDNOW run and gate | | | 36 |
| 8, fit | | 442 (7 min 22 s) | 1,126 (19 min) |
| 12, seasonality | | 1,131 (19 min) | 3,402 (57 min) |
| 13, deploy | | 374 (6 min 14 s) | 917 (15 min) |
| **1 to 14 together** | | | **5,509 (92 min)** |
| 15 and 15b, the 15 Stage 1 traces | | | 48 |
| 15c and 15d, the 7 Stage 2 traces | | | 29 |
| 15e, `trace calls-stage1` | | | 9 |

**INFO lines are expected** above the output of the `stage1` and `stage2` commands. They are not errors. The `trace` commands do not print them.

**Step 11b makes the file of the "Stage 2 results" page.** Run it in the terminal of `~/clv-redefense-data`, after the live folder exists. The command refuses to write into the folder it reads from, so the target is the live folder, and the page opens in the viewer on port 8501. Its figures come from the run in the data folder. Say so on the day.

**After step 10 the dataset is frozen,** and `stage1 run` on it refuses by design. To run Stage 1 live and still show finished Stage 2 results, prepare two folders:

| Folder | Holds | Used for |
|---|---|---|
| `~/clv-redefense-live` | Steps 1 and 2 done (Section 1), and the copy of step 11b | Live Stage 1 in front of the panel, and the "Stage 2 results" page |
| `~/clv-redefense-data` | Steps 1 to 14 done | Every Stage 2 trace, and Stage 1 if the live run fails |

Each folder has its own secrets folder, so a customer key differs between the two. The counts are the same. To reset the live folder, delete it, run its block of Section 1 again and then step 11b. Do not build the synthetic export again in the data folder. Steps 10 to 14 must run on the same commit, so build both folders after the tag.

## 3. Start the UI

The viewer is on `main`.

```bash
python -m clvpipe.demo                # then open http://127.0.0.1:8501
```

Use the same two `export` lines first. Stop it with Ctrl+C.

On the day two viewers run, one per folder of Section 2, each in its own terminal:

```bash
# terminal 1: live Stage 1
export CLV_DATA_DIR=~/clv-redefense-live CLV_SECRETS_DIR=~/clv-redefense-live-secrets
python -m clvpipe.demo --server.port=8501

# terminal 2: finished Stage 2
export CLV_DATA_DIR=~/clv-redefense-data CLV_SECRETS_DIR=~/clv-redefense-secrets
python -m clvpipe.demo --server.port=8502
```

Both were started together on 22 December with the code of pull request 67, and each opened its first page on its own folder.

**Type 11 in the "Builder seed" box** before each build, until RD-7 changes the default. The box starts at 7, and the numbers below are for 11.

**Each build in the UI is a new Stage 1 run with a new run ID.** Run the terminal `trace` commands after it, in a terminal with the same two `export` lines as that viewer. They then show the run the panel has just watched. An earlier trace file no longer counts.

**Before and during the demo:**

- **Port 8502 has no Stage 2 results page.** The Stage 2 copy is in the live folder, so show that page on port 8501.
- **Do not build on port 8502.** Its folder is frozen, so the build is refused and nothing is written. Use "Open the newest run" on its first page to see its finished Stage 1 run.
- **Run the `trace` commands in the data folder before the day,** if port 8502 should show them. A step without a trace file reads "No trace file of this run".
- **Do not press Back or F5 during a build.** The run can be left failed.
- **Open the viewer in a private window.** Something in a normal browser profile, an extension or a setting, can make an Excel download hang. If the download of a trace file still hangs, open the file from `reports/trace/<run ID>/` in the folder of that viewer.

## 4. Stage 1: what changes at each step

The numbers are the expected output. "Seed 7" is the viewer's present default. Both columns were checked: every count matched `cleaning_ledger`.

| Step | Function | What the panel sees | Seed 11 | Seed 7 | Command |
|---|---|---|---|---|---|
| Read | `formats.read_export` | Raw rows of the two Excel files | 1,797 | 1,834 | `trace read` |
| Canonical | `canonical.to_canonical` | Same rows; Shopee columns become standard fields, pesos become centavos, status becomes `completed` or `removed` | 1,797 | 1,834 | `trace canonical` |
| Hash | `pseudonymize.hash_usernames` | The username becomes a keyed hash, and the name does not go further. An empty name gets no key | 1,797 rows: 1,796 hashed, **1** empty | 1,834 rows: 1,833 hashed, **1** empty | `trace hash` |
| **R1** no buyer | `clean.r1_unattributed` | before, **removed**, after | 1,797, **1**, 1,796 | 1,834, **1**, 1,833 | `trace r1` |
| **R2** status | `clean.r2_status` | before, **removed**, after | 1,796, **117**, 1,679 | 1,833, **116**, 1,717 | `trace r2` |
| **R3** duplicates | `clean.r3_duplicate` | before, **removed**, after | 1,679, **61**, 1,618 | 1,717, **72**, 1,645 | `trace r3` |
| **R4** zero or negative | `clean.r4_non_positive`, `occasions.apply_r4_orders` | before, **removed**, after | 1,618, **1**, 1,617 | 1,645, **1**, 1,644 | `trace r4` |
| **R5** incomplete months | `clean.apply_r5` | before, **removed**, after | 1,617, **19**, 1,598 | 1,644, **24**, 1,620 | `trace r5` |
| Orders | `occasions.build_order_header` | Lines grouped into orders | 1,598 to 1,023 | 1,620 to 1,010 | `trace occasions` |
| Occasions | `occasions.build_occasions` | Orders of one customer on one day merged | 1,023 to 1,004 | 1,010 to 987 | `trace occasions` |
| Split | `splits.build_splits` | Occasions kept for fitting, and occasions sealed for the test | 699 and 305 | 713 and 274 | `trace splits` |
| Features | `features.rfm_t` | One row per customer: `x`, `t_x`, `t_cal`, `m_x_amt` | 195 customers | 192 customers | `trace rfmt` |

### Details for questions (seed 11)

- **Hash:** the 1,796 names are 269 different buyers. 109 of them are in both workbooks and get the same key in each. One buyer is spelled in two ways and still gets one key, because the name is normalized first.
- **R1:** it removes the one row with no key. That is order `SYN22070701109`, row 441 of the first workbook. Its buyer cell is empty.
- **R2, by raw label:** 71 Cancelled, 18 Refunded, 13 Returned, 11 Unpaid, 4 Shipping. Total 117.
- **R3:** 1 duplicate inside one file and 60 across the two files, because the two exports overlap in dates. The first copy stays.
- **R4:** order `SYN22090901108`, row 493 of the first workbook, line value 0.
- **R5:** the builder covers 15 June 2021 to 9 January 2025. The first order is on 17 June 2021 and the last on 8 January 2025, the two dates that `trace r5` prints. June 2021 and January 2025 are not complete months.
- **Two sums that close:** 195 customers in the calibration period plus 63 who first buy in the holdout period make 258, the number of customers after R5. And 1,004 occasions minus 258 first purchases make 746 repeat purchases, the total of `x` in `customer_full_features` after deploy.

### The windows (seed 11)

| Split | Fit on | Tested on | Customers |
|---|---|---|---|
| Selection | 1 Jul 2021 to 31 Dec 2022 | 1 Jan to 31 Dec 2023 | 118 |
| Reporting | 1 Jul 2021 to 31 Dec 2023 | 1 Jan to 31 Dec 2024, sealed until the freeze | 195 |
| Adversarial (peak season) | 1 Jul 2021 to 31 Oct 2024 | 1 Nov to 31 Dec 2024 | sealed |

### What `trace r1` prints

Seed 11, shortened. The row is there before R1 and gone after it:

```text
                  before     removed       after  recorded by the run
rows               1,797           1       1,796  match

before: 5 of 1,797 rows, from row 436
removed  _src_file  _src_sheet  _src_row  order_id        customer_key
         0          orders      440       SYN22070600131  6b32dbe07d76
yes      0          orders      441       SYN22070701109
         0          orders      442       SYN22070700230  e92887cf45c6

after: 5 of 1,796 rows, from row 436
_src_file  _src_sheet  _src_row  order_id        customer_key
0          orders      440       SYN22070600131  6b32dbe07d76
0          orders      442       SYN22070700230  e92887cf45c6
```

It also names the Excel file, with the sheets `summary`, `before`, `removed` and `after`. The codes in `customer_key` depend on the key of the folder, so they differ on each laptop. The counts do not.

If it stops with exit code 4, the export, the config or the key changed after the run, or a count differs. Run `stage1 run` again, then the trace. After a freeze, restore the changed file instead, because `stage1 run` refuses.

### What the other cleaning steps print

Seed 11, run on 24 December. Each step starts with the rows that the step before it left, and the content codes on its `Input` and `Output` lines show it.

| Command | Before | Removed | After | Also shown |
|---|---|---|---|---|
| `trace export` | 1,797 | 0 | 1,797 | 2 files, 1,116 orders, 887 and 910 rows, as planted |
| `trace read` | 1,797 | 0 | 1,797 | 887 rows in file 0, 910 in file 1 |
| `trace canonical` | 1,797 | 0 | 1,797 | Each cell beside its field |
| `trace hash` | 1,797 | 0 | 1,797 | 1,796 names hashed, 1 empty; 270 spellings, 269 names; 109 names in both files |
| `trace r1` | 1,797 | 1 | 1,796 | The row with no buyer |
| `trace r2` | 1,796 | 117 | 1,679 | Cancelled 71, Refunded 18, Returned 13, Unpaid 11, Shipping 4 |
| `trace r3` | 1,679 | 61 | 1,618 | 1 within one file, 60 across files |
| `trace r4` | 1,618 | 1 | 1,617 | 1 line at 0; no order at 0 or less |
| `trace r5` | 1,617 | 19 | 1,598 | 14 in 2021-06, 5 in 2025-01 |

### What the steps after R5 print

Seed 11, run on 26 December.

| Command | Input | Output | Also shown |
|---|---|---|---|
| `trace occasions` | 1,598 lines | 1,004 occasions | 1,023 orders in between; 37 orders become 18 occasions |
| `trace splits` | 1,004 occasions | 699 kept, 305 sealed | Orders 715 and 308, lines 1,101 and 497; customers 195, and 63 who first buy in the holdout; selection customers 118, and 77; the three windows; the average of each pair of months |
| `trace sealed` | the same | the same | The recorded hash, the check of the file now, and "not frozen" or the freeze time |
| `trace peak` | 715 orders | 715 counted | The table of `PANEL_COMMENTS.md`, Section 3, and `peak.png` |
| `trace rfmt` | 699 occasions | 195 customers | Five customers beside their occasions; the selection split, 403 occasions and 118 customers |
| `trace journey` | 6 rows | 1 kept | One row removed by each rule and one kept, up to the buyer's features. `--seed 3` picks other rows |

The middle column of `splits` and `sealed` is the rows that the main file does not hold. The trace subtracts and does not open the sealed file.

`trace peak`, shortened:

```text
month      y2021  y2022  y2023
October    15     15     18
November   48     53     52
December   49     55     59

pair   average  average_decimal  chosen
10-11  69       69.0
11-12  219/2    109.5            yes
12-01  67       67.0
```

Online Retail II and Pakistan have no peak window, because no complete calendar year lies inside their reporting calibration. `trace peak` says so, and its chart marks no month.

**`trace peak` on `ato` and `joenel`:** allowed since 27 December, when Section 25.8 of the Stage 1 `DECISIONS.md` was Closed. The custodian runs it by hand, in a plain terminal. No seller month or chart goes into the manuscript or the repository unless D9 allows it.

### Checks the panel asked for (17 December)

| Comment | Today | From RD-2 and RD-3 |
|---|---|---|
| PC-2, check the sealed holdout | `python -m clvpipe stage1 check --dataset synthetic` prints `ok sealed_hash: the sealed file matches sha256:` and 12 characters. On a copy with one byte added it prints `FAILED sealed_hash` and stops with exit code 4 | `trace sealed` gives the same check, with the rows kept and sealed and the freeze time |
| PC-3, check the synthetic export | Open `public/synthetic/raw/fixtures/manifest.json` in the data folder. Seed 11: 1,116 orders, 887 rows in the first file and 910 in the second, 1,797 together, the number that Stage 1 reads | `trace export` |
| PC-4 and PC-11, the peak window | `stage1 report` names the window, `11-12` | `trace peak`: the orders per month and the chart (`PANEL_COMMENTS.md`, Section 3) |

### Without the `trace` commands

These show the same facts today, with counts and no removed rows:

```bash
python -m clvpipe stage1 intake --dataset synthetic   # columns, statuses, months
python -m clvpipe stage1 run --dataset synthetic      # one line per rule with its count
python -m clvpipe stage1 report --dataset synthetic   # ledger, counts, splits
```

## 5. Stage 2: what each step makes

Expected output with seed 11, run on `c172101`. The Seasonality row was run later, on `638a3bc`. The pipeline code of the two commits is the same.

| Step | Makes | Expected | Command |
|---|---|---|---|
| Gate (CDNOW) | 30 checks of the group's code against published values | 30 of 30 passed | `trace gate` |
| Fit | Parameters per model and split | Table below. MBG/NBD is off: 25.4% of customers have no repeat purchase, under the 40% trigger | `trace fit` |
| Independence | Correlation of frequency and spend | Reporting r = -0.0683, passed | `trace fit` |
| Validate | Forecast against actual, 2023 | MAE: Pareto/NBD 1.9563, BG/NBD 2.0302, persistence 1.2797 | `trace validate` |
| Freeze | One model, written once | `pareto_nbd`, the lowest MAE of 2 converged models | `trace freeze` |
| Report | Forecast against the sealed 2024 data | MAE: Pareto/NBD 1.2331, persistence 1.0000 | `trace report` |
| Seasonality | Actual and expected per month of the peak season | Adversarial split: November 2024 has 55 actual and 17.94 expected (ratio 3.066, gap 2.606), December 50 and 17.64 (ratio 2.834, gap 2.374). Reporting split, all months: 142 actual and 308.91 expected (ratio 0.460). Run on `638a3bc`, 31 December | `trace seasonality` |
| Deploy | Forecast for 30 days, 90 days, 12 months, spend and CLV | 258 customers. Expected purchases: 28.1 in 30 days, 82.4 in 90 days, 302.1 in 12 months. Spend and CLV for 203 customers; 12-month CLV total PHP 275,466.19 at 7.0549% a year | `trace deploy` |

| Model | Selection fit | Reporting fit |
|---|---|---|
| Pareto/NBD | converged | converged |
| BG/NBD | converged | **did not converge**, shown and marked |
| Gamma-Gamma (spend) | converged | converged |

**55 customers have no CLV** in the deploy report. They have no repeat purchase, so the spend model has nothing to learn from (258 minus 203).

With seed 7, Gamma-Gamma converges on neither split and BG/NBD on neither split, so spend and CLV are not available. That is why the plan proposes seed 11.

**Prepare this answer.** On the synthetic data the simple baseline has the lower error: persistence has MAE 1.0000 and the chosen model 1.2331. The report says so itself. The panel will ask. The answer has two parts: synthetic data tests the software and not the model, and the real comparison is in the recorded runs, which the group must know by heart.

### The four `trace` commands from the gate to the freeze

They read the recorded tables only: they fit nothing, compute no score and do not read the raw export.

| Command | Runs on | Needs first | Tables |
|---|---|---|---|
| `trace gate` | `cdnow` only | `stage2 gate` | `checks` |
| `trace fit` | Every dataset except `cdnow` and `orii_bench` | `stage2 fit` | `fits`, `params`, `starts`, `trigger`, `independence` |
| `trace validate` | The same | `stage2 validate` | `metrics`, `classification`, `forecast` |
| `trace freeze` | The same | `stage2 freeze` | `candidates`, `choice` |

- **Before the step has run,** the command stops with exit code 3, names the command to run and writes no file.
- **Before the freeze,** `trace validate` on a public or seller dataset shows the scores, and only the number of the customer forecasts. After the freeze it shows each forecast beside the actual. Synthetic data shows both at any time.
- **After the freeze,** `trace fit` and `trace validate` show the runs that the freeze names, even when a newer run exists.
- **The files** go to `reports/trace/<run ID>/` of the run that the trace shows. For these commands that is a Stage 2 run, not the Stage 1 run. The one exception is the short-tier note of `trace validate` (Section 7).
- **The link between the steps:** the `Output` line of one command and the `Input` line of the next hold the same content code, from `trace rfmt` to `trace freeze`. The three commands below carry the code of `trace freeze`.

### The three `trace` commands after the freeze

They read the recorded tables only, and `trace deploy` also reads the settings file of its run. None of them opens the sealed file.

| Command | Runs on | Needs first | Tables |
|---|---|---|---|
| `trace report` | Every dataset except `cdnow` and `orii_bench` | `stage2 report` | `metrics`, `classification` |
| `trace seasonality` | A dataset with an adversarial split: `synthetic` and a long-tier seller | `stage2 seasonality` | `gap` |
| `trace deploy` | Every dataset except `cdnow` and `orii_bench` | `stage2 deploy` | `features`, `unvalidated_deployment_forecast`, `unvalidated_totals` |

- **`trace report` shows no customer.** The actual count of each customer on the reporting holdout is in the sealed file only. The status column marks the chosen model, and a fit that did not converge or was skipped.
- **`trace deploy` says "unvalidated deployment forecast"** in its title, its first note and the name of the forecast table. Its totals are those of `stage2 deploy-report`.
- **When the spend model did not converge,** the totals show "not available", a note gives the recorded reason, and the spend and CLV cells of the customers are empty. They are never 0. With seed 7 the reason is `fit did not converge`.
- **On a seller dataset,** `trace seasonality` and the `features` table of `trace deploy` show the number of rows only, because SD-127 does not list their columns.
- **Which run is shown:** `trace report` needs the newest report run to have succeeded. `trace seasonality` and `trace deploy` show the newest run that succeeded, as `stage2 deploy-report` does.

## 6. Order of the demo

Each step takes the same five moves: say the function, point at its input and the step that made it, run the command, open the Excel file, show the same numbers in the UI. Then say "this output is the input of the next step".

Stage 1 runs live in the UI (seed 11, port 8501), because the panel asked to see the changes from the moment the program starts. The terminal then shows the same run with `trace`. If the UI fails, `stage1 run` in the terminal takes its place.

| Part | Shows | Presenter | Folder |
|---|---|---|---|
| 1 | Raw Excel, then build and run in the UI: the hash and each rule tick with their counts | Ecie | live |
| 1b | `trace calls-stage1`: the whole path of that run on one screen, before any detail | Ayes | live |
| 2 | Open each step in the UI beside its command: `trace read`, `canonical`, `hash`, `r1` to `r5` | Ecie | live |
| 3 | `trace occasions`, `trace splits`, `trace rfmt` | Ayes | live |
| 4 | `trace journey`: one order from the Excel row to a customer | Ayes | live |
| 5 | `stage2 gate` live, then `trace gate` | Ayes | live |
| 6 | `trace gate --dataset cdnow` again, in this folder: its run ID is the one that `trace fit` names. Then `trace fit`, `trace validate`, `trace freeze` | Andre | data |
| 7 | `trace report`, `trace seasonality`, `trace deploy` | Andre | data |
| 8 | Results of the real datasets from the recorded runs: Online Retail II and Pakistan, then `ato` and `joenel` (Section 8) | Ecie, on the custodian laptop | seller |

**`trace calls-stage1` comes after part 1 because it needs a finished run.** Make the terminal at least 111 columns wide, because a narrower one leaves out the last columns. It runs Stage 1 again in a temporary folder, checks that the result equals the newest run, and writes `calls_stage1.json` and `calls_stage1.xlsx` into the trace folder of that run. A new run has a new folder, so run the command again after every new Stage 1 run. If it stops with exit code 4, it has written nothing: run it once more, and if it stops again, run `stage1 run` and then the command.

> Changed 30 December: `trace calls-stage2` is cut for the redefense. All three members agreed on pull request 97.

**Prepare this answer,** for the question why Stage 1 has the function calls and Stage 2 does not: "PC-12 asked to see the data change through the five preprocessing steps, so Stage 1 also lists its data functions in the order they ran. Each Stage 2 step has its own trace with its tables and the functions behind it. We tested recording on the Stage 2 fit, and the total time stayed about the same, so speed was not the reason. We did not build it because the comment did not ask for it, and our rules allow the temporary recorded run for Stage 1 only. The pipeline's own report, seasonality and deploy steps also read the sealed holdout, which the trace may not open."

If the panel asks for figures: `stage2 fit` took 1,240 s plain and 1,241 s recorded, one run each, both at the same time on Andre's laptop with seed 11 (`docs/notes/2026-12-29-rd-9-function-calls.md`). The two long fits hide the cost: the four short ones went from about 27 s to about 61 s. The 5 minutes in Section 2 is the time on a cloud machine. The rule on the temporary recorded run is SD-126, point 7.

If the UI stops, continue in the terminal. If the terminal stops, open the Excel files of the last run in `reports/trace/`.

## 7. Online Retail II and Pakistan

The same commands work with `--dataset online_retail_ii` and `--dataset pakistan`. They were not run while writing this file, because the public files were not available on that machine. The first dry run adds their counts here. Known differences:

- Both are in the short tier: Online Retail II has 24 complete months and Pakistan 25. They have no selection origin and no seasonality step, and the model is chosen and scored on the same months. The report marks this.
- `stage2 validate` does not run on them. `trace validate` writes a note that says so and ends with exit code 0. The note is in the folder of the Stage 1 run that built the splits.
- `trace freeze` shows the candidates and the rule. Before `stage2 report` it says that no model has been chosen yet. After it, it shows the choice and the scores of that run, so its content code changes. Run `trace freeze` again after `stage2 report`, and before `trace report` and `trace deploy`.
- `trace report` shows the run that chose the model and states the limitation. `trace seasonality` writes a note that there is no adversarial split and ends with exit code 0.
- The raw file of Online Retail II has 1,067,371 rows, more than one Excel sheet can hold, so the trace writes at most 50,000 rows a sheet and gives the full count.

## 8. Seller results

> Changed 23 December: the panel sees the sellers' results, Stage 1 and Stage 2. Ayes confirmed on 23 December that the NDAs cover it (SD-127).

By hand, by the custodian, in a plain terminal, with the network off. Never in a Claude session. The rules are SD-116 to SD-119, SD-124 and SD-127.

**Before the day, on the custodian laptop.** Copy the results of the recorded runs into a folder of their own. The guard asks for the dataset ID each time.

```bash
# Ayes's recorded runs are in ~/clv-local-demo: set CLV_DATA_DIR to it, and CLV_SECRETS_DIR to
# the secrets folder that was used with it. On another laptop, unset both for the default folders.
export CLV_CUSTODIAN=1                # this terminal only
mkdir -p ~/clv-redefense-seller ~/clv-redefense-seller-secrets
python -m clvpipe.demo extract --dataset ato --to ~/clv-redefense-seller
python -m clvpipe.demo stage2-extract --dataset ato --to ~/clv-redefense-seller
```

Repeat the last two lines with `--dataset joenel`. When RD-5 and RD-6d are on `main`, also run `trace r1` to `r5`, `trace validate` and `trace deploy` for each seller, then the copy command of RD-6d, `demo trace-extract`.

`demo trace-extract` is a new command on real data, so it needs the Real Data Protocol review (SD-118; Andre reviews under FX-1 condition 7, unless the group names another member) before its first run on `ato` or `joenel`. The review of `stage2-extract` is still open too (`FREEZE_EXCEPTION.md`, "Dates and outcome", pull request 36), so it is done before the block above runs.

**On the day.** The viewer needs neither the raw export nor the key:

```bash
export CLV_DATA_DIR=~/clv-redefense-seller CLV_SECRETS_DIR=~/clv-redefense-seller-secrets
python -m clvpipe.demo --server.port=8503
```

Press "Seller results" on the first page and choose the seller. Show in this order:

| # | What the panel sees | Works today |
|---|---|---|
| 1 | The Stage 1 report: rows removed by each rule, orders, occasions, splits | Yes, pull request 36 |
| 2 | Each customer by hash prefix: `x`, `t_x`, `t_cal`, `m_x_amt` | Yes, pull request 36 |
| 3 | The Stage 2 report: the chosen model, the parameters, the errors beside the baselines | Copied today, shown after RD-6d |
| 4 | Forecast beside actual, per customer | After RD-6d |
| 5 | Expected purchases, spend and CLV, per customer and in total, labelled "unvalidated deployment forecast" | After RD-6d |

- Say what a hash prefix is: the username is replaced while the file is read, and it is stored nowhere after that.
- Never on screen: a row of the export, a username, name, phone, address, order ID or province. To show rows before and after a rule, use the synthetic data.
- Only the panel and the three members are in the room. No photos and no recording.
- If the page fails, run `python -m clvpipe stage1 report --dataset ato` and `stage1 check --dataset ato` in the custodian terminal, as SD-116 allows, and show the Stage 2 totals in the deck. Do not run a Stage 2 command on the day: it records a new run.
- Delete `~/clv-redefense-seller` and `~/clv-redefense-seller-secrets` with the export, on the day that SD-128 sets, and record it.
- On the same day delete the `reports/trace/` folder of each seller dataset, in the folder of the recorded run too (SD-128 point 6).
- Download nothing from the viewer for a seller (SD-127 point 8).

The two copy commands and the first page were tried on 23 December with synthetic data in place of a seller. The first real try is on 4 January, by the custodian.

## 9. Dry-run record

| Check | Ayes | Ecie | Andre |
|---|---|---|---|
| Clean clone on the tag, `git status --short` prints nothing | | Not yet: `main` `11c7994`, clean, no tag yet | Not yet: 5 Jan from a clean clone, 6 Jan on the tag |
| Steps 1 to 14 finish with exit code 0 | | Yes, 30 Dec, apart from row 6 as written then (D5, fixed in #104) | Yes, 30 Dec |
| Every count in Section 4 matches | | Yes, 30 Dec | Yes, 30 Dec |
| Every `trace` step shows the same numbers in terminal, Excel and UI | | Stage 1: yes. Stage 2: terminal and Excel; the Stage 2 trace in the UI waits for RD-6c | 30 Dec: yes for `export`, `read`, `canonical`, `hash` and `r1` to `r5`. On 3 Jan: the other Stage 1 steps, and Stage 2 in terminal and Excel; the Stage 2 trace in the UI waits for RD-6c |
| Fit time on this laptop | | 442 s (7 min 22 s) | 1,126 s (19 min) |
| Seasonality time on this laptop | | 1,131 s (19 min) | 3,402 s (57 min) |
| Works with the network off | | Yes. Excel downloads need a private window (D4, checked 1 Jan in #104) | Yes, 30 Dec |
