"""S1.1 rules beyond the catalogue tests.

The catalogue tests T1.01 to T1.07 cover the Stage 1 SPEC. These tests cover the S1.1
decisions in `docs/stages/stage1/DECISIONS.md`: configuration, paths, canonical JSON, keys,
the main file, the sealed file, the run ledger, logging and the command line, plus the four
rules the S1.1 engineering review added (SD-41 to SD-44) and the check that the role and
loader lists agree with the schema.

Every test uses synthetic values in temporary folders. No test sets CLV_CUSTODIAN; a passed
guard is simulated through the guard's per-process confirmation set.

Basis: SD-14; SD-16; SD-19 to SD-25; SD-28 to SD-31; SD-33; SD-36; SD-41 to SD-44;
SD-122.
"""

from __future__ import annotations

import inspect
import io
import logging
import os
import re
import shutil
import sqlite3
import subprocess
import typing
from collections.abc import Iterator
from datetime import date
from pathlib import Path

import pytest
import yaml
from pydantic import ValidationError

from clvpipe.core import cli, config, db, guard, hashing, keys, logs, paths, registry, sealed
from clvpipe.core.errors import (
    ConfigError,
    CustodianRefused,
    DirtyTreeError,
    IntegrityFailure,
    KeyFileError,
    MainFileMissing,
    PathRefused,
    SchemaDriftError,
    SealedReadRefused,
    SealedWriteRefused,
    StageFrozenError,
)
from clvpipe.stage1.commands import COMMANDS
from clvpipe.stage2.commands import COMMANDS as STAGE2_COMMANDS

posix_only = pytest.mark.skipif(
    os.name != "posix", reason="mode bits and symbolic links are checked on POSIX systems only"
)

UTC_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
SCHEMA = db.SCHEMA_DIR / "stage1.sql"
REAL_SCRIPT = db._script
CONNECT_REFUSED = (
    "the file belongs to a local dataset that has not passed the guard in this process"
)
SHA = "ab" * 32


def _refused(condition: str) -> str:
    return (
        f"Refused: {condition}. Local datasets run only from the custodian's plain terminal. "
        "See docs/process/REAL_DATA_PROTOCOL.md."
    )


def _dataset_fields(dataset_id: str, role: str = "synthetic") -> dict:
    folder = "local" if role == "local" else "public"
    return {
        "dataset_id": dataset_id,
        "role": role,
        "loader": "shopee",
        "source": "synthetic rows built at test time",
        "currency": "PHP",
        "minor_unit_exp": 2,
        "timezone": "Asia/Manila",
        "coverage_basis": "declared",
        "files": [
            {
                "path": f"{folder}/{dataset_id}/raw/",
                "declared_start": date(2024, 1, 1),
                "declared_end": date(2025, 12, 31),
            }
        ],
        "column_map": "shopee_order_report",
        "status_map": "shopee",
    }


def _write_yaml(folder: Path, name: str, data: object) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{name}.yaml").write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")


def _tables(conn: sqlite3.Connection) -> set[str]:
    rows = conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
    return {row[0] for row in rows}


def _with_stage2_script(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    """Serve `text` as the stage 2 schema script; the real Stage 1 script stays in place."""
    monkeypatch.setattr(
        db, "_script", lambda stage: text.encode("utf-8") if stage == 2 else REAL_SCRIPT(stage)
    )


def _run(cfg, step: str = "intake"):
    return registry.run_context(
        cfg, stage=1, step=step, increment="S1.1", resolved_config={}, seed=0
    )


def _freeze(conn: sqlite3.Connection) -> None:
    """Create the table Stage 2 creates when it freezes a selection, with one row."""
    conn.execute("CREATE TABLE freeze (frozen_at TEXT NOT NULL) STRICT")
    conn.execute("INSERT INTO freeze VALUES ('2026-11-30T00:00:00Z')")


@pytest.fixture
def restored_logging() -> Iterator[logging.Logger]:
    """Undo what logs.setup adds to the root logger, so later tests start clean."""
    root = logging.getLogger()
    handlers = list(root.handlers)
    handler_filters = {handler: list(handler.filters) for handler in handlers}
    filters = list(root.filters)
    level = root.level
    yield root
    for handler in list(root.handlers):
        if handler not in handlers:
            root.removeHandler(handler)
    for handler, saved in handler_filters.items():
        handler.filters[:] = saved
    root.filters[:] = filters
    root.setLevel(level)


# Configuration (SD-16, SD-19 to SD-22)


def test_s1_1_file_path_stays_relative_to_the_data_folder():
    for rooted in ("/srv/exports", "\\Users\\x\\raw", "C:/exports", "C:exports", "//host/share/x"):
        with pytest.raises(ValidationError, match="must be relative to CLV_DATA_DIR"):
            config.FileSpec(path=rooted)
    for climbing in ("public/../local/x", "public\\..\\local", ".."):
        with pytest.raises(ValidationError, match="must not contain a '..' step"):
            config.FileSpec(path=climbing)
    assert config.FileSpec(path="public/orii/raw/").path == "public/orii/raw/"


def test_s1_1_declared_range_comes_as_a_forward_pair():
    with pytest.raises(ValidationError, match="declared_start and declared_end go together"):
        config.FileSpec(path="local/x/raw/", declared_start=date(2024, 1, 1))
    with pytest.raises(ValidationError, match="must not be after declared_end"):
        config.FileSpec(
            path="local/x/raw/", declared_start=date(2024, 2, 1), declared_end=date(2024, 1, 31)
        )
    one_day = config.FileSpec(
        path="local/x/raw/", declared_start=date(2024, 1, 1), declared_end=date(2024, 1, 1)
    )
    assert one_day.declared_start == one_day.declared_end


def test_s1_1_role_rules_depend_on_the_role(make_cfg):
    cut_range = {"start": date(2009, 12, 1), "end": date(2011, 12, 9)}
    cases = [
        ("synthetic", {"split": False}, "split: false is allowed only for role benchmark_cut"),
        ("synthetic", {"r5": False}, "r5: false is allowed only for role benchmark_cut"),
        (
            "synthetic",
            {"benchmark_cut": cut_range},
            "benchmark_cut: is allowed only for role benchmark_cut",
        ),
        ("benchmark", {}, "files.0.sha256: is required for role benchmark"),
        (
            "local",
            {"coverage_basis": "observed"},
            "coverage_basis: must be declared for role local",
        ),
        (
            "local",
            {"files": [{"path": "local/rules_t1/raw/"}]},
            "files.0.declared_start: declared_start and declared_end are required for role local",
        ),
        ("synthetic", {"column_map": None}, "column_map: may be null only for the cdnow loader"),
    ]
    for role, overrides, message in cases:
        with pytest.raises(ValidationError) as refusal:
            make_cfg("rules_t1", role, **overrides)
        assert message in str(refusal.value)

    hashed = [{"path": "public/rules_t1/raw/", "sha256": SHA}]
    cut = make_cfg(
        "rules_t1", "benchmark_cut", split=False, r5=False, benchmark_cut=cut_range, files=hashed
    )
    assert (cut.split, cut.r5) == (False, False)
    assert make_cfg("rules_t1", "benchmark", files=hashed).role == "benchmark"
    cdnow = make_cfg("rules_t1", "synthetic", loader="cdnow", column_map=None, status_map=None)
    assert cdnow.column_map is None


def test_s1_1_benchmark_cut_needs_a_cut(make_cfg):
    """A benchmark cut without its date range would keep the whole sheet as the benchmark.

    Basis: Section 4.1; D1.16; SD-10; SD-107.
    """
    hashed = [{"path": "public/rules_t1/raw/", "sha256": SHA}]
    with pytest.raises(ValidationError) as refusal:
        make_cfg("rules_t1", "benchmark_cut", split=False, r5=False, files=hashed)
    assert "benchmark_cut: is required for role benchmark_cut" in str(refusal.value)


def test_s1_1_benchmark_cut_refuses_split_and_r5(make_cfg):
    """A benchmark cut has no split and keeps R5 off, so its counts match the published studies.

    Basis: Section 4.1; D1.16; SD-10; SD-107.
    """
    hashed = [{"path": "public/rules_t1/raw/", "sha256": SHA}]
    cut_range = {"start": date(2010, 12, 1), "end": date(2011, 12, 9)}
    cases = [
        ({"r5": False}, "split: must be false for role benchmark_cut"),
        ({"split": False}, "r5: must be false for role benchmark_cut"),
    ]
    for overrides, message in cases:
        with pytest.raises(ValidationError) as refusal:
            make_cfg(
                "rules_t1", "benchmark_cut", benchmark_cut=cut_range, files=hashed, **overrides
            )
        assert message in str(refusal.value)


def test_s1_1_status_value_belongs_to_one_list(tmp_path):
    with pytest.raises(ValidationError, match="removed: Cancelled is also listed under completed"):
        config.StatusMap(completed=("Completed", "Cancelled "), removed=(" Cancelled",))
    # Matching trims whitespace but keeps letter case.
    kept = config.StatusMap(completed=("Completed",), removed=("completed",))
    assert kept.removed == ("completed",)

    base = tmp_path / "config"
    _write_yaml(
        base / "status_maps", "overlap_map", {"completed": ["Delivered"], "removed": ["Delivered"]}
    )
    with pytest.raises(ConfigError) as refusal:
        config.load_status_map("overlap_map", base)
    assert str(refusal.value) == (
        "Invalid configuration in config/status_maps/overlap_map.yaml:"
        " removed: Delivered is also listed under completed"
    )


def test_s1_1_config_errors_name_the_file_field_and_rule(tmp_path):
    base = tmp_path / "config"
    datasets = base / "datasets"
    _write_yaml(datasets, "synthetic_ok", _dataset_fields("synthetic_ok"))
    assert config.load_dataset_config("synthetic_ok", base).dataset_id == "synthetic_ok"

    (datasets / "broken_ds.yaml").write_text("dataset_id: [unclosed\n", encoding="utf-8")
    (datasets / "listed_ds.yaml").write_text("- a\n- b\n", encoding="utf-8")
    _write_yaml(datasets, "renamed_ds", _dataset_fields("other_ds"))
    _write_yaml(datasets, "bench_ds", _dataset_fields("bench_ds", role="benchmark"))
    _write_yaml(datasets, "typo_ds", {**_dataset_fields("typo_ds"), "sead": 3})

    expected = {
        "absent_ds": "config/datasets/absent_ds.yaml: (file): does not exist",
        "Bad-Name": "config/datasets/Bad-Name.yaml: name: must match ^[a-z][a-z0-9_]*$",
        "broken_ds": "config/datasets/broken_ds.yaml: (file): is not valid YAML",
        "listed_ds": "config/datasets/listed_ds.yaml: (file): must hold a mapping at the top level",
        "renamed_ds": "config/datasets/renamed_ds.yaml: dataset_id: must equal the file name"
        " renamed_ds",
        "bench_ds": "config/datasets/bench_ds.yaml: files.0.sha256: is required for role benchmark",
        "typo_ds": "config/datasets/typo_ds.yaml: sead: Extra inputs are not permitted",
    }
    for dataset_id, tail in expected.items():
        with pytest.raises(ConfigError) as refusal:
            config.load_dataset_config(dataset_id, base)
        assert refusal.value.exit_code == 2
        assert str(refusal.value) == f"Invalid configuration in {tail}"


# Paths (SD-24, SD-25, SD-36)


def test_s1_1_missing_data_folder_is_a_config_error(tmp_path, monkeypatch):
    absent = tmp_path / "absent-data"
    monkeypatch.setenv("CLV_DATA_DIR", str(absent))
    with pytest.raises(ConfigError) as refusal:
        paths.data_dir()
    assert refusal.value.exit_code == 2
    assert str(refusal.value) == logs.redact(
        "Invalid configuration in environment: CLV_DATA_DIR: folder does not exist:"
        f" {absent.resolve()}"
    )
    absent.mkdir()
    assert paths.data_dir() == absent.resolve()

    # The secrets folder need not exist, and asking for it does not create it.
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "absent-secrets"))
    assert paths.secrets_dir() == (tmp_path / "absent-secrets").resolve()
    assert not (tmp_path / "absent-secrets").exists()


def test_s1_1_repo_root_needs_a_pyproject_of_clvpipe(tmp_path, monkeypatch):
    site = tmp_path / "site"
    (tmp_path / "pyproject.toml").write_text('[project]\nname = "other"\n', encoding="utf-8")
    monkeypatch.setattr(paths, "__file__", str(site / "clvpipe" / "core" / "paths.py"))
    paths._find_repo_root.cache_clear()
    try:
        with pytest.raises(ConfigError) as refusal:
            paths.repo_root()
        assert str(refusal.value) == logs.redact(
            f"Invalid configuration in {(site / 'clvpipe').resolve().as_posix()}: repo_root:"
            " no pyproject.toml of clvpipe above the package; install with pip install -e ."
        )
        site.mkdir()
        (site / "pyproject.toml").write_text('[project]\nname = "clvpipe"\n', encoding="utf-8")
        paths._find_repo_root.cache_clear()
        assert paths.repo_root() == site.resolve()
    finally:
        paths._find_repo_root.cache_clear()


def test_s1_1_folder_expands_to_its_export_files_in_name_order(synthetic_cfg, data_dirs):
    raw = data_dirs.data / "public" / "synthetic_t1" / "raw"
    (raw / "nested").mkdir(parents=True)
    names = ("b.xlsx", "A.CSV", "c.Zip", "~$b.xlsx", ".hidden.csv", "notes.txt", "nested/d.csv")
    for name in names:
        (raw / name).write_bytes(b"")
    found = paths.raw_paths(synthetic_cfg)
    assert [path.name for path in found] == ["A.CSV", "b.xlsx", "c.Zip"]
    assert {path.parent for path in found} == {raw.resolve()}


def test_s1_1_artifacts_dir_is_in_the_dataset_folder(
    synthetic_cfg, local_cfg, data_dirs, fake_repo, monkeypatch
):
    """Saved models go to `artifacts` in the dataset folder, never inside the repository.

    Basis: 3.2.12; D1.15; SD-103.
    """
    public = data_dirs.data / "public" / "synthetic_t1" / "artifacts"
    local = data_dirs.data / "local" / "local_t1" / "artifacts"
    assert paths.artifacts_dir(synthetic_cfg) == public.resolve()
    assert paths.artifacts_dir(local_cfg) == local.resolve()
    assert not public.exists()

    inside = fake_repo / "data"
    inside.mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(inside))
    with pytest.raises(PathRefused):
        paths.artifacts_dir(synthetic_cfg)


# Canonical JSON


def test_s1_1_canonical_json_gives_the_same_bytes_for_the_same_content():
    first = hashing.canonical_json({"b": 1.5, "a": [True, None, "é", 3]})
    second = hashing.canonical_json({"a": [True, None, "é", 3], "b": 1.5})
    assert first == second == '{"a":[true,null,"é",3],"b":"0x1.8000000000000p+0"}'.encode()
    assert hashing.canonical_json([0.1]) == b'["0x1.999999999999ap-4"]'
    assert hashing.config_sha256({"x": 1, "y": 2}) == hashing.config_sha256({"y": 2, "x": 1})
    for unencodable in ({1: "x"}, {"when": date(2024, 1, 1)}, {"x": object()}):
        with pytest.raises(TypeError):
            hashing.canonical_json(unencodable)


# Keys (SD-28, SD-29, SD-43)


def test_s1_1_ensure_key_creates_a_key_before_customers_are_keyed(synthetic_cfg):
    db.open_main(synthetic_cfg, create=True).close()
    first = keys.ensure_key(synthetic_cfg)
    assert len(first) == 32
    assert keys.ensure_key(synthetic_cfg) == first


def test_s1_1_ensure_key_refuses_a_lost_key_once_customers_are_keyed(synthetic_cfg, fake_git):
    with _run(synthetic_cfg) as run, db.transaction(run.conn):
        run.conn.execute(
            "INSERT INTO order_header (order_id, customer_key, order_ts, order_date, n_lines,"
            " value_minor, is_discounted, run_id)"
            " VALUES ('O1', ?, '2024-03-01T10:00:00', '2024-03-01', 1, 100, 0, ?)",
            ("a" * 64, run.run_id),
        )
    with pytest.raises(KeyFileError) as refusal:
        keys.ensure_key(synthetic_cfg)
    assert str(refusal.value) == (
        "Key file problem for synthetic_t1: the key is missing but the main file already holds"
        " customer keys; restore the key from backup"
    )
    assert not paths.key_path(synthetic_cfg).exists()


def _assert_lost_key_refused(cfg) -> None:
    with pytest.raises(KeyFileError) as refusal:
        keys.ensure_key(cfg)
    assert "the key is missing but the main file already holds customer keys" in str(refusal.value)
    assert not paths.key_path(cfg).exists()


def test_s1_1_missing_key_refused_when_only_orders_hold_keys(synthetic_cfg, fake_git):
    """The gate dataset writes occasions only, so `order_header` stays empty (SD-102).

    Basis: 3.2.12 (keyed hash); 3.3.3; D1.9; SD-28; SD-108.
    """
    with _run(synthetic_cfg) as run, db.transaction(run.conn):
        run.conn.execute(
            "INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor,"
            " n_orders, n_orders_discounted, run_id) VALUES (1, ?, '2024-03-01', 100, 1, 0, ?)",
            ("b" * 64, run.run_id),
        )
    _assert_lost_key_refused(synthetic_cfg)


def test_s1_1_missing_key_refused_when_only_customer_rows_hold_keys(synthetic_cfg, fake_git):
    """A file whose order tables were emptied still keys its customers in `customer_full`.

    Basis: 3.2.12 (keyed hash); 3.3.3; D1.9; SD-28; SD-108.
    """
    with _run(synthetic_cfg) as run, db.transaction(run.conn):
        run.conn.execute(
            "INSERT INTO customer_full (customer_key, x, t_x, t_cal, m_x_amt, v1_amt,"
            " recency_conv, frequency_conv, monetary_conv, run_id)"
            " VALUES (?, 1, 1.0, 2.0, 1.0, 1.0, 1.0, 2, 1.0, ?)",
            ("c" * 64, run.run_id),
        )
    _assert_lost_key_refused(synthetic_cfg)


@posix_only
def test_s1_1_create_key_refuses_and_removes_a_key_whose_mode_is_not_kept(
    synthetic_cfg, monkeypatch
):
    real_chmod = os.chmod
    # A drive mounted without metadata keeps a wider mode whatever chmod asks for.
    monkeypatch.setattr(keys.os, "chmod", lambda path, mode: real_chmod(path, 0o644))
    with pytest.raises(KeyFileError) as refusal:
        keys.create_key(synthetic_cfg)
    assert str(refusal.value) == (
        "Key file problem for synthetic_t1: this file system keeps permissions 644, not"
        " owner-only (600); see CONTRIBUTING Section 2"
    )
    assert not paths.key_path(synthetic_cfg).exists()


@posix_only
def test_s1_1_key_path_keeps_the_key_name_as_written(synthetic_cfg, data_dirs, tmp_path):
    folder = data_dirs.data.resolve() / "public" / "synthetic_t1"
    folder.mkdir(parents=True)
    link = folder / "synthetic_t1.key"
    link.symlink_to(tmp_path / "elsewhere.key")
    assert paths.key_path(synthetic_cfg) == link
    assert paths.key_path(synthetic_cfg).is_symlink()


@posix_only
def test_s1_1_key_link_into_the_repository_is_refused(synthetic_cfg, data_dirs, fake_repo):
    folder = data_dirs.data / "public" / "synthetic_t1"
    folder.mkdir(parents=True)
    (folder / "synthetic_t1.key").symlink_to(fake_repo / "planted.key")
    with pytest.raises(PathRefused):
        paths.key_path(synthetic_cfg)
    with pytest.raises(KeyFileError, match="the key path is inside the repository"):
        keys.load_key(synthetic_cfg)


# Main file (SD-30, SD-42, SD-44)


def test_s1_1_open_main_without_create_needs_an_existing_file(synthetic_cfg):
    for options in ({}, {"readonly": True}, {"readonly": True, "create": True}):
        with pytest.raises(MainFileMissing) as refusal:
            db.open_main(synthetic_cfg, **options)
        assert refusal.value.exit_code == 2
        assert str(refusal.value) == "No main file for synthetic_t1. Run stage1 run first."
    assert not paths.main_path(synthetic_cfg).parent.exists()


def test_s1_1_failed_create_removes_the_half_built_file(synthetic_cfg, monkeypatch):
    def fail(*args: object) -> None:
        raise RuntimeError("register failed")

    monkeypatch.setattr(db, "register_dataset", fail)
    with pytest.raises(RuntimeError, match="register failed"):
        db.open_main(synthetic_cfg, create=True)
    main = paths.main_path(synthetic_cfg)
    assert not main.exists()
    assert not Path(f"{main}-journal").exists()


def test_s1_1_failing_stage_script_leaves_no_table(synthetic_cfg, monkeypatch):
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        before = _tables(conn)
        _with_stage2_script(
            monkeypatch,
            "CREATE TABLE s2_a (x INTEGER) STRICT;\nCREATE TABLE s2_a (x INTEGER) STRICT;\n",
        )
        with pytest.raises(sqlite3.OperationalError, match="already exists"):
            db.migrate(conn, [2])
        assert _tables(conn) == before
        assert not conn.in_transaction
        assert conn.execute("SELECT stage FROM schema_version").fetchall() == [(1,)]
    finally:
        conn.close()


def test_s1_1_migrate_refuses_transaction_statements_before_running(synthetic_cfg, monkeypatch):
    statements = (
        ("COMMIT", "COMMIT"),
        ("commit transaction", "COMMIT"),
        ("END", "END"),
        ("BEGIN", "BEGIN"),
        ("ROLLBACK", "ROLLBACK"),
        ("SAVEPOINT s2", "SAVEPOINT"),
        ("RELEASE s2", "RELEASE"),
        ("-- a comment first\n  /* and another */ Commit", "COMMIT"),
    )
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        before = _tables(conn)
        for statement, word in statements:
            _with_stage2_script(
                monkeypatch,
                "CREATE TABLE s2_a (x INTEGER) STRICT;\n"
                f"{statement};\n"
                "CREATE TABLE s2_b (y INTEGER) STRICT;\n",
            )
            with pytest.raises(SchemaDriftError) as refusal:
                db.migrate(conn, [2])
            assert str(refusal.value) == (
                f"Schema mismatch: the stage 2 script holds a transaction statement ({word});"
                " migrate runs each script in one transaction"
            )
            assert _tables(conn) == before
            assert not conn.in_transaction
    finally:
        conn.close()


def test_s1_1_migrate_accepts_trigger_bodies_and_comments(synthetic_cfg, monkeypatch):
    # The Stage 1 script, with its two triggers, has already passed inside open_main.
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        _with_stage2_script(
            monkeypatch,
            "-- COMMIT and ROLLBACK belong to migrate; this script holds neither.\n"
            "CREATE TABLE s2_t (x INTEGER) STRICT;\n"
            "CREATE TRIGGER s2_t_fixed BEFORE UPDATE ON s2_t\n"
            "BEGIN\n"
            "    SELECT RAISE(ABORT, 'fixed; never changed');\n"
            "END;\n",
        )
        db.migrate(conn, [2])
        assert "s2_t" in _tables(conn)
        stages = conn.execute("SELECT stage FROM schema_version ORDER BY stage").fetchall()
        assert stages == [(1,), (2,)]
    finally:
        conn.close()


def test_s1_1_has_freeze_needs_a_freeze_row(synthetic_cfg):
    conn = db.open_main(synthetic_cfg, create=True)
    try:
        assert db.has_freeze(conn) is False
        conn.execute("CREATE TABLE freeze (frozen_at TEXT NOT NULL) STRICT")
        assert db.has_freeze(conn) is False
        conn.execute("INSERT INTO freeze VALUES ('2026-11-30T00:00:00Z')")
        assert db.has_freeze(conn) is True
    finally:
        conn.close()


def test_s1_1_readonly_connection_refuses_a_wal_file(data_dirs, tmp_path):
    wal_file = tmp_path / "wal.sqlite"
    raw = sqlite3.connect(wal_file)
    raw.execute("PRAGMA journal_mode = WAL")
    raw.execute("CREATE TABLE t (x INTEGER)")
    raw.commit()
    raw.close()
    # A read-only connection cannot switch the file to DELETE mode, so it must not open.
    with pytest.raises((SchemaDriftError, sqlite3.OperationalError)):
        db.connect(wal_file, readonly=True)
    check = sqlite3.connect(wal_file)
    try:
        assert check.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    finally:
        check.close()


def test_s1_1_ledger_times_come_from_db_utc_now(synthetic_cfg, fake_git, monkeypatch):
    assert UTC_STAMP.fullmatch(db.utc_now())
    stamp = "2026-11-24T08:00:00Z"
    monkeypatch.setattr(db, "utc_now", lambda: stamp)
    with _run(synthetic_cfg):
        pass
    conn = db.connect(paths.main_path(synthetic_cfg), readonly=True)
    try:
        assert conn.execute("SELECT started_at, finished_at FROM run").fetchone() == (stamp, stamp)
        assert conn.execute("SELECT created_at FROM dataset").fetchone() == (stamp,)
        assert conn.execute("SELECT applied_at FROM schema_version").fetchone() == (stamp,)
    finally:
        conn.close()


def _run_rows(cfg) -> list[tuple]:
    conn = db.connect(paths.main_path(cfg), readonly=True)
    try:
        return conn.execute("SELECT status, error_class FROM run").fetchall()
    finally:
        conn.close()


def test_s1_1_a_run_marked_succeeded_with_its_rows_keeps_that_status(
    synthetic_cfg, fake_git, monkeypatch
):
    """`run_context` makes no final update after a success committed with the last rows."""
    later_marks = []

    with _run(synthetic_cfg) as run:
        monkeypatch.setattr(registry, "_mark", lambda *args: later_marks.append(args[2:]))
        with db.transaction(run.conn):
            registry.mark_succeeded(run.conn, run.run_id)
    assert later_marks == []
    assert _run_rows(synthetic_cfg) == [("succeeded", None)]


def test_s1_1_a_step_that_raises_after_its_committed_success_stays_succeeded(
    synthetic_cfg, fake_git
):
    with pytest.raises(RuntimeError), _run(synthetic_cfg) as run:
        registry.mark_succeeded(run.conn, run.run_id)
        raise RuntimeError("after the last rows")
    assert _run_rows(synthetic_cfg) == [("succeeded", None)]


def test_s1_1_an_uncommitted_success_rolls_back_with_its_rows(synthetic_cfg, fake_git):
    with pytest.raises(RuntimeError), _run(synthetic_cfg) as run, db.transaction(run.conn):
        registry.mark_succeeded(run.conn, run.run_id)
        raise RuntimeError("inside the last transaction")
    assert _run_rows(synthetic_cfg) == [("failed", "RuntimeError")]


def test_s1_1_only_a_running_run_can_be_marked_succeeded(synthetic_cfg, fake_git):
    with _run(synthetic_cfg) as run:
        registry.mark_succeeded(run.conn, run.run_id)
        with pytest.raises(IntegrityFailure, match="only a running run"):
            registry.mark_succeeded(run.conn, run.run_id)


# db.connect and the custodian guard (SD-14, SD-41)


def test_s1_1_connect_refuses_unguarded_local_and_secrets_paths(local_cfg, data_dirs, tmp_path):
    targets = [
        data_dirs.data / "local" / "local_t1" / "local_t1.sqlite",
        data_dirs.data / "local" / "local_t1" / "local_t1_holdout.sqlite.partial",
        data_dirs.data / "local" / "stray.sqlite",
        data_dirs.secrets / "local_t1.sqlite",
    ]
    for target in targets:
        target.parent.mkdir(parents=True, exist_ok=True)
        for readonly in (False, True):
            with pytest.raises(CustodianRefused) as refusal:
                db.connect(target, readonly=readonly)
            assert str(refusal.value) == _refused(CONNECT_REFUSED)
        assert not target.exists()

    # A symbolic link from elsewhere into a local folder is refused the same way.
    link = tmp_path / "shortcut.sqlite"
    try:
        link.symlink_to(targets[0])
    except OSError:
        return
    with pytest.raises(CustodianRefused):
        db.connect(link, readonly=False)
    assert not targets[0].exists()


@posix_only
def test_s1_1_connect_refuses_a_local_folder_reached_through_a_link(local_cfg, data_dirs, tmp_path):
    real_local = tmp_path / "encrypted-volume" / "local"
    (real_local / "local_t1").mkdir(parents=True)
    (data_dirs.data / "local").symlink_to(real_local, target_is_directory=True)
    target = real_local / "local_t1" / "local_t1.sqlite"
    with pytest.raises(CustodianRefused):
        db.connect(target, readonly=False)
    assert not target.exists()


def test_s1_1_local_dataset_opens_after_the_guard_passes(local_cfg, data_dirs):
    # This is what ensure_custodian records once all four conditions hold (T1.04).
    guard._confirmed.add("local_t1")
    db.open_main(local_cfg, create=True).close()
    reader = db.connect(paths.main_path(local_cfg), readonly=True)
    try:
        assert reader.execute("SELECT dataset_id, role FROM dataset").fetchone() == (
            "local_t1",
            "local",
        )
    finally:
        reader.close()

    # A confirmation covers its own dataset only.
    other = data_dirs.data / "local" / "local_t2" / "local_t2.sqlite"
    other.parent.mkdir(parents=True)
    with pytest.raises(CustodianRefused):
        db.connect(other, readonly=False)
    assert not other.exists()


def test_s1_1_connect_needs_no_data_folder_for_other_paths(tmp_path, monkeypatch):
    monkeypatch.setenv("CLV_DATA_DIR", str(tmp_path / "absent-data"))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "absent-secrets"))
    db.connect(tmp_path / "scratch.sqlite", readonly=False).close()
    assert (tmp_path / "scratch.sqlite").exists()


# Sealed file (SD-1, SD-34, D1.15)


def test_s1_1_failed_sealed_write_keeps_the_earlier_sealed_file(synthetic_cfg):
    main = db.open_main(synthetic_cfg, create=True)
    try:
        with sealed.open_sealed_writer(synthetic_cfg, main) as first:
            pass
        final = paths.sealed_path(synthetic_cfg)
        partial = final.with_name(final.name + ".partial")
        with (
            pytest.raises(RuntimeError, match="split failed"),
            sealed.open_sealed_writer(synthetic_cfg, main) as second,
        ):
            second.conn.execute("CREATE TABLE extra (x INTEGER) STRICT")
            raise RuntimeError("split failed")
        assert hashing.sha256_file(final) == first.sha256
        assert not partial.exists()
        assert not Path(f"{partial}-journal").exists()
    finally:
        main.close()


def test_s1_1_sealed_writer_refuses_a_frozen_or_foreign_main_file(synthetic_cfg, make_cfg):
    main = db.open_main(synthetic_cfg, create=True)
    try:
        other = make_cfg("other_t1", "synthetic")
        with pytest.raises(SealedWriteRefused) as refusal, sealed.open_sealed_writer(other, main):
            pass
        assert str(refusal.value) == (
            "Sealed file refused for other_t1: the main connection belongs to another dataset"
        )
        _freeze(main)
        with (
            pytest.raises(StageFrozenError) as frozen,
            sealed.open_sealed_writer(synthetic_cfg, main),
        ):
            pass
        assert str(frozen.value) == (
            "Stage 1 data for synthetic_t1 is frozen by a Stage 2 freeze row."
            " A rerun needs a group decision (N5)."
        )
        assert not paths.sealed_path(synthetic_cfg).exists()
    finally:
        main.close()


def test_s1_1_sealed_reader_checks_freeze_hash_file_and_dataset(synthetic_cfg, make_cfg, fake_git):
    def reason() -> str:
        with pytest.raises(SealedReadRefused) as refusal:
            sealed.open_sealed_reader(synthetic_cfg, run.conn)
        return str(refusal.value).removeprefix("Sealed file refused for synthetic_t1: ")

    with _run(synthetic_cfg, step="split") as run:
        with sealed.open_sealed_writer(synthetic_cfg, run.conn) as write:
            pass
        assert reason() == "the main file holds no freeze row"
        _freeze(run.conn)
        assert reason() == "the main file records no sealed hash on the reporting split"
        run.conn.execute(
            "INSERT INTO split (split_id, tier, calib_start, calib_end, holdout_start,"
            " holdout_end, calib_months, holdout_months, sealed_sha256, run_id)"
            " VALUES ('reporting', 'long', '2023-01-01', '2024-12-31', '2025-01-01',"
            " '2025-12-31', 24, 12, ?, ?)",
            (write.sha256, run.run_id),
        )
        with pytest.raises(SealedReadRefused, match="belongs to another dataset"):
            sealed.open_sealed_reader(make_cfg("other_t1", "synthetic"), run.conn)

        final = paths.sealed_path(synthetic_cfg)
        moved = final.with_name("moved.sqlite")
        final.rename(moved)
        assert reason() == "the sealed file is missing"
        moved.rename(final)

        reader = sealed.open_sealed_reader(synthetic_cfg, run.conn)
        try:
            row = reader.execute("SELECT dataset_id, file_kind FROM dataset").fetchone()
            assert row == ("synthetic_t1", "sealed")
            with pytest.raises(sqlite3.OperationalError, match="readonly"):
                reader.execute("CREATE TABLE extra (x INTEGER)")
        finally:
            reader.close()

        final.write_bytes(final.read_bytes() + b"\x00")
        assert reason() == "the sealed file does not match the hash recorded in the main file"


# Run ledger (SD-31)


def test_s1_1_git_state_refuses_a_folder_that_is_not_a_checkout(fake_repo, tmp_path):
    with pytest.raises(DirtyTreeError) as refusal:
        registry.git_state()
    assert refusal.value.exit_code == 2
    assert str(refusal.value) == (
        "The repository is not a Git checkout, so the commit cannot be recorded."
    )

    # A copy of the repository inside another checkout cannot name its own commit either.
    git = shutil.which("git")
    if git is None:
        return
    subprocess.run([git, "init", "-q", str(tmp_path)], check=True, capture_output=True)  # noqa: S603
    with pytest.raises(DirtyTreeError, match="not a Git checkout"):
        registry.git_state()


def test_s1_1_record_artifact_stores_a_relative_path_size_and_hash(
    synthetic_cfg, fake_git, tmp_path
):
    base = tmp_path / "outputs"
    report = base / "reports" / "stage1_run.json"
    report.parent.mkdir(parents=True)
    report.write_bytes(b'{"rows": 3}\n')
    with _run(synthetic_cfg, step="report") as run:
        registry.record_artifact(run.conn, run.run_id, report, "report_json", base)
        row = run.conn.execute(
            "SELECT run_id, kind, rel_path, size_bytes, sha256 FROM artifact"
        ).fetchone()
    assert row == (
        run.run_id,
        "report_json",
        "reports/stage1_run.json",
        len(b'{"rows": 3}\n'),
        hashing.sha256_file(report),
    )


@pytest.mark.parametrize("name", ["pareto_nbd.nc", "churn.joblib"])
def test_s1_1_record_artifact_stores_a_model_file(synthetic_cfg, fake_git, tmp_path, name):
    """A fitted model is recorded with its path, size and SHA-256.

    Basis: 3.2.12; Table 3.12 (Tables of the Project Database); SD-103.
    """
    base = tmp_path / "outputs"
    model = base / "artifacts" / name
    model.parent.mkdir(parents=True)
    model.write_bytes(b"a fitted model")
    with _run(synthetic_cfg, step="fit") as run:
        registry.record_artifact(run.conn, run.run_id, model, "model_file", base)
        row = run.conn.execute(
            "SELECT run_id, kind, rel_path, size_bytes, sha256 FROM artifact"
        ).fetchone()
    assert row == (
        run.run_id,
        "model_file",
        f"artifacts/{name}",
        len(b"a fitted model"),
        hashing.sha256_file(model),
    )


# Logging (SD-33)


def test_s1_1_redaction_reaches_records_of_child_loggers(restored_logging):
    stream = io.StringIO()
    restored_logging.addHandler(logging.StreamHandler(stream))
    logs.setup()
    logs.setup()
    pipeline = [h for h in restored_logging.handlers if isinstance(h, logs._PipelineHandler)]
    assert len(pipeline) == 1
    logging.getLogger("clvpipe.stage1.intake").warning(
        "key %s, mail %s, phones %s and %s",
        "ab" * 32,
        "seller.one@example.com",
        "0917 123 4567",
        "+639171234567",
    )
    assert stream.getvalue() == "key [hex64], mail [email], phones [phone] and [phone]\n"


# Command line (SD-14, SD-35)


def _registry(error: BaseException, *, needs_dataset: bool = True) -> dict:
    def run(args: object) -> int:
        raise error

    return {
        ("stage1", "probe"): cli.CommandSpec(
            help="raises for the test", run=run, needs_dataset=needs_dataset
        )
    }


def test_s1_1_help_lists_every_stage1_step(capsys, restored_logging):
    assert cli.main(["--help"], COMMANDS) == 0
    shown = capsys.readouterr().out
    assert "steps:" in shown
    for stage, step in COMMANDS:
        assert f"{stage} {step}" in shown


def test_s1_1_allow_dirty_help_names_only_the_steps_that_take_it(capsys, restored_logging):
    """The help on every step names the steps that pass the flag on, and no other step.

    `stage2 deploy` is named before S2.6 registers it, so a later change of the text does not
    end the gate pass. Once it is registered, it has to pass the flag on as well.

    Basis: SD-122.
    """
    named = {("stage1", "run"), ("stage2", "fit"), ("stage2", "validate"), ("stage2", "deploy")}
    registry_of_all = {**COMMANDS, **STAGE2_COMMANDS}
    for stage, step in registry_of_all:
        assert cli.main([stage, step, "--help"], registry_of_all) == 0
        shown = " ".join(capsys.readouterr().out.split())
        assert (
            "--allow-dirty record a dirty tree in the run row; taken only by stage1 run and by"
            " stage2 fit, validate and deploy (S2.6)"
        ) in shown, f"{stage} {step}"

    takes_it = {
        key
        for key, spec in registry_of_all.items()
        if "args.allow_dirty" in inspect.getsource(spec.run)
    }
    assert takes_it == named & set(registry_of_all)


def test_s1_1_unknown_step_exits_2(capsys, restored_logging):
    """Replaces the placeholder test once S1.9b makes every Stage 1 step real (decision 1).

    Basis: Section 4.6; SD-35.
    """
    assert cli.main(["stage1", "no_such_step", "--dataset", "synthetic_t1"], COMMANDS) == 2
    assert "invalid choice" in capsys.readouterr().err
    assert cli.main(["stage1", "run"], COMMANDS) == 2


def test_s1_1_named_refusal_prints_its_message_and_exits_with_its_code(capsys, restored_logging):
    cases = (
        (ConfigError("config/datasets/x.yaml", "seed", "must be 0 or more"), 2),
        (MainFileMissing("synthetic_t1"), 2),
        (KeyFileError("synthetic_t1", "the key file is missing"), 3),
        (CustodianRefused("CLV_CUSTODIAN is not set to 1"), 3),
        (IntegrityFailure("dataset_identity", "file holds no dataset row"), 4),
        (SchemaDriftError("journal mode is wal, expected delete"), 4),
    )
    for error, code in cases:
        argv = ["stage1", "probe", "--dataset", "synthetic_t1"]
        assert cli.main(argv, _registry(error)) == code
        assert capsys.readouterr().err == error.message + "\n"


def test_s1_1_unexpected_error_hides_its_message_unless_dataset_is_public(
    tmp_path, capsys, restored_logging
):
    base = tmp_path / "config"
    _write_yaml(base / "datasets", "local_cli", _dataset_fields("local_cli", role="local"))
    _write_yaml(base / "datasets", "synthetic_cli", _dataset_fields("synthetic_cli"))
    error = ValueError("cell value 0917 123 4567")
    hidden = re.compile(r"Unexpected error: ValueError in \S+, line \d+\.\n")
    cases = (
        (["stage1", "probe", "--dataset", "local_cli", "--config-dir", str(base)], True),
        (["stage1", "probe", "--dataset", "unknown_cli", "--config-dir", str(base)], True),
        (["stage1", "probe"], False),
    )
    for argv, needs_dataset in cases:
        assert cli.main(argv, _registry(error, needs_dataset=needs_dataset)) == 5
        shown = capsys.readouterr().err
        assert hidden.fullmatch(shown), shown
        assert "0917" not in shown

    argv = ["stage1", "probe", "--dataset", "synthetic_cli", "--config-dir", str(base)]
    assert cli.main(argv, _registry(error)) == 5
    shown = capsys.readouterr().err
    assert "Traceback" in shown
    assert "cell value" in shown


def test_s1_1_negative_seed_is_refused_by_the_parser(capsys, restored_logging):
    argv = ["stage1", "run", "--dataset", "synthetic_t1", "--seed=-1"]
    assert cli.main(argv, COMMANDS) == 2
    shown = capsys.readouterr()
    assert "the seed must be 0 or more" in shown.err
    assert "not yet implemented" not in shown.out


# Configuration and schema agree


def _check_list(column: str) -> set[str]:
    text = SCHEMA.read_text(encoding="utf-8")
    match = re.search(rf"CHECK \({column} IN \(([^)]*)\)\)", text)
    assert match, f"stage1.sql has no CHECK list for {column}"
    return set(re.findall(r"'([^']*)'", match.group(1)))


def test_s1_1_role_and_loader_lists_match_the_schema_checks():
    assert set(typing.get_args(config.Role)) == _check_list("role")
    assert set(typing.get_args(config.Loader)) == _check_list("loader")
