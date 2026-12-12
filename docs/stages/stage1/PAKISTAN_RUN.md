# Testing and running Stage 1 on the Pakistan dataset

A short guide for a member who runs `pakistan`: put the downloaded file in place, test the branch, run Stage 1 and check the result. The dataset is public (role `comparison`), so no custodian prompt applies. Its decisions are SD-84 to SD-86 and SD-104 in `DECISIONS.md` Section 14, and the change is recorded in `docs/notes/2026-12-12-s1.8b-pakistan-maps.md`.

## 1. What you need

- The `clv-thesis` environment (CONTRIBUTING Section 2): `conda activate clv-thesis`, then `pip install -e . --no-deps` in the clone.
- A clean checkout of the branch or commit you test. A run records the commit and refuses uncommitted changes (`DirtyTreeError`).
- The file `Pakistan Largest Ecommerce Dataset.csv` from Kaggle, "Pakistan's Largest E-Commerce Dataset" (zusmani). It is about 100 MB and holds 584,524 rows.

## 2. Put the file in place and check it

The data folder is `~/thesis-data` unless `CLV_DATA_DIR` names another one. It must be outside the clone.

```bash
mkdir -p ~/thesis-data/public/pakistan/raw
cp "<download folder>/Pakistan Largest Ecommerce Dataset.csv" ~/thesis-data/public/pakistan/raw/
```

Compare the file's SHA-256 with the hash in `config/datasets/pakistan.yaml`, which starts `aa1344e8dde4`. Run this from the clone; it prints `match` or `DIFFERENT`:

```bash
want=$(grep sha256 config/datasets/pakistan.yaml | tr -d ' "' | cut -d: -f2)
have=$(sha256sum ~/thesis-data/public/pakistan/raw/"Pakistan Largest Ecommerce Dataset.csv" | cut -d' ' -f1)
[ "$want" = "$have" ] && echo match || echo DIFFERENT
```

On macOS use `shasum -a 256` in place of `sha256sum`. If it prints `DIFFERENT`, the file is another version of the dataset: download it again and do not edit the hash in the config.

## 3. Test

Run these from the clone, in order. Each line says what a pass looks like.

| Command | Pass |
|---|---|
| `ruff format --check . && ruff check . && lint-imports` | clean; 3 contracts kept |
| `pytest -q -m "not local_data"` | no failure; the skips are public files that are not downloaded |
| `pytest -q tests/stage1/test_t1_12_status.py tests/stage1/test_t1_24_pakistan.py` | no failure, nothing skipped once the file is in place |
| `pytest -q -m public_data tests/stage1/test_t1_24_pakistan.py` | 2 passed: the 17 raw statuses, and the load with its counts |

The last line is the check on the real data. `the_downloaded_file_covers_july_2016_to_august_2018` loads the file and checks the counts in Section 5. If it is skipped, the file is not where Section 2 puts it; the skip message names the path it expects.

## 4. Run

```bash
python -m clvpipe stage1 intake --dataset pakistan    # reads, maps and hashes in memory; writes nothing
python -m clvpipe stage1 run --dataset pakistan       # the full Stage 1 run
python -m clvpipe stage1 check --dataset pakistan     # the post-run checks, read-only
python -m clvpipe stage1 report --dataset pakistan    # prints the report of the newest run
python -m clvpipe stage1 crosscheck                   # one dataset per main file, for every public dataset
```

Leave out `--seed` so the run uses the seed of the config. `intake` is a quick first look: it prints the row count, the fields found and the 17 status counts, and stops on the first problem without writing anything.

A run takes about a minute and needs about 1 GB of memory. It writes only under `~/thesis-data/public/pakistan/`:

| Path | What it is |
|---|---|
| `pakistan.sqlite` | the main file: cleaned lines, orders, occasions, the calibration features, the ledger and the run row |
| `pakistan_holdout.sqlite` | the sealed holdout file; only `stage1.splits` writes it and only `stage2.holdout` reads it |
| `pakistan.key` | the dataset's hashing key; keep it with the main file, since a rerun needs it |
| `reports/stage1_run.md` and `.json` | the aggregate report, counts only |

Running `stage1 run` again replaces the build. Do not delete `pakistan.key` while `pakistan.sqlite` exists: the run then refuses, so that a lost key is restored from backup and not silently replaced.

## 5. What a correct run shows

| Item | Expected |
|---|---|
| Rows read | 584,524 |
| Coverage | 2016-07-01 to 2018-08-28, observed |
| L and tier | 25, `short` (Table 3.7 says 30; SD-84 corrects it, C-38) |
| Split | one `reporting` split: calibration 2016-07-01 to 2017-07-31, holdout 2017-08-01 to 2018-07-31, 13 + 12 months |
| Peak window | `n/a`: the calibration holds no whole calendar year (SD-6, SD-98) |
| Status counts | 17 values; `complete` 233,685, `received` 77,290; the empty status shows as `""` with 15 |
| R1 | 11 rows, the `#N/A` customers (SD-104) |
| R2 | 273,539 rows, every status but `complete` and `received` (SD-85, SD-86) |
| `stage1 check` | every line starts with `ok`; the coverage line reads `L = 25, tier short` |

R1 and R2 come from the counts of the S1.8b trial, and the `public_data` test checks them; it passed on the downloaded file on 12 December 2026 (pull request 55). Later counts (R3, R4, R5, customers) are read from the report, not from this guide.

## 6. When something stops

| Message | Cause | What to do |
|---|---|---|
| `files.0.sha256 ... does not match the bytes of` | another version of the file | Section 2: download it again |
| `The working tree has uncommitted changes` | the clone has changes | commit or stash them; `--allow-dirty` is only for a trial and is recorded in the run row |
| `Unmapped order status values: ...` | a status the map does not list, so not the checked file | check the hash; never add a value without a group decision (D1.2) |
| `Could not parse order_status in 15 rows` | a checkout without this change | update the branch; `config/status_maps/pakistan.yaml` must list `""` |
| `Key file problem for pakistan` | the key is missing or unreadable while the main file holds customer keys | restore `pakistan.key` from backup, or remove both `pakistan.sqlite` files to rebuild |
| `The Pakistan dataset is not downloaded: ...` (a test skip) | the file is not in the data folder | Section 2 |

## 7. For the recorded runs

The runs that G1 cites are made on a fresh clone of `backend-lock` (SC-1), with nothing passed but `--dataset`. Record the run ID, the first 12 characters of each report hash (SD-89) and the commit, in the forms of "How to record evidence" in the Stage 1 checklist. Report figures go into the pack from the report, never from this guide.
