"""SQLite access to a dataset's main file: connections, schema, dataset row and freeze check.

Every connection enforces foreign keys, keeps a single-file rollback journal so a file's hash
is stable, and leaves transactions to the caller (`isolation_level = None` with explicit
`BEGIN IMMEDIATE` and `COMMIT`). One file holds one dataset.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from clvpipe.core import config, guard, paths
from clvpipe.core.errors import ConfigError, IntegrityFailure, MainFileMissing, SchemaDriftError

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

SCHEMA_DIR = Path(__file__).resolve().parent / "schema"
DOCS_SCHEMA = Path("docs") / "stages" / "stage1" / "schema.sql"


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(path: Path, *, readonly: bool) -> sqlite3.Connection:
    """Open a SQLite file with foreign keys on and the DELETE journal mode.

    Read-only connections open `file:<path>?mode=ro` as a URI, so no write can succeed.

    Basis: 3.2.12; Table 3.13 (Integrity Rules Enforced by the Project Database).
    """
    path = Path(path)
    if readonly:
        uri = f"{path.resolve().as_uri()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, isolation_level=None)
    else:
        conn = sqlite3.connect(path, isolation_level=None)
    try:
        conn.execute("PRAGMA foreign_keys = ON")
        mode = str(conn.execute("PRAGMA journal_mode = DELETE").fetchone()[0]).lower()
        if mode != "delete":
            raise SchemaDriftError(f"journal mode is {mode}, expected delete")
        if conn.execute("PRAGMA foreign_keys").fetchone()[0] != 1:
            raise SchemaDriftError("foreign keys cannot be enforced on this connection")
    except BaseException:
        conn.close()
        raise
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """Run a block between `BEGIN IMMEDIATE` and `COMMIT`, rolling back on any failure.

    A COMMIT that fails, for example on a deferred foreign key, also rolls back, so the
    connection never stays inside a dead transaction. Inside a transaction the caller already
    opened, the block joins it.

    Basis: 3.2.12; Section 4.7 (database access).
    """
    if conn.in_transaction:
        yield
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
        conn.execute("COMMIT")
    except BaseException:
        if conn.in_transaction:
            conn.execute("ROLLBACK")
        raise


def _script(stage: int) -> bytes:
    try:
        return (SCHEMA_DIR / f"stage{stage}.sql").read_bytes()
    except FileNotFoundError as exc:
        raise SchemaDriftError(f"no schema script for stage {stage}") from exc


def _check_docs_copy(script: bytes) -> None:
    """Refuse a core Stage 1 script that differs from the documented contract.

    Basis: 3.2.12; stage SPEC 4.1; T1.02.
    """
    try:
        root = paths.repo_root()
    except ConfigError:
        return
    documented = root / DOCS_SCHEMA
    if documented.is_file() and documented.read_bytes() != script:
        raise SchemaDriftError("core/schema/stage1.sql differs from docs/stages/stage1/schema.sql")


def _recorded_hash(conn: sqlite3.Connection, stage: int) -> str | None:
    table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'schema_version'"
    ).fetchone()
    if table is None:
        return None
    row = conn.execute("SELECT sha256 FROM schema_version WHERE stage = ?", (stage,)).fetchone()
    return None if row is None else row[0]


def migrate(conn: sqlite3.Connection, stages: Sequence[int]) -> None:
    """Apply `core/schema/stage<n>.sql` once per stage, each in one transaction.

    The script's SHA-256 is recorded in `schema_version`. A recorded hash that differs from
    the current script means the file was built with another schema, so the file is rebuilt
    rather than patched. Before Stage 1 applies, its script must equal the documented copy.

    Basis: 3.2.12; Table 3.12 (Tables of the Project Database); T1.02.
    """
    for stage in stages:
        if not 1 <= stage <= 4:
            raise ValueError(f"stage must be 1 to 4, not {stage}")
        script = _script(stage)
        if stage == 1:
            _check_docs_copy(script)
        digest = hashlib.sha256(script).hexdigest()
        recorded = _recorded_hash(conn, stage)
        if recorded == digest:
            continue
        if recorded is not None:
            raise SchemaDriftError(
                f"the file was built with another stage {stage} schema;"
                f" rebuild it by rerunning Stage {stage}"
            )
        if conn.in_transaction:
            raise RuntimeError("migrate needs a connection with no open transaction")
        try:
            # The script runs inside one explicit transaction that stays open afterwards,
            # so the schema and its schema_version row commit together.
            conn.executescript("BEGIN IMMEDIATE;\n" + script.decode("utf-8"))
            conn.execute(
                "INSERT INTO schema_version (stage, sha256, applied_at) VALUES (?, ?, ?)",
                (stage, digest, _utc_now()),
            )
            conn.execute("COMMIT")
        except BaseException:
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            raise


def _identity_detail(found: tuple, expected: tuple) -> str:
    return (
        f"file holds {found[0]} ({found[1]}, {found[2]}),"
        f" expected {expected[0]} ({expected[1]}, {expected[2]})"
    )


def register_dataset(
    conn: sqlite3.Connection, cfg: DatasetConfig, file_kind: Literal["main", "sealed"]
) -> None:
    """Insert the file's single `dataset` row, or check that the existing row is this dataset.

    Coverage, months and tier stay NULL until Stage 1 computes them (SD-37). The schema's
    triggers refuse a second row and any change of identity.

    Basis: 3.2.12; Table 3.13 (Integrity Rules Enforced by the Project Database); T1.06;
    SD-37; SD-38.
    """
    expected = (cfg.dataset_id, cfg.role, file_kind)
    rows = conn.execute("SELECT dataset_id, role, file_kind FROM dataset").fetchall()
    if rows:
        found = tuple(rows[0])
        if found != expected:
            raise IntegrityFailure("dataset_identity", _identity_detail(found, expected))
        return
    with transaction(conn):
        conn.execute(
            "INSERT INTO dataset (dataset_id, file_kind, role, loader, source, currency,"
            " minor_unit_exp, timezone, coverage_basis, created_at)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (
                cfg.dataset_id,
                file_kind,
                cfg.role,
                cfg.loader,
                cfg.source,
                cfg.currency,
                cfg.minor_unit_exp,
                cfg.timezone,
                cfg.coverage_basis,
                _utc_now(),
            ),
        )


def _verify_existing(
    conn: sqlite3.Connection, cfg: DatasetConfig, file_kind: Literal["main", "sealed"]
) -> None:
    """Check an existing file's Stage 1 schema record and its dataset row.

    Basis: 3.2.12; Table 3.13 (Integrity Rules Enforced by the Project Database); SD-38.
    """
    recorded = _recorded_hash(conn, 1)
    if recorded is None:
        raise SchemaDriftError(f"the {file_kind} file of {cfg.dataset_id} has no Stage 1 schema")
    script = _script(1)
    _check_docs_copy(script)
    if recorded != hashlib.sha256(script).hexdigest():
        raise SchemaDriftError(
            "the file was built with another stage 1 schema; rebuild it by rerunning Stage 1"
        )
    rows = conn.execute("SELECT dataset_id, role, file_kind FROM dataset").fetchall()
    expected = (cfg.dataset_id, cfg.role, file_kind)
    if not rows:
        raise IntegrityFailure(
            "dataset_identity", f"file holds no dataset row, expected {expected[0]}"
        )
    if tuple(rows[0]) != expected:
        raise IntegrityFailure("dataset_identity", _identity_detail(tuple(rows[0]), expected))


def _remove_file(path: Path) -> None:
    path.unlink(missing_ok=True)
    Path(f"{path}-journal").unlink(missing_ok=True)


def open_main(
    dataset: str | DatasetConfig, *, readonly: bool = False, create: bool = False
) -> sqlite3.Connection:
    """Open a dataset's main file, creating it on request.

    The guard runs before any path of a local dataset is touched. With `create=True` and no
    file, the file is created, the Stage 1 schema applied and the dataset registered; a failure
    on the way removes the half-built file. An existing file is checked first.

    Basis: 3.2.12; 3.3.3; Table 3.13 (Integrity Rules Enforced by the Project Database);
    D1.15; SD-14; SD-30.
    """
    cfg = config.load_dataset_config(dataset) if isinstance(dataset, str) else dataset
    guard.ensure_custodian(cfg)
    path = paths.main_path(cfg)
    if path.exists():
        conn = connect(path, readonly=readonly)
        try:
            _verify_existing(conn, cfg, "main")
        except BaseException:
            conn.close()
            raise
        return conn
    if readonly or not create:
        raise MainFileMissing(cfg.dataset_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path, readonly=False)
    try:
        migrate(conn, [1])
        register_dataset(conn, cfg, "main")
    except BaseException:
        conn.close()
        _remove_file(path)
        raise
    return conn


def has_freeze(conn: sqlite3.Connection) -> bool:
    """Return True when a table named `freeze` exists and holds at least one row.

    Stage 1 never creates that table; Stage 2 does when it freezes a selection.

    Basis: 3.2.5; C-25; SD-8.
    """
    table = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'freeze'"
    ).fetchone()
    if table is None:
        return False
    return conn.execute("SELECT EXISTS (SELECT 1 FROM freeze)").fetchone()[0] == 1
