# Stage 1 frame contracts: the canonical frame and the loader protocol

This file states two contracts that cross from S1.3 to S1.4, S1.5 and the loaders of S1.8. Hand-off H-07 of the dependency register asks for the canonical frame in a repository file before code builds on it, and hand-off H-08 asks for the loader protocol that every loader follows. Until now both lived only in the Stage 1 build specification, Sections 4.3 and 4.4, which is not in the repository. A change to either contract is agreed at the review of the increment that produces it. Section 5 adds the frames that S1.5 hands to S1.6, S1.7 and S1.8c (H-11).

## 1. The canonical frame (S1.3 to S1.4)

For loaders that use shared intake, `stage1.loaders.<name>.load(cfg)` returns a
`CanonicalBatch` whose `frame` is the canonical frame. It holds one row for every export line
whose mapped cells are not all empty. Nothing in it is cleaned: rules R1 to R4 of S1.4 remove
rows, and each removal is counted in the ledger. CDNOW's separate occasions contract is in
Section 3.

| Column | Type in memory | Values |
|---|---|---|
| `order_id` | text (`object` dtype) | 1 to 64 characters, or `None` when the cell is empty; R1 removes the row |
| `customer_key` | text (`object` dtype) | 64 lower-case hexadecimal characters, or `None` when the username is empty after normalization; R1 removes the row |
| `order_timestamp` | text | `YYYY-MM-DDTHH:MM:SS`, local time in `dataset.timezone`, without a zone |
| `order_status` | text | `completed` or `removed`; R2 removes `removed`. `None` only in a row that R1 removes |
| `quantity` | `Int64` | any integer; zero and negative values pass to R4 |
| `line_net_value` | `Int64` | minor units; zero and negative values pass to R4 |
| `sku_id` | text | or `None` |
| `product_category` | text | or `None` |
| `returned_quantity` | `Int64` | 0 or more, or null |
| `platform_voucher_value` | `Int64` | minor units, 0 or more, or null |
| `seller_voucher_value` | `Int64` | minor units, 0 or more, or null |
| `bundle_discount_value` | `Int64` | minor units, 0 or more, or null |
| `coin_cashback_value` | `Int64` | minor units, 0 or more, or null |
| `card_discount_value` | `Int64` | minor units, 0 or more, or null |
| `delivery_province` | text | from a province-level column only (D1.10), or `None` |
| `order_completed_timestamp` | text | as `order_timestamp`, or `None` |
| `_src_file` | `int64` | index of the source file in sorted order across the dataset's files; each archive member counts as one file |
| `_src_sheet` | text | the sheet name of a workbook, or `None` for a text file |
| `_src_row` | `int64` | 1-based row number in the source sheet or file, title rows and the header included |

Rules of the frame:

1. The columns come in the order above, and every one is always present. A recommended field that the column map lacks, or that some file lacks, is an all-null column, and its dependent is listed in `report.features_disabled` (build specification Section 4.3).
2. No frame has a `username` column or any column outside this table. The column names contain none of the personal-data words that T1.14 checks.
3. Text columns hold Python `None` for a missing value, so `customer_key is None` is the R1 test. `Int64` columns hold `pd.NA`. In a row whose `order_id` or `customer_key` is `None`, the other required fields may be empty too (`None` or `pd.NA`), because R1 removes that row before any other rule reads it (SD-52). In every other row the required fields are filled; an empty `quantity` or `line_net_value` that reaches R4 is refused (SD-76). `order_status` holds `completed` or `removed` in every row that R1 keeps, and in every row when the status map lists `""`: an empty status cell is then the raw status `""`, which a status map may list under `removed` only, so R2 removes the row. Under a map that does not list `""`, an empty status cell is refused, except in a row that R1 removes, where it stays `None` (SD-52, SD-86). A username equal to a marker of the column map's `empty` option, such as `#N/A` in the `pakistan` map, is `None`, so R1 removes the row (SD-104).
4. `frame.attrs["money_levels"]` maps each money column that the column map resolves to `line` or `order`. S1.5 takes an `order` value once per order, not once per line.
5. Exact duplicates of a canonical line stay in the frame, including those from two exports whose date ranges overlap. R3 removes them, and `_src_file` lets R3 count duplicates inside one file apart from duplicates across files: R3 keeps one ledger row, and a counts-only log line gives the split (SD-77).
6. `line_no` is assigned after R4, as the 1-based rank within `order_id` ordered by (`_src_file`, `_src_sheet`, `_src_row`); S1.4 moved it from after R3 (SD-69). The three helper columns are never written to a table.
7. Money follows SD-4 and SD-72. `line_net_value` holds deal price times quantity. Every seller-funded discount is subtracted once in `order_header.value_minor` (S1.5), whatever its level: a field of level `order` once per order, a field of level `line` as the sum of its lines. K-8 records how this departs from the Stage 1 SPEC.

## 2. The field report

`CanonicalBatch.report` is a `FieldReport` with counts and labels only:

| Field | Meaning |
|---|---|
| `files` | one entry per sheet or text file: `rel_path`, `file_sha256`, `sheet`, `rows_read` |
| `present` | canonical fields that resolve in every file, `username` included |
| `features_disabled` | dependents of missing recommended fields, sorted |
| `warnings` | one line per missing recommended field |
| `money_cells_rounded` | money values that rounding to the minor unit changed (SD-11) |
| `case_fold_collisions` | how many keys would merge if usernames were also case-folded (D1.3) |
| `status_counts` | raw status label to row count, the empty status under `""` when the status map lists it (SD-86); otherwise a row without a status, which R1 removes, is not counted |

## 3. The loader protocol (S1.3 to S1.8)

Every loader module that uses shared intake exposes

```python
def load(cfg: DatasetConfig, *, config_dir: Path | None = None) -> CanonicalBatch
```

`stage1/loaders/__init__.py` holds the shared parts:

| Name | Job |
|---|---|
| `CanonicalBatch(frame, report)` | the return value of loaders that use shared intake |
| `Loader` | the protocol above |
| `intake(cfg, column_map, status_map)` | the shared sequence: custodian guard, dataset key, declared-coverage check, export files, `formats.read_export` for each file, `canonical.to_canonical` |
| `check_declared_coverage(cfg)` | refuses declared ranges that leave a gap (SD-16) |
| `get_loader(cfg)` | returns the `load` of the module named by `cfg.loader` |

A public loader (S1.8) reads its maps with `config.load_column_map` and `config.load_status_map`, calls `intake`, and adds only what its source needs, such as the benchmark cut of `orii_bench`. It registers its module name in the `_MODULES` table of `stage1/loaders/__init__.py`; `get_loader` refuses a loader name that is not there with a `ConfigError` (its message still names S1.8). Since S1.8b every loader that a dataset config names is registered: `shopee`, `online_retail_ii`, `pakistan` and `cdnow`.

The Online Retail II loader (S1.8a) serves `online_retail_ii` and `orii_bench`. It returns an `OnlineRetailBatch`, a subclass of `CanonicalBatch` with two counts: `non_product_lines`, the frame's lines with a non-product stock code (D1.11, SD-81), and `rows_outside_cut`, the rows that the `orii_bench` cut leaves out (D1.16, SD-79). The frame is the canonical frame of Section 1, cut to the benchmark days for `orii_bench`; the field report describes every row read, before the cut (SD-80).

The Pakistan loader (S1.8b) serves `pakistan`. It returns a `PakistanBatch`, a subclass of `CanonicalBatch` with `months`, the `MonthsInfo` of Section 5.3 computed from the frame right after intake, before cleaning (D1.4, SD-78, SD-87). The frame and the field report are those of Sections 1 and 2. `pakistan.list_statuses(path, cfg)` lists every raw status of one file with its count, through the same reader (SD-83).

CDNOW is the exception: it bypasses canonical intake and cleaning and returns a frozen
`CdnowBatch(occasions, months)`. Its `occasions` frame follows c44: one row per customer-day,
with `occasion_id` assigned after sorting by (`occasion_date`, `customer_key`), hashed
`customer_key`, midnight `occasion_date`, integer `value_minor`, raw-row `n_orders`,
`n_orders_discounted`, and the five discount sums. CDNOW has no `line_item` or
`order_header` rows; S1.7 writes `orders` and `holdout_orders` from these occasions. Its
`MonthsInfo` records the 18 complete published months from 1997-01 through 1998-06, tier
`gate`, and coverage 1997-01-01 through 1998-06-30. The CDNOW loader verifies the configured
file hash before parsing, uses the dataset key and shared username hashing for sample IDs,
and does not build RFM-T or holdout statistics; S1.7 calls `rfm_t` for the gate split.

## 4. To agree

| Item | Increment | When |
|---|---|---|
| The columns, types and missing-value forms of Section 1 | S1.4 | S1.4 plan review, 26 Nov |
| SD-4 and the meaning of `money_levels` | S1.5 | S1.5 plan review (H-10); answered in S1.5 by SD-4 accepted, SD-71, SD-72 and K-8 in `DECISIONS.md` |
| The loader protocol of Section 3 | S1.8a, S1.8b, S1.8c | S1.3 pull request review |
| The order header frame, the occasions frame and `MonthsInfo` of Section 5 (H-11) | S1.5 | S1.5 pull request review; the S1.6, S1.7 and S1.8c drivers confirm. S1.7 accepts it with the value range of SD-74 |

## 5. The S1.5 frames (S1.5 to S1.6, S1.7 and S1.8c)

Hand-off H-11 asks for the frames that S1.5 produces in this file, as H-07 did for the canonical frame. They come from `stage1/occasions.py` and `stage1/months.py`, in the order of a run given in `occasions.py` (SD-71): coverage from every parsed order date (`months.observed_dates`, SD-78), R1 to R4, `build_order_header`, `apply_r4_orders`, complete months, R5, the orders whose lines R5 kept, and `build_occasions`. The S1.9b runner chains them.

### 5.1 The order header frame

`occasions.build_order_header(li, level_map)` returns one row per `order_id`, sorted by `order_id`, with the columns of the `order_header` table except `run_id`, which the writer adds:

| Column | Type in memory | Values |
|---|---|---|
| `order_id` | text | as in the line items |
| `customer_key` | text | the one key of the order's lines |
| `order_ts` | text | `YYYY-MM-DDTHH:MM:SS`, local time, the earliest time of the order's lines, which all fall on one local day (SD-73) |
| `order_date` | text | `YYYY-MM-DD`, the first ten characters of `order_ts` |
| `n_lines` | `int64` | 1 or more |
| `value_minor` | `int64` | the sum of `line_net_value` less every seller-funded discount, each taken once, of either level (SD-4, SD-72, K-8); 0 or less only before `apply_r4_orders` |
| `platform_voucher_minor`, `seller_voucher_minor`, `bundle_discount_minor`, `coin_cashback_minor`, `card_discount_minor` | `int64` | 0 or more: a field of level `order` taken once, of level `line` summed, missing from the map 0 |
| `is_discounted` | `int64` | 1 when any of the five is above 0, else 0 |

### 5.2 The occasions frame

`occasions.build_occasions(oh)` returns one row per (`customer_key`, local order date), in the columns and order of the CDNOW loader's occasions (SD-74):

| Column | Type in memory | Values |
|---|---|---|
| `occasion_id` | `int64` | 1 to n after sorting by (`occasion_date`, `customer_key`) |
| `customer_key` | text | 64 lower-case hexadecimal characters |
| `occasion_date` | `datetime64`, no zone | the local order date at midnight (D1.5, D1.14) |
| `value_minor` | `int64` | above 0, the sum of the orders' `value_minor` |
| `n_orders` | `int64` | orders on that customer-day |
| `n_orders_discounted` | `int64` | those with `is_discounted`, 0 to `n_orders` |
| the five `_minor` discount columns | `int64` | sums over the orders |

The CDNOW loader's occasions share these columns and types but not this value range: their `value_minor` may be 0, because SD-66 keeps CDNOW's zero-value purchases (SD-74). S1.6's `rfm_t` reads `customer_key`, `occasion_date` and `value_minor`. S1.7 splits these rows into `orders` and `holdout_orders`; the `occasion_id` is fixed before the split, so it is unique across the main and sealed files.

### 5.3 `MonthsInfo`

`months.months_info(coverage, tz, *, role=None)` returns a frozen `MonthsInfo` whose fields have the names and order of the CDNOW loader's (SD-75): `first_complete_month` and `last_complete_month` (`YYYY-MM`, or `None` when no month is complete), `n_complete_months`, `tier` (`long`, `short`, `too_short`, `gate`, or `none` for a benchmark cut, SD-82), `coverage_basis`, `coverage_start` and `coverage_end` (dates). `L` is `n_complete_months`. `months.record_months(conn, info)` writes these fields into the file's `dataset` row (SD-37).
