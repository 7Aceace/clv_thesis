# Stage 1 decisions recorded in S1.1, S1.3, S1.8c, S1.4, S1.5, S1.8a, S1.8b, S1.7, S1.9a, S1.9b and C1

This file records decisions that Stage 1 increments depend on or create; Sections 2 to 7 are S1.1, Section 8 is S1.3, Section 9 records the CDNOW loader decisions of S1.8c, Section 10 is S1.4, Section 11 is S1.5, Section 12 is S1.8a, Section 13 closes C-01 for S2.1, Section 14 is S1.8b, Section 15 is S1.7, Section 16 is S1.9a, Section 17 is S1.9b, Section 18 is C1, the local data shown at the 50 percent defense, and Section 19 is C1, the Shopee status labels of the first `ato` intake. Code cites these IDs in `Basis:` lines, and reviews check the code against them. The questions come from three places: the Stage 1 SPEC Decisions table (D1.n), the Stage 1 build specification proposals (SD-n) and its register of kit inconsistencies (K-n). Those sources are PDF and Word files, so the answers live here, as text that Git tracks and the pull request shows.

## 1. How a decision closes

A decision closes when it holds the choice, the date and three sets of initials (Stage 1 SPEC Section 6). Ayes recorded each choice below on 24 November 2026. Andre and Ecie initial in Section 7, in one of two ways:

1. fill in their row of Section 7 in a review commit on the S1.1 pull request, or
2. reply to the S1.1 N5 message with "a" and their initials, and Ayes fills in the row.

An objection names the ID and the reason in the pull request review. That decision reopens, and the increment stops on it until the group answers (WORKFLOW Section 5).

| Status | Meaning |
|---|---|
| Accepted | Recorded by the driver; initials of the other two members pending |
| Closed | Three sets of initials in Section 7 |
| Proposed | Recommended by the driver and not yet confirmed; code waits for it |

## 2. Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.7 | How is money stored? | The recommended default: INTEGER minor units in every Stage 1 table; currency units as REAL only from `rfm_t` onward, in columns ending `_amt` | SQLite has no exact decimal type, and a binary float cannot hold 2.55 exactly. Integer minor units are how payment systems store money, and STRICT tables check the type of every value | Every increment that writes a Stage 1 table; `rfm_t` (S1.6) converts to `_amt` | Closed |
| D1.9 | Are public datasets pseudonymized, and where do their keys live? | The recommended default: yes, with one key per dataset, kept in the public dataset folder | One key per dataset stops a customer from being linked across datasets. Every file passes the same 64-character `customer_key` CHECK. Development sessions never open the secrets folder | Public loaders (S1.3, S1.8); workstation setup | Closed |
| D1.15 | How many files does a dataset have? | The recommended default: a main file and a sealed holdout file for Stages 1 to 3; Stage 4 adds a production file | A separate file is a boundary that a test can verify by its hash. A flag column inside one file is one query away from a leak | Everyone | Closed |

## 3. Build specification proposals adopted in S1.1

| ID | Proposal | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| SD-1 | `core.sealed.open_sealed_reader` itself refuses without a freeze row and on a hash mismatch; `stage2.holdout` calls it | Adopted as written | The check sits at the only way in, so a second caller cannot skip it | S2.4a, S2.4b | Closed |
| SD-13 | New files: `core/config.py`, `core/hashing.py`, `core/logs.py`, `stage1/derive.py`, `stage1/integrity.py`, `stage1/commands.py`, `clvpipe/__main__.py`, empty Stage 2 to 4 packages | Adopted as written | Each job has one home, and `core` imports no stage | Everyone | Closed |
| SD-14 | Guard hardening: an empty blocked-variables file refuses; one confirmation per process; every local file open goes through the guard; unexpected errors on local datasets print no message text | Adopted as written | The guard fails closed, and a library message can quote a cell value | Everyone | Closed |
| SD-16 | Declared coverage per file; the union must be contiguous | Adopted with three precisions. A declared range includes both end dates. Two ranges are contiguous when the second starts on or before the day after the first ends. Overlaps are allowed, because R3 removes duplicate lines. S1.1 adds `declared_start` and `declared_end` to `FileSpec` and checks `declared_start <= declared_end`. The contiguity check and `CoverageGap` arrive in S1.3 with intake, because Section 4.5 makes a gap an exit-3 refusal at load rather than a configuration error | A missing week would make a month look complete | S1.3; S1.5 (coverage, D1.4) | Closed |

## 4. New decisions for gaps in the S1.1 contract

The S1.1 contract leaves these points open. Each choice follows common engineering practice, and the "Why" column names that practice. SD-41 to SD-44 come from the engineering review of the S1.1 branch on 24 November 2026 (review answers D4, D8, D6 and D9).

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-18 | Signatures follow the build specification Section 6, not the shorter forms in Stage 1 SPEC 4.1 (K-7). Core functions take a `DatasetConfig`, and the sealed functions also take the main connection. `db.open_main` also accepts a dataset ID string | Section 6 is the later text. A validated config passes once instead of being re-read, and passing the main connection makes the freeze check testable without a file on disk | Everyone | Closed |
| SD-19 | `ColumnMap` and `StatusMap` follow Section 4.2. A derivation name is plain text in `core.config` and is checked against `stage1/derive.py` in S1.3. Derivation arguments (`prefix`, `minuend`, `subtrahend`, `value`, `sources`) are named fields, so `extra="forbid"` still rejects a mistyped option. A status value listed under both `completed` and `removed` is a `ConfigError` | `core` imports no stage (Section 3.4) | S1.3, S1.8 | Closed |
| SD-20 | Role rules depend on `role`, not on a dataset ID. `split: false`, `r5: false` and a non-null `benchmark_cut` are allowed only for role `benchmark_cut`. `sha256` is required for roles `benchmark`, `comparison`, `gate` and `benchmark_cut`, and optional for `synthetic`. `declared_start` and `declared_end` are required for role `local` | SD-10 gives `orii_bench` that role. A rule keyed on a role survives a renamed dataset | S1.8 configs | Closed |
| SD-21 | `FileSpec.path` is relative and has no `..` part; otherwise `ConfigError` | Stops a config path from leaving `CLV_DATA_DIR` (path traversal) | Everyone who writes a dataset config | Closed |
| SD-22 | Configuration files are read with `yaml.safe_load` only | A full YAML loader can build arbitrary Python objects from a file | Everyone who reads YAML | Closed |
| SD-23 | `resolved_config` returns one dictionary with the keys `dataset`, `column_map`, `status_map` and `cli`, holding the whole dataset config, both maps and the command-line options | Any change that could alter an output changes `config_sha256` | Everyone who uses `run_context` | Closed |
| SD-24 | A `CLV_DATA_DIR` folder that does not exist is a `ConfigError` (exit 2). `data_dir()` and `secrets_dir()` read the environment on every call | A missing folder is a setup problem. Reading on every call lets tests swap folders | Workstation setup; tests | Closed |
| SD-25 | A folder in `FileSpec.path` expands to its own `.xlsx`, `.csv` and `.zip` files, not recursively, with the extension matched in any letter case, skipping names that start with `.` or `~$`, sorted by name | Excel leaves a `~$` lock file beside an open export; hidden files belong to the operating system | S1.3, S1.8 | Closed |
| SD-26 | The blocked-variables file holds one name per line. Blank lines and lines starting with `#` are ignored. The file counts as empty when no name remains | The usual reading of a one-name-per-line file. A file of comments only still fails closed | Every member's `~/.config/clvpipe/blocked_env` | Closed |
| SD-27 | `create_key` on a path inside the repository raises `KeyFileError` with the reason `the key path is inside the repository` | Section 4.5 lists that reason under `KeyFileError`, and T1.05 covers keys | S1.3 | Closed |
| SD-28 | `ensure_key` creates a key only while the main file is absent or holds no `order_header` row. A missing key for a main file that already holds customer keys raises `KeyFileError` with the reason `the key is missing but the main file already holds customer keys; restore the key from backup` | A silent new key re-keys every customer and breaks the link to earlier runs. Losing a key is a recovery event, never a silent rotation | S1.3; the custodian's backups | Closed |
| SD-29 | The key permission check (owner-only, `0o600`) runs on POSIX systems only | Windows has no owner, group and other mode bits; the pipeline runs under Linux, macOS or WSL 2. The rule matches how SSH treats private key files | Workstation setup (Section 6 of `CORE_INTERFACE.md`) | Closed |
| SD-30 | `open_main(create=False)` on a missing file raises the new class `MainFileMissing` (exit 2): `No main file for <dataset_id>. Run stage1 run first.` | No class in Section 4.5 fits. This is the only class S1.1 adds to that table | Stage 2 code that opens a main file read-only | Closed |
| SD-31 | When the repository is not a Git checkout, `git_state` raises `DirtyTreeError` with the text `The repository is not a Git checkout, so the commit cannot be recorded.` | Section 6.10 asks for the reason; the dirty-tree text stays exact | Runs from an exported archive | Closed |
| SD-32 | `run.started_at`, `run.finished_at`, `schema_version.applied_at` and `dataset.created_at` are UTC, written `YYYY-MM-DDTHH:MM:SSZ` | These are event times of the system, not times in the data, so D1.14 does not apply. Content hashes exclude them | Everyone who reads run rows | Closed |
| SD-33 | `logs.setup` attaches the redacting filter to the handler it installs, to every handler already on the root logger and to the root logger. Stage code gets loggers with `logging.getLogger(__name__)` and never adds a handler | A logger's own filters see only records logged on that logger, not records passed up from child loggers such as `clvpipe.stage1`. A handler added later carries no filter | Everyone who logs | Closed |
| SD-34 | After `os.replace`, the sealed writer also calls `fsync` on the dataset folder on POSIX systems | Without it, a crash can lose the rename | S1.7 | Closed |
| SD-35 | `CommandSpec` lives in `core/cli.py` with the fields `help: str`, `run: Callable[[argparse.Namespace], int]` and `needs_dataset: bool = True` (false for `crosscheck`). Registry keys are `(stage, step)` text pairs such as `("stage1", "run")` | `core.cli` defines the shape; each stage's `commands.py` fills it (Section 3.4) | S1.9b; Stage 2 commands | Closed |
| SD-36 | `repo_root()` walks up from the installed package to the first folder whose `pyproject.toml` names the project `clvpipe`. When there is none (a non-editable install), it raises `ConfigError`: `Invalid configuration in <package folder>: repo_root: no pyproject.toml of clvpipe above the package; install with pip install -e .` | Fail closed: without the repository root, the check that data stays outside the repository cannot run. The project-name check stops a stray `pyproject.toml` in a parent folder from passing as the root | Workstation setup | Closed |
| SD-37 | `dataset.coverage_start` and `dataset.coverage_end` become nullable, with the added check `(coverage_start IS NULL) = (coverage_end IS NULL)`. `register_dataset` writes the identity and description columns and `created_at`, and leaves coverage, months and tier NULL. S1.5 writes coverage for every basis under D1.4. The S1.9b post-run check requires coverage to be set after a successful run | `run_context` creates the `dataset` row before the loader reads any file, because `run.dataset_id` references it. Observed and published coverage is unknown at that moment. NULL marks a fact not yet known, as the schema already does for `tier` and the month columns, and avoids a placeholder date | S1.5, S1.7, S1.9b; the Stage 1 schema | Closed |
| SD-38 | When `register_dataset` finds an existing `dataset` row with another `dataset_id`, `role` or `file_kind`, it raises `IntegrityFailure` with the check name `dataset_identity`: `Integrity check failed: dataset_identity: file holds <dataset_id> (<role>, <file_kind>), expected <dataset_id> (<role>, <file_kind>)` | Table 3.13 states that datasets never mix, and `IntegrityFailure` is the class for a broken Table 3.13 rule. Dataset IDs are not personal data | T1.06; everyone who opens a file | Closed |
| SD-39 | A blocked-variables file that exists but cannot be read as UTF-8 text (a folder, no permission, other bytes) refuses with the condition text `the blocked-variables file cannot be read` | The guard fails closed with exit 3 and names the real problem, instead of stopping with an unexpected error (exit 5) | Every member's `blocked_env` | Closed |
| SD-40 | The sealed-import contract also lists `clvpipe.core.logs`, `clvpipe.core.errors` and `clvpipe.__main__` among the modules that may not import `clvpipe.core.sealed` | Appendix B left them out, so they could have opened the sealed file without breaking the contract (Section 3.4 rule 2) | Everyone; `pyproject.toml` | Closed |
| SD-41 | `db.connect` refuses a path under `data_dir()/local/<id>/` or in the secrets folder unless dataset `<id>` passed the guard earlier in the same process. The check runs before any file is opened or created, follows symbolic links, and needs neither folder to exist. The refusal is `CustodianRefused` with the condition `the file belongs to a local dataset that has not passed the guard in this process`. `connect` stays public; `paths.guarded_dataset` and `guard.is_confirmed` are added for the check | SD-14 says every local file open goes through the guard, and `connect` is the one function every open passes through. A check there enforces the rule at run time instead of relying on each member to remember it. This closes the `db.connect` item that Section 6 listed as open | Everyone who opens a SQLite file; tests that open local paths | Closed |
| SD-42 | `migrate` splits each schema script into statements with `sqlite3.complete_statement` and refuses a script that holds a top-level `BEGIN`, `COMMIT`, `END`, `ROLLBACK`, `SAVEPOINT` or `RELEASE`, before any statement runs: `Schema mismatch: the stage <n> script holds a transaction statement (<WORD>); migrate runs each script in one transaction`. The `BEGIN` and `END` of a trigger body are part of `CREATE TRIGGER` and pass | `migrate` runs a script inside one transaction so that a failure leaves no table behind. A `COMMIT` inside the script ends that transaction early, and the tables before it stay after a later failure | Every stage that adds a schema script (S2, S3, S4) | Closed |
| SD-43 | `paths.key_path` is the only place that builds a key path. It returns the folder resolved and the file name as written, after checking the fully resolved path against the repository. `core.keys` uses it and keeps no copy | Two copies of the location could drift apart, so the path that was checked and the path that was written would differ. Keeping the name unresolved lets `core.keys` see a symbolic link at the key path and refuse it (SD-27, SD-29) | `core.keys`; anyone who calls `paths.key_path` | Closed |
| SD-44 | `db.utc_now()` is public and is the one source of the SD-32 timestamp text. `core.db` and `core.registry` use it, and stage code that writes a `*_at` column calls it | One function fixes the format in one place, and Stage 2 and S1.9b need the same text | Everyone who writes a ledger time | Closed |
| SD-66 | Zero-value customer-day occasions are valid RFM-T purchases. `v1_amt` and `monetary_conv` may be zero in `customer_calib` and `customer_full`; `m_x_amt` remains positive when `x > 0` | SPEC 5 counts every CDNOW row as a purchase. Dropping its eight zero-value first purchases would change the published customer and x=0 counts; the current CDNOW data has no zero-valued repeat purchase | S1.6; Stage 1 schema copies | Closed |
| SD-99 | A zero value is valid only in a dataset of role `gate`, and the database refuses it elsewhere. `value_minor >= 0` in `orders` and `holdout_orders`, and triggers before insert and update on `orders`, `holdout_orders`, `customer_calib` and `customer_full` abort a zero `value_minor`, `v1_amt` or `monetary_conv` unless the file's one `dataset` row has role `gate`. `rfm_t` keeps its merged signature. This limits SD-66 to the gate | The merged checks refuse CDNOW's eight zero-value first purchases in `orders`, so no CDNOW main file can be written. 3.2.1.3 keeps the published 2,357-customer sample whole, and 3.2.3 keeps empty values out of every other dataset. SD-71 and SD-74 already keep zero orders out of the research occasions, so an `allow_zero_value` keyword in `rfm_t` would repeat a check; a trigger holds it in the database whatever code writes | `core/schema/stage1.sql` and `docs/stages/stage1/schema.sql`; T1.02; `build_splits` (S1.7) | Closed |
| SD-103 | `artifact.kind` also accepts `model_file`, a fitted model that a run saves: a NetCDF file (Stage 2) or a joblib file (Stage 3). These files go to `<dataset folder>/artifacts`, which `paths.artifacts_dir(cfg)` returns | 3.2.12 records the path, size and SHA-256 of these files, and the four earlier kinds leave no place for them. Stages 2 and 3 need the same folder, and one function keeps it in one place | `core/schema/stage1.sql` and `docs/stages/stage1/schema.sql`; `core/paths.py`; T1.02; S2.2 (T2.10); Stage 3 | Closed |
| SD-107 | A config of role `benchmark_cut` needs a non-null `benchmark_cut`, `split: false` and `r5: false`; otherwise `load_dataset_config` refuses it with `ConfigError`. SD-20 already keeps all three away from every other role | 3.2.5 sets the cut so that record counts match the published studies, and D1.16 gives it R5 off and no split. With R5 left on, `orii_bench` still runs and keeps 375,660 lines in place of 392,687, with no error; without the cut, the loader keeps the whole sheet. The runner reads `cfg.r5` and `cfg.split`, so the config must hold them | `core/config.py`; `config/datasets/orii_bench.yaml` already complies; S1.9b runner | Closed |
| SD-108 | The check of SD-28 covers every table of the main file that has a `customer_key` column, not `order_header` alone: `ensure_key` refuses to create a key while any of them holds a row | The gate dataset writes occasions only (SD-102), so its `order_header` stays empty. With the CDNOW key deleted, a rerun under the old check makes a new key without an error, and none of the 2,357 customers keeps their key. Reading the column, not a list of tables, also covers the tables of later stages | `core/keys.py`; S1.9b runner | Closed |

SD-66 carries the number SD-45 in pull request 11 and its commit; S1.3 holds SD-45 to SD-65 (Section 8.3). SD-99 limits SD-66 to the gate dataset. Ayes recorded SD-99 on 2 December 2026 (branch `fix/s1.1-zero-value-gate`, pull request 23), because S1.7 cannot write the CDNOW main file without it; it stands here because it changes the S1.1 schema. Ayes recorded SD-103 on 3 December 2026 (branch `fix/s1.1-model-file-kind`, group decision G9) for the same reason: S2.2 cannot record a saved model without it. Ayes recorded SD-107 and SD-108 on 5 December 2026 (branch `fix/s1.1-key-and-cut`), from the S1.9b plan review: the runner relies on both, and both change S1.1 code. SD-108 widens the check of SD-28, whose row keeps its signed text. SD-104 and SD-106 belong to S1.8b (pull request 21), which records SD-106 first, and SD-105 is kept for S1.9a, so this fix starts at SD-107.

## 5. Kit inconsistency found in S1.1

| ID | Inconsistency | Resolution |
|---|---|---|
| K-7 | Stage 1 SPEC 4.1 gives `open_main(dataset_id, readonly=False)`, `open_sealed_writer(dataset_id)`, `open_sealed_reader(dataset_id)`, `run_context(dataset_id, stage, step, increment, config, seed)` and `require_custodian(dataset)`. The build specification Section 6 passes a `DatasetConfig` and, for sealed files, the main connection | SD-18 |

## 6. Decisions still open after S1.1

These stay open and are listed here so that no one builds on an unrecorded answer. The question of the unguarded `db.connect`, listed here before the review, is closed by SD-41. D1.1, D1.2, D1.3, D1.10 and D1.13 left this list in S1.3 (Section 8.1), D1.4, D1.5 and D1.14 in S1.5, D1.11 and D1.16 in S1.8a, and D1.6 and D1.8 in S1.7; Section 8.5 lists what S1.3 leaves open.

| Item | Owner | Needed by |
|---|---|---|
| Short-tier selection versus the sealed boundary | Group (N5) | Before Tue 1 Dec |
| SD-9 versus C-35: when the raw export of the local dataset is deleted. Answered for the defense by SD-119 (Section 18.8): the export is kept until the defense, then deleted by each member; G1 passes on a gate exception for Stage 1 SPEC Section 9, item 7 (pull request 35) | Group | Before C1, Mon 30 Nov; answered 9 December 2026 |
| K-5 (location of `require_gate`) and K-6 (form of the code hash) | Ayes and Andre | S2.1c plan review |
| Rebuilding a main file after `SchemaDriftError`, or one left half-built by a killed process: `run_context` opens it with `create=True` and refuses it, so a rerun cannot start until the file is removed. The Stage 1 runner needs to own that rebuild (SD-8) | Ayes | S1.9b |

## 7. Sign-off

Each member initials every Accepted decision in Sections 2 to 5, or lists the IDs they object to. Proposed decisions take initials once they become Accepted.

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 24 Nov 2026; SD-66 and SD-99 on 2 Dec 2026; SD-103 on 3 Dec 2026; SD-107 and SD-108 on 5 Dec 2026 | none |
| Andre | Andre | 1 Dec 2026; SD-99 on 2 Dec 2026; SD-103 on 3 Dec 2026; SD-107 and SD-108 on 5 Dec 2026 | none |
| Ecie | Ecie | 2 Dec 2026; SD-99 on 2 Dec 2026; SD-107 and SD-108 on 5 Dec 2026; SD-103 on 7 Dec 2026 | none |

With all three rows initialled, every decision in Sections 2 to 4 is Closed. SD-66 was added on 29 November 2026, after Ayes initialled this section on 24 November; Ayes initialled it on 2 December, which closes it. SD-99 is added on 2 December 2026; Ecie and Andre initialled it the same day in comments on pull request 23. SD-103 is added on 3 December 2026; Ayes and Andre initialled it on 3 December, and Ecie on 7 December 2026 in a commit on branch `docs/g1-pack-prep`, which closes it. SD-107 and SD-108 are added on 5 December 2026; all three members initialled both the same day, in commits on pull request 30, which closes them.

## 8. Decisions recorded in S1.3 (25 November 2026)

Ayes recorded each choice below on 25 November 2026. They close the way Section 1 describes, with the S1.3 pull request and the sign-off table of Section 8.6.

### 8.1 Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.1 | What is the line monetary value? | The recommended default: the seller-revenue view, deal price times quantity minus seller-funded discounts. Platform vouchers, platform coins and card discounts do not reduce it, and shipping is excluded. The columns are confirmed against the seller's header (P0.2) | The value the seller keeps is the value a seller's customer is worth to them | S1.3 column map; S1.5 order value (with SD-4) | Closed 10 December 2026: Ayes, Andre and Ecie initialled (Section 8.6) |
| D1.2 | Which statuses count as completed? | The recommended default: Shopee `Completed`, and since SD-120 the undated `Order Received`; Online Retail II invoices not starting with `C`; Pakistan `complete` and `received` until the values are listed in S1.8. An unmapped value stops the load | Table 3.4: an unknown status must not enter the purchase count | Status maps; T1.12, T1.24; SD-120 | Closed (13 Dec 2026); the Shopee part amended by SD-120 (10 Dec 2026) |
| D1.3 | How are usernames normalized? | The recommended default: Unicode NFKC and removal of surrounding whitespace, case kept; the field report counts case-fold collisions | A changed case may be a different account; the count lets the group revisit the choice with evidence | `stage1/pseudonymize.py`; T1.13 | Closed 10 December 2026: Ayes, Andre and Ecie initialled (Section 8.6) |
| D1.10 | Where does the delivery province come from? | The recommended default: a province-level column only; an address is never parsed | An address is personal data, and parsing one is unreliable | Column maps; the `ColumnMap` check (SD-46) | Closed 10 December 2026: Ayes, Andre and Ecie initialled (Section 8.6) |
| D1.13 | Are the extra discount fields read? | The recommended default: bundle discount, coin cashback and card discount are recommended fields | Equation (30) uses them (C-04) | Section 4.3 fields; column maps | Closed 10 December 2026: Ayes, Andre and Ecie initialled (Section 8.6) |

### 8.2 Build specification proposals adopted in S1.3

| ID | Proposal | Choice | Status |
|---|---|---|---|
| SD-2 | Exact texts for the refusals the manuscript leaves open | Adopted as written; the texts are in `core/errors.py` | Accepted |
| SD-3 | Accept `.zip` archives of `.xlsx` or `.csv` files of one type, with member, size and encryption limits | Adopted as written, with SD-50 | Accepted |
| SD-4 | Seller-funded discounts reported per order are subtracted once in `order_header.value_minor` (S1.5) | Adopted for S1.3 as the reading of `level: order`; Ecie accepts or rejects it at the S1.5 plan review (H-10) | Accepted; S1.5 accepts it with SD-71 and SD-72 and names its departure from the Stage 1 SPEC (K-8); Ayes confirmed on 2 December 2026 |
| SD-5 | Column maps use named derivations; free-text expressions are never evaluated | Adopted as written | Accepted |
| SD-11 | Money from cell text with `Decimal`, separator and sign handling only by map options, half-even rounding with a count | Adopted as written, with SD-54 | Accepted |
| SD-12 | Integral numeric IDs become integer text; non-integral IDs or IDs of 2^53 or more refuse; text timestamps need a format | Adopted as written | Accepted |
| SD-17 | Unparseable required cells refuse the file with field, count and row numbers | Adopted as written, with SD-52 | Accepted |

SD-16 (Section 3) gains its contiguity check in S1.3: `loaders.check_declared_coverage` raises `CoverageGap` before any file is read.

### 8.3 New decisions for gaps in the S1.3 contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-45 | `RequiredFieldMissing` is raised when the column map lacks a required field, before any file is read. A file that lacks a mapped header is refused by the header search | The message names a map file to edit, so it fits a map problem; a file problem has its own message | T1.11 | Accepted |
| SD-46 | Loading a column map refuses a field name outside the Section 4.3 table, a money field without `level`, and a `delivery_province` whose source header contains the word `address` | Section 4.3 asks config validation to refuse fields outside the table, and stage SPEC 4.3 requires `level`; D1.10 forbids an address column | Every column map; T1.14 | Accepted |
| SD-47 | An unknown derivation name, or a derivation without one of its options, is a `ConfigError` naming the field and the option | Closes SD-19, which left the derivation check to S1.3 | Every column map | Accepted |
| SD-48 | A `.csv` file is searched for its header row like a sheet, in its first 20 records, and source rows are record numbers. The sniffed delimiter is tried first. When sniffing fails, or the sniffed delimiter finds no header row, each of comma, semicolon and tab is tried, and exactly one must find it; otherwise the file is refused with the delimiter message | Build specification 7.6 rule 4 accepts a delimiter only when it splits the header into resolving cells; title rows above the header mislead the sniffer, which the review of 25 November 2026 showed on a comma file with one title row | T1.09, T1.10; S1.3 rule tests | Accepted |
| SD-49 | Legacy Excel bytes under any accepted extension refuse with the `.xls` message. Other bytes that do not match the extension refuse with `Upload an .xlsx or .csv export.`, and so do a `.csv` the text reader cannot split into records and a workbook without a worksheet. A `.csv` with a NUL byte in its first 8 KiB refuses with the UTF-8 message, because UTF-16 text is the usual cause | A renamed legacy file needs the re-export advice; a UTF-16 export needs the UTF-8 advice; other mismatches are not exports at all | T1.09; S1.3 rule tests | Accepted |
| SD-50 | Each file is read once, and its SHA-256 is taken over the bytes that are parsed. Each archive member is its own source file, named `<archive path>/<member name>` and hashed over its own bytes. The 1 GB limit (10^9 bytes) counts the bytes actually read as well as the sizes the archive declares. Members whose name starts with `.` or `~$`, and members under `__MACOSX/`, are skipped as SD-25 skips such files in a folder. Members of mixed types refuse with the member message naming the first member of another type, and so does a member that cannot be decompressed or opened as its type. An archive without other members, and an export folder without export files, refuse with `Upload an .xlsx or .csv export.` | A declared size can be false; a member's own hash identifies what was read; an archive made on macOS carries resource files with the same extension | T1.09; S1.3 rule tests | Accepted |
| SD-51 | Rows whose mapped cells are all empty are skipped and not counted. A mapped header that appears twice in the header row refuses the file: `The header row of <file> names <header> more than once.` | Spreadsheet exports carry empty rows; reading either copy of a doubled column would be a silent guess | S1.3 rule tests | Accepted |
| SD-52 | A `ParseFailure` also covers an empty required cell other than `order_id` and the username, an `order_id` longer than 64 characters, a non-empty recommended cell that cannot be parsed, a discount below 0 after `negate` (checked before rounding, so -0.004 is refused), and a negative `returned_quantity`. An empty recommended cell is null. In a row whose `order_id` or username is empty, which R1 removes, other empty required cells stay empty instead of failing; a non-empty cell that cannot be parsed still fails | Nothing is dropped or nulled silently (SD-17); the schema stores these fields with the same limits. A row without an order or a buyer, such as a totals line or an Online Retail II line without an invoice, belongs to R1 and its ledger count | S1.3 rule tests | Accepted |
| SD-53 | A refusal names a source by its path relative to `CLV_DATA_DIR`, followed by `, sheet <name>` for a sheet. Parse failures are checked file by file, fields in Section 4.3 order. Statuses are checked after every file is parsed, and unmapped values are listed by row count, largest first, then by value | Row numbers mean nothing without the sheet; one refusal lists every unmapped value of the whole dataset | T1.10, T1.11, T1.12 | Accepted |
| SD-54 | A number cell becomes `Decimal(str(cell))`. Text loses one leading currency sign, before or after a leading plus or minus sign, and loses the map's thousands separator only when the digits before the decimal point are grouped in threes by it; `12,50` under `thousands: ","` is a parse failure, not 1250.00. Derivations work on unrounded values and round once, half-even. `money_cells_rounded` counts the values that rounding changed. A timestamp loses any fraction of a second; it is never rounded up | `str` of a float gives its shortest form, so 2.55 stays 2.55; rounding the price before the product would change the line value; a decimal comma read as a separator would make a value 100 times too large; rounding 23:59:59.6 up would move a purchase to the next day | T1.11; S1.3 rule tests | Accepted |
| SD-55 | Every canonical column is in the frame. A recommended field that resolves in some files only is treated as missing in all of them: null, warned and disabled. Text columns are `object` columns that hold `None` | One column set for S1.4 and S1.5; a feature cannot run on part of the data | `FRAMES.md` Section 1 | Accepted |
| SD-56 | A `FileSpec.sha256` that does not match the file's bytes, and a sheet listed in `FileSpec.sheets` that the workbook lacks, are `ConfigError`s naming the FileSpec | The config describes a file that is not there, which is a configuration problem (exit 2) | S1.8 configs | Accepted |
| SD-57 | `stage1 intake` writes no run row and no file except a dataset key on the first run. It prints the field report as text, with each file hash as a 12-character prefix | Intake works in memory (build specification Section 3); SD-15 sets the hash form for printed reports | The acceptance run | Accepted |
| SD-58 | `joenel.yaml` keeps its declared range empty, so the config refuses to load until the custodian copies the range chosen in Seller Centre. `synthetic.yaml` reads `public/synthetic/raw/` with the Shopee maps and `coverage_basis: observed` | A guessed range would hide a gap (SD-16); the synthetic builder, not a seller, chooses its dates | Dataset configs | Accepted; `joenel` part closed by SD-123 |
| SD-59 | Intake refuses a `.xls` file found in an export folder with the `.xls` message | SD-25 lists only `.xlsx`, `.csv` and `.zip` files, so a legacy export would otherwise be left out without a word | S1.3 rule tests | Accepted |
| SD-60 | The allowlist is applied at the header: from each later row only the positions of mapped columns are kept. The other cells exist only inside the spreadsheet or text parser while it reads that one row, and are never stored, returned, logged or put in a frame | The pinned parsers build a whole row before any cell can be dropped; a hand-written reader would add risk for no gain in what reaches a frame | T1.11, T1.14 | Accepted |
| SD-61 | The Pakistan maps are drafted from the published header of the dataset and wait for T1.24 in S1.8. The Shopee map first held the candidate headers of build specification Appendix D; SD-64 replaces them with the seller's header row | Code and tests run on the generic path; only header text changes later | Column and status maps | Accepted; Shopee part closed by SD-64 |
| SD-62 | In a `.csv` file, every non-blank row after the header must hold as many cells as the header row, or more only when the extra cells are empty. Otherwise the file is refused, with row numbers only: `<n> rows of <file> do not hold as many cells as the header row (first rows: <r1>, ...). Quote every cell that contains the delimiter, or export the file as .xlsx.` | An unquoted delimiter inside a cell, such as the comma in an address, shifts every later cell one place. The review of 25 November 2026 showed an address fragment reaching the status refusal and the province column that way | S1.3 rule tests | Accepted |
| SD-63 | Every `ClvError` message passes through `core.logs.redact` as it is built, and so does the text of the `stage1 intake` field report: a run of 64 or more hexadecimal characters, an email address or a Philippine mobile number becomes `[hex64]`, `[email]` or `[phone]`, and the account folder of a home path (`/home/<user>`, `/Users/<user>`, `C:\Users\<user>`) becomes `[user]`. Log lines name a source file by its index, never by its name. The `FieldReport` object keeps `rel_path` and `sheet` exactly; every text written from it passes through the same redactor | A refusal and the report quote file names, sheet names and status labels, which come from the export; Section 4.5 says no message holds a phone or an email, and CONTRIBUTING limits logs to counts, dates and dataset IDs. No Section 4.5 template holds a hash, so no template text changes. A username, a person's name, a street address or a phone number other than a Philippine mobile, such as a landline or a foreign number, inside a file name, a sheet name, an archive member or an unmapped status label matches none of the three patterns and passes unchanged; it stays a residual risk of the Section 4.5 `<file>` and `<value>` placeholders (review of 29 November 2026). A column map that reads a personal column under another field, a column of a person's name or of a buyer's free text included, is refused (SD-67), so `UnmappedStatus` lists the values of a status column only; SD-68 records which texts the no-exposure rule covers. These texts print only on the terminal that runs the command, which for a local dataset is the custodian's | Every refusal; `stage1 intake`; S1.9a report writer (H-15); T1.14 | Accepted |
| SD-64 | The Shopee column map holds the header row the seller sent on 26 November 2026, header only (H-03). Each of the 60 columns appears once, under `fields` or `not_read`. The Shopee Voucher repeats on every line of an order, so it is `level: order`; the four seller-funded and card columns are 0 in every row of the seller's export, so their level cannot be observed, and they stay `level: order` until an export with nonzero values shows otherwise (SD-4). Timestamps keep the format of the synthetic export until a date cell of the seller's export is checked. `config/status_maps/shopee.yaml` lists the five placeholder labels of the S1.2 export under `removed` | Build specification Appendix D commits no header text before the seller's header is checked; reading an unobserved discount once per order cannot count it twice; the synthetic export must load through the same maps as the seller's export | Shopee column and status maps; `tests/helpers/files.py` | Accepted |
| SD-65 | An export folder holds export files only. The S1.2 builder keeps its `.csv` copy, its single-purpose fixtures and its manifest in a subfolder of `public/synthetic/raw/`, which a folder read never enters (SD-25 reads a folder without recursion) | Thesis Section 3.2.2: no dataset is pooled with a copy of itself; the unknown-status fixture refuses the load by design | `synthetic.yaml`; S1.2 builder; S1.3 rule tests | Accepted; Ecie confirmed at the S1.2 review (pull request 10) |
| SD-67 | Loading a column map also refuses any field other than `username` that reads the username column, or a personal header, through `source`, `sources`, `minuend` or `subtrahend`: `fields.<field>.<option>: names a personal column; only username may read it (SD-67)`. A header is personal when its words include receiver, recipient, phone, telephone, mobile, email, mail, address, contact, username, fullname, firstname, lastname, surname, nickname, buyername or customername; a free-text word: remark, remarks, note, notes, message, comment or comments; or `name` alone or beside buyer, customer, client, shopper, consignee, member, person, user, account, full, first, middle, last, given or family. The SD-46 province check runs first and keeps its message | A personal column read under another field puts a person's details into the canonical frame, such as receivers' names in `sku_id`, or into the `UnmappedStatus` refusal; Section 3.3.1 lets the project read usernames only for the hashing step. A buyer's free text, such as Shopee's `Remark from buyer` and `Note`, can hold a name, a phone number or an address. `name` beside a product word, as in `Product Name`, `Variation Name` and Pakistan's `category_name_1`, and `buyer` without `name`, as in Shopee's `Buyer Paid Shipping Fee`, hold no personal data and stay readable. The word lists were widened at the review of 30 November 2026, so `Customer Name`, `Buyer Name` and Shopee's bare `Name` column are now refused under any field | Every column map; T1.14 | Accepted |
| SD-68 | The rule that the pipeline never prints a username, phone, email or address (Stage 1 SPEC, the `Never` row; Section 4.5) covers the buyers' data in the export: the cells of the username column and of every personal column. File names, sheet names and archive members, which the custodian or the platform chooses, print as Section 4.5 places them, after the SD-63 redactor. A source file is named by its path relative to `CLV_DATA_DIR`, or by its bare name when it lies outside that folder (SD-53), and the path in `PathRefused` prints with its home-folder account name masked as `[user]` | Section 3.3.1 sets the privacy duty around the buyers' data in the export, and Table 3.3 asks for an error message without naming a file. Leaving file names out of every message and the report would change the Section 4.5 texts and leave the custodian unable to tell which file is refused. With SD-62 and SD-67, no cell of a column with a personal header, a name or free-text column included, reaches a frame, the report or a message, and with SD-63 no message shows the operating-system account of the member who runs the command. What remains is text the custodian or the platform types into a file name, a sheet name or an archive member, such as a person's name or a street address: no pattern can tell it from an ordinary name, so it stays the residual risk SD-63 records. SD-68 therefore also asks the custodian to keep export file, sheet and archive names free of personal data | Every refusal; `stage1 intake`; T1.14 | Proposed; Ecie accepted it on 2 December 2026 (Section 8.6); Andre decides in Section 8.6 |

SD-63 to SD-65 follow the review of 27 November 2026, and SD-67 and SD-68 the second review of 29 November 2026. The review of 30 November 2026 widens SD-67, adds the home-folder mask to SD-63 and narrows SD-68.

### 8.4 Deviations from build specification Section 7

1. `CanonicalBatch` lives in `stage1/loaders/__init__.py` beside the loader protocol, and `stage1/loaders/shopee.py` imports it from there. Each public loader can then import it without importing the Shopee loader.
2. Each `load` also takes an optional `config_dir`, so the `--config-dir` option reaches the column and status maps.
3. `stage1/derive.py` adds `inputs` and `compute` beside `DERIVATIONS`; `stage1/canonical.py` adds `field_inputs`, `header_text` and `source_name`; `stage1/loaders/__init__.py` adds `intake`, `check_declared_coverage` and `get_loader`.
4. `core/config.py` gains `REQUIRED_FIELDS`, `RECOMMENDED_FIELDS`, `CANONICAL_FIELDS` and `MONEY_FIELDS`, because `core` validates column maps and imports no stage.

### 8.5 Open after S1.3

| Item | Owner | Needed by |
|---|---|---|
| The level of the four seller-funded and card columns, on an export with nonzero values, and the format of one date cell of the seller's export (SD-64) | Ayes, with the custodian | The first `ato` load; the Joenel export |
| SD-4 accepted or rejected (H-10) | Ecie | Closed in S1.5: accepted with SD-71 and SD-72; Ayes confirmed on 2 December 2026 |
| The canonical frame contract of `FRAMES.md` (H-07) and the loader protocol (H-08) | Ecie, Andre | S1.4 plan review; S1.3 pull request. For R1 to R4, S1.4 accepts the contract with SD-69 (Section 10) |
| The S1.9a report writer passes its text through `core.logs.redact` (SD-63, H-15) | Ecie | S1.9a plan review. Answered in S1.9a: H-15 in Section 16 |
| Each seller's preference on being named (thesis Section 3.3.4), recorded where the report and deck writers can read it | Ecie | Before any document names a seller |
| Pakistan header, `created_at` format and status values confirmed (T1.24) | Ecie | S1.8. In S1.8b the header and the `created_at` format are confirmed and the 17 status values are listed (Section 14); their mapping is SD-85 and SD-86 |
| The ledger object of `apply_rules(df, ledger)`; the T1.10 R3 test passes a list until then (H-09) | Ecie | S1.4 plan review; proposed as SD-70 (Section 10) |
| Before the first load of each seller export, the custodian reads every file, sheet and archive member name. A file name that holds personal data is changed before the load. For a sheet or archive member name, the custodian stops and asks for a fresh export, because the C1 steps never edit the export (SD-63, SD-68). No pattern can tell a person's name or a street address typed into a name from an ordinary name, so no check in the code catches it. Added on 2 December 2026; it needs no code, no test and no schema change | Ayes (custodian) | Before the C1 run |

### 8.6 Sign-off for S1.3

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 25 Nov 2026 | none |
| Andre | Andre, entered by Ecie at Andre's request (pull request 35, comment of 10 December 2026); for D1.1 (with the K-8 resolution), D1.2, D1.3, D1.10 and D1.13 | 10 Dec 2026 | none |
| Ecie | Ecie | 2 Dec 2026 | none |

On 13 December 2026 the status of the general D1.2 row is set to Closed: this table holds three sets of initials, the Pakistan part reads Closed with SD-85 and SD-86 (Section 14.5, pull request 55), and SD-120 holds three sets of initials (Section 19.2). Andre asked for it on pull request 35 (comment of 13 December 2026). The initials above are unchanged. Any new `joenel` status label is a new D1.2 group decision.

## 9. CDNOW loader decisions (S1.8c)

| Choice | Decision | Why | Affects |
|---|---|---|---|
| Return contract | `load(cfg)` returns a frozen `CdnowBatch` containing c44 `occasions` and published `MonthsInfo`, not a canonical frame or loader-owned RFM-T/holdout statistics | CDNOW is already a transaction-level customer-day source; S1.7 builds the gate split with `rfm_t` | CDNOW loader; S1.7 |
| File identity | Before parsing, compare the configured file's bytes with `FileSpec.sha256` using `core.hashing.sha256_file`; refuse mismatch with `FileContentRefused` (exit 3). T1.25 asserts the published 2,357-customer count because the configured hash identifies the exact file | No CDNOW-specific refusal class is needed, and a count refusal would duplicate the byte-level identity check | CDNOW loader; T1.25 |
| Customer keys | Call `keys.ensure_key(cfg)` and `pseudonymize.hash_usernames` for sample IDs, using the ordinary per-dataset HMAC key | The sample identifier is not personal data, but the shared 64-hex key format keeps schema and integrity rules uniform | CDNOW loader; S1.7 |
| Order tables | CDNOW writes no `line_item` or `order_header` rows; S1.7 builds `orders` and `holdout_orders` from occasions | The source provides purchases but no line-item or order-header representation | S1.7 |
| Configured source | Read only `cfg.files[0]` through `core.paths.raw_paths`; use `public/cdnow/raw/CDNOW_sample.txt` and the readme's 1/10th sample description | A single config path keeps CDNOW consistent with the public data layout and removes environment/home-folder overrides | CDNOW config and loader |
| Parse refusals | `FileContentRefused` covers invalid layout; `ParseFailure` covers unparseable dates and amounts | These are the existing c45 refusal classes with the correct exit code | CDNOW loader |

## 10. Decisions recorded in S1.4 (30 November 2026)

Ecie recorded each choice below as driver of S1.4 (pull request 15): SD-69 and SD-70 on 30 November 2026, and SD-76 and SD-77 on 1 December 2026 from Ayes's answers at the review of that day. They close the way Section 1 describes, with the S1.4 pull request and the sign-off table of Section 10.2. Ayes decides SD-69 because it changes the S1.3 contract of `FRAMES.md` (H-07), and SD-70 because Ayes's T1.10 test passes the ledger (H-09). SD-71 to SD-75 are S1.5 (pull request 16).

### 10.1 New decisions for gaps in the S1.4 contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-69 | `line_no` is assigned after R4, not after R3 as `FRAMES.md` rule 6 first said, as the 1-based rank within `order_id` in source order (`_src_file`, `_src_sheet`, `_src_row`). `FRAMES.md` rule 6 now says so | Numbering after R4 gives each order's kept lines the numbers 1, 2, 3 without a gap, also when R4 removes a line in the middle of an order (T1.15 `line_no_has_no_gap_where_r4_removes_a_middle_line`). Every later removal takes whole orders: S1.5 removes an order under R4 with all its lines (SD-71), and R5 removes whole orders because `build_order_header` refuses an order whose lines fall on more than one local day (SD-73, S1.5, pull request 16, revised 2 December 2026), and one day lies in one month. So no later rule opens a gap | `stage1/clean.py`; `FRAMES.md` rule 6; H-07; the `line_item` key (`order_id`, `line_no`) | Accepted; Ayes decided on 2 December 2026 |
| SD-70 | The cleaning ledger is a plain `list` of `LedgerEntry(rule, seq, rows_in, rows_removed)`, a named tuple whose `rows_out` is `rows_in - rows_removed`. `apply_rules` refuses a ledger that already holds entries and adds its four entries only after every rule has run. When S1.5 removes orders under R4 (SD-71), it replaces the R4 entry with `LedgerEntry._replace`, because a named tuple cannot change, and it does so before `apply_r5`, which adds entry 5 and checks that the ledger ends at R4 with the frame's row count. `check_ledger` refuses entries out of order, rows that do not chain, and a last `rows_out` that differs from the line items written | It fits the T1.10 test of S1.3, which passes `[]`, and the insert loop of CORE_INTERFACE.md Section 4, which unpacks four values. A run that fails halfway leaves the ledger empty. The schema keeps one row per rule, so the order-level R4 removals of S1.5 join the one R4 entry | `stage1/clean.py`; H-09; S1.5 (R4 for orders, R5); S1.7 (the write, SD-7) | Accepted; Ayes decided on 2 December 2026 |
| SD-76 | When a row reaches R4 with an empty `quantity` or `line_net_value`, `apply_rules` raises `IntegrityFailure` (check `R4_non_positive`) with the count of such rows and no row value, before it adds any ledger entry | `FRAMES.md` rule 3 and SD-52 fill the required fields of every row that R1 keeps, so an empty value at R4 is a loader fault. R4 cannot tell an empty value from a positive one, and the NOT NULL check of `line_item` would only refuse it at the write, later and without a count | `stage1/clean.py`; T1.15 | Accepted; Ayes preferred it at the review of 1 December 2026 |
| SD-77 | R3 keeps one ledger row. One counts-only log line splits its removals: `R3_duplicate: <n> within one file, <m> across files`. A duplicate is within one file when the copy that R3 keeps comes from the same `_src_file` | The schema keeps one ledger row per rule, and `FRAMES.md` rule 5 asks that R3 can count duplicates inside one file apart from those across files. A field of the S1.9a run report can carry the split if the report needs it | `stage1/clean.py`; `FRAMES.md` rule 5; S1.9a | Accepted; Ayes answered at the review of 1 December 2026 |

These answer two items of Section 8.5: the frame contract (H-07), for R1 to R4, with SD-69; and the ledger object (H-09) with SD-70.

### 10.2 Sign-off for S1.4

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie | 2 Dec 2026 | none |
| Ayes | Ayes | 2 Dec 2026 | none |
| Andre | | | |

## 11. Decisions recorded in S1.5 (30 November 2026)

Ecie recorded each choice below as driver of S1.5 (pull request 16): D1.4, D1.5, D1.14, SD-4 and SD-71 to SD-75 on 30 November 2026, and SD-78, K-8 and the revision of SD-72 on 1 December 2026 after Ayes's review of pull request 16. SD-73 is revised on 2 December 2026 (branch `fix/s1.5-order-time`), after Ayes found that it stops every Online Retail II run. They close the way Section 1 describes, with the S1.5 pull request and the sign-off table at the end of this section. S1.4 (pull request 15), which S1.5 builds on, holds SD-69, SD-70, SD-76 and SD-77. Ayes confirms SD-4, SD-71 and SD-73, because H-10 crosses from Ayes's S1.3 to S1.5, and decides SD-72, which changes `FRAMES.md` rule 7 (H-07).

### 11.1 Stage 1 SPEC decisions

Section 6 left these three to "their increments"; S1.5 is that increment for all three.

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.4 | Where does coverage come from? | The recommended default: the range the seller declared in Seller Centre for a local export, the first and last observed order date for a public dataset, the published range for CDNOW. A declared range runs from the earliest `declared_start` to the latest `declared_end` of the dataset's files; intake has already refused a gap (SD-16). An observed range reads every parsed order date, before cleaning (SD-78) | The seller's chosen range is the truth for a local export; an observed range is all a public file offers | `months.coverage`; complete months; the tier | Closed |
| D1.5 | What is a purchase occasion? | The recommended default: the lines of one `order_id` collapse into one order, then the orders of one customer on one local calendar day collapse into one occasion | Section 3.2.5 counts customer-days; Table 3.1 groups by `order_id` (C-03) | `occasions.build_order_header`, `occasions.build_occasions` | Closed |
| D1.14 | Which time zone does a source use? | The recommended default: Asia/Manila for the Shopee sellers, Europe/London for Online Retail II, Asia/Karachi for Pakistan. Complete months and customer-days are counted in that local time | Complete months and paydays are local facts | `months.complete_months`; the order date of each order | Closed |

### 11.2 Build specification proposals answered in S1.5

| ID | Proposal | Choice | Status |
|---|---|---|---|
| SD-4 | Seller-funded discounts reported per order are subtracted once in `order_header.value_minor` (S1.5) | Accepted by Ecie at S1.5 as H-10 reads it: subtracted once, and an order at 0 or less after the subtraction removed under R4 (SD-71). SD-72 extends the subtraction to seller-funded discounts reported per line. This departs from Stage 1 SPEC Section 4.6, row 1, which makes `order_header.value_minor` the sum of line values (D1.1); K-8 records the departure. It answers the SD-4 item of Section 8.5 and the `money_levels` row of `FRAMES.md` Section 4 | Accepted; Ayes confirmed on 2 December 2026 |

### 11.3 New decisions for gaps in the S1.5 contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-71 | An order whose `value_minor` is 0 or less after SD-4 is removed under R4 with all its lines. `occasions.apply_r4_orders` does it after `clean.apply_rules` and before R5, and replaces the one R4 entry of the ledger with one that counts the removed lines too (SD-70); that entry must be the last and match the line count. The order of a run is: coverage from the parsed order dates (SD-78), R1 to R4, `build_order_header`, `apply_r4_orders`, complete months, R5, the orders whose lines R5 kept, `build_occasions`. A log line gives the order and line counts only | H-10 names R4 for these orders. The schema keeps one ledger row per rule (key `run_id`, `rule`; `seq` 1 to 5), so a second R4 row would be refused, and the count must be in R4 before R5 reads the rows. The order value is computed once, in `occasions.py`, so R4 and `order_header` cannot disagree. The check `order_header.value_minor > 0`, and a strict `rfm_t` if the group adopts one, then never meet such an order | `stage1/occasions.py`; `stage1/clean.py` (R4 has a line part in S1.4 and an order part here); SD-70; the cleaning ledger; S1.7; the S1.9b runner, which chains the run order | Accepted; Ayes confirmed on 2 December 2026; Ayes's review of pull request 16 accepts it |
| SD-72 | The seller-funded fields are `seller_voucher_value`, `bundle_discount_value` and `coin_cashback_value`. `build_order_header` subtracts each of them once from the sum of `line_net_value`, whatever its level: a `level: order` field once per order, a `level: line` field as the sum of its lines. `line_net_value` is deal price times quantity (`FRAMES.md` rule 7). `platform_voucher_value` and `card_discount_value` do not reduce the value | The Stage 1 SPEC row of D1.1 names them: "seller voucher, seller bundle, seller-absorbed coin cashback; platform vouchers, platform coins and card discounts do not reduce it". The Shopee header calls the third "Coin Cashback Voucher Amount Sponsored by Seller". Every column map derives `line_net_value` as price times quantity, so a seller discount marked `level: line` and left out of the order value would overstate it without a refusal (review of pull request 16). One place that subtracts every seller-funded field cannot count a discount twice or miss it. The line value stays gross, so the line part of R4 judges price times quantity and the order part (SD-71) judges the net order | `occasions.SELLER_FUNDED`, `occasions.build_order_header`; `FRAMES.md` rule 7 and Section 5.1; every column map | Accepted; Ayes decided on 2 December 2026 |
| SD-73 | `build_order_header` refuses, with `IntegrityFailure` and a count only, an order whose lines name more than one customer or fall on more than one local day, an order whose lines hold different values of a `level: order` field, and a discount field that holds values but has no level in the column map. A field the map lacks counts as 0 | A `level: order` value repeats on every line (SD-64); lines that disagree mean the level is wrong, and taking one of them would miscount without a word. One local day per order is what lets R5 remove whole orders (SD-69). The level of the seller-funded columns is still unobserved (SD-64), so a wrong level stops the load instead of passing. Revised on 2 December 2026: the first rule refused an order whose lines hold more than one order time, and Online Retail II has 64 invoices (30 in `orii_bench`) whose lines are stamped up to two minutes apart on one day, so no Online Retail II run could pass. Every later step reads only an order's date or month (occasions, R5, the splits, `rfm_t`), so one day per order keeps whole orders together and on one side of every cutoff. `order_ts` is the earliest time of the order's lines, so it does not depend on row order, and `line_item` keeps each line's own time. One log line gives the number of orders with more than one time and the largest gap. The cost: two orders that share an ID on one day become one, which that log line keeps visible. The options not taken: dropping those orders removes real sales, which no rule of R1 to R5 allows; splitting them by time counts one invoice twice and changes P; a gap of some minutes adds a threshold the thesis does not have | `stage1/occasions.py`; `FRAMES.md` Section 5.1; the first `ato` and Joenel loads; every Online Retail II run | Accepted; Ayes confirmed on 2 December 2026; Ayes's review of pull request 16 prefers a stop to a warning. Revision proposed by Ayes (review comment on pull request 16, 2 December 2026) and accepted by Ecie; Andre agrees, as SD-73 is shared |
| SD-74 | The occasions frame has the columns of the CDNOW loader, in its order: `occasion_id`, `customer_key`, `occasion_date`, `value_minor`, `n_orders`, `n_orders_discounted` and the five `_minor` discount sums. `occasion_date` is the local order date at midnight, without a zone; the numbers are `int64`. The column set and types are shared; the value range differs by source: `value_minor` is above 0 in the occasions S1.5 builds (SD-71), and may be 0 in the CDNOW occasions (SD-66). `order_header` has the columns of its table, with `order_ts` and `order_date` as text | S1.7 builds splits from both sources and S1.6's `rfm_t` reads `customer_key`, `occasion_date` and `value_minor`; one shape for both avoids a second code path. The date resolution is left to pandas | `stage1/occasions.py`; `stage1/loaders/cdnow.py` (S1.8c); S1.6; S1.7 | Accepted |
| SD-75 | `months.MonthsInfo` is a frozen dataclass with the fields, names and order of the CDNOW loader's `MonthsInfo`: `first_complete_month`, `last_complete_month` (`None` when no month is complete), `n_complete_months`, `tier`, `coverage_basis`, `coverage_start`, `coverage_end`, with `L` as `n_complete_months`. `months.months_info(coverage, tz, *, role=None)` builds it. `months.record_months(conn, info)` writes its fields into the `dataset` row inside `core.db.transaction`, and refuses (`IntegrityFailure`, `coverage`) when the row's `coverage_basis` differs from the one in `info` | H-11 hands S1.6 and S1.7 a `MonthsInfo`, and the CDNOW loader already uses these field names, which are also the `dataset` columns. SD-37 leaves the coverage, month and tier columns NULL for S1.5 to write for every basis | `stage1/months.py`; `stage1/loaders/cdnow.py` (S1.8c), which can import this type once S1.5 merges; S1.6; S1.7; S1.9b's post-run check | Accepted |
| SD-78 | Observed coverage runs from the first to the last local order date of every parsed `order_timestamp` in the canonical frame, before R1 to R4. `months.observed_dates(frame)` returns those dates and passes over an empty timestamp, which only a row that R1 removes can hold (SD-52). `months.coverage` refuses a published basis without its range, and a published range for another basis (`IntegrityFailure`, `coverage`) | D1.4's reason is that a quiet day must not drop a month. Coverage read after cleaning would move when R2 removes a cancelled order on the first day, which works against that reason; Ayes answered with the parsed dates in the review of pull request 16 | `months.observed_dates`, `months.coverage`; the run order of SD-71; the S1.9b runner | Accepted; Ayes answered in the review of pull request 16 |

H-11 (the frames S1.5 hands to S1.6 and S1.7) is answered in `FRAMES.md` Section 5, with SD-74 and SD-75. Ayes accepts it for S1.7 now that SD-74 states the value range by source.

### 11.4 Kit inconsistency found in S1.5

| ID | Inconsistency | Resolution |
|---|---|---|
| K-8 | Stage 1 SPEC Section 4.6, row 1, makes `order_header.value_minor` the sum of line values (D1.1), with each line value net of seller-funded discounts. H-10 and SD-4 subtract the seller-funded discounts reported per order once, at the order, and no export reports a per-line net value: every column map derives `line_net_value` as price times quantity | The order value follows SD-4 and SD-72: the sum of `line_net_value` (price times quantity) less every seller-funded discount, each taken once. Per order this is the seller-revenue value of D1.1; only the place of the subtraction moves from the line to the order. `occasions.build_order_header` cites this entry in its `Basis:` line |

### 11.5 Open after S1.5

| Item | Owner | Needed by |
|---|---|---|
| The ledger has one R4 row, so the order part of R4 is not shown apart from the line part, as SD-77 does for R3 in a log line. Should the run report carry the order count? | Ecie, Ayes | S1.9a plan review. Answered in S1.9a by SD-93: the runner passes it in `extras` |
| The schema allows tier `none`, which the Stage 1 SPEC does not define; it may belong to the `benchmark_cut` role (SD-20). How `r5: false` skips R5 for that role is open too | Ecie, Ayes | Answered in S1.8a by SD-82 and the note under it |
| The CDNOW loader defines its own `MonthsInfo` with the same fields as SD-75; once S1.5 merges it can import `months.MonthsInfo` instead | Andre | S1.8c review |
| No function runs the whole S1.5 order (SD-71) and calls `clean.apply_r5`. The S1.9b runner chains it, as Ayes answered in the review of pull request 16, so S1.5 does not grow after S1.4 | Ecie, Andre | S1.9b |
| The revision of SD-73 (one local day per order, `order_ts` the earliest time): Andre agrees, as SD-73 is shared, and Ayes and Andre initial it with Section 11.6 | Andre, Ayes | Answered on 2 December 2026: both rows of Section 11.6 |
| SD-73 stops the first `ato` load if one of the four unobserved seller-funded and card columns turns out to differ between the lines of an order (SD-64). The custodian is told to expect that stop, and it goes on the C1 preparation list of the Real Data Protocol | Ecie, with the custodian | C1, before the first `ato` load |
| Section 9 (S1.8c) has no decision IDs, no status column and no sign-off table | Andre | Before the S1.8c decisions are initialled |
| The "File identity" row of Section 9, and `stage1/loaders/cdnow.py`, refuse a `FileSpec.sha256` mismatch with `FileContentRefused` (exit 3); SD-56 makes it a `ConfigError` (exit 2). One of the two changes | Andre | Before the S1.8c decisions are initialled |

### 11.6 Sign-off for S1.5

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie | 1 Dec 2026 | none |
| Ayes | Ayes, for SD-4 and SD-71 to SD-73; Ayes, for D1.4, D1.5 and D1.14 | 2 Dec 2026; D1.4, D1.5 and D1.14 on 10 Dec 2026 | none |
| Andre | Andre | 2 Dec 2026 | none |

## 12. Decisions recorded in S1.8a (1 December 2026)

Ecie recorded each choice below on 1 December 2026, as driver of S1.8a (branch `feature/s1.8a-online-retail-ii`). They close the way Section 1 describes, with the S1.8a pull request and the sign-off table at the end of this section. S1.8a builds on S1.5 (pull request 16, Section 11) for `months.py`. D1.11 and D1.16 leave the Section 6 list, and SD-82 answers the S1.5 open item on tier `none` and `r5: false`.

### 12.1 Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.11 | Are non-product codes in Online Retail II kept? | The recommended default: keep the lines in Stage 1 and count them for the report. SD-81 lists the codes and SD-80 carries the count | The four generic cleaning rules do not name them, and keeping them keeps comparisons with published work honest; Stage 3 revisits them for the benchmark | `loaders/online_retail_ii.py`; the S1.9a report | Closed 10 December 2026: Ayes, Andre and Ecie initialled (Section 12.4) |
| D1.16 | How is the Online Retail II clustering benchmark cut kept away from the sealed holdout? | The recommended default: a separate dataset `orii_bench` from the same file, 1 December 2010 to 9 December 2011, R5 off, no split, no models. It reads the "Year 2010-2011" sheet (SD-79) | The cut overlaps the sealed holdout of `online_retail_ii` (C-07); its own dataset ID, key and files keep the two apart (SD-10, SD-20) | `config/datasets/orii_bench.yaml`; the loader; S1.7; S1.9b | Closed 10 December 2026: Ayes, Andre and Ecie initialled (Section 12.4) |

### 12.2 New decisions for gaps in the S1.8a contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-79 | `orii_bench` reads the "Year 2010-2011" sheet only. The loader applies `benchmark_cut` right after intake, before cleaning: it keeps the rows whose local order date lies between `start` and `end`, both days whole, keeps a row without an order timestamp for R1 (SD-52), and counts the rows it leaves out. The field report still describes every row read; the count reconciles the two | The two sheets overlap: the first runs to 9 December 2010 and the second starts on 1 December 2010, so cutting both gives 564,433 rows, 22,523 of them from the first sheet, beside the 541,909 rows Kumar cites. The second sheet holds 541,910 rows, all inside the cut. The ledger schema allows the rule names R1 to R5 only, so the cut is not a ledger row; applied before cleaning, it leaves the ledger and observed coverage (SD-78) on the cut alone | `config/datasets/orii_bench.yaml`; `online_retail_ii.apply_cut`; the S1.9a report | Accepted |
| SD-80 | `online_retail_ii.load` returns an `OnlineRetailBatch`, a dataclass that subclasses `CanonicalBatch` with `non_product_lines` and `rows_outside_cut`. One log line gives both counts and the dataset ID, never a code. `FieldReport` gains no field. The S1.9a report shows two non-product counts: the lines read, before R1 to R4 (`non_product_lines`; 5,932 for `online_retail_ii`, 2,951 for `orii_bench`), and the lines kept after R4 (2,828 and 1,539), which S1.9a or the S1.9b runner counts with `is_non_product` on the cleaned frame | `stage1 intake` and the loader protocol (H-08) read a `CanonicalBatch`; a subclass keeps both working, where a second return value would break `batch.report`. A `FieldReport` field would change the S1.3 contract. The read count reconciles with the raw file; the kept count is what the Stage 3 benchmark sees, so the report needs both | `loaders/online_retail_ii.py`; S1.9a and S1.9b, which read and count them | Accepted |
| SD-81 | A non-product line has one of these stock codes: `POST`, `DOT`, `C2`, `C3`, `M`, `m`, `D`, `S`, `B`, `BANK CHARGES`, `ADJUST`, `ADJUST2`, `AMAZONFEE`, `PADS`, `CRUK`, `TEST001`, `TEST002`, `GIFT`, or a code that starts with `gift_0001_`. The `DCGS` gift sets and `SP1002` are products | These are postage, carriage, fees, manual and adjustment lines, samples, test lines and gift vouchers. The 62 codes that are not five digits with an optional letter suffix include the `DCGS` gift sets and `SP1002`, which are sold items. `PADS` ("PADS TO MATCH ALL CUSHIONS") is also sold, but 17 of its 19 lines carry a placeholder price of £0.001, which rounds to 0 minor units, so R4 removes most of them; it stays on the list as a placeholder line rather than a priced product | `online_retail_ii.NON_PRODUCT_CODES`, `NON_PRODUCT_PREFIXES` | Accepted |
| SD-82 | A dataset of role `benchmark_cut` has tier `none`, whatever its number of complete months: `months.tier` returns `none` for that role, and `months_info` passes the role on | `orii_bench` has no split and no models, so no tier applies; its twelve complete months would read `too_short`, which suggests a split was weighed. The schema allows `none` (Table 3.12, `dataset.tier`) | `months.tier`, `months.Tier`; T1.17; the `dataset` row of `orii_bench` | Accepted |

`r5: false` and `split: false` need no new code here: the S1.9b runner skips `clean.apply_r5` for such a config, and `check_ledger` accepts a ledger that ends at R4; S1.7 builds no split for it. This answers the S1.5 open item on tier `none` and `r5: false` for `benchmark_cut`.

### 12.3 Open after S1.8a

| Item | Owner | Needed by |
|---|---|---|
| The calibration (December 2009 to November 2010) and holdout (December 2010 to November 2011) of `online_retail_ii` come from the split builder | Ayes | S1.7. Answered: `build_splits` gives both windows on the downloaded file (Section 15) |
| The S1.9a report shows `non_product_lines`, `rows_outside_cut`, and the `orii_bench` row count beside the 541,909 rows Kumar cites | Ecie | S1.9a: the report shows them from `extras` (SD-90); the runner passes them (S1.9b, Section 16.2) |
| The S1.9b runner skips R5 and the split for a `benchmark_cut` dataset | Ecie, Andre | S1.9b |
| `DatasetConfig` ties role `benchmark_cut` one-to-one to a non-null `benchmark_cut`, `split: false` and `r5: false`. Today `core/config.py` only refuses those settings for other roles, so a `benchmark_cut` role with no cut loads with no cut and `rows_outside_cut` 0, and one with `split: true` would reach the `split.tier` CHECK at the write. The rule belongs in core (S1.1), raised in the review of pull request 18 | Ayes | S1.9b |
| The S1.9a report gives the non-product lines kept after R4 beside the lines read (SD-80) | Ecie | S1.9a: through `extras` (SD-90); the runner passes the count (S1.9b, Section 16.2) |
| The S1.9a report explains the `orii_bench` count against Kumar: 541,910 raw rows against 541,909, and 392,687 lines after R1 to R4 against Kumar's 397,884 valid records. R3 removes 5,194 exact duplicates; with them added back the count is 397,881, 3 short of Kumar. Kumar does not state its cleaning rules, so the report says the gap is consistent with Kumar keeping duplicates, not that Kumar keeps them | Ecie | S1.9a: the report carries the counts; the explanation goes into the G1 evidence pack (Section 16.2) |

### 12.4 Sign-off for S1.8a

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie | 1 Dec 2026 | none |
| Ayes | Ayes | 6 Dec 2026 | none |
| Andre | Andre, entered at Andre's request (comment on pull request 35, 10 Dec 2026) | 10 Dec 2026 | none |

Andre asked on pull request 35 (comment of 10 December 2026) for his initials on D1.11 and D1.16 here, after reviewing them; Ayes enters the row (Section 1, way 2) in pull request 37. With three sets of initials, D1.11 and D1.16 read Closed.

## 13. C-01 closed for S2.1 (2 December 2026)

| Item | Choice | Evidence | Status |
|---|---|---|---|
| C-01 | The BG/NBD CDNOW calibration log-likelihood is `-9582.4`, not `-9682.4` | Manuscript §3.2.1.3, PDF p. 77; Environment with the settled C-01 #5; `config/constants/published.yaml` | Closed 2 December 2026 |

## 14. Decisions recorded in S1.8b (2 December 2026)

Ecie recorded each choice below on 2 December 2026, as driver of S1.8b (branch `feature/s1.8b-pakistan-loader`). They close the way Section 1 describes, with the S1.8b pull request and the sign-off table at the end of this section. S1.8b builds on S1.3 (pull request 6) for intake and the `pakistan` maps, and on S1.5 (pull request 16) for `months.py`. On 3 December 2026 the branch took main with S1.7 (pull request 25, tag `s1.7`), so the split that L = 25 gives is checked against the S1.7 code (T1.24, SD-84). The task card asks for the status values to be listed first and for a group decision before they are mapped, so the mapping (SD-85, SD-86) and the Table 3.7 correction (SD-84) are Proposed and wait for the group (N5). Ayes's review of pull request 21 (at 8896285) asked for five fixes; they are in, and each change is named in the row it touches and in the S1.8b note. The inconsistency first numbered K-9 is K-12, because K-9 to K-11 are taken in the dependency plan and the S2.5 plan.

### 14.1 Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.2 (Pakistan) | Which Pakistan statuses count as completed? | Listed in S1.8b and mapped on 12 December 2026 (pull request 55). The downloaded file holds 17 raw values, listed with their counts under SD-85. The default keeps `complete` and `received`; SD-85 says where the other 15 go, and SD-86 how the empty status is treated | Stage 1 SPEC Section 5 and the task card: list the raw values first, then map them by a group decision. An unmapped value stops the load (Table 3.4) | `config/status_maps/pakistan.yaml`; T1.24 | Closed 12 December 2026, with SD-85 and SD-86 (Section 14.5). Before that: Ayes agreed with SD-85 and SD-86 (Ayes's review of pull request 21 (at 8896285)) |

### 14.2 New decisions for gaps in the S1.8b contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-83 | `pakistan.list_statuses(path, cfg, *, config_dir=None) -> list[tuple[str, int]]` reads one export file through `formats.read_export` with the dataset's column map and returns every raw status value with its row count. A value is trimmed as intake trims it, an empty status is listed as `""`, rows whose mapped cells are all blank are skipped (SD-51), and the list runs from the largest count down, then by value, the order of `UnmappedStatus` (SD-53). Its log line holds the number of values and rows only. The task card names `list_statuses(path)`; `cfg` is added because the Table 3.3 reader needs the column map and checks the file hash (SD-56) | Reading through the same reader as intake means the list holds exactly the values intake would map, after the same header search, UTF-8 check and hash check. A status is a platform label, not personal data, but the log still holds counts only (Section 4.5) | `stage1/loaders/pakistan.py`; T1.24, which checks the hash refusal and the column map of `config_dir` since Ayes's review of pull request 21 (at 8896285) | Accepted |
| SD-84 | The Pakistan row of Table 3.7 is corrected from the data. The downloaded file (SHA-256 `aa1344e8...`) has order dates from 1 July 2016 to 28 August 2018, so observed coverage (D1.4, SD-78) gives the complete months July 2016 to July 2018, L = 25, tier `short`. Table 3.7 gives March 2016 to August 2018 and L = 30. August 2018 is partial, as Stage 1 SPEC Section 5 foresees (L = 29 for that alone), and the file also starts four months after March 2016. Two other places in the manuscript carry the same figures. Table 3.2 (PDF p. 70, printed p. 67) gives "Approximately 500,000 orders, March 2016 to August 2018": the file holds 584,524 rows and 408,782 distinct order IDs (`increment_id`), so the row should read about 409,000 orders (584,524 rows), July 2016 to August 2018. Section 3.2.5 (PDF p. 92, printed p. 89) says the rejected one-third rule would give the Pakistan dataset a holdout of "ten" months; with L = 25 it is about eight (25 / 3). The code follows the data. The three corrections are one manuscript conflict, C-38 (C-37 is taken by H-23), which the group accepts. With L = 25, the reporting split that S1.7 builds would have a 13-month calibration (July 2016 to July 2017) and a 12-month holdout (August 2017 to July 2018) | Stage 1 SPEC Section 5 asks for the Table 3.7 row to be "confirmed or corrected" at load. Every month from July 2016 to August 2018 holds orders (8,837 rows in July 2016, 11,896 in August 2018), so no month is lost to a quiet day. The published March 2016 start may simply be wrong: the file's first rows are dated 7/1/2016, and a public analysis of this dataset reports the same 584,524 rows and also starts on 1 July 2016. The first text said the start "describes a different extract"; Ayes asked for it to be softened (Ayes's review of pull request 21 (at 8896285)) | Table 3.2, Section 3.2.5 and Table 3.7 (manuscript, C-38); S1.7 split; the S1.9a report; T1.24 | Closed 12 December 2026: Ayes, Andre and Ecie initialled (Section 14.5), and C-38 is agreed; its register entry and the manuscript correction stay open (Section 14.4). Ayes checked the date math in the review of pull request 21 (at 8896285) |
| SD-85 | The status map of `pakistan` keeps the D1.2 default, `completed: [complete, received]`, and lists under `removed` every other non-empty value of the downloaded file: `canceled` (201,249 rows), `order_refunded` (59,529), `refund` (8,050), `cod` (2,859), `paid` (1,159), `closed` (494), `payment_review` (57), `pending` (48), `processing` (33), `holded` (31), `fraud` (10), `pending_paypal` (7), `\N` (4) and `exchange` (4). `complete` has 233,685 rows and `received` 77,290, so 310,975 of the 584,524 rows read stay as completed. Applied in `config/status_maps/pakistan.yaml` on 12 December 2026 (pull request 55) | Only `complete` and `received` say that the buyer has the goods. `cod`, `paid`, `processing`, `pending`, `payment_review`, `holded` and `pending_paypal` are orders whose outcome the file does not show, so counting them could count purchases that were later cancelled (Table 3.4: an unknown status must not enter x). `refund`, `order_refunded`, `closed` and `exchange` are after-sale states, and `\N` is a database null marker that carries no status. `cod` and `paid` are the two values where the choice changes the most rows. `cod` and `paid` are 4,018 rows, 1.3% of the 310,975 rows kept. By month they bunch: `cod` has no row before September 2017, 1,096 rows in November 2017 and 650 in August 2018; `paid` has 317 in August 2018. August 2018 is the partial last month, outside the L = 25 window (SD-84), and holds 967 of the 4,018; November 2017 is the 11.11 sale month. The full table is in the S1.8b note, as Ayes asked (Ayes's review of pull request 21 (at 8896285)) | `config/status_maps/pakistan.yaml`; T1.24 | Closed 12 December 2026, with `cod` and `paid` removed: initials of Ecie, Ayes and Andre in Section 14.5. Ayes agreed with the default in the review of pull request 21 (at 8896285). For the group, from Ayes's recheck of 8576802: of the 4,018 `cod` and `paid` rows, 2,812 fall in the holdout (August 2017 to July 2018), 239 in calibration (July 2016 to July 2017) and 967 in August 2018, outside the window, so the default trims the holdout more than the calibration; it is about 1%, and Ayes still supports the default |
| SD-86 | 15 rows of the downloaded file have an empty status cell. Intake refuses them with `ParseFailure` (`Could not parse order_status in 15 rows of Pakistan Largest Ecommerce Dataset.csv`) before the status map is read, because the reader turns an empty cell into no value and a status map cannot name one. Proposed, in the simpler form of Ayes's review of pull request 21 (at 8896285): `removed` may list `""`, the empty status, with two guards: `""` is refused under `completed`, and it must be written exactly as `""`, not as spaces. R2 then removes those rows and the ledger counts them; a map that does not list `""` keeps the refusal. In `pakistan.yaml` the text `\N` is written in single quotes, `'\N'`, because in double quotes YAML reads `\N` as an escape (U+0085, a line break), which trims to an empty status. The change touches: `core/config.py` (`StatusMap` and its two guards); `stage1/canonical.py` (an empty status maps through the map instead of failing); SD-52, which refuses an empty required cell and would except an empty `order_status` when the map lists `""`; `FRAMES.md` rule 3 (required fields are filled in every row R1 keeps) and its `status_counts` row (rows without a status are not counted, so `""` would be counted); SD-90, whose report refuses a status the map does not list, so the report can show all 17 values only once the map lists `""`, and the Markdown then needs a label for the blank status; `config/status_maps/pakistan.yaml`; and T1.12 and T1.24. Not taken: a separate option in the status map, the first text, which adds a field where a listed value does the same; dropping the rows in the loader before intake, which removes rows outside the ledger; keeping the refusal, which stops every Pakistan load | Nothing is dropped silently (SD-17), and a row without a status is not a completed purchase. Listing `""` under `removed` uses the map's own rule, so no new field is needed; the guards keep a blank from being counted as a purchase or written by accident. Ayes tried it on a copy: seven lines, and 544 tests passed without the public files. A trial on a copy of the downloaded file, with the empty status sent to removed and the SD-85 map, ran through cleaning, order headers and occasions without a refusal (counts in the S1.8b note) | `core/config.py`; `stage1/canonical.py`; SD-52; `FRAMES.md` rule 3 and Section 2; SD-90 and `stage1/report.py`; `config/status_maps/pakistan.yaml`; T1.12; T1.24 | Closed 12 December 2026: initials of Ecie, Ayes and Andre in Section 14.5. Ayes agreed with the simpler form (Ayes's review of pull request 21 (at 8896285)) and made the change, with T1.12 tests, on branch `fix/s1.8b-pakistan-statuses` (pull request 55), as the owner of `core/config.py` and `stage1/canonical.py` |
| SD-87 | `pakistan.load` returns a `PakistanBatch`, a dataclass that subclasses `CanonicalBatch` with `months`, the `MonthsInfo` of the dataset computed right after intake from `months.observed_dates` of the frame. One log line gives the coverage dates, L and the tier. `FieldReport` gains no field | The task card asks the loader to report the first and last dates and L. Computing them from the frame before cleaning follows SD-78, and a subclass keeps the loader protocol and `stage1 intake` unchanged, as SD-80 does for Online Retail II. The S1.9b runner reaches the same values through the same functions | `stage1/loaders/pakistan.py`; T1.24 | Accepted |
| SD-104 | 11 rows of the downloaded file hold the text `#N/A` in `Customer ID` (and in `Customer Since`), a spreadsheet null marker; they are 9 orders, dated January and March 2018. Intake reads `#N/A` as a username and hashes it, so the 11 rows share one customer key and R1 removes none of them. Under SD-85, R2 removes 10 (`canceled` 5, `order_refunded` 5), and 1 `received` row stays, as one order of a customer that does not exist. Proposed: a username equal to `#N/A` counts as empty, so R1 removes the row and the ledger counts it, set for `pakistan` only, with the SD-86 change. Form proposed in Ayes's recheck of 8576802: an option on one field of the column map, `username: {source: "Customer ID", empty: ["#N/A"]}`, so a listed marker reads as empty; only `pakistan.yaml` lists it. Not taken: dropping the rows in the loader, which removes rows outside the ledger (SD-17); leaving it, which keeps one made-up customer (1 of 79,454 in the trial) | Found on 4 December 2026 while checking the public analysis that Ayes cited: pandas reads `#N/A` as missing and counts 11 missing `Customer ID` values, while the Table 3.3 reader keeps the text. Table 3.4 requires a username, and a null marker is not one. The effect is one row, so it does not hold back the merge | `core/config.py` and `stage1/canonical.py` (with SD-86); `config/column_maps/pakistan.yaml`; T1.12; T1.24 | Closed 12 December 2026, with SD-86: initials of Ecie, Ayes and Andre in Section 14.5; applied in pull request 55. Ayes (recheck of 8576802): it goes on the same branch as SD-86, because both change `core/config.py` and `canonical.py`, both need T1.12 tests and both wait for the same group answer; the number SD-104 stays |
| SD-106 | A Stage 1 test that skips because a public file is not downloaded names the file by its path inside the data folder (for example `public/pakistan/raw/Pakistan Largest Ecommerce Dataset.csv`) and says the data folder is `CLV_DATA_DIR`, default `~/thesis-data`. It never prints the full path. `_place` in `tests/stage1/conftest.py`, used by `orii_real_file` and `pakistan_real_file`, follows this rule | The full path holds the home folder and so the machine's username, and pytest prints the skip reason on every machine without the file, CI included. CONTRIBUTING Section 5 keeps usernames out of output (logs hold counts, dates and dataset IDs only) and asks for a clear skip message; the path inside the data folder is still clear enough to find the file. Found in Andre's review of pull request 21 (at 8576802), finding 1. Not taken: the file name alone, which does not say where the file goes. Numbered SD-105 at first; renumbered SD-106 after Ayes's recheck of 8576802, which keeps SD-105 for the duplicate SD-103 of S1.9a, so S1.9b starts at SD-107 | `tests/stage1/conftest.py`; T1.24 `a_missing_public_file_skips_without_the_home_path`. The Stage 2 fixtures of T2.01 to T2.05 and T2.28 skip with the `ConfigError` of `paths.data_dir`, which can hold the full folder; that is handed to Stage 2 (Section 14.4) | Accepted. Andre asked for it; Ayes and Andre initial in Section 14.5 |

### 14.3 Kit inconsistency found in S1.8b

| ID | Inconsistency | Resolution |
|---|---|---|
| K-12 | The task card lists `config/datasets/pakistan.yaml` among the files S1.8b creates, but S1.0 committed it (pull request 8). The card also names `list_statuses(path)` | S1.8b checks the config against the downloaded file and leaves it unchanged: the hash, file name, role, zone and coverage basis are right. `list_statuses` takes `cfg` as well (SD-83). First numbered K-9; renumbered in Ayes's review of pull request 21 (at 8896285), because K-9 to K-11 are taken in the dependency plan and the S2.5 plan |

### 14.4 Open after S1.8b

| Item | Owner | Needed by |
|---|---|---|
| The status mapping of SD-85, with `cod` and `paid` as the values to settle | Group (N5) | Before a Pakistan load and the S1.9a Pakistan report. Done: applied on branch `fix/s1.8b-pakistan-statuses` (pull request 55, note `2026-12-12-s1.8b-pakistan-maps.md`) and closed on 12 December 2026 with the initials of Section 14.5. |
| The empty status of SD-86: once the group agrees, `removed` may list `""` with the two guards, in `StatusMap` and `canonical.py`, with T1.12 tests (the simpler form of Ayes's review) | Group (N5); then Ayes, on a separate branch | Before a Pakistan load. Done: applied on branch `fix/s1.8b-pakistan-statuses` (pull request 55, note `2026-12-12-s1.8b-pakistan-maps.md`) and closed on 12 December 2026 with the initials of Section 14.5. |
| The Pakistan rows of the manuscript (SD-84): Table 3.7 (L = 25, July 2016 to July 2018), Table 3.2 (about 409,000 orders, 584,524 rows, July 2016 to August 2018) and Section 3.2.5 (about eight months under the rejected one-third rule), entered as conflict C-38 | Group; SD-84 initialled 12 December 2026 and C-38 agreed, so the C-38 entry in the Master Specification register and the manuscript edit are left | Before the G1 evidence pack and the defense deck |
| T1.24 `the_downloaded_file_covers_july_2016_to_august_2018` is a strict expected failure until SD-85 and SD-86 are applied, and since Ayes's review of pull request 21 (at 8896285) it expects `ParseFailure` only (`raises=ParseFailure`), so another error fails it. Once a load passes it reports an unexpected pass, and the marker is removed | Ecie | Done in pull request 55: the marker is removed, and the test also checks the status counts and the R1 and R2 counts. It passed on the downloaded file on 12 December 2026 (Ecie, at `4be02aa`): R1 = 11, R2 = 273,539. |
| The Pakistan reporting split from L = 25 | Ayes | S1.7. Answered on 3 December 2026: S1.7 merged, and T1.24 `the_observed_dates_give_the_split_that_s1_7_builds` runs the dates of SD-84 through `months` and `splits.plan_windows`: one reporting split, calibration July 2016 to July 2017 (13 months), holdout August 2017 to July 2018 (12 months). P is undefined, because that calibration holds no whole calendar year (SD-6, SD-98), so Pakistan has no peak window to report. The split itself is built by the S1.9b runner once a Pakistan load passes |
| The S1.9a report lists the 17 status values with their counts and the mapping chosen | Ecie | S1.9a, merged (pull request 22). The report takes the status counts from `extras` under the revised SD-90: `status_map` must be the map's name, and every label in `status_counts` must be a status value that map lists. So the report shows all 17 values only once the map lists every one, the empty status `""` included (SD-86), and its Markdown has a label for the blank status. The S1.9b runner passes them (Section 16.2) |
| Whether Pakistan stays in scope. The code freeze is Friday 4 December at 18:00, and Pakistan is the first item cut when a must-have is late (timeline, cut order). If SD-85 and SD-86 are not applied by Thursday 3 December, the branch merges with the listing and the findings, and the defense states the Pakistan run as not done | Group (N5) | Answered in Ayes's review of pull request 21 (at 8896285): merge this branch now as the listing and the findings, with the Pakistan run stated as not done. It reopens only if S1.9b and S2.1c are merged and time remains before the code freeze (Friday 4 December, 18:00) |
| Before SD-85 and SD-86 are applied: a trial of the downloaded file through cleaning, order headers, occasions and splits, counts only | Ecie | Done on 4 December 2026, on a trial copy with the SD-85 map and the empty status sent to removed, through cleaning, order headers, R4 for orders and occasions, with the reporting window of `splits.plan_windows` applied to the occasions (the split rows themselves are written by the S1.9b runner): no refusal; 0 orders with more than one customer, 0 orders on more than one day, 0 rows with an empty `Customer ID` (11 hold the text `#N/A`, SD-104), 58 rows removed by R3 (counts in the S1.8b note) |
| The `#N/A` customer IDs of SD-104, as an `empty` option on the column map's `username` field (Ayes's recheck of 8576802) | Group (N5); then Ayes, on the SD-86 branch | Before a Pakistan load. Done: applied on branch `fix/s1.8b-pakistan-statuses` (pull request 55, note `2026-12-12-s1.8b-pakistan-maps.md`) and closed on 12 December 2026 with the initials of Section 14.5. |
| The Stage 2 skip messages of T2.01 to T2.05 and T2.28 print the `ConfigError` of `paths.data_dir`, which names the missing data folder and can hold the username; SD-106 is the Stage 1 rule for the same case. Found while answering Andre's review of pull request 21 | Andre (T2.01 to T2.04), Ayes (T2.05, T2.28) | Before the code freeze if time allows; otherwise noted as known |
| Andre's review of pull request 21 (at 8576802), finding 3: the 8 mutations that escaped Ayes's independent set were not listed, so they were not rerun exactly; the S1.8b note now limits its claim to the 14 mutations it lists. Ayes's recheck of 8576802 reports the six of the revision caught, "17 of 19 with mine"; which 2 escape, and whether they are among the earlier 8, is not stated | Ayes names the 2 if they should be covered; Ecie adds the tests | Not needed for the merge |

Answered in Ayes's review of pull request 21 (at 8896285): SD-85, agree, keep the default; SD-86, agree with the simpler form, which Ayes makes on a separate branch once the group agrees; SD-84, the date math is right and Ayes supports L = 25 with the Table 3.2 and Section 3.2.5 items in; scope, merge now as the listing and the findings. Ayes initials SD-83 and SD-87 once fixes 1 to 3 are in; SD-84 to SD-86 wait for the group.

Answered in Ayes's recheck of pull request 21 (at 8576802, 4 December 2026): all five fixes and the smaller fixes are in; the six mutations of the revision are caught ("17 of 19 with mine", the 2 not named); the `cod` and `paid` counts by month and the trial counts add up. Ayes initials SD-83 and SD-87 ("a, Ayes") and asks Ecie to fill in the row below as in Section 11.6. SD-104 goes on the SD-86 branch, in the column-map form above. SD-105 is kept for the duplicate SD-103 of S1.9a.

Answered in pull request 55 (12 December 2026): Ecie, Ayes and Andre initial SD-85 (with `cod` and `paid` removed), SD-86 and SD-104, with no objections, so the three close and D1.2's Pakistan part with them. Ecie ran the two `public_data` tests of T1.24 on the downloaded file at `4be02aa`: 2 passed. SD-84 closed the same day: the three members agreed to it, and to entering C-38, in the group call and group chat of 12 December 2026, and Ayes enters the rows of Andre and Ecie (Section 1). Ecie confirmed SD-84 and C-38 in pull request 55 on 12 December 2026. The manuscript correction of C-38 stays open (Section 14.4).

### 14.5 Sign-off for S1.8b

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie; SD-84 entered by Ayes (agreed in the group call and chat) and confirmed by Ecie in pull request 55 (12 December 2026) | 2 Dec 2026; SD-106 on 4 Dec 2026; SD-85, SD-86, SD-104 and SD-84 on 12 Dec 2026 | none |
| Ayes | Ayes, for SD-83, SD-87 and SD-106; also for SD-85, SD-86, SD-104 and SD-84 | 4 Dec 2026; SD-106 recorded 5 Dec 2026; SD-85, SD-86, SD-104 and SD-84 on 12 Dec 2026 | none |
| Andre | Andre, also for SD-85, SD-86 and SD-104; SD-84 entered by Ayes (agreed in the group call and chat) | 4 Dec 2026; SD-85, SD-86, SD-104 and SD-84 on 12 Dec 2026 | none |

## 15. Decisions recorded in S1.7 (2 December 2026)

Ayes recorded each choice below on 2 December 2026, as driver of S1.7 (branch `feature/s1.7-splits`). They close the way Section 1 describes, with the S1.7 pull request and the sign-off table at the end of this section. Section 13 is C-01, Section 14 is S1.8b (pull request 21), and Section 16 is S1.9a (pull request 22); Ecie corrected these numbers on 3 December 2026, when pull request 22 took main after S1.7 merged. SD-99, the zero-value rule of the schema, comes from this work and stands in Section 4 (pull request 23). The hand-off proposals of pull request 14 that main does not answer already are in 15.4.

### 15.1 Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.6 | What does the sealed file hold? | The recommended default: Rule S, including `customer_full`. The main file holds nothing derived from an occasion dated after the reporting cutoff; `customer_full` goes to the sealed file, except for a too-short dataset and `orii_bench` | A table built from every occasion carries holdout purchases into the main file, which is the leak the sealed file stops (3.2.12, Table 3.13 row 1). It resolves C-02, C-05 and C-24 | `build_splits`, `assert_rule_s`; the Stage 2 holdout reader | Closed |
| D1.8 | How is P counted, and how do ties break? | The recommended default: one count per `order_header` row, by the month of `order_date` in local time; a tie goes to the pair that starts earliest from January, with (Dec, Jan) last | 3.2.5 defines P by "the highest average order count", and a fixed tie rule keeps P reproducible | `peak_window`; T1.20 | Closed |

### 15.2 Build specification proposals adopted in S1.7

| ID | Proposal | Choice | Status |
|---|---|---|---|
| SD-6 | P edge rules | Adopted as written. P is undefined when the reporting calibration holds no complete calendar year (`no_complete_calendar_year`); a pair with no qualifying year is left out of `peak_window_basis`; averages are exact fractions, stored as fraction strings such as `"13/2"` | Accepted |
| SD-7 | Write-once rule and the reading of Rule S | Adopted as written. No Stage 1 step before the split builder writes a dated row. Three split-level aggregates are in the main file: `n_new_in_holdout` of the selection, reporting and gate rows, the whole-export `cleaning_ledger`, and `sealed_sha256`. No count or value of holdout purchases is in the main file, the log or the Stage 1 report. SD-100 narrows `n_new_in_holdout` for the adversarial row | Accepted |
| SD-8 | Rerun policy | Adopted as written. A rerun replaces the data tables of the main file in one transaction and rebuilds the sealed file; `run`, `artifact` and `cleaning_ledger` rows of earlier runs stay; after a freeze the rerun and the sealed write are refused. Table 3.12 keys `cleaning_ledger` by `run_id` and `rule`, so it holds several runs. SD-95 (pull request 22) first refused two runs in that table; it was revised on 2 December 2026 (commit 2107e29), so the report counts runs on the data tables only and shows the ledger rows of its own run (Section 16.1). Ecie updated this sentence when pull request 22 took main; the decision itself is unchanged | Accepted |

### 15.3 New decisions for gaps in the S1.7 contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-96 | A skipped adversarial row keeps its calibration at m_1 to the reporting cutoff, with `calib_months = L - 12`, no holdout dates and `skipped_reason = "peak_crosses_holdout_boundary"` | `split.calib_start` and `split.calib_end` are NOT NULL, and a skipped row holds no holdout dates; the reporting calibration is the one the split would start from | `adversarial_plan`; the `split` row | Accepted |
| SD-97 | For tier `gate`, the cutoff after which rows go to the sealed file is the gate calibration end, 1997-09-30. The window is fixed, so a gate dataset whose complete months are not exactly January 1997 to June 1998 is refused before a split or a sealed file is written | Stage 1 SPEC 4.8 seals the CDNOW holdout, 1997-10-01 to 1998-06-30. The last day of m_(L-12) would be 1997-06-30 for L = 18 and would put three calibration months in the sealed file. With other months, the fixed window does not fit the data, and rows can go to the wrong file | `plan_windows`; `build_splits`; `assert_rule_s` | Accepted |
| SD-98 | When P is undefined, `peak_window_basis` is `{}`: no pair is stored, not even (Dec, Jan) | 3.2.5 defines P over the complete calendar years inside the reporting calibration; with none, a lone (Dec, Jan) average describes a peak the rule never computes | `peak_window`; `split.peak_window_basis` | Accepted |
| SD-100 | The adversarial row of the main file holds no `n_customers_calib`, `n_new_in_holdout` or `share_x0`; its sealed copy holds the two counts. `assert_rule_s` refuses a main row that holds one | The adversarial calibration can run past the reporting cutoff, so its counts come from sealed occasions. Keeping them empty for every P is one rule with no exception | `build_splits`; `assert_rule_s`; T1.21; T1.22; the S1.9a report, which shows `n/a` | Accepted |
| SD-101 | The full window of a benchmark cut ends on the last day of the cut, 9 December 2011 for `orii_bench`, not on the last day of m_L | 3.2.5 sets the cut to 9 December 2011 "so that record counts match the published studies", and R5 is off for it (D1.16). The last day of m_L is 30 November 2011 and would leave nine days out of `customer_full` | `build_splits`; Stage 3 benchmark | Accepted |
| SD-102 | The empty and missing cases of `build_splits`. The gate dataset passes occasions only: no line items, order headers, ledger or field report. `SplitResult.peak` is None for a dataset without a reporting calibration. With no complete month, no customer is written to `customer_full`. The sealed file's `run` row is a copy as it stands, so its status reads `running`, and the coverage columns of its `dataset` row stay NULL. Frames that do not name the same orders, a ledger that does not end at the line items, and an occasion outside the complete months are refused with `IntegrityFailure` before any file is written; a benchmark cut, which skips R5, is not checked for the months. Tier `none` with another role, or a benchmark cut with another tier, is refused (SD-82) | The pack and the Stage 1 SPEC are silent on each. CDNOW has no line items (H-13). The run ends after the sealed file is closed, so its final status cannot be in it; the main file holds the final status. A row outside the complete months would put a partial month into a file. A dataset of tier `none` is written whole to the main file, so no other role may have it | `stage1/splits.py`; `tests/stage1/test_s1_7_build_rules.py` | Accepted |

### 15.4 Answers to decisions and hand-offs of other increments

| ID | Answer of Ayes | Why |
|---|---|---|
| SD-66 | Accepted with the limit of SD-99 (Section 4; initials in Section 7) | CDNOW's zero-value purchases stay (Stage 1 SPEC Section 5 counts every row), and no other dataset holds one. The real sample then gives 2,357 customers and 1,411 with x = 0 |
| SD-69 | Accepted | Numbers given after R4 leave no gap in an order, and no later rule removes part of an order. The `line_item` key (`order_id`, `line_no`) is then the same in the main and sealed files |
| SD-70 | Accepted | `build_splits` writes the list as it is and `check_ledger` ties it to the rows of both files. On the real Online Retail II file the last `rows_out` equals the line items of the two files |
| SD-4, SD-71 | Confirmed | The order value is seller revenue (D1.1), each discount is taken once, and an order at 0 or less leaves with all its lines, so no split sees half an order |
| SD-72 | Accepted; its row and Section 11.6 say so | The three fields are the seller-funded ones that D1.1 names, and taking each once in one place cannot count a discount twice. SD-73 stops the load when a level is wrong |
| SD-73 | The order-time part is revised on main (pull request 24): refuse an order whose lines fall on more than one local day, and take the earliest time. Ayes proposed and confirms it, Ecie accepted it and Andre agrees | The first rule refuses the real Online Retail II file. With the revision, both Online Retail II datasets run through `build_splits` |
| H-09 | Settled by SD-70 | `LedgerEntry` is the in-memory ledger |
| H-11 | Settled by `FRAMES.md` Section 5 | `build_splits` reads the frames and `MonthsInfo` as they are written there |
| H-12 | Settled as merged in S1.6, without `allow_zero_value` (SD-99) | `rfm_t(occasions, calib_end, holdout_end=None, *, minor_unit_exp)` |
| H-13 | Settled as merged in S1.8c. The error class for a wrong file hash stays open with Andre (Section 11.5) | `CdnowBatch(occasions, months)`; its `MonthsInfo` has the fields of SD-75 |

### 15.5 Open after S1.7

| Item | Owner | Needed by |
|---|---|---|
| SD-95 of pull request 22 counts `cleaning_ledger` as a build table, so the report of a rerun is refused (SD-8) | Ecie | Answered on 2 December 2026 in pull request 22 (commit 2107e29): SD-95 counts runs on the data tables only, and T1.26 checks a rerun (Section 16.1) |
| Short-tier selection reads the reporting holdout, which is sealed until a freeze exists (H-23). S1.7 seals it as the SPEC says | Group (N5) | Overdue since 1 December |
| The core check that ties role `benchmark_cut` to its settings (Section 12.3). S1.7 reads the tier, and refuses a benchmark cut without its dates | Ayes | S1.9b |
| `ensure_key` finds existing customer keys in `order_header` only, which CDNOW leaves empty, so a lost CDNOW key would be replaced without a refusal (SD-28) | Ayes | S1.9b |
| No step records the sealed file as an artifact of the run | Ayes | S1.9b |
| `SplitResult.sealed.rows` holds holdout row counts. S1.9b uses them in its checks alone and never logs, prints or reports them (SD-7) | Ayes | S1.9b |
| T1.27 compares two runs in separate folders, because a rerun in one file keeps the earlier ledger rows (SD-8) | Ayes | S1.9b |

### 15.6 Sign-off for S1.7

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 2 Dec 2026 | none |
| Andre | Andre, filled in by Ayes at Andre's request | 3 Dec 2026 | none |
| Ecie | Ecie | 3 Dec 2026 | none |

The gate-month sentence of SD-97 answers the objection of Andre on pull request 25. It is added on 3 December 2026, after the initials that Ecie gave in a comment on that pull request. Andre approves the fixes of both findings, so the row of Andre replaces the objection, and Ecie accepts the new sentence. Ayes records both answers here on 3 December 2026 at their request.

On 13 December 2026 the statuses of D1.6 and D1.8 are set to Closed, because this table holds three sets of initials (Section 1). Andre asked for it on pull request 35 (comment of 13 December 2026). The initials above are unchanged.

## 16. Decisions recorded in S1.9a (2 December 2026)

Ecie recorded each choice below on 2 December 2026, as driver of S1.9a (branch `feature/s1.9a-report-writer`). Section 14 is S1.8b (pull request 21). They close the way Section 1 describes, with the S1.9a pull request and the sign-off table at the end of this section. When S1.9a was planned, neither the split builder (S1.7) nor the Stage 1 runner (S1.9b) was on main, so S1.9a built and tested the writer against main files that the tests fill through the schema; every choice is Proposed until Ayes, who drives the runner, confirms it at the review. S1.7 merged on 3 December 2026 (commit e7c9e07, tag `s1.7`); this branch then took main, and T1.26 gained a test on main files that `build_splits` writes. Section 1 says code waits for a Proposed decision. Here the driver approved the code against these proposals on 2 December 2026, so that the writer is ready when the runner lands two days before the code freeze; if Ayes objects to one at the review, the code changes with it before the merge. SD-88 to SD-95 answer the S1.9a plan-review items of Sections 8.5, 11.5 and 12.3. The review of pull request 22 (3 December 2026) changed H-15, SD-88, SD-89, SD-90, SD-92 and SD-95 and added SD-105; the note of S1.9a lists each change. SD-105 carried the number SD-103 in pull request 22 and its commits; Section 4 already holds SD-103 (`model_file`), so Ecie renumbered it on 6 December 2026 (Section 17.3).

### 16.1 New decisions for gaps in the S1.9a contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| H-15 | Every text the report writer produces passes through `core.logs.redact`. `to_json` redacts every text value, keys included, before `canonical_json`, then the serialised text once more; `to_markdown` redacts the Markdown text. Both texts are built before either is written (SD-88). Redacting before serialising answers Ayes's fix 3 in the review of pull request 22 (3 December 2026): JSON doubles each backslash, so a Windows home path written as JSON escaped the home-folder pattern and stayed visible. The redactor is the second line of defence only: free text from a source file cannot reach a report at all, because `extras` takes a fixed list of names and status values from the dataset's own status map (SD-90), which is what Andre's check of H-15 rests on | SD-63 asks for it, and it is the second line of defence after SD-89 and SD-90: a hash, an email address, a Philippine mobile number or a home-folder name that reached a report would be masked. It cannot mask a name, an address or another phone format, as Andre noted, which is why SD-90 keeps free text out rather than relying on it. A clean report needs no masking, which T1.26 checks. This row also answers the hand-off H-15 (Ecie S1.9a to Ayes S1.9b: `write_report(conn, cfg)`, aggregate only, hashes written as SD-15) as a whole: the signature is SD-88, which adds `run_id` and `extras` to `write_report(conn, cfg)`, with `extras` ruled by SD-90; the hashes are 12-character prefixes (SD-89, which replaces SD-15 for the report JSON); aggregate only is checked by T1.26 (no 64-hex string, no customer key, a size that does not grow with the customers). Andre checks H-15 at the review of pull request 22, in place of the S1.9a plan review that did not happen before the code | `stage1/report.py`; T1.26; S1.9b runner | Proposed. In the review of pull request 22 (3 December 2026), Ayes accepted it once fix 3 was in, and Andre did not approve the first text, because pattern masking cannot catch names or addresses and `extras` accepted any label. Fix 3 and the revised SD-90 are in; Ayes and Andre check them and initial Section 16.3 |
| SD-88 | `report.write_report(conn, cfg, *, run_id, extras=None) -> tuple[Path, Path]` writes `stage1_run.json` and `stage1_run.md` in `paths.reports_dir(cfg)` and records them as artifacts of kind `report_json` and `report_md` under `run_id`, with paths relative to the dataset folder (`reports/stage1_run.json`). The report and both of its texts are built before the first file is written, so a refusal or a failure leaves no file (since the review of pull request 22 (3 December 2026)). `build_report`, `to_json` and `to_markdown` are public, so the runner and `stage1 report` reuse them. The task card names `write_report(conn, cfg)`; `run_id` is added because `record_artifact` needs the run that writes the files, and the report names that run. Only the Stage 1 runner calls `write_report`, once per run, under the run that built the main file (SD-95); `stage1 report` prints `reports/stage1_run.md` and writes nothing (Ayes's answer in the review of pull request 22 (3 December 2026)). A second call under one run would overwrite the files and then fail on the unique artifact row, leaving a stored hash that no longer matches | The file names follow the help text of `stage1 report` ("print reports/stage1_run.md"). Recording both files as artifacts gives each report a size and SHA-256 in the run's record (Table 3.12, `artifact`; 3.2.11). Building first keeps a half-written report out of the folder | `stage1/report.py`; S1.9b runner; T1.26 | Proposed. Ayes accepts it once both texts are built before the first write (review of pull request 22, 3 December 2026), which is in |
| SD-89 | A hash appears in a report as its first 12 characters: the sealed file's SHA-256 (`sealed_sha256_prefix`) and the configuration's (`config_sha256_prefix`). The 40-character Git commit appears in full. For the report JSON this replaces SD-15 of the build specification, which keeps full hashes under `_sha256` keys; T1.26 forbids any 64-hex string in a report, so the report uses prefixes under `_sha256_prefix` keys. The full hashes stay in the `run` and `split` rows | The task card asks for the sealed file's hash, and T1.26 forbids any 64-hex string in a report. Twelve characters identify a file among a project's few artifacts and match the field report of `stage1 intake` (SD-15, `HASH_PREFIX`). The full hash stays in the `split` and `run` rows | `stage1/report.py`; T1.26 | Proposed. Ayes accepts it, asking that it say it replaces SD-15 for the JSON (review of pull request 22, 3 December 2026), which it now does |
| SD-90 | `extras` carries what only the loader knows, by a fixed list of names; any other name is refused. Counts, each an integer of 0 or more: `non_product_lines`, `non_product_lines_kept`, `rows_outside_cut`, `case_fold_collisions`, `money_cells_rounded` and `r4_orders_removed`. `status_counts`: a mapping of status values to counts, where every status value must be listed in the dataset's own status map (`config/status_maps/<name>.yaml`). `status_map`: the name of that map, which must equal the dataset's `status_map`. Anything else, including the counts of `SplitResult.sealed.rows` (SD-7), is refused with `ValueError` before a file is written, and the refusal names the rule, never the value it refused. Revised in the review of pull request 22 (3 December 2026): the first text accepted any lower-case name with a count, a label of up to 200 characters, or a mapping of labels to counts | The values of SD-80, the Kumar figures of Section 12.3 and the Pakistan status counts of Section 14 live on the loader's batch, not in a table, and `write_report` reads only the main file. The first type rule did not keep customer-level values out, as Ayes showed: `{"status_counts": {"juan_delacruz88": 12}}` was accepted and the made-up username appeared in both reports, and a mapping of 5,000 labels and the sealed counts were accepted too. Andre added that the redactor masks hashes, email addresses, Philippine mobile numbers and home folders, but not names, addresses or other phone formats, so pattern masking cannot be the privacy check. A fixed list keeps every free text out: the names are fixed in code, and a status value can only be one already listed in a committed, reviewed status map, which intake requires for every raw status anyway (Table 3.4). The size of the map bounds the mapping. Not taken: a pattern for safe labels, which a username such as `juan_delacruz88` passes; a length or count limit alone, which does not stop one name; and dropping `status_counts`, which the S1.8b listing and the Pakistan report need. Proposed by Ayes (fix 2) and Andre in the review of pull request 22 (3 December 2026) | `stage1/report.py` (`EXTRA_NAMES`, `_check_extras`); S1.9b runner, which passes these names; T1.26 | Proposed. Revised after the objections of Ayes and Andre (review of pull request 22, 3 December 2026); both check the revision |
| SD-91 | `share_x0` appears as a decimal string with four places, such as `0.4000`; no other float appears in a report | `canonical_json` writes floats in hexadecimal form (`0x1.999999999999ap-2`) so that bytes are exact; a fixed decimal string keeps the bytes deterministic and readable. Four places resolve one customer in ten thousand. The stored value keeps full precision | `stage1/report.py`; T1.26 | Proposed; Ayes confirms; Ayes accepted it in the review of pull request 22 (3 December 2026) |
| SD-92 | A report on a dataset of role `local` shows `source` as `null` in JSON and "withheld (local dataset)" in Markdown, and names the dataset by its ID only | The source text of a seller's config can name the seller, and Section 3.3.4 leaves naming a seller to the seller's preference, which is still open (Section 8.5). Withholding it keeps the seller's name out of the source text of every local report. It does not make a report anonymous: the dataset ID (`ato`, `joenel`) still points to the seller, so any document that shows a local report still follows the seller's preference (Section 3.3.4, the Section 8.5 item). Corrected in the review of pull request 22 (3 December 2026), as Ayes asked; the first text called withholding "safe whatever the preference turns out to be" | `stage1/report.py`; T1.26 | Proposed; Ayes accepts it with the corrected text (review of pull request 22, 3 December 2026) |
| SD-93 | The report shows the ledger's single R4 row as stored. When the runner passes `r4_orders_removed` in `extras`, the report shows it under "Loader counts" | This answers the Section 11.5 item on the order part of R4. The ledger keeps one row per rule (SD-70), and S1.5 adds the order removals to that row (SD-71), so the order count can only come from the runner, which holds it when it calls R4 for orders | `stage1/report.py`; S1.9b runner | Proposed; Ayes and Ecie confirm; Ayes accepted it in the review of pull request 22 (3 December 2026) |
| SD-94 | S1.9a holds the writer-level part of T1.26 (`tests/stage1/test_t1_26_report.py`) and T1.28 (`tests/stage1/test_t1_28_crosscheck.py`, with `report.crosscheck` in `stage1/report.py`). S1.9b adds the end-to-end synthetic run of T1.26 and T1.27, and wires the `stage1 report` and `stage1 crosscheck` commands, which stay placeholders here | The task card lists T1.26 to T1.28 and one test file; Ecie's member plan gives S1.9a "Part of T1.26 to T1.28". T1.27 compares two full Stage 1 runs, which need the runner; the T1.26 end-to-end run needs it too. T1.28 is the "report script" of Table 3.13 and needs only main files, so it belongs with the writer. Leaving the commands to S1.9b keeps this branch off `stage1/commands.py`, which the runner rewrites | `stage1/report.py`; tests; S1.9b | Proposed; Ayes confirms; Ayes accepted it in the review of pull request 22 (3 December 2026) |
| SD-95 | A main file holds one Stage 1 build. `build_report` refuses a file whose Stage 1 data tables (`order_header`, `line_item`, `orders`, `split`, `customer_calib`, `customer_full`, `holdout_actual`) hold rows of more than one run, with `IntegrityFailure` (`report_one_build`). The cleaning ledger is not in that list: it keeps the rows of earlier runs (SD-8), and the report shows only the ledger rows of its own build, or of `run_id` when R1 to R4 left no data rows. The raw rows are the `rows_in` of that ledger's first row, the rows R1 receives. A file before any build gives empty sections and `raw_rows` null. Revised on 2 December 2026 after Ayes's review of pull request 22, Ayes's proposal. The report run must be the build's run: when the data tables hold a build and `run_id` is another run, `build_report` refuses with `IntegrityFailure` (`report_run`), and the ledger is read under `run_id`. Added in the review of pull request 22 (3 December 2026) (Ayes's fix 1): a file built twice and reported under the first run's ID showed that run's ID, commit and configuration above the second run's data, with no error | Counts that mixed two builds would describe no run. Every Stage 1 table carries `run_id`, so one query finds the builds. The first text listed `cleaning_ledger` among the build tables; a rerun replaces the data rows but keeps the ledger rows of earlier runs (SD-8, build specification; its row is in Section 15.2 since S1.7), so after one rerun every report was refused (`report_one_build`) although the data came from one run. Ayes found it while building S1.7. Table 3.12 gives `cleaning_ledger` the key (`run_id`, `rule`), so it is meant to hold several runs, and the earlier rows record what each run removed; the data tables have no run in their key. `_ledger` already reads by run, so leaving the ledger out loses no check. Falling back to `run_id` keeps the ledger of a build whose rows were all removed, the case where the ledger matters most. Not taken: deleting the older ledger rows at a rerun, which loses each run's record and changes S1.7's rerun; refusing only when the data tables and the ledger disagree, which is more code for the same result. The rows R1 receives are the rows read from the export (FRAMES.md rule 3), and for `online_retail_ii` they give the 1,067,371 the code walkthrough asks the report to show | `stage1/report.py` (`BUILD_TABLES`, `_build_run`, `build_report`); S1.7 rerun; S1.9b runner; T1.26 | Proposed. Ayes accepted the ledger change and objected to the rest until fix 1 was in (review of pull request 22, 3 December 2026); fix 1 is in |
| SD-105 | Four additions from the review of pull request 22 (3 December 2026). (1) `counts_through` is the calibration end of the reporting or gate split, and the Markdown says the counts cover the main file up to that cutoff and that later rows are sealed; a dataset without a split says none is sealed. (2) The gate dataset shows no line-item or order count (null in JSON, `n/a` in Markdown) and says it has occasions only (H-13). (3) Each split shows `n_x0_calib`, the customers with x = 0 in its calibration, counted from the `customer_calib` rows of the main file; a calibration kept in the sealed file shows none. (4) Each split shows `calib_ref`, and the Markdown says when an adversarial split reuses the reporting calibration | Ayes found that "Line items" for `online_retail_ii` (386,718) was far below the ledger's last count (762,378) with no word that the rest is sealed (Section 3.3.5 asks for honest reporting); that the CDNOW report showed 0 line items and 0 orders, which reads as an empty load; that it did not show the 1,411 customers with x = 0; and that `calib_ref` was missing. All four are aggregates of the main file or of a split row, so Rule S and T1.26 still hold | `stage1/report.py`; T1.26 | Proposed; Ayes checks |

### 16.2 Open after S1.9a

| Item | Owner | Needed by |
|---|---|---|
| The card's "Reports exist for synthetic, online_retail_ii, orii_bench, cdnow (and pakistan)": the runner builds each main file and calls `write_report` inside `run_context` with the run's ID. S1.7 merged on 3 December 2026, so the reports now wait on the S1.9b runner alone | Ayes (S1.9b), with Ecie and Andre | Before the G1 evidence pack |
| The runner passes `extras`: `non_product_lines` and `rows_outside_cut` (SD-80), the non-product lines kept after R4, the field report's counts, `r4_orders_removed` (SD-93), and for `pakistan` the status counts of Section 14. It passes only the names of SD-90; `write_report` refuses any other, the counts of `SplitResult.sealed.rows` (SD-7, Section 15.5) among them. Ayes confirmed the call `write_report(conn, cfg, run_id=handle.run_id, extras=...)` inside `run_context` in the review of pull request 22 (3 December 2026) | Ayes, with Ecie | S1.9b |
| The T1.26 end-to-end synthetic run and T1.27, and the `stage1 report` and `stage1 crosscheck` commands (SD-94) | Ayes | S1.9b |
| The `orii_bench` explanation against Kumar (Section 12.3) goes into the G1 evidence pack and the deck beside the report's counts; the report carries the counts only | Ecie | G1 evidence pack |
| SD-8 (a rerun replaces the data rows and keeps the ledger rows of earlier runs) has no row in this file yet. SD-95 and `stage1/report.py` cite it from the build specification; once Ayes adds its row, Ecie checks that SD-95's wording matches | Ayes, then Ecie | Answered on 3 December 2026: SD-8 is in Section 15.2 and keeps the `run`, `artifact` and `cleaning_ledger` rows of earlier runs, which SD-95 matches |

Answered in the review of pull request 22 (3 December 2026): `stage1 report` writes nothing; it prints `reports/stage1_run.md`, and only the runner calls `write_report`, once, under the build's run (SD-88). The split of SD-94 is right, and both commands stay with S1.9b. Ayes initials Section 16.3 once the four fixes are in. Andre's check of H-15 is open; the dependency plan gives Andre the merge of S1.9a.

### 16.3 Sign-off for S1.9a

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie | 2 Dec 2026 | none |
| Ayes |  Ayes | 3 Dec 2026 | none |
| Andre | Andre | 3 Dec 2026 | none |

## 17. Decisions recorded in S1.9b (5 December 2026)

The choices below are those of Ayes, as driver of S1.9b (branch `feature/s1.9b-runner`), and follow the S1.9b plan of 5 December 2026. They close the way Section 1 describes, with the S1.9b pull request and the sign-off table at the end of this section. Numbering: SD-104 and SD-106 are decisions of S1.8b (pull request 21), the `#N/A` usernames and the skip message of a test whose public file is missing; SD-105 is the S1.9a decision that carried the number SD-103 until 6 December 2026 (Section 16.1); SD-107 and SD-108 are the S1.1 fix that the runner relies on (Section 4, pull request 30, merged on 5 December 2026).

### 17.1 New decisions for gaps in the S1.9b contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-109 | `pipeline.run(cfg, *, seed, allow_dirty=False, config_dir=None) -> RunOutcome` runs, in order: `integrity.preflight`; `db.clear_unusable_main` (SD-111); `run_context`; the loader; coverage from the loaded dates; R1 to R4; the order header; R4 on orders; the months; R5 only when `cfg.r5`, keeping the orders whose lines R5 kept; the occasions; `build_splits`; the recorded files (SD-110); `write_report` with the extras of SD-90; the post-run checks on a read-only connection (SD-112). The gate dataset arrives as occasions and skips every cleaning rule. A failed check raises `IntegrityFailure` (exit 4) and the run row says `failed`, so `RunOutcome.status` is `succeeded` whenever a value is returned. The resolved configuration holds the seed only as its command-line part, so `--allow-dirty` does not change the configuration hash; the run row records it | SD-71 sets the order; the pack's signature has no `config_dir`, which the loaders and `--config-dir` need (plan decision 5). `cfg.r5` has no reader before S1.9b: with R5 on, `orii_bench` keeps 375,660 lines in place of 392,687 | `stage1/pipeline.py`; T1.26; T1.27 | Accepted |
| SD-110 | Each run records every source file as `source_file` and, when it writes one, the sealed file as `sealed_file`, both with paths relative to the data folder. The reports stay relative to the dataset folder (SD-88). `preflight` refuses a source file that resolves outside the data folder, such as a link elsewhere, with `PathRefused` (exit 3), which takes an optional reason for this case. The refusal shows a public file's path from the data folder; for a local dataset it shows only the folder of the config entry (`a file in <folder>/`), never a file name, also when the entry names one file | Table 3.12 keeps the SHA-256 of every file a run reads or writes. `orii_bench` reads a file in the folder of `online_retail_ii`, so the dataset folder cannot be the base. A link elsewhere would record a file the data folder does not hold, and `record_artifact` cannot express its path (plan decision 4). A local file is named by the custodian and can hold a person's name or address (3.3.1), and an entry that names one file holds that name, so only the folder shows (review of pull request 31, and its re-review at `21dd24b`) | `stage1/pipeline.py`, `stage1/integrity.py`, `core/errors.py` | Accepted |
| SD-111 | `db.clear_unusable_main(cfg)` runs before the run row. It opens an existing main file for writing first, so SQLite rolls back a transaction a killed process left in its journal. A usable file stays. A file with no rows beyond its schema and dataset row, an empty file among them, is removed. A file with other rows is renamed `<id>.sqlite.old-<UTC time>` and kept, and only while the key exists when it holds customer keys. A frozen file, a file of another dataset and a file that is not a database are refused and left unchanged | Without it, `run_context` refuses every such file and no rerun can start (Section 6). Keeping an old file costs disk space only; deleting data cannot be undone. A rebuild with a new key would re-key every customer (SD-28, SD-108) (plan decision 3) | `core/db.py`; S1.9b rule tests | Accepted |
| SD-112 | The post-run checks, in order: `one_dataset_per_file`, `rule_s`, `sealed_hash`, `no_personal_columns`, `key_format`, `ledger_chain`, `report_clean`, `coverage_set`. Against pack Section 9.3: `ledger_chain` expects no rule for the gate dataset, R1 to R4 for a benchmark cut and R1 to R5 otherwise; `report_clean` checks the 12-character prefixes of SD-89, that the report on disk is the run's and that its bytes match the recorded artifacts; `no_personal_columns` skips SQLite's own tables; `coverage_set` is added. A check that cannot be evaluated, such as `rule_s` or `coverage_set` on a file without its dataset row, fails with its reason and the other checks still run. `sealed_hash` hashes the sealed file's bytes with `hashing.sha256_file`; it never opens the file as a database and does not import `core.sealed`. This hash is the one read of the sealed file outside `stage1.splits` and `stage2.holdout` | The gate run writes `sqlite_sequence`, whose column `name` would fail the check. SD-37 asks that coverage, months and tier be set once Stage 1 ends. SD-89 replaces the full hashes of the pack. Pack Section 9.3 asks for the `sealed_hash` check and also says the runner never opens a sealed file; a byte hash reveals no row, so it meets CONTRIBUTING rule 4 in substance, and recording it here settles the wording (review of pull request 31) | `stage1/integrity.py`; S1.9b rule tests | Accepted |
| SD-113 | `stage1 check` runs the post-run checks read-only on the newest build and prints one line each; without the split builder's summary, the ledger's last count is compared only when no sealed file exists. `stage1 report` prints `reports/stage1_run.md` only when the newest Stage 1 run succeeded and the file is the one that run recorded; otherwise it refuses (exit 4). `stage1 crosscheck` reads every `public/<id>/<id>.sqlite` read-only through its config, with `report.crosscheck` for the dataset rows (SD-94) and a check that every run row names the same dataset; local files are not opened, and the custodian checks a local file with `stage1 check` | A failed run leaves its report on disk (pack 9.7), and printing it would show a failed run's numbers as a result (3.3.5). `joenel` has no loadable config, and a public command should not open a local file (plan decisions 7 and 8) | `stage1/commands.py`, `stage1/integrity.py`; T1.28 | Accepted |
| SD-114 | `preflight` refuses a run when the loader, source, currency, minor unit, time zone or coverage basis in the config differs from the dataset row of the existing main file, and names the fields | The dataset row keeps the values of the file's first run, so the report would show the old values. Setting the file aside and rerunning rebuilds it with the new ones | `stage1/integrity.py` | Accepted |
| SD-115 | T1.27 runs Stage 1 twice, each in its own data folder, with the same export and the same key, and compares a content hash per table. It leaves out run IDs, times, `split.sealed_sha256` and `artifact.sha256`, the last two because they hash files that hold run IDs and times | With two keys every customer key differs. The pack's test would fail on correct code without the exclusions (plan decision 6) | T1.27 | Accepted |

### 17.2 Answers to open items

| Item | Answer |
|---|---|
| Section 6: rebuilding a main file after `SchemaDriftError`, or one left half-built | SD-111 |
| Section 16.2: the runner calls `write_report` inside `run_context` with `extras` | Done as confirmed: only SD-90 names, never the counts of `SplitResult.sealed.rows` (SD-7) |
| Section 16.2: the T1.26 end-to-end run, T1.27, and the `stage1 report` and `stage1 crosscheck` commands (SD-94) | Done; SD-113 and SD-115 |
| Section 16.2: reports for synthetic, online_retail_ii, orii_bench, cdnow (and pakistan) | The runner builds them; the recorded runs happen on main after the merge |
| The placeholder test `test_s1_1_placeholder_steps_exit_2` | Replaced by `test_s1_1_unknown_step_exits_2`, as Ayes approved (plan decision 1) |

### 17.3 Open after S1.9b

| Item | Owner | Needed by |
|---|---|---|
| SD-105: S1.9a renumbers its SD-103 (Section 16.1), cited in this file and in one comment of `tests/stage1/test_t1_26_report.py` | Ecie | Done on 6 December 2026: Section 16.1, the T1.26 comment and the S1.9a note say SD-105 |
| The recorded runs of synthetic, online_retail_ii, cdnow and orii_bench on main, then `stage1 crosscheck` and the recorded gate run | Ayes, with Andre for the gate | After this merges; before G1 |

### 17.4 Sign-off for S1.9b

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 6 Dec 2026 | none |
| Andre | Andre | 6 Dec 2026 | none |
| Ecie | Ecie | 6 Dec 2026 | none |

## 18. Local data at the 50 percent defense (5 December 2026)

Ayes recorded the choice below on 5 December 2026, as custodian (work pack C1), after the group agreed and then the sellers agreed that local results may be shown at the defense presentation. Section 17 and SD-109 to SD-115 are S1.9b (pull request 31, merged on 6 December 2026). The choice closes the way Section 1 describes, with its pull request and the sign-off table in Section 18.3.

### 18.1 Decision

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-116 | At the 50 percent defense the panel may see the aggregate results of `ato` on the custodian's laptop, with its network off. Only `ato` is shown: `joenel` has no declared range yet (SD-58), and no viewer or other interface shows `ato`. The DEMO-UI viewer (FX-1, UI-1 to UI-9) shows synthetic data and the CDNOW gate table only, refuses `ato` and `joenel` by name, and never runs on the custodian laptop. The Stage 1 run of `ato` happens before the day, under the Real Data Protocol and work pack C1, so nothing loads, cleans or rebuilds `ato` in front of the panel. On the day the custodian opens a plain terminal from the operating system, sets `CLV_CUSTODIAN=1` in that terminal only, and runs `stage1 report --dataset ato` and `stage1 check --dataset ato`, typing the dataset ID at the guard; the Stage 2 report of `ato` is shown the same way once it exists. Conditions: only the panel, under its NDA, and the three members are in the room; no photos, screenshots or recording; no file under `~/thesis-data/local/` or `~/thesis-secrets/` is opened except through these commands, and the sealed holdout file is never opened; no customer-level row, customer key, username, order ID or province reaches the screen, and the reports hold none. The live walk through every step runs on the synthetic export, which has the Shopee format and passes through the same loader, maps and rules as `ato`, and on Online Retail II, as the Defense Kit plans | The group agreed, and then the sellers, who control their buyers' data (thesis 3.3.1), agreed on 5 December 2026 that the panel may see the results at the defense presentation. Nothing leaves the laptop and only aggregates appear, as Master Specification Section 4.4 asks. The reports hold counts, dates and 12-character hash prefixes only (T1.26, SD-89), and no personal column reaches a frame (SD-67, SD-68). A first load of a seller export can stop on an unmapped status, on the date format of the export or on SD-73, and the Defense Kit forbids debugging in front of the panel, so the run happens before the day. The report names the dataset by its ID only (SD-92), and the ID points to the seller, so the slides follow each seller's naming preference (Section 8.5) | Defense Kit (23) Section 3, "Do not open any file under `~/thesis-data/local/` on the projector", and Section 6, rule 3, "Public data only on screen", for the defense day only; Real Data Protocol (22) Section 4, step 3, which copies figures by hand; work pack C1; the deck. The Word, PDF and text copies of the kit keep their wording until after the defense | Closed |

Amended on 7 December 2026: "and no viewer or other interface is built for the day" became the text above, so that SD-116 agrees with FX-1 option b (`docs/stages/demo/FREEZE_EXCEPTION.md`, pull request 33). Andre and Ecie had not initialled SD-116, so the amended text is the one all three initial. FX-1 and SD-116 are initialled together, or the demo viewer is dropped.

If the viewer is dropped under FX-1, condition 3 (not merged by the frontend lock, Tuesday 15 December 2026, 22:00; SC-1 as amended on 11 December 2026), the sentence about the DEMO-UI viewer describes nothing, and the rest of SD-116 stands as initialled. No viewer or other interface shows `ato` in either case.

### 18.2 Open after SD-116

| Item | Owner | Needed by |
|---|---|---|
| The Stage 1 run of `ato` (work pack C1). Pull request 31 merged on 6 December 2026; `s1.9` is tagged on the S1.9b merge commit `dfc85fd` (Ayes, 8 December 2026), since H-16 asks for the tag before any run of `ato`, the dry run included. The dry run planned for Tuesday 8 December became the intake check of 10 December 2026: it found an unmapped Shopee status, which SD-120 settles before the lock (Section 19, pull request 47). The recorded run, the one the defense shows, is made on `backend-lock` (SC-1; the tag is made on Sunday 13 December 2026, 12:00) on Sunday 13 December 2026, from 12:15, before the G1 evidence pack, the G1 sign-off (14:00) and the `ato` Stage 2 run (C2), so both stages of `ato` come from the locked code, as the other recorded runs do; every run and report is on Ayes's laptop by 21:00 (SC-1 as amended on 12 December 2026). Before the recorded run, Ayes lists `local/ato/raw/` and checks that the `<start>_<end>` dates in the file names cover 2020-07-01 to 2026-11-20 with no missing day, that no file falls outside that range, and that every name starts with the same `Order.<status>.`; the note records the number of files and the first and last dates, without the names. Stage 1 cannot find a missing monthly export itself: the coverage of a local dataset is its declared range (D1.4, SD-16), so a missing month would count as a complete month with no orders. This check is separate from the file-name check below, which looks for names that could identify the seller (SD-63, SD-68). Then the drill and the file-name check. If the recorded run fails, G1 waits for it; Ayes fixes the cause and reruns on `backend-lock` the same day if the fix can be made, and a failure that needs a code change goes through the one exception of SC-1. A failure not fixed by Sunday 13 December 2026, 21:00, goes into the documentation as pending, with its error, and is fixed on Monday 14 December after 10:00 (SC-1 as amended on 12 December 2026). If no recorded run succeeds by Monday 14 December, the last day that amendment holds a rerun, part 7 drops `ato`; the dry-run figures never go in the deck | Ayes | Sunday 13 December 2026, from 12:15, every run and report on Ayes's laptop by 21:00; rerun by Monday 14 December |
| How the deck shows `ato` (run sheet, part 7; Defense Kit v3, pull request 40). The deck quotes only the totals that Ayes copies by hand from the recorded report (Real Data Protocol (22) Section 4, step 3; after the recorded run on Sunday 13 December 2026); Ecie presents them. If the seller pages (UI-10 to UI-12) merged, the member presenting uploads the raw export on their own custodian laptop (SD-118, SD-119), and the Seller results page shows the customers by hash prefix (SD-117). Upload runs are demo runs and are never quoted. If the upload refuses, the presenter switches to another member's custodian laptop or shows the Seller results page of the recorded run's extract on Ayes's laptop, and nothing is debugged in front of the panel. Ayes runs `stage1 report --dataset ato` and `stage1 check --dataset ato` live, as SD-116 allows, only if the panel asks to see the source | Ecie, Ayes | Deck draft 2, once every report is on Ayes's laptop (Sunday 13 December 2026, 21:00; SC-1 as amended on 12 December 2026). Timeline v3 (pull request 40) sets the date of the draft |
| Each seller's written agreement to the defense presentation is kept with the signed NDA, outside the repository. Done: each seller signed an NDA on 8 December 2026 that covers the defense presentation under SD-116 to SD-119, including customer-level rows (SD-117), the live upload (SD-118), and the three custodian laptops, the USB hand-over and keeping the raw export until the defense (SD-119). Ayes reports on 13 December 2026 that the NDAs also cover full Stage 1 and Stage 2 runs on all three laptops, the check that SD-124 asks for before the hand-over (pull request 59, Section 22.3). The group holds the signed NDAs outside the repository (reported by Ayes on 8 and 13 December 2026); this repository never holds or quotes them | Ayes | Done, 8 December 2026; runs on three laptops: done, reported on 13 December 2026 |
| The adviser is told of SD-117 to SD-119. SD-119 departs from manuscript Section 3.2.12, which keeps the export "on one researcher's laptop" (`docs/ApprovedThesis.pdf`, p. 124), and `21_Notifications` asks for an adviser email on any decision that touches the manuscript. Ayes sends it (N12 channel), naming the three custodian laptops, the supervision and the deletion after the defense, and records its date and the adviser's answer in this row. If the adviser objects, SD-119 and SD-118 reopen and part 7 shows the recorded run on Ayes's laptop only. The email was sent on 12 December 2026 and covers full Stage 1 and Stage 2 runs on all three laptops (SD-124, pull request 59), as reported by Ayes. Ayes reports on 13 December 2026 that the adviser has answered by email and is in step with the schedule; no objection is reported. The answer is held outside the repository and is not quoted here. | Ayes | Done: email 12 December 2026; answer reported 13 December 2026 |
| A record for each custodian laptop (SD-119): full-disk encryption on, the Protocol Section 2 setup checked, the demo folders on the editor and tool deny list (Master Specification 4.4, layer 2), the date the raw export and the USB drive arrive, the supervisor at each step (the setup, the USB hand-over, the check on the day of the hand-over, the defense, the deletion), and the deletion date. SD-124 (pull request 59, Sections 22.2 and 22.3) adds WSL 2, the blocked-variables file and the guard drill on synthetic data to the setup, and `~/clv-local-run`, `~/clv-local-run-secrets` and every `set_aside/` folder of a seller to the deletion. The record goes in the Stage 1 CHECKLIST, as the demo HANDOVER, Section 3, says | Each member; supervisors to be named by the group | Setup: before the USB hand-over, which follows the G1 sign-off on Sunday 13 December 2026 and waits for the recorded `ato` Stage 1 run (SD-124, pull request 59, Section 22.3; the run plan of 12 December); deletion: after the defense |
| The Seller results extract, `extracts/ato.json` in Ayes's demo folder: Ayes writes it once from the recorded run (Tue 15 or Wed 16 December), keeps it off the USB copy of the reports, and deletes it after the defense with the demo folder; the date goes in the Stage 1 CHECKLIST | Ayes | After the defense |
| Review of `python -m clvpipe.demo extract`, the only demo command that reads a seller's main file: reviewed under the Real Data Protocol by the DEMO-UI reviewer (Andre, FX-1 condition 7), unless the group names another member | Andre (to confirm) | Before the frontend lock, Tuesday 15 December 2026, 22:00 (SC-1 as amended on 11 December 2026) |
| G1 and the raw export. Stage 1 SPEC Section 9, item 7 deletes the raw `ato` export once its load is verified, and the G1 checklist waits for it (pull request 35, Section D, item 7). SD-119 keeps the export until the defense, so G1 passes on a gate exception that cites SD-119, recorded under "Gate exceptions" in pull request 35 | Ecie (pull request 35), Ayes | G1, Sunday 13 December 2026, 14:00 (SC-1 as amended on 12 December 2026) |
| Code and test text that still says there is one custodian (`core/errors.py`, `core/guard.py`, the tests that assert the message, `CORE_INTERFACE.md`). The text stays as it is through the defense: it holds on each custodian laptop, because each member is the custodian on their own laptop (SD-119), and a change under `core` after the backend lock needs the SC-1 exception and repeats the recorded runs and the gate. It is changed after the defense | Ayes | After the defense |
| The Defense Kit and the Real Data Protocol state SD-116 to SD-119 in their Word, PDF and text copies | Group | After the defense |

Correction of 28 December 2026, outside the rows above: the third row says that each seller signed an NDA on 8 December 2026. `ato` signed its NDA & Research Informed Consent on 8 December 2026, and `joenel` signed its own on 25 November 2026, not on 8 December 2026 (Ayes, from the signed text, pull request 75, [comment of 27 December 2026](https://github.com/7Aceace/clv_thesis/pull/75#issuecomment-8110580852)). Section 25.7, term 1, names the clauses. Ayes confirmed on pull request 87 that `joenel`'s NDA of 25 November 2026 also covers the USB hand-over ([comment of 28 December 2026](https://github.com/7Aceace/clv_thesis/pull/87#issuecomment-8138374846)). What the row says the NDAs cover is unchanged.

### 18.3 Sign-off for SD-116

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 6 Dec 2026; amended text 7 Dec 2026 | none |
| Andre | Andre | 8 Dec 2026 | none |
| Ecie | Ecie | 7 Dec 2026 | none |

### 18.4 Customer-level results, hashed (8 December 2026)

The group decided on 8 December 2026 that the panel sees the actual figures of the seller datasets, customer by customer, with every customer hashed. The sellers agreed to the defense presentation under the NDA (Section 18.2, third item), and the panel works under its NDA. SD-117 widens SD-116 from totals to customer rows; Section 18.10 lists the sentences of SD-116 it replaces, and the rest of SD-116 stands.

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-117 | At the 50 percent defense the panel may also see the results of a local dataset customer by customer: for each customer of the `selection` and `reporting` calibration splits, the first 12 characters of its keyed hash, `x`, `t_x`, `t_cal` and `m_x_amt`, beside the Stage 1 report. The custodian writes them with `python -m clvpipe.demo extract --dataset <id> --to <demo data folder>` in the plain terminal of the custodian laptop, after the custodian guard, which does not change. The DEMO-UI viewer shows that extract on its "Seller results" page (UI-10), on the custodian laptop with the network off, sorted by hash prefix with no ranking by spend, and reads nothing else for that page. No username, name, phone, address, order ID or province reaches the screen: the extract reads only `customer_calib`, which holds the customer key and the calibration figures. The main file does hold the raw order ID (`order_header.order_id`) and the province (`line_item.delivery_province`); the extract never reads them, and no username, name, phone or address is stored at all (SD-67, SD-68). The sealed file stays closed until the freeze (Rule S). `joenel` follows once its declared range exists (SD-58). The extract is deleted after the defense | The group wants the panel to see the actual figures the method produces, not totals only. The customer prefix is new to SD-117: until now only file hashes appeared as 12-character prefixes (SD-89), and no report holds a customer key. A prefix does not show the username, and without the key nobody can compute it from a username, so a viewer cannot look a buyer up. It is not anonymous: the custodian, who holds the key, can link it to the buyer, and the seller, who holds the raw orders, could match a row by its counts and spend; the sellers agreed to customer-level rows in their NDAs of 8 December 2026 (Section 18.2). Sorting by prefix keeps the largest buyers from standing out at the top (UI-10). The guard keeps the raw export and the key away from every other process, which is what Section 3.3.3 asks | SD-116; FX-1 conditions 5 and 8 and UI-10 (`docs/stages/demo/`, pull request into `feature/demo-ui`); the run sheet, part 7 (pull request 40) | Closed |

Correction of 28 December 2026, outside the initialled row above: the Why column of SD-117 speaks of the sellers' "NDAs of 8 December 2026". `ato` signed its NDA & Research Informed Consent on 8 December 2026, and `joenel` signed its own on 25 November 2026, not on 8 December 2026 (Ayes, from the signed text, pull request 75, [comment of 27 December 2026](https://github.com/7Aceace/clv_thesis/pull/75#issuecomment-8110580852)). SD-117 itself is unchanged.

### 18.5 Sign-off for SD-117

Initials mean the member accepts SD-117. The group decided it together. For the text revised on 9 December 2026, Andre entered Andre's own row (`b256946`), and Ayes entered Ecie's row at Ecie's request. Andre also gave his initials for the text of `36a15f8` in the group call and chat (reported by Ayes on 13 December 2026).

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 8 Dec 2026; revised text 9 Dec 2026 | none |
| Andre | Andre | 10 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes at Ecie's request (Section 1, way 2; Ecie initialled the text of `36a15f8` on pull request 37) | 9 Dec 2026 | none |

### 18.6 A raw export uploaded and hashed live (8 December 2026)

The group decided on 8 December 2026 that the defense shows the pipeline ingesting the raw export of a seller and hashing it inside the pipeline, not only its results. SD-118 allows that for the demo viewer. It changes the clauses of SD-116 and SD-117 that keep raw data and the viewer apart ("nothing loads, cleans or rebuilds `ato` in front of the panel"; the viewer "never opens the raw export"), as Section 18.10 lists; the rest of both stands.

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-118 | At the 50 percent defense the custodian may upload the raw Seller Centre export of a local dataset in the demo viewer's "Seller upload" page (UI-11) and run Stage 1 on it live, on the custodian laptop with the network off. The custodian starts the viewer from the plain terminal with `CLV_CUSTODIAN=1`. The order of an upload is: the browser reads the chosen files and Streamlit passes their bytes to the viewer (`local.ingest_upload`); the custodian guard, unchanged, then asks for the dataset ID in that terminal, on the first upload of the process only; the file names and the dates in them are checked (UI-12); only then are the files written and Stage 1 run. Nothing reaches the disk before the guard passes. The files go into `local/<id>/raw/` of the demo's own data folder, never `~/thesis-data`, and Stage 1 hashes every buyer with that folder's own key, never the key in `~/thesis-secrets`. The screen shows the Stage 1 report and each customer's 12-character hash prefix (SD-117), never a raw row, username, name, phone, address, order ID or province. The recorded runs on `backend-lock`, their key and their sealed files are not touched, and the deck still quotes the recorded run (18.2). The conditions of FX-1 conditions 5 and 6 as amended on 8 December 2026 and of UI-11 apply (pull request 33): the sealed file the run writes is never opened; the upload goes through a private browser window with no extensions and no sync, with the network off; the viewer is stopped after the demo, because the guard's confirmation lasts for the whole process; and if the live run refuses, the presenter shows the recorded report, and nothing is debugged in front of the panel. The demo folder, its key and its sealed file are deleted after the defense | The group needs to show that the method itself turns a raw seller export into hashed customers (3.2.1, 3.2.12), which a recorded run alone cannot show. The guard's four conditions keep the upload with the custodian at the custodian laptop. A separate folder and key keep a live run from replacing the recorded files on the eve of the defense; its counts match the recorded run when the files are the same, which the panel can check | SD-116; SD-117; FX-1 condition 5 and 8, UI-3, UI-4 and UI-11 (`docs/stages/demo/`); the Defense Kit v3, Section 3 and Section 6, rule 3 (pull request 40) | Closed |

### 18.7 Sign-off for SD-118

Initials mean the member accepts SD-118. The group decided it together. For the text revised on 9 December 2026, Andre entered Andre's own row (`b256946`), and Ayes entered Ecie's row at Ecie's request. Andre also gave his initials for the text of `36a15f8` in the group call and chat (reported by Ayes on 13 December 2026).

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 8 Dec 2026; revised text 9 Dec 2026 | none |
| Andre | Andre | 10 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes at Ecie's request (Section 1, way 2; Ecie initialled the text of `36a15f8` on pull request 37) | 9 Dec 2026 | none |

### 18.8 Three custodian laptops (8 December 2026)

The group decided on 8 December 2026 that the laptops of all three members are custodian laptops at the defense, and each is used there. SD-119 records that. Where SD-116, SD-117 and SD-118 say "the custodian" or "the custodian laptop", they now mean any of the three members on their own laptop, under the conditions below; the rest of those decisions stands.

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-119 | For the 50 percent defense, the laptops of Ayes, Andre and Ecie are custodian laptops, and each member is the custodian of the local data on their own laptop. Each laptop meets the same conditions: full-disk encryption on; the Real Data Protocol (22) Section 2 setup, that is a plain terminal from the operating system, editor integrations and automation tools closed, a clean checkout of `defense-50`, `CLV_CUSTODIAN=1` set in that terminal only and never in a shell profile, and the blocked-variables file in place; the network off while a local file is open. The raw Seller Centre export reaches the other two laptops only on an encrypted USB drive handed over in person, never through the repository, a cloud drive, a chat, email, a shared document or any external service (Protocol Section 1). Each member uploads it in the viewer's "Seller upload" page into their own demo data folder, with that folder's own key (SD-118). The recorded runs, `~/thesis-data/local/` and `~/thesis-secrets/` stay on Ayes's laptop, where C1 and C2 ran (18.2). The raw export is kept until the defense, in place of Protocol Section 4, step 5; after the defense each member deletes the raw export, their demo folder and its key, and the USB copy is wiped, and each records the date in the Stage 1 CHECKLIST (Protocol Section 6). Each laptop is used under supervision: another member is present at the USB hand-over, the setup, the Saturday check, the defense and the deletion, and the laptop record (Section 18.2) names who. A suspected incident on any of the three laptops follows Protocol Section 5 | All three members present, and each shows the pipeline ingesting and hashing a raw export on the laptop in front of them. Each laptop then holds the export, so each needs the custodian guard and the Protocol's conditions, not only Ayes's. The guard is per machine and per process, so it needs no change. Each laptop's own demo key gives the same buyer a different hash prefix on each laptop; the customer counts match, and prefixes are compared on one laptop only. The recorded runs stay on one laptop so the deck quotes one source | SD-116; SD-117; SD-118; Real Data Protocol (22) Sections 1, 4, 5 and 6; Stage 1 SPEC Section 9, item 7, and the G1 checklist, by a gate exception (Section 18.2; pull request 35); manuscript 3.2.12, "one researcher's laptop" (adviser told, Section 18.2); FX-1 condition 8 and UI-11 (`docs/stages/demo/`); the Defense Kit v3, Sections 3 and 5 and Section 6, rule 3 (pull request 40) | Closed |

### 18.9 Sign-off for SD-119

Initials mean the member accepts SD-119. The group decided it together. For the text revised on 9 December 2026, Andre entered Andre's own row (`b256946`), and Ayes entered Ecie's row at Ecie's request. Andre also gave his initials for the text of `36a15f8` in the group call and chat (reported by Ayes on 13 December 2026).

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 8 Dec 2026; revised text 9 Dec 2026 | none |
| Andre | Andre | 10 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes at Ecie's request (Section 1, way 2; Ecie initialled the text of `36a15f8` on pull request 37) | 9 Dec 2026 | none |

### 18.10 What SD-117 to SD-119 replace, and the revision of 9 December 2026

The SD-116 row stays as initialled (Section 18.3). Where its text and the first text of SD-117 and SD-118 disagree with the decisions of 8 December 2026, read them as follows.

| Record | Initialled text | Now reads |
|---|---|---|
| SD-116, Choice | "no viewer or other interface shows `ato`" | The DEMO-UI viewer shows `ato` on its seller pages only (UI-10, UI-11): customers by 12-character hash prefix (SD-117) and a live upload of the raw export (SD-118), on a custodian laptop (SD-119) |
| SD-116, Choice | "The DEMO-UI viewer (FX-1, UI-1 to UI-9) shows synthetic data and the CDNOW gate table only, refuses `ato` and `joenel` by name, and never runs on the custodian laptop" | The synthetic pages show synthetic data and the CDNOW gate table and refuse every other dataset ID; the seller pages read `ato` or `joenel` behind the guard and run only on a custodian laptop (FX-1 conditions 5 and 8 as amended, pull request 33) |
| SD-116, Choice | "nothing loads, cleans or rebuilds `ato` in front of the panel" | The recorded run is still made before the day; a live upload into the demo folder may load and hash the raw export in front of the panel, as a demo run that is never quoted (SD-118) |
| SD-116, Conditions | "no customer-level row, customer key, username, order ID or province reaches the screen" | Customer-level rows reach the screen as a 12-character hash prefix with `x`, `t_x`, `t_cal` and `m_x_amt`; no full customer key, username, name, phone, address, order ID or province (SD-117) |
| SD-116, Choice | "on the custodian's laptop" | On any of the three members' laptops, each its own custodian (SD-119) |
| SD-117 (8 December) | "the viewer ... never opens the raw export, the main file of the seller, the secrets folder or the key" | The Seller results page reads the extract only; the Seller upload page reads the demo folder's own main file read-only, after `stage1.pipeline.run` has read the raw export with the demo folder's own key (SD-118; FX-1 condition 5 as amended) |
| SD-117 (8 December) | "because none exists in the main file to copy (SD-67, SD-68)" | The extract reads only `customer_calib`; the main file holds the order ID and the province, and the extract never reads them |
| SD-117 (8 December) | "A customer appears as a hash prefix, as in the reports; without the key ... a prefix cannot be traced to a buyer" | The prefix is new to SD-117; it is not anonymous to the custodian or the seller (the Why column above) |
| SD-118 (8 December) | "asks for the dataset ID in that terminal before anything is written" | The order of the steps, with the browser reading the files first (the Choice column above) |

Revision of 9 December 2026. Ayes revised SD-117, SD-118 and SD-119 in one commit, as the reviews of pull request 37 asked (Ecie, rounds 3 to 5; Andre, 8 December 2026; Ayes, 8 December 2026, items 1 to 16). The decisions do not change; the wording, the reasons and the Affects columns do, and Section 18.2 gains the open items. Since Closed rows changed, SD-117 to SD-119 were Accepted until Andre and Ecie initialled the revised text (Section 1). Ecie initialled it on 9 December 2026 and Andre on 10 December 2026 (`b256946`), both with no objections, so SD-117 to SD-119 are Closed again.

## 19. Decisions recorded in C1 (10 December 2026)

The choice below settles the status question of the first Ato intake (pack C1, 10.2 step 5), on branch `fix/c1-shopee-statuses`, pull request 47. Ecie, Andre and Ayes each answer B on the pull request on 10 December 2026. Section 18 and SD-116 to SD-119 are kept for the branch `docs/c1-ato-at-defense`. The row counts behind the checks stay on the custodian laptop (Real Data Protocol); the note `docs/notes/2026-12-10-c1-shopee-statuses.md` gives the checks without figures.

### 19.1 New decision

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-120 | Shopee's undated `Order Received` counts as completed: `config/status_maps/shopee.yaml` lists it under `completed` with `Completed`. The eight labels `Order Received, but buyer can raise return/refund until <date>`, one for each date from 2026-12-08 to 2026-12-15, stay under `removed`. Before the merge, a read-only check on the custodian laptop finds no order with the undated label in another file or with another status, so no order counts twice | The first Ato intake refuses on these nine labels. Ecie: the undated label marks purchases whose status had not yet changed to `Completed` when the file was exported; the dated labels mark orders whose buyer can still raise a return or refund, which D1.2 keeps out. Some orders with the undated label fall inside the modelled months (July 2020 to October 2026), so leaving the label out would drop purchases; the dated labels hold only November and December 2026 orders, which R5 removes in any case. Andre asks for the double-count check, and for D1.2, the status-map test and the C1 note to follow the decision (review of pull request 47) | D1.2; `config/status_maps/shopee.yaml`; `test_repo_shopee_status_map_removes_the_s1_2_placeholder_statuses`; the C1 note | Accepted |

### 19.2 Sign-off for SD-120

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 10 Dec 2026 | none |
| Andre | Andre | 10 Dec 2026 | none |
| Ecie | Ecie | 10 Dec 2026 | none |

## 20. Decision proposed in the review follow-ups of pull request 50 (11 December 2026)

Ecie's review of pull request 50 found that the RFM-T cross-check of T1.18 refuses correct customers with large amounts. The choice below changes how `features.rfm_t` reads "agree to 1e-9", so it waits for the initials of all three members before the branch `fix/stage1-core-review-followups` merges (CONTRIBUTING rule 1).

### 20.1 New decision

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-121 | T1.18's "agree to 1e-9" stays absolute for `x`, `t_x` and `t_cal`. For the amounts `m_x_amt` and `v1_amt` it is read as absolute up to 1 and relative above 1: the cross-check fails when the independent and PyMC-Marketing values differ by more than `1e-9 * max(1, abs(library value))` | `v1_amt` and `m_x_amt` are amounts in currency units. A float carries a rounding of about 2.2e-16 times its size, so an absolute 1e-9 refuses a correct customer from about 4.5 million currency units. In tests on the current code, five purchases totalling about 12.6 million PHP fail the cross-check, as do 16 of 100 random customers near 10 million PHP; none fails below 1 million. A real disagreement of 1.4e-9 relative at 7 million, or 2e-9 on a small amount, still fails. `x` is a whole number, so a real difference is at least 1. `t_x` and `t_cal` reach about 333 weeks for the longest window, where rounding is about 6e-14, far below 1e-9; a relative reading would loosen their check about 330 times for no reason | `stage1/features.py` (`CROSSCHECK_TOLERANCE`); T1.18 tests; the gate pass (`gate.relevant_files` covers `stage1`) | Closed 12 December 2026: Ayes, Andre and Ecie initialled (Section 20.2) |

### 20.2 Sign-off for SD-121

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 12 Dec 2026 | none |
| Andre | Andre, entered by Ayes (agreed in the group call and chat); the narrower text he asked for in his review | 12 Dec 2026 | none |
| Ecie | Ecie | 12 Dec 2026 | none |

Andre's review of pull request 54 narrowed the relative reading to the amounts after Ayes and Ecie had initialled. Ayes approves the narrower text, and Ecie's initials cover it too: Ecie proposed this wording in the re-review (pull request 54, 12 December 2026).

Known limit: `v1_amt` is compared with the customer's total minus `x` times the library's `m_x_amt`, so its rounding follows the total and not the first purchase. A first purchase of about 3 PHP or less followed by repeats of 1 to 5 million PHP each can still fail the cross-check (24 of 200 random customers with a first purchase of 0 PHP, 37 of 200 up to 3 PHP; none from 10 PHP, and none with repeats up to 300,000 PHP). The run stops and writes no wrong value. SD-121 does not change this.

### 20.3 Interface changes on the same branch

These two changes carry out rules that are already recorded, so they take no decision ID and are not part of the sign-off above.

| Change | Why | Affects |
|---|---|---|
| `registry.mark_succeeded(conn, run_id)` is new. It marks a running run `succeeded` inside the caller's transaction, and `run_context` keeps that status, even if the step fails afterwards. A step calls it only as its last write, because an earlier call would hide a later failure | The freeze row and the short tier's choice are written once (Stage 2 SPEC 4.5, T11). Their run's success has to commit with them, or a failed final update leaves a row that cannot change under a run that never succeeded | `core/registry.py`; `stage2/selection.py` and `stage2/reporting.py` (Stage 2 `DECISIONS.md`, section S2.3b); `CORE_INTERFACE.md` Section 2.8 |
| `report.write_report` and `report.build_report` take `config_dir=None`, beside the arguments of SD-88. The runner passes its own folder. Without it, the report reads the default folder, as before | SD-90 checks the `status_counts` labels against the dataset's status map, and the run loads that map from `--config-dir` (SD-109). The report now reads the same map | `stage1/report.py`; `stage1/pipeline.py` |

## 21. The dirty-tree message (12 December 2026)

The second text of `DirtyTreeError` (SD-31) told every reader to "pass --allow-dirty". Four steps refuse a dirty tree whatever the flag says. `stage2 freeze`, `stage2 report` and `stage2 seasonality` (decision 4 of S2.5) raise `DirtyTreeError`, so their message sent the user to a flag that cannot help; `stage2 seasonality --allow-dirty` still exits with code 2. `stage2 gate` refuses with its own `GateRefused` text, so the new text never appears for it. The error is raised in `core`, which is part of the gate fingerprint, so the change goes in before the backend lock (SC-1) as a pull request of its own. Section 20 and SD-121 are on main (pull request 54).

### 21.1 New decision

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-122 | The dirty-tree text becomes `The working tree has uncommitted changes. Commit them. --allow-dirty (recorded in the run row) works only for a step that takes it; freeze, report and seasonality do not.` The exit code stays 2 and the "not a Git checkout" text is unchanged. The `--allow-dirty` help text in `core/cli.py`, which every step shows, becomes `record a dirty tree in the run row; taken only by stage1 run and by stage2 fit, validate and deploy (S2.6)`. No call site, signature or check changes | One text serves every step, so no step needs a keyword or a second class. A step that takes the flag still reads the right instruction, and a step that does not no longer sends the user to it. SD-31 fixed the second text; this changes its wording only. The help names the steps that take the flag, because `stage2 gate` refuses a dirty tree and `stage1 intake`, `stage1 check`, `stage1 report` and `stage1 crosscheck` ignore the flag (reviews of pull request 58). It names `stage2 deploy` before S2.6 registers that step: a later change of `core/cli.py` would end the gate pass that `stage2 deploy` checks | `core/errors.py`, `core/cli.py`, `CORE_INTERFACE.md` (errors table), `tests/stage1/test_t1_03_run_ledger.py`, `tests/test_s1_1_core_rules.py` | Closed 12 December 2026: Ayes, Andre and Ecie initialled (Section 21.2) |

### 21.2 Sign-off for SD-122

Andre and Ecie agreed in the group call and group chat of 12 December 2026, and Ayes enters their rows (Section 1). The help text changed after that, as both asked in their reviews of pull request 58. Ecie's review confirms the row in writing and agrees to a help text that names only the steps that take the flag. Andre's row covers the message text; Andre confirms the new help text in pull request 58 before the merge.

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 12 Dec 2026 | none |
| Andre | Andre, entered by Ayes (agreed in the group call and chat) | 12 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes (agreed in the group call and chat; confirmed in the review of pull request 58) | 12 Dec 2026 | none |

## 22. Custodian runs on three laptops, and repeated runs (12 December 2026)

Ayes proposes the decision below on 12 December 2026 (decision B of the group plan), on branch `docs/c1-custodian-runs`. It amends SD-119, which is in Section 18. Section 20 (SD-121), Section 21 (SD-122) and Section 23 (SD-123, the declared range of `joenel`) stand beside it. The three members agree in the group chat and group call of 12 December 2026 (Section 22.4). The recorded runs are to be redone on `backend-lock-3` by the N5 of 16 December 2026 (Section 22.5). The hand-over waits for the items of Section 22.3; the table there shows which are done.

### 22.1 New decision

| ID | Choice | Affects | Status |
|---|---|---|---|
| SD-124 | All three members may run Stage 1 and Stage 2 on the seller data, each on their own custodian laptop, as often as they need. Each dataset keeps one cited source: one recorded run on one laptop. Parts 1 to 8 give the terms | SD-119 (Section 22.2); SD-118, unchanged; SD-8, unchanged; Real Data Protocol (22) Sections 1, 2, 4 and 6; manuscript Section 3.2.12, "one researcher's laptop"; packs C1 and C2 | Closed |

| Part | Choice | Why |
|---|---|---|
| 1. Recorded runs | Recorded runs are made on two laptops, and the deck and the documentation cite these runs only. Ayes: `cdnow`, `ato` and `joenel`. Andre: `synthetic`, `online_retail_ii`, `orii_bench` and `pakistan`. Both laptops run on `backend-lock-3` (commit `c172101`) and both run the CDNOW gate; the two printed gate tables must agree row by row, in the 30 numbers and their marks to the printed digits, before any other recorded run counts. The table holds no customer key; keys and customer hashes differ between laptops and are never compared (part 2) | One laptop cannot finish every run between the lock and the documentation deadline. One source for each dataset keeps every quoted figure traceable to one run row |
| 2. Check runs | Andre and Ecie run `ato` and `joenel` as check runs, Stage 1 and Stage 2, in `~/clv-local-run` with their own keys in `~/clv-local-run-secrets`. A check run is never cited. Its counts must equal those of Ayes's recorded run. The members compare them in person; no figure goes into the repository, a chat or an issue. If a count differs, the figure is not quoted until the cause is known, and the cause is looked for on synthetic data | A second and third machine show that the pipeline gives the same counts from the same export. The keys differ, so customer hashes differ between laptops and are never compared |
| 3. Hand-over | The raw exports go from Ayes to Andre and Ecie on an encrypted USB drive, in person, with another member present (SD-119), and only after Ayes's recorded Stage 1 run of `ato` succeeds. `joenel` follows the same rule, and runs on no laptop before its declared range is recorded (SD-58). The laptop record (Section 18.2) holds the date. The keys are never copied | The export is known to be complete and readable before it is copied. A copied key would let two laptops produce the same hashes |
| 4. Laptop conditions | The conditions of SD-119 hold. On Windows, every run is made in Ubuntu under WSL 2, with the repository, the data and the keys on its Linux file system, and BitLocker or device encryption is on for drive C | Key files need owner-only rights (SD-29), and the Linux file system of WSL 2 is a file on drive C, so it is encrypted only if that drive is |
| 5. Adviser | Ayes tells the adviser of the three-laptop runs before the hand-over. If the adviser objects, no hand-over takes place and SD-119 holds | SD-124 widens a departure from manuscript Section 3.2.12 |
| 6. Repeated runs | Practice, dry and check runs may be repeated at any time, without asking, also after a freeze. Before a repeat, the files of the last run (main file, sealed file, reports and saved models) are moved together into a dated folder under `set_aside/` in the dataset folder, so the next run starts from fresh files and writes its own report. Nothing is deleted before the defense. No freeze row, trigger or check is edited or switched off | SD-8 refuses a rerun after a freeze in the same main file, which protects a recorded result. Moving the whole run keeps its freeze row with it and leaves that rule in force |
| 7. Recorded runs stay | A recorded run is marked as kept once it succeeds and is not moved. Repeating one needs a group decision (N5). The recorded run of a dataset is the run made for that purpose on the lock tag; it is never picked from several runs by its results | Choosing among runs after seeing the reporting holdout would turn the holdout into a selection set |
| 8. What a repeat may not change | No rule, threshold, window, model choice or configuration changes because of what a repeated run shows. Each member logs every run of seller data: date, dataset, commit, run ID, exit code and purpose, without figures | Repeated runs on local data show the reporting holdout more than once. The log lets a reviewer see that nothing was tuned on it |

### 22.2 What SD-124 changes in SD-119

| SD-119 text | Now reads |
|---|---|
| "a clean checkout of `defense-50`" | Recorded and check runs use `backend-lock-3`; the viewer upload uses `defense-50` |
| "Each member uploads it in the viewer's "Seller upload" page into their own demo data folder" | This stays (SD-118, `~/clv-demo-data`). Each member may also make the check runs of part 2 in `~/clv-local-run` |
| "The recorded runs, `~/thesis-data/local/` and `~/thesis-secrets/` stay on Ayes's laptop" | This stays for `ato` and `joenel`. The recorded runs of the synthetic and public datasets of part 1 are on Andre's laptop |
| "The raw export is kept until the defense ... after the defense each member deletes the raw export, their demo folder and its key" | This stays, and the deletion also covers `~/clv-local-run`, `~/clv-local-run-secrets` and every `set_aside/` folder of a seller. It is supervised and dated as SD-119 says |
| "the Saturday check" | The check of the laptop on the day of the hand-over |

### 22.3 Open before the hand-over

| Item | Owner | Needed by |
|---|---|---|
| The adviser email covers the three-laptop runs; its date and the answer go in Section 18.2 | Ayes | Done: email 12 December 2026, answer reported 13 December 2026 (Section 18.2) |
| The signed NDA of each seller covers Stage 1 and Stage 2 runs on three laptops, and not only the viewer upload. Ayes reads it and records yes or no here, without quoting it. If it does not, the seller agrees in writing first | Ayes | Done: yes, reported on 13 December 2026 (Section 18.2) |
| The laptop record of Andre and of Ecie is complete: encryption on, WSL 2, the blocked-variables file and the guard drill on synthetic data | Andre, Ecie | Before the hand-over |
| The declared range of `joenel` (SD-58) is recorded in its own pull request | Ayes | Done: SD-123, Section 23 |

### 22.4 Sign-off for SD-124

Initials mean the member accepts parts 1 to 8 and Section 22.2. Andre and Ecie give their agreement in the group chat and group call, and Ayes enters their rows (Section 1).

| Member | Initials | Date | Objections (parts) |
|---|---|---|---|
| Ayes | Ayes | 12 Dec 2026 | none |
| Andre | Andre, entered by Ayes (agreed in the group chat and group call) | 12 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes (agreed in the group chat and group call) | 12 Dec 2026 | none |

### 22.5 The recorded runs redone on `backend-lock-3` (16 December 2026)

Ayes proposed on 16 December 2026 (N5, pull request 59): redo the recorded runs on `backend-lock-3`, because the earlier fits name a gate pass that is no longer current, `deploy-report` was not available, and pull request 65 changes the convergence rule. The new runs replace the old ones whatever they show, and the old runs stay in `set_aside/` (SD-124, parts 6 and 7). Andre agreed in his comment of 16 December 2026, after checking that `backend-lock-3` is `c172101`, the main of that day, with pull requests 61 and 65. Ecie agreed in her comment of 23 December 2026, accepting Andre's three conditions as recorded here, and asked for her agreement to be entered; Ayes enters it below.

This is the group decision that part 7 asks for. It changes no rule of SD-124. Andre's three conditions hold:

- Pull request 59 merges first, so the redo follows SD-124 as it stands on main. Part 1 and Section 22.2 name `backend-lock-3`.
- The CDNOW gate comes first. Ayes and Andre both run it on `backend-lock-3` and compare the printed tables row by row. No other recorded run counts until they agree (part 1).
- Before each new recorded freeze except `synthetic`, Ayes and Ecie confirm in the group chat, with the dataset, the tag and "H-29 confirmed" (Stage 2 `DECISIONS.md`, "The check before each recorded freeze, H-29").

Ayes redoes the runs of part 1 on his laptop in this order: `cdnow` first, as the gate run that is compared with Andre's; then, once the gate tables agree, `ato`, then `joenel`. Once the gate tables agree, Andre redoes `synthetic`, `online_retail_ii`, `orii_bench` and `pakistan` on his laptop. Each member logs each run (part 8). If a run fails or the gate tables differ, the member posts the step and the exit code on pull request 59, and the runs after it wait.

For each recorded freeze other than `synthetic`, whoever runs it first pings Ayes and Ecie in the group chat with the dataset and the tag, and waits for both "H-29 confirmed" lines before running it.

| Member | Answer to the N5 | Date |
|---|---|---|
| Ayes | Proposed it | 16 Dec 2026 |
| Andre | Agree, with the three conditions above (comment on pull request 59) | 16 Dec 2026 |
| Ecie | Agree, accepting the three conditions (comment on pull request 59), entered by Ayes | 23 Dec 2026 |

### 22.6 The recorded runs use `backend-lock-4` (D11, 23 December 2026)

Ayes proposes on 23 December 2026: the recorded and check runs of SD-124, not yet redone on `backend-lock-3`, are made on `backend-lock-4` (`c27d35c`). Read `backend-lock-4` where parts 1 and 2 of Section 22.1, Section 22.2 and Section 22.5 name `backend-lock-3`. Everything else in SD-124 and Andre's three conditions stay.

- **Why.** The code under `src/` and the files under `config/` are the same on both tags. Only `environment.yml` and documents differ. The SC-1 fourth amendment (pull request 69) compares with `backend-lock-4`, so one tag serves the runs and the check. A new environment built from `environment.yml` also works on this tag, and not on `backend-lock-3`.
- **The gate.** Both laptops build the environment from `conda-lock.yml` and run the CDNOW gate on `backend-lock-4` first. The gate hashes the library versions, so an earlier pass is not reused.
- **One checkout.** Each recorded run stays on the tag until its last Stage 2 step, because `stage2 report` and `stage2 seasonality` refuse another commit.

It takes effect when all three have answered. Until then `backend-lock-3` holds, and no recorded run starts. All three answered on 23 December 2026, so `backend-lock-4` applies.

| Member | Answer | Date |
|---|---|---|
| Ayes | Yes | 23 Dec 2026 |
| Andre | Yes, with the three conditions unchanged (comment on pull request 69), entered by Ayes | 23 Dec 2026 |
| Ecie | Yes (comment on pull request 69), entered by Ayes at Ecie's request | 23 Dec 2026 |

## 23. The declared range of Joenel (12 December 2026)

SD-58 kept the range of `joenel` empty until the export arrived. It has arrived, and the three members agree on the range below in the group call and group chat of 12 December 2026. Sections 18 and 22 are in pull requests 37 and 59.

### 23.1 New decision

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-123 | `joenel` is loaded with the declared range 2023-11-01 to 2026-10-31, 36 complete months. Export files that start on or after 1 November 2026 stay out of `local/joenel/raw/`. Orders are dated by `Order Creation Date`, as for `ato`, because both use the Shopee column map | D1.4 takes the coverage from the date range of the exports, and no order date moves it. The end of October is the last month end at which both sellers have the same two holdout years: November 2024 to October 2025 (selection) and November 2025 to October 2026 (reporting). Orders of November 2026 and later can still be open for a return or refund at the export date, which D1.2 keeps out (SD-120), so their months are not settled. 36 months meet the long tier, so the model is selected on one holdout and reported on another (Section 3.2.5) | SD-58 (closed for `joenel`); SD-16; D1.4; `config/datasets/joenel.yaml`; `test_repo_joenel_config_holds_the_declared_range`; `test_repo_local_config_refuses_an_empty_declared_range` | Closed |

| Split | Calibration | Holdout |
|---|---|---|
| `selection` | 2023-11-01 to 2024-10-31 | 2024-11-01 to 2025-10-31 |
| `reporting` | 2023-11-01 to 2025-10-31 | 2025-11-01 to 2026-10-31 |

`test_repo_joenel_config_refuses_until_declared_range_is_set` asserted the empty range of SD-58, so it cannot hold once the range is set. Two tests replace it: one checks the range, the tier and the holdouts, and one keeps the rule it stood for, that a local dataset with an empty range is refused.

### 23.2 Sign-off for SD-123

Initials mean the member accepts SD-123 and the replacement of the test above. Andre and Ecie give their agreement in the group call and group chat, and Ayes enters their rows (Section 1).

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 12 Dec 2026 | none |
| Andre | Andre, entered by Ayes (agreed in the group call and chat) | 12 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes (agreed in the group call and chat; confirmed in the review of pull request 60) | 12 Dec 2026 | none |

## 24. D1.12, the retention period (13 December 2026)

D1.12 asks how long the data of each seller is kept; Stage 1 SPEC Section 6 recommends a period set with each seller, which the panel review flagged as missing. Each local seller has signed the consent form, and the period below is agreed with each of them. The terms stay with the signed documents, outside the repository (Section 18); this section records the end date only. Section 22 is on `main` since 23 December 2026 (pull request 59).

### 24.1 New decision

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-125 | D1.12: the data of `ato` and `joenel` is kept until 30 May 2027 at the latest. That covers the raw exports, the main and sealed files, the keys and the reports, on every laptop that holds them. By that date each member deletes them and records the date in the Stage 1 checklist. An earlier deletion that another decision requires still applies: SD-119 (Section 18.8) is unchanged | The date is the one agreed with each seller and held in the signed consent forms. Recording the date alone answers D1.12 without disclosing the terms of the agreements | D1.12 (Section 6); Stage 1 CHECKLIST Section A, "Retention period agreed with each seller" and "Consent form"; SD-119 unchanged | Closed (14 December 2026) |

### 24.2 Sign-off for SD-125

Initials mean the member accepts SD-125.

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie | 13 Dec 2026 | none |
| Ayes | Ayes, entered by Ecie at Ayes's request (group chat) | 14 Dec 2026 | none |
| Andre | Andre, entered by Ecie at Andre's request (group chat) | 14 Dec 2026 | none |

With three sets of initials, SD-125 and D1.12 read Closed on 14 December 2026, and D1.12 leaves the list of Section 6.

Note of 23 December 2026, outside the initialled row: SD-125 says that SD-119 is unchanged, which was true on 14 December 2026. SD-128 (Section 25.4) has since amended SD-119. The raw exports are deleted on the first Saturday after the 100 percent defense, or, if the NDAs end first and no extension is signed, on the last day they cover, and that earlier day holds for them. 30 May 2027 stays the latest date for the recorded runs and the reports, which follow D1.12 (Section 25.4, point 3).

## 25. The redefense of 8 January 2027: the trace, the sellers' results and the exports (23 December 2026)

These are D2 to D4 of the redefense plan (`docs/redefense/PLAN.md`). D1, the dates and the paths that may change, is the fourth amendment of SC-1 (`docs/kit_v3/SC-1_Defense_Dates_Decision.md`, pull request 69). Section 22 is on `main` since 23 December 2026 (pull request 59), and Section 24 is in pull request 63.

### 25.1 New decisions

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-126 | The command group `trace` may show what each step of Stage 1 and Stage 2 receives, removes and gives, on the terms of Section 25.2 | The panel asked to see the changes at each step, including the hashing. No step prints its rows today | `src/clvpipe/trace/`; UI-19 | Closed |
| SD-127 | At the redefense the panel sees the results of `ato` and `joenel`, Stage 1 and Stage 2, on the terms of Section 25.3 | The sellers agreed to it in their NDAs (reported by Ayes on 23 December 2026). The synthetic data tests the software; the sellers' results are what the study is about | SD-116 and SD-117, which it widens; UI-6; UI-10; UI-18; UI-19 | Closed on 23 December 2026, when Ayes confirmed the NDA check of Section 25.4 |
| SD-128 | The raw seller exports are kept until the 100 percent defense and then deleted, on the terms of Section 25.4 | SD-119 deletes them after the defense. The redefense needs the same data, and Gate G4 of Stage 4 needs one production run for each seller, which starts from a raw export (Stage 4 SPEC Sections 4.6 and 8) | SD-119; SD-124 (Section 22.2) | Closed. The checks of Section 25.4 are open |

### 25.2 Terms of SD-126, what the trace may show

1. A trace calls the pipeline's own functions, opens the main file read-only and never opens the sealed file. Its counts must equal the recorded ones, or it stops with exit code 4.
2. Synthetic data: every row, the made-up username included.
3. Public data (`online_retail_ii`, `pakistan`): rows up to the reporting cutoff until the dataset is frozen, with the customer number as the file holds it. `orii_bench`: counts only.
4. Seller data: SD-127. A seller's username is never shown.
5. `trace hash` sets each raw name beside the key that the loader gave that row, matched on `_src_file`, `_src_sheet` and `_src_row`. It never prints the secret key or a full customer key: a key is cut to its first 12 characters.
6. Every output of `trace deploy`, in the terminal, in Excel, in the trace file and in the viewer, carries the label "unvalidated deployment forecast".
7. A trace writes only under `reports/trace/<run_id>/` of the dataset. Two further writes are allowed: `trace calls-stage1` runs Stage 1 on synthetic data in a temporary folder that it deletes, and the viewer writes the trace files of a synthetic run it has just made.

Points 5 (the full key) and 6 are Andre's additions of 23 December 2026.

### 25.3 Terms of SD-127, the sellers' results

| For `ato` and `joenel` | Shown | Allowed before SD-127 |
|---|---|---|
| Counts of each Stage 1 step | Yes | SD-116 |
| One row per customer: 12-character hash prefix, split, `x`, `t_x`, `t_cal`, `m_x_amt` | Yes | SD-117 |
| Stage 2 scores: parameters, convergence, the chosen model, the errors beside the baselines, the classification table | Yes | SD-116 for the terminal; UI-18, proposed, for the viewer |
| One row per customer: hash prefix, forecast beside the actual, only after the freeze | Yes | No |
| One row per customer: hash prefix, expected purchases for 30 days, 90 days and 12 months, `p_alive`, spend and CLV, with the label of SD-126; and their totals | Yes | No |
| A row of the raw export, a username, name, phone, address, order ID or province | Never | Never (SD-117, SD-118) |
| The orders per month of the reporting calibration, the average of each pair of months and the chart (`trace peak`). `trace r5` still shows only its total. Added on 27 December 2026 with three sets of initials, Section 25.8 | Yes | No |

1. The figures come from the recorded run, never from a live run.
2. Customers are listed by hash prefix and never ranked by an amount (UI-10).
3. The conditions of SD-116 hold on the day: a custodian laptop, the network off, only the panel under its NDA and the three members in the room, no photos and no recording, and each seller named as that seller prefers. `joenel` may be shown too, because its range is declared (SD-123).
4. Every command on a seller dataset passes the custodian guard first. The copies in the viewer's folder are deleted with the exports (SD-128).
5. If the NDAs do not cover what this decision adds, only what SD-116 and SD-117 allowed before is shown.
6. If a laptop no longer holds an export, no trace that reads the export runs there. The recorded results do not need it.
7. Until Ayes confirms the NDA check of Section 25.4 from the signed text, nothing per customer is shown. Ayes confirmed it on 23 December 2026.
8. The viewer offers no download of a seller dataset's results. (Added on 23 December 2026 with three sets of initials, Section 25.6.)

Point 8 is Ecie's proposal of 23 December 2026 (pull request 70). A download would leave a copy in the laptop's Downloads folder, which point 4 and Section 25.4 do not reach.

Point 5 has Andre's wording of 23 December 2026. The earlier text only stopped the reading of raw exports, but the forecast, spend and CLV of each customer come from the recorded run. Point 7 is Ecie's term of the same day. Andre's wording of point 5 also keeps the customer rows of SD-117 (`x`, `t_x`, `t_cal`, `m_x_amt`). Ecie agrees to it (reported by Ayes on 23 December 2026).

**Which reading holds.** On pull request 36 Ayes and Andre chose option (a) for UI-19, which keeps the forecast of each customer off the page. On 23 December 2026 Ayes replaced that answer: the panel sees the sellers' full results as the table above says, not counts only. Ecie and Andre agree (Google Meet and group chat, 23 December 2026), so this section holds and option (a) falls. UI-19, UI-6 and UI-10 change to match, with their own initials (pull request 36, Ecie).

### 25.4 Terms of SD-128, the exports

1. The exports, the demo folders and their keys are kept until the 100 percent defense, which the group plans for January 2027.
2. They are then deleted on one day: the first Saturday after that defense. For a defense on Friday 29 January that is Saturday 30 January 2027. If the NDAs do not cover that day and no extension is signed, the exports are deleted on the last day that the NDAs cover. The deletion is supervised and recorded in the Stage 1 `CHECKLIST.md`, as SD-119 says.
3. The deletion covers every folder that holds a seller's data on each laptop, including: the raw export under `~/thesis-data/local/`, `~/clv-demo-data`, `~/clv-practice`, `~/clv-local-demo` and `~/clv_local_demo` (Ayes), `~/clv-redefense-seller`, `~/clv-local-run`, every `set_aside/` folder of a seller, the keys of the demo and check folders, the Windows `Zone.Identifier` files beside the exports, and the USB copy. What happens to the recorded runs and their key on Ayes's laptop follows D1.12, not this decision.
4. Where SD-119 names a checkout of `defense-50`, read `redefense-lock`. Its other conditions stay.
5. SD-119 deletes the exports after the defense, which took place on 17 December 2026. The members kept them from 17 to 23 December without a decision that allowed it. That is a departure from SD-119, recorded here. From 23 December this decision covers the exports.
6. The trace files of a seller dataset (`reports/trace/<run_id>/`, JSON, Excel and PNG) are deleted on the day of point 2 with everything else, those in the folder of a recorded run included. The recorded run itself still follows D1.12. (Added on 23 December 2026 with three sets of initials, Section 25.6. PNG was added on 27 December 2026 with three sets of initials, Section 25.8.)

Point 6 answers Ecie's question of 23 December 2026 (pull request 70). Ayes proposed it.

Point 5, and `~/clv-practice` in point 3, are Andre's additions of 23 December 2026. `~/clv-local-demo` and `~/clv_local_demo` were found on Ayes's laptop the same day. They fall under "every folder", and are named so that nobody misses them.

| Check | Owner | State on 23 December 2026 |
|---|---|---|
| Nothing is deleted yet: Andre | Andre | Done. `joenel`: 36 files in `~/clv-demo-data` and 36 in `~/thesis-data`. `ato`: 77 and 83. The loader ignores the 83 `Zone.Identifier` files |
| Nothing is deleted yet: Ecie | Ecie | Done (pull request 70, comment of 23 December). `ato`: 77 files, `joenel`: 36, counted without opening one |
| Nothing is deleted yet: Ayes | Ayes | `ato`: done, counted by file only. 83 files in `~/clv-practice`, 83 in `~/clv-local-demo`, 77 in `~/clv_local_demo` and 77 in `~/clv-demo-data`. `joenel`: open |
| Why Andre's two `ato` folders differ by 6 files | Andre, by file name only | Done on 23 December. The 6 files are the months January to June 2020, one file a month, before the declared start of 1 July 2020. None overlaps another file. R5 removes their rows, so the customer results should be the same, but the counts of R1 to R5 and the list of source files differ |
| Every laptop loads the same 77 `ato` files, July 2020 to November 2026, in the runs of SD-124 (proposed by Andre). The 6 files are moved out of the `raw/` folder first and not deleted | Each member, own laptop | Open, before the runs of 26 December |
| Which `ato` folder the earlier recorded run loaded, 77 or 83 files | Ayes, by the count of source files that the run recorded | Done: **83 files.** It is the run of 13 December 2026, 13:40, in `~/clv-local-demo`, where Ayes's recorded runs are, and not in `~/thesis-data`. The viewer runs of 16 and 17 December in `~/clv-demo-data` loaded 77. So the R1 to R5 counts of the two differ, and the new recorded run replaces the old one with 77 files |
| The NDAs allow the results to be shown | Ayes | Done: yes, reported on 23 December 2026 |
| The NDAs cover 8 January 2027, both sellers, the forecast, spend and CLV per customer, and keeping the exports until the deletion day | Ayes, from the signed text, without quoting it here | Done: yes, confirmed by Ayes on 23 December 2026. Point 2 still limits the deletion day to the last day that the NDAs cover |
| The NDAs cover showing the monthly order totals of both sellers to the panel (Section 25.8) | Ayes, from the signed text, without quoting it here | Done: yes, confirmed by Ayes on 27 December 2026 |
| Gate G4 is held before the deletion day of point 2 (Stage 3 and 4 plan; asked by Andre) | Ayes, who drafts that plan | Open. The kit still dates G4 on 14 March 2027 |
| The adviser is told of the new dates, of the results per customer and of the later deletion | Ayes | Open, due Thursday 24 December |
| The date of the 100 percent defense, which sets the deletion day | All three | Open |

### 25.5 Sign-off for SD-126 to SD-128

Initials mean the member accepts the decision and its terms. Ayes enters the rows of the other two (Section 1).

| Member | SD-126 | SD-127 | SD-128 | Date | Objections (IDs) |
|---|---|---|---|---|---|
| Ayes | Ayes | Ayes | Ayes | 23 Dec 2026 | none |
| Ecie | Ecie, filled in by Ayes at Ecie's request (pull request 70, comment of 23 December 2026) | Ecie, filled in by Ayes at Ecie's request (Google Meet and group chat, 23 December 2026), on the term that is now point 7 | Ecie, filled in by Ayes at Ecie's request (same) | 23 Dec 2026 | none |
| Andre | Andre, entered by Ayes (agreed with two additions, now points 5 and 6) | Andre, filled in by Ayes at Andre's request (Google Meet and group chat, 23 December 2026), with two fixes, now point 5 and the status | Andre, filled in by Ayes at Andre's request (same), with two fixes, now in points 3 and 5 | 23 Dec 2026 | none, with the fixes in |

### 25.6 Two terms added on 23 December

Point 8 of Section 25.3 and point 6 of Section 25.4 were added after the sign-off of Section 25.5, from Ecie's review of pull request 70. Both hold: each column has three sets of initials. SD-126 to SD-128 as initialled do not change.

| Member | SD-127 point 8 | SD-128 point 6 | Date | Objections |
|---|---|---|---|---|
| Ayes | Ayes | Ayes | 23 Dec 2026 | none |
| Ecie | Ecie, filled in by Ayes at Ecie's request (Google Chat, 23 December 2026) | Ecie, filled in by Ayes at Ecie's request (same) | 23 Dec 2026 | none |
| Andre | Andre | Andre | 23 Dec 2026 | none |

### 25.7 Amendment of SD-127 point 1: a live Stage 2 run of a seller (24 December 2026)

Proposed by Ecie on 24 December 2026, with UI-23 (`docs/stages/demo/DECISIONS.md`, pull request of `docs/ui-23-live-stage2`). SD-127 is Closed, and its initialled text stays as it is. This section proposes a new reading of point 1 only. No new SD number is taken, because nothing else in SD-127 changes; the plan's D8 to D10 (Ayes, by Monday 28 December) keep the next free numbers.

Point 1 now reads: "The figures come from the recorded run, never from a live run."

Proposed reading:

> The figures that the group cites, in the deck, in the manuscript and when it states a result, come from the recorded run. A live Stage 2 run of `ato` or `joenel` may also be shown, on the terms of UI-23: in a seller live folder of UI-23, point (10), from a seller upload made in the same running viewer, on a custodian laptop under the conditions of point 3, with the guard before every step, and beside the recorded run, field by field. It is a demo run and is never cited (UI-8).

Terms of the amendment:

1. **NDA check.** Point 5 applies. Ayes checks from the signed NDA text that a live Stage 2 run of each seller's data in front of the panel is covered, and records here the date and the clause. Until then this amendment does not hold, even with three sets of initials, as point 7 held the per-customer rows. Ecie reported on 24 December 2026 that the signed NDAs cover it; the clause is to be entered by Ayes from the signed text. Clause: `ato`, clauses 2 and 3 of the NDA & Research Informed Consent signed on 8 December 2026; `joenel`, clauses 2 and 3 of the NDA & Research Informed Consent signed on 25 November 2026 (entered by Ecie at Ayes's request, pull request 75, [comment of 27 December 2026](https://github.com/7Aceace/clv_thesis/pull/75#issuecomment-8109879155), with the seller of each NDA as Ayes clarified the same day). Date checked: 27 December 2026 (Ayes, [comment of 27 December 2026](https://github.com/7Aceace/clv_thesis/pull/75#issuecomment-8107854917)).
2. **No more than Section 25.3 allows.** A live run shows the aggregate report and the pipeline's log lines only. No per-customer row of a live run is shown; the rows of Section 25.3 come from the recorded run, as before.
3. **If the two differ.** Only the recorded figures are cited. The test on Ayes's custodian laptop on Monday 4 January 2027 (UI-23, point (10)) compares the live report with the recorded one. The test passes when the headline model, the tier, the convergence flags, the customer counts, the independence check, the MBG/NBD trigger and the hiatus months are equal, and every parameter, score and TP, FP, TN and FN of a model that converged in both runs, and of each baseline, is equal at the four decimal places that the page shows (`app.stage2_text`, as `stage2/report.py` writes them in its Markdown; four decimal places confirmed by Ayes, pull request 75, comment of 25 December 2026). Every figure with decimals, those of the independence check and the trigger included, is compared at those four decimal places. A difference in a model that did not converge in both runs, and in the baseline comparison when that model is the headline, is written down and does not fail the test. A convergence flag can change with the order of the customers alone (seen by Ayes on made-up data); that fails the test. Run IDs, times and commits always differ, and the seller live folder has its own key, which changes the order of the customers, so fitted figures can differ, mostly for a model that did not converge; the page says that live figures can differ. If the test fails, the sellers stay on the recorded copy.
4. **Deletion.** The demo folder's copies of the export, main file, sealed file and key are deleted with the exports (point 4; SD-128). The two seller live folders of UI-23, point (10), `~/clv-redefense-seller-live-test` and `~/clv-redefense-seller-live`, with their secrets folders, are added to the list of Section 25.4, point 3.
5. **Who runs it.** Only the custodian, by hand, never in a Claude session (Real Data Protocol; redefense runbook, Section 8). Each live seller run, rehearsals included, is logged as SD-124 part 8 says, and is never a recorded run (SD-124 part 7).
6. **Real Data Protocol review.** The live-mode code gets a Real Data Protocol review (SD-118) before its first run on `ato` or `joenel`. Ayes does it: the redefense runbook names Andre for these reviews "unless the group names another member", and Andre reviews the package code. The seller part of the code is opened as a pull request of its own by Sunday 3 January 2027 at the latest, the review is finished before the test of term 3, and the test runs on the reviewed commit.
7. **SD-118 in the live mode.** SD-118 says that the sealed file of an upload run is never opened. In the live mode, a `stage2` process that the viewer starts after the upload reads it through `stage2.holdout`, as every `stage2` command does; the viewer's own process never opens it. Its rule "if the live run refuses, the presenter shows the recorded report, and nothing is debugged in front of the panel" holds for every live Stage 2 step: the page says that the reason is in the terminal.
8. **Lines read anew.** Point 1 of Section 25.3 and the line of the redefense plan, Section 4.1, "Results come from the recorded run, never from a live run", and of the redefense runbook, item 2 of its opening list, "never from a live run", hold for every figure the group cites. A live run is shown and never cited. The plan and the runbook change with the code pull request.

| Member | Point 1 as amended | NDA check (Ayes) | Date | Objections (IDs) |
|---|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request (pull request 75, [comment of 27 December 2026](https://github.com/7Aceace/clv_thesis/pull/75#issuecomment-8107854917)) | Ayes, filled in by Ecie at Ayes's request (the clause and date of term 1) | 27 Dec 2026 | none |
| Ecie | Ecie (proposer, last, on the text at `2239cbf`) | not applicable | 27 Dec 2026 | none |
| Andre | Andre, filled in by Ecie at Andre's request (pull request 75, [comment of 27 December 2026](https://github.com/7Aceace/clv_thesis/pull/75#issuecomment-8110223968)) | not applicable | 27 Dec 2026 | none |

Initialled by all three on 27 December 2026, with the NDA check of term 1 recorded: this amendment is **Closed**, and point 1 reads as proposed above.

### 25.8 Seller months in `trace peak` (27 December 2026)

Proposed from Andre's review of pull request 84. Section 25.7 is proposed in pull request 75. This section adds the `trace peak` row of Section 25.3 and the PNG files of point 6 of Section 25.4. Each addition holds only with three sets of initials in its column. Both columns have them since 27 December 2026, so both additions hold and this section is **Closed**.

- No `trace peak` runs on `ato` or `joenel` until the NDA check for monthly order totals (Section 25.4) is done and both columns have three sets of initials. The other trace steps do not wait.
- No seller month or chart goes into the manuscript or the repository unless D9 allows it.
- If the NDAs do not cover monthly order totals, `peak` withholds both tables and the chart for a seller dataset, and the code changes before any such run.

Initials mean the member accepts the addition of that column.

| Member | `trace peak` row of Section 25.3 | PNG files in SD-128 point 6 | Date | Objections |
|---|---|---|---|---|
| Ayes | Ayes | Ayes | 27 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes at Ecie's request (pull request 84, comment of 27 December 2026) | Ecie, entered by Ayes at Ecie's request (same) | 27 Dec 2026 | none |
| Andre | Andre, entered by Ayes at Andre's request (pull request 84, comment of 27 December 2026) | Andre, entered by Ayes at Andre's request (same) | 27 Dec 2026 | none |

Update of 28 December 2026, outside the initialled text above: "Section 25.7 is proposed in pull request 75" no longer holds. Pull request 75 merged on 27 December 2026, and Section 25.7 is Closed.

### 25.9 Amendment of SD-127 point 2: filter and sort (28 December 2026)

This is D8 of the redefense plan, for panel comment PC-10, with UI-24 (`docs/stages/demo/DECISIONS.md`). SD-127 is Closed, and its initialled text stays as it is. This section proposes a new reading of point 2 only.

Point 2 now reads: "Customers are listed by hash prefix and never ranked by an amount (UI-10)."

Proposed reading:

> A customer table opens in hash order. It may be filtered and sorted on every column, the amounts (`m_x_amt`, `expected_spend_amt`, `clv_amt`, `clv_hdi_low_amt` and `clv_hdi_high_amt`) included, on the terms of UI-24.

The customer rows of SD-117 read the same way. This lifts "never ranked by an amount": a table that the presenter sorts by an amount shows a seller's largest buyers first.

**NDA check.** Point 5 applies. The check of Section 25.4 of 23 December 2026 covers the forecast, spend and CLV per customer, and was made while point 2 still barred a ranking. Ayes checks from the signed NDA text that a table ranked by an amount is covered, for each seller, and records here the date and the clause. Until then this amendment does not hold, even with three sets of initials. Clause: `ato`, clauses 2 and 3 of the NDA & Research Informed Consent signed on 8 December 2026; `joenel`, clauses 2 and 3 of the NDA & Research Informed Consent signed on 25 November 2026. Date checked: 29 December 2026 (Ayes).

| Member | Point 2 as amended, and the customer rows of SD-117 | NDA check (Ayes) | Date | Objections (IDs) |
|---|---|---|---|---|
| Ayes | Ayes | Ayes (the clause and date above) | 29 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes (pull request 90, [comment of 29 December 2026](https://github.com/7Aceace/clv_thesis/pull/90#issuecomment-8173102262)) | not applicable | 29 Dec 2026 | none |
| Andre | Andre, entered by Ayes (pull request 90, [comment of 29 December 2026](https://github.com/7Aceace/clv_thesis/pull/90#issuecomment-8170976273); confirmed on `19b7ee8`, [second comment](https://github.com/7Aceace/clv_thesis/pull/90#issuecomment-8176108069)) | not applicable | 29 Dec 2026 | none |

Initialled by all three on 29 December 2026, with the NDA check recorded: this amendment is **Closed**, and point 2 of SD-127 and the customer rows of SD-117 read as proposed above.

## 26. The documentation and the panel's package (28 December 2026)

These are D9 and D10 of the redefense plan (`docs/redefense/PANEL_COMMENTS.md`, Section 4).

### 26.1 New decisions

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-129 | What about the sellers may stand in the documentation and its appendix, on the terms of Section 26.2 | The NDA check of SD-127 covers what is shown at the redefense. A document is kept and copied | PC-1, PC-4, PC-6, PC-8, PC-9, PC-11; RD-11; Section 25.8 | Closed |
| SD-130 | What the panel receives of Stage 1 and Stage 2, on the terms of Section 26.3 | The panel asks for both stages (PC-15). The seller results are shown in the room only (SD-116) | PC-7, PC-15; RD-12 | Closed |

### 26.2 Terms of SD-129, the documentation

| Item | In the documentation and its appendix | In the repository |
|---|---|---|
| Monthly order totals and the peak chart of a seller (PC-4, PC-11) | Only if the seller's NDA or a written yes covers the document | Never |
| Any other aggregate figure of a seller, such as one on a slide of 17 December (PC-6) | Only if the seller's NDA or a written yes covers the document | No new figure |
| A row about one customer of a seller, with or without the hash prefix, a screenshot of the viewer included | Never | Never |
| Screenshots of conversations with a seller, and letters to a shop owner (PC-1, PC-8, PC-9) | Only with the seller's written yes, and with names, numbers, addresses, photos, account names and buyers' details covered | Never |

1. Each seller is named as that seller prefers (SD-116).
2. What has no cover is left out. The peak chart and the monthly table of the synthetic data stand in the document in any case.
3. Ayes asks both sellers, and checks the signed NDA text, before any seller item enters the document. The table below records the answer. No NDA text and no message of a seller is quoted or stored in the repository.
4. The UREC papers describe the use of seller data as SD-127, SD-128 and this decision allow it. Ayes checks this with the adviser with PC-5.
5. This is the permission that Section 25.8 means by "unless D9 allows it".
6. A seller's monthly totals reach the document only as figures that the custodian copies by hand, where the cover of point 3 allows it, and the chart is drawn again from them. The PNG and the trace files under `local/` are never copied (Real Data Protocol, Section 1 and Section 4, step 3).

| Seller | Monthly totals and figures in the document | Screenshots and letters in the appendix | NDA clause or written yes, with its date |
|---|---|---|---|
| `ato` | Yes | The NDA covers them (Ayes). The seller's own written yes, which the table above asks for: not recorded yet | Clauses 2 and 3 of the NDA & Research Informed Consent signed on 8 December 2026. Date checked: 30 December 2026 (Ayes, from the signed text) |
| `joenel` | Yes | The NDA covers them (Ayes). The seller's own written yes, which the table above asks for: not recorded yet | Clauses 2 and 3 of the NDA & Research Informed Consent signed on 25 November 2026. Date checked: 30 December 2026 (Ayes, from the signed text) |

### 26.3 Terms of SD-130, the panel's package

1. The package holds a `git bundle` of the tag `redefense-lock` (the code, the runbook, the committed documents and their history), the synthetic export of builder seed 11 (UI-20), the public CDNOW file that the gate reads (`CDNOW_sample.txt`, with the SHA-256 that `config/datasets/cdnow.yaml` pins), the Stage 1 and Stage 2 reports of the public datasets from the recorded runs, and those of the synthetic dataset from a run at the tag on the packaged export. The panel clones the bundle and checks out the tag. A folder made with `git archive` is not a Git checkout, and every run refuses it (SD-31).
2. It holds no file from a seller's data folder: no export, database, key, model file, report, trace file or extract, and no screenshot.
3. The committed documents in the bundle, and their history, name `ato` and `joenel` and record facts about their data and runs: the declared date range, the number of months, the tier, the split dates, the peak month pair, the selected model, the run IDs, the NDA signing dates, the numbers of export files and the state of the deployment runs. They stay as they are in the repository: a checkout with a file taken out is dirty, and `stage2 freeze`, `report` and `seasonality` refuse a dirty tree (SD-122). The Stage 2 `CHECKLIST.md` records that the NDAs allow the tier and the selected model (Ayes, 15 December 2026).
4. It goes to the panel by a channel that the adviser accepts, after the tag on Wednesday 6 January 2027. Andre builds and sends it (RD-12).
5. Before it is sent, Andre checks on a clean machine, with the packaged files only, that the bundle clones, the code installs, and steps 1 to 14 of Section 2 of the redefense runbook and its trace commands on `synthetic` run, and that a search finds no file from a seller's data folder.
6. Stage 3 and Stage 4 follow for the 100 percent defense.

### 26.4 Sign-off for SD-129 and SD-130

Initials mean the member accepts the decision and its terms.

| Member | SD-129 | SD-130 | Date | Objections (IDs) |
|---|---|---|---|---|
| Ayes | Ayes | Ayes | 29 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes (pull request 90, [comment of 29 December 2026](https://github.com/7Aceace/clv_thesis/pull/90#issuecomment-8173102262)) | Ecie, entered by Ayes (same) | 29 Dec 2026 | none |
| Andre | Andre, entered by Ayes (pull request 90, [comment of 29 December 2026](https://github.com/7Aceace/clv_thesis/pull/90#issuecomment-8170976273); confirmed on `19b7ee8`, [second comment](https://github.com/7Aceace/clv_thesis/pull/90#issuecomment-8176108069)) | Andre, entered by Ayes (same) | 29 Dec 2026 | none |

Initialled by all three on 29 December 2026: SD-129 and SD-130 are **Closed**.
