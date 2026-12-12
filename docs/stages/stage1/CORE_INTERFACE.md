# Core library interface (S1.1)

`clvpipe.core` is the library that every stage builds on. This file lists what other increments call, what each call guarantees and what it raises. The signatures follow the Stage 1 build specification Section 6 and the decisions in `DECISIONS.md` (cited here as SD-n). The code on branch `s1.1-foundation` implements this interface. A change after the merge needs a new entry in `DECISIONS.md` and a line in that increment's note.

## 1. Rules for code outside `core`

1. Get a dataset config from `config.load_dataset_config` and pass the `DatasetConfig` object to core functions. `db.open_main` also takes a dataset ID string (SD-18).
2. Build no data, secrets or key path by hand. `core.paths` returns every path and refuses any path that resolves inside the repository, symbolic links included.
3. Open SQLite files only through `core.db`. Only `stage1.splits` imports `core.sealed` (the writer), and only `stage2.holdout` (the reader). `lint-imports` fails the build otherwise.
4. Run every step inside `registry.run_context`. It writes the `run` row before the step starts and marks it `succeeded` or `failed` at the end. A step whose last rows are written once marks the run itself, with `registry.mark_succeeded` in the same transaction (Section 2.8).
5. Raise errors from `core.errors` with the exact messages of Section 3. No message contains a username, customer key, phone, email or address.
6. Get loggers with `logging.getLogger(__name__)`. Never add a handler or call `logging.basicConfig`. `core.logs.setup` installs the only handlers and puts the redacting filter on them (SD-33).
7. Connections run without implicit transactions (`isolation_level = None`). A write runs inside `with db.transaction(conn):`, which issues `BEGIN IMMEDIATE` and `COMMIT` and rolls back when the block or the `COMMIT` fails. Inserts use `executemany` with explicit column lists and Python native types, never `DataFrame.to_sql`, so STRICT typing checks every value.
8. Money in Stage 1 tables is INTEGER minor units. Currency units as REAL start at `rfm_t`, in columns ending `_amt` (D1.7).
9. Times in the data are naive local times (`YYYY-MM-DDTHH:MM:SS`, D1.14). Ledger times in `*_at` columns are UTC, written `YYYY-MM-DDTHH:MM:SSZ` and taken from `db.utc_now()` (SD-32, SD-44).
10. A local dataset's file or key opens only through a core function, because each of them calls the custodian guard first (SD-14). `db.connect` itself refuses a file in a local dataset's folder or in the secrets folder until that dataset has passed the guard in the same process (SD-41).
11. A schema script under `core/schema/` holds no `BEGIN`, `COMMIT`, `END`, `ROLLBACK`, `SAVEPOINT` or `RELEASE` statement; `migrate` wraps each script in one transaction and refuses a script that does (SD-42).

## 2. Modules

### 2.1 `core.config`

Pydantic v2 models with `extra="forbid"` and `frozen=True`: `DatasetConfig`, `FileSpec`, `ColumnMap`, `StatusMap`. The fields are those of build specification Sections 4.1 and 4.2, with these S1.1 rules added:

* Role rules depend on `role` (SD-20). `split: false`, `r5: false` and `benchmark_cut` are allowed only for role `benchmark_cut`, and that role needs all three (SD-107). `sha256` is required for roles `benchmark`, `comparison`, `gate` and `benchmark_cut`. `declared_start` and `declared_end` are required for role `local`, whose `coverage_basis` must be `declared` (Section 4.1).
* `column_map` and `status_map` are written in every file and may be `null` only for the `cdnow` loader.
* `FileSpec.path` is relative to `CLV_DATA_DIR`: no drive, no leading `/` or `\`, no `..` part (SD-21). Each file checks `declared_start <= declared_end`. The contiguity check across files arrives in S1.3 (SD-16).
* A derivation name in a column map is plain text here; S1.3 checks it against `stage1/derive.py` (SD-19). A status map needs at least one `completed` value.

| Function | Reads | Raises |
|---|---|---|
| `load_dataset_config(dataset_id: str, config_dir: Path \| None = None) -> DatasetConfig` | `<config_dir>/datasets/<dataset_id>.yaml`; `config_dir` defaults to `<repository>/config` | `ConfigError` naming the file, the field path and the first failed rule |
| `load_column_map(name: str, config_dir: Path \| None = None) -> ColumnMap` | `<config_dir>/column_maps/<name>.yaml` | `ConfigError` |
| `load_status_map(name: str, config_dir: Path \| None = None) -> StatusMap` | `<config_dir>/status_maps/<name>.yaml`; a value under both `completed` and `removed` is refused | `ConfigError` |
| `resolved_config(cfg, column_map, status_map, cli: Mapping[str, object]) -> dict` | Nothing; returns `{"dataset": ..., "column_map": ..., "status_map": ..., "cli": ...}` (SD-23) | |

Every file is read with `yaml.safe_load` (SD-22).

### 2.2 `core.paths`

| Function | Returns |
|---|---|
| `repo_root() -> Path` | The folder above the installed package whose `pyproject.toml` names the project `clvpipe`; `ConfigError` when there is none (SD-36) |
| `data_dir() -> Path` | `CLV_DATA_DIR`, or `~/thesis-data`; the folder must exist (SD-24) |
| `secrets_dir() -> Path` | `CLV_SECRETS_DIR`, or `~/thesis-secrets` |
| `dataset_dir(cfg) -> Path` | `data_dir()/local/<id>` for role `local`, otherwise `data_dir()/public/<id>` |
| `main_path(cfg) -> Path` | `dataset_dir/<id>.sqlite` |
| `sealed_path(cfg) -> Path` | `dataset_dir/<id>_holdout.sqlite` |
| `key_path(cfg) -> Path` | `secrets_dir()/<id>.key` for role `local`, otherwise `dataset_dir/<id>.key` (D1.9). The folder is resolved and the file name kept as written, so `core.keys` sees a symbolic link at the key path and refuses it; a link into the repository raises `PathRefused` here (SD-43) |
| `guarded_dataset(path: Path) -> str \| None` | The dataset whose guard covers `path`: `<id>` for a path under `data_dir()/local/<id>/`, the name without its suffix for a path in the secrets folder, an empty string for either folder itself, and `None` elsewhere. Neither folder needs to exist (SD-41) |
| `raw_paths(cfg) -> list[Path]` | Each `FileSpec.path`; a folder expands to its own `.xlsx`, `.csv` and `.zip` files in name order, skipping names that start with `.` or `~$` (SD-25) |
| `reports_dir(cfg) -> Path` | `dataset_dir/reports` |
| `artifacts_dir(cfg) -> Path` | `dataset_dir/artifacts`, the folder of the saved models (SD-103) |
| `assert_outside_repo(path: Path) -> Path` | The resolved path; raises `PathRefused` when it lies inside `repo_root()` |

Every function that returns a data or secrets path passes it through `assert_outside_repo`. `data_dir()` and `secrets_dir()` read the environment on every call, so tests can swap folders.

### 2.3 `core.hashing`

| Function | Returns |
|---|---|
| `sha256_file(path: Path, chunk: int = 1 << 20) -> str` | Lower-case hexadecimal SHA-256 of the file bytes |
| `canonical_json(obj: object) -> bytes` | UTF-8 JSON with sorted keys, separators `,` and `:`, floats written with `float.hex` |
| `config_sha256(resolved: Mapping) -> str` | SHA-256 of `canonical_json(resolved)` |
| `table_content_sha256(conn, table: str, exclude: Collection[str] = ("run_id", "created_at", "started_at", "finished_at", "applied_at")) -> str` | SHA-256 over the rows of `table` in primary-key order, without the excluded columns. The caller passes the connection; the function opens no file |

### 2.4 `core.keys`

| Function | Does | Raises |
|---|---|---|
| `create_key(cfg) -> Path` | Writes 32 bytes from `secrets.token_bytes(32)` with mode `0o600`, creating the folder with `0o700`; never overwrites and never writes through a symbolic link | `KeyFileError` when the file or a link exists, the path is inside the repository (SD-27), or the file system cannot keep mode `0o600` (SD-29) |
| `load_key(cfg) -> bytes` | Reads the key | `KeyFileError` when it is missing, a symbolic link, not exactly 32 bytes, or, on POSIX systems, readable by group or others (SD-29) |
| `ensure_key(cfg) -> bytes` | Loads the key, or creates it while the main file is absent or none of its tables with a `customer_key` column holds a row (SD-28, SD-108) | `KeyFileError` when the key is missing but the main file already holds customer keys |

Each function calls `guard.ensure_custodian(cfg)` first.

### 2.5 `core.db`

| Function | Does | Raises |
|---|---|---|
| `connect(path: Path, *, readonly: bool) -> sqlite3.Connection` | Sets `PRAGMA foreign_keys = ON`, `PRAGMA journal_mode = DELETE` and `isolation_level = None`; read-only connections open `file:<path>?mode=ro`. A path that `paths.guarded_dataset` assigns to a dataset opens only after that dataset passed the guard in this process, checked before any file is opened or created (SD-41). Stage code still opens main files with `open_main` | `CustodianRefused` with the condition `the file belongs to a local dataset that has not passed the guard in this process`; `SchemaDriftError` when the journal mode cannot be DELETE; a read-only connection to a file left in WAL mode fails with SQLite's own `OperationalError` and leaves the file unchanged |
| `open_main(dataset: str \| DatasetConfig, *, readonly: bool = False, create: bool = False) -> sqlite3.Connection` | Calls the guard for a local dataset before touching any path. With `create=True` and no file, it creates the file, applies the Stage 1 schema and registers the dataset; a failure on the way deletes the half-built file. An existing file is checked for its Stage 1 schema record and its `dataset` row | `MainFileMissing` when the file is absent and `create=False` (SD-30); `SchemaDriftError`; `IntegrityFailure`; `CustodianRefused` |
| `migrate(conn, stages: Sequence[int]) -> None` | Applies `core/schema/stage<n>.sql` once per stage in one transaction and records it in `schema_version`. Before anything runs, it splits the script into statements with `sqlite3.complete_statement` and refuses a top-level `BEGIN`, `COMMIT`, `END`, `ROLLBACK`, `SAVEPOINT` or `RELEASE`; the `BEGIN` and `END` of a trigger body do not count (SD-42) | `SchemaDriftError` when a recorded script hash differs, when `core/schema/stage1.sql` differs from `docs/stages/stage1/schema.sql`, or when the script holds a transaction statement: `Schema mismatch: the stage <n> script holds a transaction statement (<WORD>); migrate runs each script in one transaction` |
| `register_dataset(conn, cfg, file_kind: Literal["main", "sealed"]) -> None` | Inserts the single `dataset` row, or checks that the existing row has the same `dataset_id`, `role` and `file_kind`. Coverage, months and tier stay NULL until S1.5 writes them (SD-37) | `IntegrityFailure` with the check name `dataset_identity` when the existing row names another dataset, role or file kind (SD-38); the schema triggers refuse a second row or a change of identity |
| `has_freeze(conn) -> bool` | True when a table named `freeze` exists and holds at least one row. Stage 1 never creates that table | |
| `clear_unusable_main(cfg) -> Path \| None` | Run by the Stage 1 runner before the run row. Opens an existing main file for writing so SQLite rolls back a hot journal; keeps a usable file; removes a file with no rows beyond its schema and dataset row; renames a file with other rows to `<id>.sqlite.old-<UTC time>` and returns that path (SD-111) | `StageFrozenError` for a frozen file; `IntegrityFailure` (`dataset_identity`) for another dataset's file and (`main_file`) for a file that is not a database; `KeyFileError` when the file holds customer keys and the key is missing |
| `transaction(conn) -> Iterator[None]` (context manager) | Runs the block between `BEGIN IMMEDIATE` and `COMMIT`; an exception in the block or a failing `COMMIT` (such as a deferred foreign key) rolls back and re-raises. Inside a transaction already open it adds nothing | The error of the block or of `COMMIT` |
| `utc_now() -> str` | The current UTC time as `YYYY-MM-DDTHH:MM:SSZ`, the one source of every ledger time in `core` and in stage code (SD-32, SD-44) | |

A file built with an older schema raises `SchemaDriftError`. The fix is a rebuild, never a patch: `stage1 run` sets such a file aside and builds it again (`clear_unusable_main`, SD-111).

### 2.6 `core.sealed` (only `stage1.splits` and `stage2.holdout` import it)

| Function | Does | Raises |
|---|---|---|
| `open_sealed_writer(cfg, main_conn) -> Iterator[SealedWrite]` (context manager) | Writes `<id>_holdout.sqlite.partial`, then on a clean exit commits, closes, calls `fsync`, replaces `<id>_holdout.sqlite` and calls `fsync` on the folder (SD-34). `SealedWrite.sha256` holds the file hash after the block. On an exception the partial file is deleted and the previous sealed file stays | `StageFrozenError` when the main file holds a freeze row; `SealedWriteRefused` when the main connection belongs to another dataset |
| `open_sealed_reader(cfg, main_conn) -> sqlite3.Connection` | Opens the sealed file read-only after checking the freeze row and the file hash against `sealed_sha256` in the main file (SD-1) | `SealedReadRefused` |

### 2.7 `core.guard`

`require_custodian(cfg, *, environ=None, stdin=None, stdout=None, read_line=None, blocked_env_file=None) -> None` checks four conditions in order and names the first that fails:

1. `CLV_CUSTODIAN` equals `1`.
2. The blocked-variables file (`CLV_BLOCKED_ENV_FILE`, default `~/.config/clvpipe/blocked_env`) exists, can be read as UTF-8 text, holds at least one name, and none of its names is set. One name per line; blank lines and `#` lines are ignored (SD-26). The condition texts are `the blocked-variables file is missing`, `the blocked-variables file cannot be read` (SD-39), `the blocked-variables file is empty` and `a blocked environment variable is set (<NAME>)`.
3. Standard input and standard output are interactive terminals.
4. The typed text after `Type the dataset id to confirm: `, trimmed, equals the dataset ID.

`ensure_custodian(cfg) -> None` does nothing unless `cfg.role == "local"`. A passing check is remembered for the rest of the process, so a run asks once. `is_confirmed(dataset_id: str) -> bool` reports whether that check passed in this process; `db.connect` asks it (SD-41). Tests pass `environ` as a dictionary and never set `CLV_CUSTODIAN` in a shell.

### 2.8 `core.registry`

```python
@dataclass(frozen=True)
class GitState:
    commit: str  # 40 hexadecimal characters
    dirty: bool


@dataclass
class RunHandle:
    run_id: str  # uuid4().hex
    cfg: DatasetConfig
    conn: sqlite3.Connection
    seed: int
```

| Function | Does | Raises |
|---|---|---|
| `git_state() -> GitState` | Reads `git rev-parse HEAD` and `git status --porcelain`, untracked files included | `DirtyTreeError` when the folder is not a Git checkout (SD-31) |
| `lib_versions() -> dict[str, str]` | Versions of `python`, `sqlite` and the packages of Stage 1 SPEC Section 11; a missing package is `absent` | |
| `run_context(cfg, *, stage, step, increment, resolved_config, seed, allow_dirty=False) -> Iterator[RunHandle]` | Opens the main file (`create=True`), inserts the run row with status `running` and commits at once. When the step returns, a transaction it left open is committed and the row set to `succeeded`; if the step raises, or that `COMMIT` fails, the open transaction rolls back, the row is set to `failed` with the class name, and the error is re-raised | `DirtyTreeError` on a dirty tree without `allow_dirty` |
| `mark_succeeded(conn, run_id) -> None` | Marks a running run `succeeded` inside the caller's transaction, so rows that are written once and the run's success commit or roll back together. `run_context` then keeps that status, even if the step fails afterwards. Call it only as the last write of the step: an earlier call would hide a later failure | `IntegrityFailure` when the run is not `running` |
| `record_artifact(conn, run_id, path, kind, base) -> None` | Records `path` relative to `base`, with forward slashes, its size and its SHA-256. `kind` is `source_file`, `sealed_file`, `report_json`, `report_md` or `model_file` (SD-103) | |

### 2.9 `core.logs`, `core.cli`, `clvpipe.__main__`

* `logs.setup(level) -> None` installs one standard-error handler and the redacting filter (SD-33); calling it again adds no second handler. `logs.redact(text)` replaces runs of 64 or more hexadecimal characters with `[hex64]`, email addresses with `[email]`, Philippine mobile numbers with `[phone]` and the account folder of a home path with `[user]` (SD-63, SD-68); `logs.RedactingFilter` applies it to every record.
* An unexpected error (exit 5) prints the traceback only for a known non-local dataset. For a local dataset, or a step without `--dataset`, it prints the class, module and line only.
* `cli.main(argv, registry) -> int` builds the parser `python -m clvpipe <stage> <step> --dataset <id> [--seed N] [--allow-dirty] [--config-dir PATH]` and maps errors to exit codes.
* `clvpipe/__main__.py` passes `clvpipe.stage1.commands.COMMANDS` to `cli.main`. In S1.1 every Stage 1 step (`run`, `intake`, `report`, `check`, `crosscheck`) printed `not yet implemented` and returned 2; S1.3 made `intake` real and S1.9b the other four (SD-113).

## 3. Errors and exit codes

Every refusal derives from `ClvError`. For a `ClvError` the command line prints the message only, never a traceback. For any other exception on a local dataset it prints the class, module and line, without the message (SD-14). Rows marked S1.1 are new or changed in this increment.

| Class | Message (exact) | Exit |
|---|---|---|
| `ConfigError` | `Invalid configuration in <file>: <field>: <reason>` | 2 |
| `CustodianRefused` | `Refused: <condition>. Local datasets run only from the custodian's plain terminal. See docs/process/REAL_DATA_PROTOCOL.md.` | 3 |
| `KeyFileError` | `Key file problem for <dataset_id>: <reason>` | 3 |
| `PathRefused` | `Data paths must be outside the repository: <path>`, or `<reason>: <path>` when a reason is given, as for a source file that links out of the data folder; for a local dataset `<path>` is `a file in <folder of the config entry>/`, never a file name (SD-110) | 3 |
| `FileFormatRefused` | `Legacy .xls files are not accepted. Re-export or save the file as .xlsx.` or `Upload an .xlsx or .csv export.` | 3 |
| `FileContentRefused` | Texts of build specification Section 7.6 (S1.3) | 3 |
| `RequiredFieldMissing` | `Required field missing: <field>. Map it in config/column_maps/<map>.yaml (Table 3.4).` | 3 |
| `UnmappedStatus` | `Unmapped order status values: <value> (<count>), ... Add each to config/status_maps/<map>.yaml as completed or removed (D1.2).` | 3 |
| `ParseFailure` | `Could not parse <field> in <n> rows of <file> (first rows: <r1>, ...). Check the column map options.` | 3 |
| `CoverageGap` | `Declared export ranges leave a gap from <date> to <date>.` | 3 |
| `DirtyTreeError` (S1.1: second text) | `The working tree has uncommitted changes. Commit them. --allow-dirty (recorded in the run row) works only for a step that takes it; freeze, report and seasonality do not.` or `The repository is not a Git checkout, so the commit cannot be recorded.` | 2 |
| `MainFileMissing` (S1.1: new) | `No main file for <dataset_id>. Run stage1 run first.` | 2 |
| `SchemaDriftError` | `Schema mismatch: <detail>` | 4 |
| `StageFrozenError` | `Stage 1 data for <dataset_id> is frozen by a Stage 2 freeze row. A rerun needs a group decision (N5).` | 3 |
| `SealedWriteRefused`, `SealedReadRefused` | `Sealed file refused for <dataset_id>: <reason>` | 3 |
| `RuleSViolation` | `Rule S violation in <table>: <n> rows dated after <cutoff>.` | 4 |
| `IntegrityFailure` | `Integrity check failed: <check>: <detail>` | 4 |

Exit 0 is success, 2 a usage or configuration problem, 3 a refusal, 4 an integrity failure, 5 an unexpected error.

## 4. Patterns

A step inside the run ledger:

```python
from clvpipe.core import config, db, registry

cfg = config.load_dataset_config("synthetic")
cmap = config.load_column_map(cfg.column_map)
smap = config.load_status_map(cfg.status_map)
resolved = config.resolved_config(cfg, cmap, smap, {"seed": cfg.seed})

with registry.run_context(
    cfg, stage=1, step="clean", increment="S1.4", resolved_config=resolved, seed=cfg.seed
) as run:
    with db.transaction(run.conn):
        run.conn.executemany(
            "INSERT INTO cleaning_ledger (run_id, rule, seq, rows_in, rows_removed, rows_out)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (run.run_id, rule, seq, n_in, n_removed, n_in - n_removed)
                for rule, seq, n_in, n_removed in ledger
            ],  # sorted by seq
        )
```

`db.transaction` rolls back when the insert or the `COMMIT` fails, and `run_context` then marks the run `failed`.

A command registered by a stage (SD-35):

```python
import argparse

from clvpipe.core.cli import CommandSpec


def _run(args: argparse.Namespace) -> int:
    ...
    return 0


COMMANDS = {
    ("stage1", "run"): CommandSpec(help="full Stage 1", run=_run),
    ("stage1", "crosscheck"): CommandSpec(
        help="one dataset_id per main file", run=_cross, needs_dataset=False
    ),
}
```

Stage 2 adds its own `clvpipe/stage2/commands.py`, and `__main__.py` merges the registries when Stage 2 arrives.

## 5. Test fixtures in `tests/conftest.py`

| Fixture | Gives |
|---|---|
| `data_dirs` | `CLV_DATA_DIR` and `CLV_SECRETS_DIR` pointed at fresh temporary folders |
| `blocked_env_file` | A blocked-variables file with made-up names, and `CLV_BLOCKED_ENV_FILE` pointed at it |
| `fake_tty` | Standard input and output that report as interactive, with a scripted typed line |
| `fake_git` | A fixed `git_state()` result, clean or dirty |
| `synthetic_cfg`, `local_cfg` | Small valid `DatasetConfig` objects for role `synthetic` and role `local`, inside the temporary folders |
| `make_cfg` | A factory `make_cfg(dataset_id, role, **overrides)` for further valid configs |
| `fake_repo` | A temporary folder that `paths.repo_root()` returns, for tests of paths inside the repository |
| (automatic) | Clears the guard's per-process memory between tests |

Tests use synthetic data built at test time in temporary folders. No test sets `CLV_CUSTODIAN` in the environment.

## 6. Workstation setup changes

1. **Editable install.** Run `pip install -e . --no-deps` in the `clv-thesis` environment once the branch is checked out. `repo_root()` needs it (SD-36).
2. **Blocked-variables file.** `~/.config/clvpipe/blocked_env` may now hold blank lines and `#` comments (SD-26). It still needs at least one name.
3. **Key permissions under WSL 2.** Key files must stay owner-only (`0o600`, SD-29). A Windows drive that WSL mounts without the `metadata` option cannot store that mode: `chmod 600` there reads back as `777`, and `load_key` refuses the key. Keep `~/thesis-data` and `~/thesis-secrets` on the Linux file system, or add the lines below to `/etc/wsl.conf`, run `wsl --shutdown` from Windows and reopen WSL:

   ```ini
   [automount]
   options = "metadata,umask=22,fmask=111"
   ```

   If the repository itself sits on such a drive, run `chmod +x .githooks/*` afterwards, because Git under WSL skips hooks that are not executable.

## 7. Differences from Stage 1 SPEC 4.1 (K-7)

| Stage 1 SPEC 4.1 | S1.1 |
|---|---|
| `open_main(dataset_id, readonly=False)` | `open_main(dataset: str \| DatasetConfig, *, readonly=False, create=False)` |
| `open_sealed_writer(dataset_id)` | `open_sealed_writer(cfg, main_conn)` |
| `open_sealed_reader(dataset_id)` | `open_sealed_reader(cfg, main_conn)` |
| `run_context(dataset_id, stage, step, increment, config, seed)` | `run_context(cfg, *, stage, step, increment, resolved_config, seed, allow_dirty=False)` |
| `require_custodian(dataset)` | `require_custodian(cfg, *, environ=None, stdin=None, stdout=None, read_line=None, blocked_env_file=None)` |
