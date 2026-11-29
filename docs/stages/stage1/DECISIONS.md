# Stage 1 decisions recorded in S1.1

This file records every decision that S1.1 (Foundation) depends on or creates. Code cites these IDs in `Basis:` lines, and reviews check the code against them. The questions come from three places: the Stage 1 SPEC Decisions table (D1.n), the Stage 1 build specification proposals (SD-n) and its register of kit inconsistencies (K-n). Those sources are PDF and Word files, so the answers live here, as text that Git tracks and the pull request shows.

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
| D1.7 | How is money stored? | The recommended default: INTEGER minor units in every Stage 1 table; currency units as REAL only from `rfm_t` onward, in columns ending `_amt` | SQLite has no exact decimal type, and a binary float cannot hold 2.55 exactly. Integer minor units are how payment systems store money, and STRICT tables check the type of every value | Every increment that writes a Stage 1 table; `rfm_t` (S1.6) converts to `_amt` | Accepted |
| D1.9 | Are public datasets pseudonymized, and where do their keys live? | The recommended default: yes, with one key per dataset, kept in the public dataset folder | One key per dataset stops a customer from being linked across datasets. Every file passes the same 64-character `customer_key` CHECK. Development sessions never open the secrets folder | Public loaders (S1.3, S1.8); workstation setup | Accepted |
| D1.15 | How many files does a dataset have? | The recommended default: a main file and a sealed holdout file for Stages 1 to 3; Stage 4 adds a production file | A separate file is a boundary that a test can verify by its hash. A flag column inside one file is one query away from a leak | Everyone | Accepted |

## 3. Build specification proposals adopted in S1.1

| ID | Proposal | Choice | Why | Affects | Status |
|---|---|---|---|---|---|
| SD-1 | `core.sealed.open_sealed_reader` itself refuses without a freeze row and on a hash mismatch; `stage2.holdout` calls it | Adopted as written | The check sits at the only way in, so a second caller cannot skip it | S2.4a, S2.4b | Accepted |
| SD-13 | New files: `core/config.py`, `core/hashing.py`, `core/logs.py`, `stage1/derive.py`, `stage1/integrity.py`, `stage1/commands.py`, `clvpipe/__main__.py`, empty Stage 2 to 4 packages | Adopted as written | Each job has one home, and `core` imports no stage | Everyone | Accepted |
| SD-14 | Guard hardening: an empty blocked-variables file refuses; one confirmation per process; every local file open goes through the guard; unexpected errors on local datasets print no message text | Adopted as written | The guard fails closed, and a library message can quote a cell value | Everyone | Accepted |
| SD-16 | Declared coverage per file; the union must be contiguous | Adopted with three precisions. A declared range includes both end dates. Two ranges are contiguous when the second starts on or before the day after the first ends. Overlaps are allowed, because R3 removes duplicate lines. S1.1 adds `declared_start` and `declared_end` to `FileSpec` and checks `declared_start <= declared_end`. The contiguity check and `CoverageGap` arrive in S1.3 with intake, because Section 4.5 makes a gap an exit-3 refusal at load rather than a configuration error | A missing week would make a month look complete | S1.3; S1.5 (coverage, D1.4) | Accepted |

## 4. New decisions for gaps in the S1.1 contract

The S1.1 contract leaves these points open. Each choice follows common engineering practice, and the "Why" column names that practice. SD-41 to SD-44 come from the engineering review of the S1.1 branch on 24 November 2026 (review answers D4, D8, D6 and D9).

| ID | Choice | Why | Affects | Status |
|---|---|---|---|---|
| SD-18 | Signatures follow the build specification Section 6, not the shorter forms in Stage 1 SPEC 4.1 (K-7). Core functions take a `DatasetConfig`, and the sealed functions also take the main connection. `db.open_main` also accepts a dataset ID string | Section 6 is the later text. A validated config passes once instead of being re-read, and passing the main connection makes the freeze check testable without a file on disk | Everyone | Accepted |
| SD-19 | `ColumnMap` and `StatusMap` follow Section 4.2. A derivation name is plain text in `core.config` and is checked against `stage1/derive.py` in S1.3. Derivation arguments (`prefix`, `minuend`, `subtrahend`, `value`, `sources`) are named fields, so `extra="forbid"` still rejects a mistyped option. A status value listed under both `completed` and `removed` is a `ConfigError` | `core` imports no stage (Section 3.4) | S1.3, S1.8 | Accepted |
| SD-20 | Role rules depend on `role`, not on a dataset ID. `split: false`, `r5: false` and a non-null `benchmark_cut` are allowed only for role `benchmark_cut`. `sha256` is required for roles `benchmark`, `comparison`, `gate` and `benchmark_cut`, and optional for `synthetic`. `declared_start` and `declared_end` are required for role `local` | SD-10 gives `orii_bench` that role. A rule keyed on a role survives a renamed dataset | S1.8 configs | Accepted |
| SD-21 | `FileSpec.path` is relative and has no `..` part; otherwise `ConfigError` | Stops a config path from leaving `CLV_DATA_DIR` (path traversal) | Everyone who writes a dataset config | Accepted |
| SD-22 | Configuration files are read with `yaml.safe_load` only | A full YAML loader can build arbitrary Python objects from a file | Everyone who reads YAML | Accepted |
| SD-23 | `resolved_config` returns one dictionary with the keys `dataset`, `column_map`, `status_map` and `cli`, holding the whole dataset config, both maps and the command-line options | Any change that could alter an output changes `config_sha256` | Everyone who uses `run_context` | Accepted |
| SD-24 | A `CLV_DATA_DIR` folder that does not exist is a `ConfigError` (exit 2). `data_dir()` and `secrets_dir()` read the environment on every call | A missing folder is a setup problem. Reading on every call lets tests swap folders | Workstation setup; tests | Accepted |
| SD-25 | A folder in `FileSpec.path` expands to its own `.xlsx`, `.csv` and `.zip` files, not recursively, with the extension matched in any letter case, skipping names that start with `.` or `~$`, sorted by name | Excel leaves a `~$` lock file beside an open export; hidden files belong to the operating system | S1.3, S1.8 | Accepted |
| SD-26 | The blocked-variables file holds one name per line. Blank lines and lines starting with `#` are ignored. The file counts as empty when no name remains | The usual reading of a one-name-per-line file. A file of comments only still fails closed | Every member's `~/.config/clvpipe/blocked_env` | Accepted |
| SD-27 | `create_key` on a path inside the repository raises `KeyFileError` with the reason `the key path is inside the repository` | Section 4.5 lists that reason under `KeyFileError`, and T1.05 covers keys | S1.3 | Accepted |
| SD-28 | `ensure_key` creates a key only while the main file is absent or holds no `order_header` row. A missing key for a main file that already holds customer keys raises `KeyFileError` with the reason `the key is missing but the main file already holds customer keys; restore the key from backup` | A silent new key re-keys every customer and breaks the link to earlier runs. Losing a key is a recovery event, never a silent rotation | S1.3; the custodian's backups | Accepted |
| SD-29 | The key permission check (owner-only, `0o600`) runs on POSIX systems only | Windows has no owner, group and other mode bits; the pipeline runs under Linux, macOS or WSL 2. The rule matches how SSH treats private key files | Workstation setup (Section 6 of `CORE_INTERFACE.md`) | Accepted |
| SD-30 | `open_main(create=False)` on a missing file raises the new class `MainFileMissing` (exit 2): `No main file for <dataset_id>. Run stage1 run first.` | No class in Section 4.5 fits. This is the only class S1.1 adds to that table | Stage 2 code that opens a main file read-only | Accepted |
| SD-31 | When the repository is not a Git checkout, `git_state` raises `DirtyTreeError` with the text `The repository is not a Git checkout, so the commit cannot be recorded.` | Section 6.10 asks for the reason; the dirty-tree text stays exact | Runs from an exported archive | Accepted |
| SD-32 | `run.started_at`, `run.finished_at`, `schema_version.applied_at` and `dataset.created_at` are UTC, written `YYYY-MM-DDTHH:MM:SSZ` | These are event times of the system, not times in the data, so D1.14 does not apply. Content hashes exclude them | Everyone who reads run rows | Accepted |
| SD-33 | `logs.setup` attaches the redacting filter to the handler it installs, to every handler already on the root logger and to the root logger. Stage code gets loggers with `logging.getLogger(__name__)` and never adds a handler | A logger's own filters see only records logged on that logger, not records passed up from child loggers such as `clvpipe.stage1`. A handler added later carries no filter | Everyone who logs | Accepted |
| SD-34 | After `os.replace`, the sealed writer also calls `fsync` on the dataset folder on POSIX systems | Without it, a crash can lose the rename | S1.7 | Accepted |
| SD-35 | `CommandSpec` lives in `core/cli.py` with the fields `help: str`, `run: Callable[[argparse.Namespace], int]` and `needs_dataset: bool = True` (false for `crosscheck`). Registry keys are `(stage, step)` text pairs such as `("stage1", "run")` | `core.cli` defines the shape; each stage's `commands.py` fills it (Section 3.4) | S1.9b; Stage 2 commands | Accepted |
| SD-36 | `repo_root()` walks up from the installed package to the first folder whose `pyproject.toml` names the project `clvpipe`. When there is none (a non-editable install), it raises `ConfigError`: `Invalid configuration in <package folder>: repo_root: no pyproject.toml of clvpipe above the package; install with pip install -e .` | Fail closed: without the repository root, the check that data stays outside the repository cannot run. The project-name check stops a stray `pyproject.toml` in a parent folder from passing as the root | Workstation setup | Accepted |
| SD-37 | `dataset.coverage_start` and `dataset.coverage_end` become nullable, with the added check `(coverage_start IS NULL) = (coverage_end IS NULL)`. `register_dataset` writes the identity and description columns and `created_at`, and leaves coverage, months and tier NULL. S1.5 writes coverage for every basis under D1.4. The S1.9b post-run check requires coverage to be set after a successful run | `run_context` creates the `dataset` row before the loader reads any file, because `run.dataset_id` references it. Observed and published coverage is unknown at that moment. NULL marks a fact not yet known, as the schema already does for `tier` and the month columns, and avoids a placeholder date | S1.5, S1.7, S1.9b; the Stage 1 schema | Accepted |
| SD-38 | When `register_dataset` finds an existing `dataset` row with another `dataset_id`, `role` or `file_kind`, it raises `IntegrityFailure` with the check name `dataset_identity`: `Integrity check failed: dataset_identity: file holds <dataset_id> (<role>, <file_kind>), expected <dataset_id> (<role>, <file_kind>)` | Table 3.13 states that datasets never mix, and `IntegrityFailure` is the class for a broken Table 3.13 rule. Dataset IDs are not personal data | T1.06; everyone who opens a file | Accepted |
| SD-39 | A blocked-variables file that exists but cannot be read as UTF-8 text (a folder, no permission, other bytes) refuses with the condition text `the blocked-variables file cannot be read` | The guard fails closed with exit 3 and names the real problem, instead of stopping with an unexpected error (exit 5) | Every member's `blocked_env` | Accepted |
| SD-40 | The sealed-import contract also lists `clvpipe.core.logs`, `clvpipe.core.errors` and `clvpipe.__main__` among the modules that may not import `clvpipe.core.sealed` | Appendix B left them out, so they could have opened the sealed file without breaking the contract (Section 3.4 rule 2) | Everyone; `pyproject.toml` | Accepted |
| SD-41 | `db.connect` refuses a path under `data_dir()/local/<id>/` or in the secrets folder unless dataset `<id>` passed the guard earlier in the same process. The check runs before any file is opened or created, follows symbolic links, and needs neither folder to exist. The refusal is `CustodianRefused` with the condition `the file belongs to a local dataset that has not passed the guard in this process`. `connect` stays public; `paths.guarded_dataset` and `guard.is_confirmed` are added for the check | SD-14 says every local file open goes through the guard, and `connect` is the one function every open passes through. A check there enforces the rule at run time instead of relying on each member to remember it. This closes the `db.connect` item that Section 6 listed as open | Everyone who opens a SQLite file; tests that open local paths | Accepted |
| SD-42 | `migrate` splits each schema script into statements with `sqlite3.complete_statement` and refuses a script that holds a top-level `BEGIN`, `COMMIT`, `END`, `ROLLBACK`, `SAVEPOINT` or `RELEASE`, before any statement runs: `Schema mismatch: the stage <n> script holds a transaction statement (<WORD>); migrate runs each script in one transaction`. The `BEGIN` and `END` of a trigger body are part of `CREATE TRIGGER` and pass | `migrate` runs a script inside one transaction so that a failure leaves no table behind. A `COMMIT` inside the script ends that transaction early, and the tables before it stay after a later failure | Every stage that adds a schema script (S2, S3, S4) | Accepted |
| SD-43 | `paths.key_path` is the only place that builds a key path. It returns the folder resolved and the file name as written, after checking the fully resolved path against the repository. `core.keys` uses it and keeps no copy | Two copies of the location could drift apart, so the path that was checked and the path that was written would differ. Keeping the name unresolved lets `core.keys` see a symbolic link at the key path and refuse it (SD-27, SD-29) | `core.keys`; anyone who calls `paths.key_path` | Accepted |
| SD-44 | `db.utc_now()` is public and is the one source of the SD-32 timestamp text. `core.db` and `core.registry` use it, and stage code that writes a `*_at` column calls it | One function fixes the format in one place, and Stage 2 and S1.9b need the same text | Everyone who writes a ledger time | Accepted |
| SD-45 | Zero-value customer-day occasions are valid RFM-T purchases. `v1_amt` and `monetary_conv` may be zero in `customer_calib` and `customer_full`; `m_x_amt` remains positive when `x > 0` | SPEC 5 counts every CDNOW row as a purchase. Dropping its eight zero-value first purchases would change the published customer and x=0 counts; the current CDNOW data has no zero-valued repeat purchase | S1.6; Stage 1 schema copies | Accepted |

## 5. Kit inconsistency found in S1.1

| ID | Inconsistency | Resolution |
|---|---|---|
| K-7 | Stage 1 SPEC 4.1 gives `open_main(dataset_id, readonly=False)`, `open_sealed_writer(dataset_id)`, `open_sealed_reader(dataset_id)`, `run_context(dataset_id, stage, step, increment, config, seed)` and `require_custodian(dataset)`. The build specification Section 6 passes a `DatasetConfig` and, for sealed files, the main connection | SD-18 |

## 6. Decisions still open after S1.1

These stay open and are listed here so that no one builds on an unrecorded answer. The question of the unguarded `db.connect`, listed here before the review, is closed by SD-41.

| Item | Owner | Needed by |
|---|---|---|
| D1.1, D1.2, D1.3, D1.10, D1.13 | Ayes | S1.3, Wed 25 Nov |
| D1.6, D1.8 | Ayes | S1.7, Thu 26 Nov |
| D1.4, D1.5, D1.11, D1.12, D1.14, D1.16 | Ecie and Andre, in their increments | Their increments |
| Short-tier selection versus the sealed boundary | Group (N5) | Before Tue 1 Dec |
| SD-9 versus C-35: when the raw export of the local dataset is deleted | Group | Before C1, Mon 30 Nov |
| K-5 (location of `require_gate`) and K-6 (form of the code hash) | Ayes and Andre | S2.1c plan review |
| C-01: BG/NBD CDNOW log-likelihood, -9582.4 in the source and -9682.4 in `docs/ApprovedThesis.pdf` p. 77 | Andre (PDF check) | Before S2.1c |
| Rebuilding a main file after `SchemaDriftError`, or one left half-built by a killed process: `run_context` opens it with `create=True` and refuses it, so a rerun cannot start until the file is removed. The Stage 1 runner needs to own that rebuild (SD-8) | Ayes | S1.9b |

## 7. Sign-off

Each member initials every Accepted decision in Sections 2 to 5, or lists the IDs they object to. Proposed decisions take initials once they become Accepted.

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ayes | Ayes | 24 Nov 2026 | none |
| Andre | | | |
| Ecie | | | |
