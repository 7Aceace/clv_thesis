# Stage 1 decisions recorded in S1.1, S1.3, S1.8c, S1.4, S1.5, S1.8a, S1.8b and S1.7

This file records decisions that Stage 1 increments depend on or create; Sections 2 to 7 are S1.1, Section 8 is S1.3, Section 9 records the CDNOW loader decisions of S1.8c, Section 10 is S1.4, Section 11 is S1.5, Section 12 is S1.8a, Section 13 closes C-01 for S2.1, Section 14 is S1.8b, and Section 15 is S1.7 (Section 16 is S1.9a, pull request 22). Code cites these IDs in `Basis:` lines, and reviews check the code against them. The questions come from three places: the Stage 1 SPEC Decisions table (D1.n), the Stage 1 build specification proposals (SD-n) and its register of kit inconsistencies (K-n). Those sources are PDF and Word files, so the answers live here, as text that Git tracks and the pull request shows.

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

SD-66 carries the number SD-45 in pull request 11 and its commit; S1.3 holds SD-45 to SD-65 (Section 8.3). SD-99 limits SD-66 to the gate dataset. Ayes recorded SD-99 on 2 December 2026 (branch `fix/s1.1-zero-value-gate`, pull request 23), because S1.7 cannot write the CDNOW main file without it; it stands here because it changes the S1.1 schema.

## 5. Kit inconsistency found in S1.1

| ID | Inconsistency | Resolution |
|---|---|---|
| K-7 | Stage 1 SPEC 4.1 gives `open_main(dataset_id, readonly=False)`, `open_sealed_writer(dataset_id)`, `open_sealed_reader(dataset_id)`, `run_context(dataset_id, stage, step, increment, config, seed)` and `require_custodian(dataset)`. The build specification Section 6 passes a `DatasetConfig` and, for sealed files, the main connection | SD-18 |

## 6. Decisions still open after S1.1

These stay open and are listed here so that no one builds on an unrecorded answer. The question of the unguarded `db.connect`, listed here before the review, is closed by SD-41. D1.1, D1.2, D1.3, D1.10 and D1.13 left this list in S1.3 (Section 8.1), D1.4, D1.5 and D1.14 in S1.5, D1.11 and D1.16 in S1.8a, and D1.6 and D1.8 in S1.7; Section 8.5 lists what S1.3 leaves open.

| Item | Owner | Needed by |
|---|---|---|
| D1.12 | Ecie and Andre, in their increments | Their increments |
| Short-tier selection versus the sealed boundary | Group (N5) | Before Tue 1 Dec |
| SD-9 versus C-35: when the raw export of the local dataset is deleted | Group | Before C1, Mon 30 Nov |
| K-5 (location of `require_gate`) and K-6 (form of the code hash) | Ayes and Andre | S2.1c plan review |
| Rebuilding a main file after `SchemaDriftError`, or one left half-built by a killed process: `run_context` opens it with `create=True` and refuses it, so a rerun cannot start until the file is removed. The Stage 1 runner needs to own that rebuild (SD-8) | Ayes | S1.9b |

## 7. Sign-off

Each member initials every Accepted decision in Sections 2 to 5, or lists the IDs they object to. Proposed decisions take initials once they become Accepted.

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 24 Nov 2026; SD-66 and SD-99 on 2 Dec 2026 | none |
| Andre | Andre | 1 Dec 2026; SD-99 on 2 Dec 2026 | none |
| Ecie | Ecie | 2 Dec 2026; SD-99 on 2 Dec 2026 | none |

With all three rows initialled, every decision in Sections 2 to 4 is Closed. SD-66 was added on 29 November 2026, after Ayes initialled this section on 24 November; Ayes initialled it on 2 December, which closes it. SD-99 is added on 2 December 2026; Ecie and Andre initialled it the same day in comments on pull request 23.

## 8. Decisions recorded in S1.3 (25 November 2026)

Ayes recorded each choice below on 25 November 2026. They close the way Section 1 describes, with the S1.3 pull request and the sign-off table of Section 8.6.

### 8.1 Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.1 | What is the line monetary value? | The recommended default: the seller-revenue view, deal price times quantity minus seller-funded discounts. Platform vouchers, platform coins and card discounts do not reduce it, and shipping is excluded. The columns are confirmed against the seller's header (P0.2) | The value the seller keeps is the value a seller's customer is worth to them | S1.3 column map; S1.5 order value (with SD-4) | Accepted |
| D1.2 | Which statuses count as completed? | The recommended default: Shopee `Completed` only; Online Retail II invoices not starting with `C`; Pakistan `complete` and `received` until the values are listed in S1.8. An unmapped value stops the load | Table 3.4: an unknown status must not enter the purchase count | Status maps; T1.12, T1.24 | Accepted |
| D1.3 | How are usernames normalized? | The recommended default: Unicode NFKC and removal of surrounding whitespace, case kept; the field report counts case-fold collisions | A changed case may be a different account; the count lets the group revisit the choice with evidence | `stage1/pseudonymize.py`; T1.13 | Accepted |
| D1.10 | Where does the delivery province come from? | The recommended default: a province-level column only; an address is never parsed | An address is personal data, and parsing one is unreliable | Column maps; the `ColumnMap` check (SD-46) | Accepted |
| D1.13 | Are the extra discount fields read? | The recommended default: bundle discount, coin cashback and card discount are recommended fields | Equation (30) uses them (C-04) | Section 4.3 fields; column maps | Accepted |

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
| SD-58 | `joenel.yaml` keeps its declared range empty, so the config refuses to load until the custodian copies the range chosen in Seller Centre. `synthetic.yaml` reads `public/synthetic/raw/` with the Shopee maps and `coverage_basis: observed` | A guessed range would hide a gap (SD-16); the synthetic builder, not a seller, chooses its dates | Dataset configs | Accepted |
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
| The S1.9a report writer passes its text through `core.logs.redact` (SD-63, H-15) | Ecie | S1.9a plan review |
| Each seller's preference on being named (thesis Section 3.3.4), recorded where the report and deck writers can read it | Ecie | Before any document names a seller |
| Pakistan header, `created_at` format and status values confirmed (T1.24) | Ecie | S1.8. In S1.8b the header and the `created_at` format are confirmed and the 17 status values are listed (Section 14); their mapping is SD-85 and SD-86 |
| The ledger object of `apply_rules(df, ledger)`; the T1.10 R3 test passes a list until then (H-09) | Ecie | S1.4 plan review; proposed as SD-70 (Section 10) |
| Before the first load of each seller export, the custodian reads every file, sheet and archive member name. A file name that holds personal data is changed before the load. For a sheet or archive member name, the custodian stops and asks for a fresh export, because the C1 steps never edit the export (SD-63, SD-68). No pattern can tell a person's name or a street address typed into a name from an ordinary name, so no check in the code catches it. Added on 2 December 2026; it needs no code, no test and no schema change | Ayes (custodian) | Before the C1 run |

### 8.6 Sign-off for S1.3

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 25 Nov 2026 | none |
| Andre | | | |
| Ecie | Ecie | 2 Dec 2026 | none |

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
| D1.4 | Where does coverage come from? | The recommended default: the range the seller declared in Seller Centre for a local export, the first and last observed order date for a public dataset, the published range for CDNOW. A declared range runs from the earliest `declared_start` to the latest `declared_end` of the dataset's files; intake has already refused a gap (SD-16). An observed range reads every parsed order date, before cleaning (SD-78) | The seller's chosen range is the truth for a local export; an observed range is all a public file offers | `months.coverage`; complete months; the tier | Accepted |
| D1.5 | What is a purchase occasion? | The recommended default: the lines of one `order_id` collapse into one order, then the orders of one customer on one local calendar day collapse into one occasion | Section 3.2.5 counts customer-days; Table 3.1 groups by `order_id` (C-03) | `occasions.build_order_header`, `occasions.build_occasions` | Accepted |
| D1.14 | Which time zone does a source use? | The recommended default: Asia/Manila for the Shopee sellers, Europe/London for Online Retail II, Asia/Karachi for Pakistan. Complete months and customer-days are counted in that local time | Complete months and paydays are local facts | `months.complete_months`; the order date of each order | Accepted |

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
| The ledger has one R4 row, so the order part of R4 is not shown apart from the line part, as SD-77 does for R3 in a log line. Should the run report carry the order count? | Ecie, Ayes | S1.9a plan review |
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
| Ayes | Ayes, for SD-4 and SD-71 to SD-73 | 2 Dec 2026 | none |
| Andre | Andre | 2 Dec 2026 | none |

## 12. Decisions recorded in S1.8a (1 December 2026)

Ecie recorded each choice below on 1 December 2026, as driver of S1.8a (branch `feature/s1.8a-online-retail-ii`). They close the way Section 1 describes, with the S1.8a pull request and the sign-off table at the end of this section. S1.8a builds on S1.5 (pull request 16, Section 11) for `months.py`. D1.11 and D1.16 leave the Section 6 list, and SD-82 answers the S1.5 open item on tier `none` and `r5: false`.

### 12.1 Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.11 | Are non-product codes in Online Retail II kept? | The recommended default: keep the lines in Stage 1 and count them for the report. SD-81 lists the codes and SD-80 carries the count | The four generic cleaning rules do not name them, and keeping them keeps comparisons with published work honest; Stage 3 revisits them for the benchmark | `loaders/online_retail_ii.py`; the S1.9a report | Accepted |
| D1.16 | How is the Online Retail II clustering benchmark cut kept away from the sealed holdout? | The recommended default: a separate dataset `orii_bench` from the same file, 1 December 2010 to 9 December 2011, R5 off, no split, no models. It reads the "Year 2010-2011" sheet (SD-79) | The cut overlaps the sealed holdout of `online_retail_ii` (C-07); its own dataset ID, key and files keep the two apart (SD-10, SD-20) | `config/datasets/orii_bench.yaml`; the loader; S1.7; S1.9b | Accepted |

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
| The S1.9a report shows `non_product_lines`, `rows_outside_cut`, and the `orii_bench` row count beside the 541,909 rows Kumar cites | Ecie | S1.9a |
| The S1.9b runner skips R5 and the split for a `benchmark_cut` dataset | Ecie, Andre | S1.9b |
| `DatasetConfig` ties role `benchmark_cut` one-to-one to a non-null `benchmark_cut`, `split: false` and `r5: false`. Today `core/config.py` only refuses those settings for other roles, so a `benchmark_cut` role with no cut loads with no cut and `rows_outside_cut` 0, and one with `split: true` would reach the `split.tier` CHECK at the write. The rule belongs in core (S1.1), raised in the review of pull request 18 | Ayes | S1.9b |
| The S1.9a report gives the non-product lines kept after R4 beside the lines read (SD-80) | Ecie | S1.9a |
| The S1.9a report explains the `orii_bench` count against Kumar: 541,910 raw rows against 541,909, and 392,687 lines after R1 to R4 against Kumar's 397,884 valid records. R3 removes 5,194 exact duplicates; with them added back the count is 397,881, 3 short of Kumar. Kumar does not state its cleaning rules, so the report says the gap is consistent with Kumar keeping duplicates, not that Kumar keeps them | Ecie | S1.9a |

### 12.4 Sign-off for S1.8a

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie | 1 Dec 2026 | none |
| Ayes | | | |
| Andre | | | |

## 13. C-01 closed for S2.1 (2 December 2026)

| Item | Choice | Evidence | Status |
|---|---|---|---|
| C-01 | The BG/NBD CDNOW calibration log-likelihood is `-9582.4`, not `-9682.4` | Manuscript §3.2.1.3, PDF p. 77; Environment with the settled C-01 #5; `config/constants/published.yaml` | Closed 2 December 2026 |

## 14. Decisions recorded in S1.8b (2 December 2026)

Ecie recorded each choice below on 2 December 2026, as driver of S1.8b (branch `feature/s1.8b-pakistan-loader`). They close the way Section 1 describes, with the S1.8b pull request and the sign-off table at the end of this section. S1.8b builds on S1.3 (pull request 6) for intake and the `pakistan` maps, and on S1.5 (pull request 16) for `months.py`. On 3 December 2026 the branch took main with S1.7 (pull request 25, tag `s1.7`), so the split that L = 25 gives is checked against the S1.7 code (T1.24, SD-84). The task card asks for the status values to be listed first and for a group decision before they are mapped, so the mapping (SD-85, SD-86) and the Table 3.7 correction (SD-84) are Proposed and wait for the group (N5).

### 14.1 Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.2 (Pakistan) | Which Pakistan statuses count as completed? | Listed, not yet mapped. The downloaded file holds 17 raw values, listed with their counts under SD-85. The default keeps `complete` and `received`; SD-85 proposes where the other 15 go, and SD-86 how the empty status is treated | Stage 1 SPEC Section 5 and the task card: list the raw values first, then map them by a group decision. An unmapped value stops the load (Table 3.4) | `config/status_maps/pakistan.yaml`; T1.24 | Proposed; the group decides (N5) |

### 14.2 New decisions for gaps in the S1.8b contract

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-83 | `pakistan.list_statuses(path, cfg, *, config_dir=None) -> list[tuple[str, int]]` reads one export file through `formats.read_export` with the dataset's column map and returns every raw status value with its row count. A value is trimmed as intake trims it, an empty status is listed as `""`, rows whose mapped cells are all blank are skipped (SD-51), and the list runs from the largest count down, then by value, the order of `UnmappedStatus` (SD-53). Its log line holds the number of values and rows only. The task card names `list_statuses(path)`; `cfg` is added because the Table 3.3 reader needs the column map and checks the file hash (SD-56) | Reading through the same reader as intake means the list holds exactly the values intake would map, after the same header search, UTF-8 check and hash check. A status is a platform label, not personal data, but the log still holds counts only (Section 4.5) | `stage1/loaders/pakistan.py`; T1.24 | Accepted |
| SD-84 | The Pakistan row of Table 3.7 is corrected from the data. The downloaded file (SHA-256 `aa1344e8...`) has order dates from 1 July 2016 to 28 August 2018, so observed coverage (D1.4, SD-78) gives the complete months July 2016 to July 2018, L = 25, tier `short`. Table 3.7 gives March 2016 to August 2018 and L = 30. August 2018 is partial, as Stage 1 SPEC Section 5 foresees (L = 29 for that alone), and the file also starts four months after March 2016. The code follows the data; the Table 3.7 row needs a manuscript conflict entry, whose C number the group assigns. With L = 25, the reporting split that S1.7 builds would have a 13-month calibration (July 2016 to July 2017) and a 12-month holdout (August 2017 to July 2018) | Stage 1 SPEC Section 5 asks for the Table 3.7 row to be "confirmed or corrected" at load. Every month from July 2016 to August 2018 holds orders (8,837 rows in July 2016, 11,896 in August 2018), so no month is lost to a quiet day. The March 2016 start describes a different extract than the file whose hash the config records | Table 3.7 (manuscript); S1.7 split; the S1.9a report; T1.24 | Proposed; the group decides and enters the conflict |
| SD-85 | The status map of `pakistan` keeps the D1.2 default, `completed: [complete, received]`, and lists under `removed` every other non-empty value of the downloaded file: `canceled` (201,249 rows), `order_refunded` (59,529), `refund` (8,050), `cod` (2,859), `paid` (1,159), `closed` (494), `payment_review` (57), `pending` (48), `processing` (33), `holded` (31), `fraud` (10), `pending_paypal` (7), `\N` (4) and `exchange` (4). `complete` has 233,685 rows and `received` 77,290, so 310,975 of the 584,524 rows read stay as completed. Not applied yet: `config/status_maps/pakistan.yaml` keeps only the two default values until the group decides | Only `complete` and `received` say that the buyer has the goods. `cod`, `paid`, `processing`, `pending`, `payment_review`, `holded` and `pending_paypal` are orders whose outcome the file does not show, so counting them could count purchases that were later cancelled (Table 3.4: an unknown status must not enter x). `refund`, `order_refunded`, `closed` and `exchange` are after-sale states, and `\N` is a database null marker that carries no status. `cod` and `paid` are the two values where the choice changes the most rows | `config/status_maps/pakistan.yaml`; T1.24 | Proposed; the group decides (N5) |
| SD-86 | 15 rows of the downloaded file have an empty status cell. Intake refuses them with `ParseFailure` (`Could not parse order_status in 15 rows of Pakistan Largest Ecommerce Dataset.csv`) before the status map is read, because the reader turns an empty cell into no value and a status map cannot name one. Proposed: the status map gains an option that sends an empty status to `removed`, set only in `pakistan.yaml`, so R2 removes those rows and the ledger counts them, and every other map keeps the refusal. The options not taken: dropping the rows in the loader before intake, which removes rows outside the ledger; and keeping the refusal, which stops every Pakistan load | Nothing is dropped silently (SD-17), and a row without a status is not a completed purchase. The change touches `core/config.py` (`StatusMap`) and `stage1/canonical.py`, so its owner is Ayes (S1.1, S1.3) with Ecie | `core/config.py`; `stage1/canonical.py`; `config/status_maps/pakistan.yaml`; T1.12; T1.24 | Proposed; the group decides, then Ayes and Ecie |
| SD-87 | `pakistan.load` returns a `PakistanBatch`, a dataclass that subclasses `CanonicalBatch` with `months`, the `MonthsInfo` of the dataset computed right after intake from `months.observed_dates` of the frame. One log line gives the coverage dates, L and the tier. `FieldReport` gains no field | The task card asks the loader to report the first and last dates and L. Computing them from the frame before cleaning follows SD-78, and a subclass keeps the loader protocol and `stage1 intake` unchanged, as SD-80 does for Online Retail II. The S1.9b runner reaches the same values through the same functions | `stage1/loaders/pakistan.py`; T1.24 | Accepted |

### 14.3 Kit inconsistency found in S1.8b

| ID | Inconsistency | Resolution |
|---|---|---|
| K-9 | The task card lists `config/datasets/pakistan.yaml` among the files S1.8b creates, but S1.0 committed it (pull request 8). The card also names `list_statuses(path)` | S1.8b checks the config against the downloaded file and leaves it unchanged: the hash, file name, role, zone and coverage basis are right. `list_statuses` takes `cfg` as well (SD-83) |

### 14.4 Open after S1.8b

| Item | Owner | Needed by |
|---|---|---|
| The status mapping of SD-85, with `cod` and `paid` as the values to settle | Group (N5) | Before a Pakistan load and the S1.9a Pakistan report |
| The empty status of SD-86: the group chooses an option, then the `StatusMap` option and its use in `canonical.py`, with a T1.12 test | Group (N5); then Ayes, with Ecie | Before a Pakistan load |
| The Table 3.7 Pakistan row (SD-84): L = 25, July 2016 to July 2018, entered as a manuscript conflict with a C number | Group | Before the G1 evidence pack and the defense deck |
| T1.24 `the_downloaded_file_covers_july_2016_to_august_2018` is a strict expected failure until SD-85 and SD-86 are applied. Once a load passes it reports an unexpected pass, and the marker is removed | Ecie | With the SD-85 and SD-86 change |
| The Pakistan reporting split from L = 25 | Ayes | S1.7. Answered on 3 December 2026: S1.7 merged, and T1.24 `the_observed_dates_give_the_split_that_s1_7_builds` runs the dates of SD-84 through `months` and `splits.plan_windows`: one reporting split, calibration July 2016 to July 2017 (13 months), holdout August 2017 to July 2018 (12 months). P is undefined, because that calibration holds no whole calendar year (SD-6, SD-98), so Pakistan has no peak window to report. The split itself is built by the S1.9b runner once a Pakistan load passes |
| The S1.9a report lists the 17 status values with their counts and the mapping chosen | Ecie | S1.9a, pull request 22: the report shows them from `extras` (SD-90), the status counts as a mapping of labels to counts and the mapping as a label; the S1.9b runner passes them (Section 16.2 of pull request 22) |
| Whether Pakistan stays in scope. The code freeze is Friday 4 December at 18:00, and Pakistan is the first item cut when a must-have is late (timeline, cut order). If SD-85 and SD-86 are not applied by Thursday 3 December, the branch merges with the listing and the findings, and the defense states the Pakistan run as not done | Group (N5) | Thursday 3 December |

### 14.5 Sign-off for S1.8b

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie | 2 Dec 2026 | none |
| Ayes | | | |
| Andre | | | |

## 15. Decisions recorded in S1.7 (2 December 2026)

Ayes recorded each choice below on 2 December 2026, as driver of S1.7 (branch `feature/s1.7-splits`). They close the way Section 1 describes, with the S1.7 pull request and the sign-off table at the end of this section. Section 13 is C-01, Section 14 is S1.8b (pull request 21), and Section 16 is S1.9a (pull request 22); Ecie corrected these numbers on 3 December 2026, when pull request 22 took main after S1.7 merged. SD-99, the zero-value rule of the schema, comes from this work and stands in Section 4 (pull request 23). The hand-off proposals of pull request 14 that main does not answer already are in 15.4.

### 15.1 Stage 1 SPEC decisions

| ID | Question | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| D1.6 | What does the sealed file hold? | The recommended default: Rule S, including `customer_full`. The main file holds nothing derived from an occasion dated after the reporting cutoff; `customer_full` goes to the sealed file, except for a too-short dataset and `orii_bench` | A table built from every occasion carries holdout purchases into the main file, which is the leak the sealed file stops (3.2.12, Table 3.13 row 1). It resolves C-02, C-05 and C-24 | `build_splits`, `assert_rule_s`; the Stage 2 holdout reader | Accepted |
| D1.8 | How is P counted, and how do ties break? | The recommended default: one count per `order_header` row, by the month of `order_date` in local time; a tie goes to the pair that starts earliest from January, with (Dec, Jan) last | 3.2.5 defines P by "the highest average order count", and a fixed tie rule keeps P reproducible | `peak_window`; T1.20 | Accepted |

### 15.2 Build specification proposals adopted in S1.7

| ID | Proposal | Choice | Status |
|---|---|---|---|
| SD-6 | P edge rules | Adopted as written. P is undefined when the reporting calibration holds no complete calendar year (`no_complete_calendar_year`); a pair with no qualifying year is left out of `peak_window_basis`; averages are exact fractions, stored as fraction strings such as `"13/2"` | Accepted |
| SD-7 | Write-once rule and the reading of Rule S | Adopted as written. No Stage 1 step before the split builder writes a dated row. Three split-level aggregates are in the main file: `n_new_in_holdout` of the selection, reporting and gate rows, the whole-export `cleaning_ledger`, and `sealed_sha256`. No count or value of holdout purchases is in the main file, the log or the Stage 1 report. SD-100 narrows `n_new_in_holdout` for the adversarial row | Accepted |
| SD-8 | Rerun policy | Adopted as written. A rerun replaces the data tables of the main file in one transaction and rebuilds the sealed file; `run`, `artifact` and `cleaning_ledger` rows of earlier runs stay; after a freeze the rerun and the sealed write are refused. Table 3.12 keys `cleaning_ledger` by `run_id` and `rule`, so it holds several runs. SD-95 (pull request 22) refuses two runs in that table and changes with this | Accepted |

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
| SD-95 of pull request 22 counts `cleaning_ledger` as a build table, so the report of a rerun is refused (SD-8) | Ecie | Before pull request 22 merges |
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
