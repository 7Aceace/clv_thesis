"""S1.9b rules beyond the catalogue tests: run order, recorded files, rebuilds and commands.

Most tests run Stage 1 on a CDNOW-format sample of nine made-up rows (`helpers.runs`), which
takes about a second. No test sets CLV_CUSTODIAN or reads a real export.

Basis: 3.2.1; 3.2.11; 3.2.12 (Tables 3.12 and 3.13); 3.3.5; D1.16; SD-8; SD-28; SD-37; SD-71;
SD-88; SD-89; SD-107; SD-108; SD-110; SD-112; S1.9b plan decisions 3, 4, 7 and 8.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from datetime import date

import pytest
import yaml
from helpers.frames import freeze
from helpers.runs import GATE_ID, gate_config, gate_sample, gate_yaml, synthetic_export

from clvpipe.core import cli, db, guard, hashing, keys, paths
from clvpipe.core.errors import (
    DirtyTreeError,
    IntegrityFailure,
    KeyFileError,
    PathRefused,
    StageFrozenError,
)
from clvpipe.stage1 import integrity, pipeline, splits
from clvpipe.stage1.commands import COMMANDS

posix_only = pytest.mark.skipif(
    os.name != "posix", reason="symbolic links and mode bits are checked on POSIX systems only"
)


@pytest.fixture
def gate_cfg(data_dirs, make_cfg, fake_git):
    gate_sample(data_dirs.data)
    return gate_config(make_cfg)


def _rows(cfg, sql: str, *params: object) -> list[tuple]:
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        return conn.execute(sql, params).fetchall()


def _old_schema_file(cfg, *, customer_rows: bool) -> None:
    """Leave a main file whose recorded schema hash is not the current one, with data."""
    conn = db.open_main(cfg, create=True)
    with db.transaction(conn):
        conn.execute(
            "INSERT INTO run (run_id, dataset_id, stage, step, increment, status, git_commit,"
            " git_dirty, allow_dirty, config_sha256, seed, lib_versions, started_at,"
            " finished_at) VALUES (?, ?, 1, 'run', 'S1.7', 'succeeded', ?, 0, 0, ?, 0, '{}',"
            " '2026-12-01T00:00:00Z', '2026-12-01T00:01:00Z')",
            ("a" * 32, cfg.dataset_id, "c" * 40, "f" * 64),
        )
        if customer_rows:
            conn.execute(
                "INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor,"
                " n_orders, n_orders_discounted, run_id) VALUES (1, ?, '1997-01-01', 100, 1, 0, ?)",
                ("b" * 64, "a" * 32),
            )
        conn.execute("UPDATE schema_version SET sha256 = ? WHERE stage = 1", ("0" * 64,))
    conn.close()


# Run order (SD-71, D1.16)


def test_s1_9b_report_reads_the_status_map_of_the_run_config(
    data_dirs, make_cfg, fake_git, tmp_path, monkeypatch
):
    """The report checks status labels against the map the run loaded (`--config-dir`)."""
    custom = tmp_path / "custom_config"
    shutil.copytree(paths.repo_root() / "config", custom)
    source = synthetic_export(data_dirs.data) / "shopee_like_a.xlsx"
    rel = source.relative_to(data_dirs.data).as_posix()
    cfg = make_cfg(
        "config_dir_t9",
        "benchmark_cut",
        coverage_basis="observed",
        files=[{"path": rel, "sha256": hashing.sha256_file(source)}],
        split=False,
        r5=False,
        benchmark_cut={"start": date(2021, 6, 15), "end": date(2023, 6, 30)},
    )
    seen = []
    original = pipeline.report.write_report

    def spy(*args, **kwargs):
        seen.append(kwargs.get("config_dir"))
        return original(*args, **kwargs)

    monkeypatch.setattr(pipeline.report, "write_report", spy)

    outcome = pipeline.run(cfg, seed=0, config_dir=custom)

    assert outcome.status == "succeeded"
    assert seen == [custom]


def test_s1_9b_benchmark_cut_skips_r5_and_makes_no_sealed_file(data_dirs, make_cfg, fake_git):
    source = synthetic_export(data_dirs.data) / "shopee_like_a.xlsx"
    rel = source.relative_to(data_dirs.data).as_posix()
    cfg = make_cfg(
        "bench_t9",
        "benchmark_cut",
        coverage_basis="observed",
        files=[{"path": rel, "sha256": hashing.sha256_file(source)}],
        split=False,
        r5=False,
        benchmark_cut={"start": date(2021, 6, 15), "end": date(2023, 6, 30)},
    )

    outcome = pipeline.run(cfg, seed=0)

    ledger = _rows(cfg, "SELECT rule FROM cleaning_ledger ORDER BY seq")
    assert [row[0] for row in ledger] == [
        "R1_unattributed",
        "R2_status",
        "R3_duplicate",
        "R4_non_positive",
    ]
    assert _rows(cfg, "SELECT COUNT(*) FROM split") == [(0,)]
    assert _rows(cfg, "SELECT tier FROM dataset") == [("none",)]
    assert not paths.sealed_path(cfg).exists()
    assert outcome.status == "succeeded"


def test_s1_9b_gate_run_has_no_ledger(gate_cfg):
    pipeline.run(gate_cfg, seed=0)

    assert _rows(gate_cfg, "SELECT COUNT(*) FROM cleaning_ledger") == [(0,)]
    assert _rows(gate_cfg, "SELECT split_id, tier FROM split") == [("gate", "gate")]
    assert _rows(gate_cfg, "SELECT COUNT(DISTINCT customer_key) FROM orders") == [(6,)]
    assert _rows(gate_cfg, "SELECT COUNT(*) FROM order_header") == [(0,)]
    assert paths.sealed_path(gate_cfg).is_file()


# Recorded files (decision 4)


def test_s1_9b_sealed_and_source_files_are_recorded(gate_cfg, data_dirs):
    outcome = pipeline.run(gate_cfg, seed=0)

    rows = _rows(
        gate_cfg,
        "SELECT kind, rel_path, sha256 FROM artifact WHERE run_id = ? ORDER BY kind",
        outcome.run_id,
    )
    recorded = {kind: (rel, sha) for kind, rel, sha in rows}
    sealed = paths.sealed_path(gate_cfg)
    source = data_dirs.data / gate_cfg.files[0].path
    assert recorded["sealed_file"] == (
        sealed.relative_to(data_dirs.data).as_posix(),
        hashing.sha256_file(sealed),
    )
    assert recorded["source_file"] == (gate_cfg.files[0].path, hashing.sha256_file(source))
    stored = _rows(gate_cfg, "SELECT sealed_sha256 FROM split WHERE split_id = 'gate'")
    assert stored == [(hashing.sha256_file(sealed),)]


@posix_only
def test_s1_9b_linked_raw_file_is_refused(data_dirs, make_cfg, fake_git, tmp_path):
    outside = gate_sample(tmp_path / "elsewhere")
    link = data_dirs.data / "public" / GATE_ID / "raw" / "sample.txt"
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(outside)
    cfg = gate_config(make_cfg)

    with pytest.raises(PathRefused, match="sample.txt"):
        pipeline.run(cfg, seed=0)
    assert not paths.main_path(cfg).exists()


@posix_only
def test_s1_9b_linked_local_file_is_refused_without_its_name(
    data_dirs, make_cfg, fake_git, tmp_path
):
    """A local file name is the custodian's and can hold a person's name or address.

    The refusal names the config entry, which the repository already holds, never the file.
    """
    cfg = make_cfg("local_t9", "local")
    folder = data_dirs.data / "local" / "local_t9" / "raw"
    folder.mkdir(parents=True)
    outside = tmp_path / "elsewhere.xlsx"
    outside.write_bytes(b"made-up bytes")
    (folder / "Jane Doe - 123 Main Street.xlsx").symlink_to(outside)
    guard._confirmed.add(cfg.dataset_id)  # a passed guard, as the custodian's terminal gives

    with pytest.raises(PathRefused) as refused:
        integrity.preflight(cfg, allow_dirty=False)
    assert "Jane Doe" not in refused.value.message
    assert "Main Street" not in refused.value.message
    assert refused.value.message.endswith(": a file in local/local_t9/raw/")


@posix_only
def test_s1_9b_linked_local_exact_file_is_refused_without_its_name(
    data_dirs, make_cfg, fake_git, tmp_path
):
    """A config entry that names one local file is refused without that name as well.

    The refusal names the folder of the entry only, so a name or address in the file name
    never reaches the message.
    """
    name = "Jane Doe - 123 Main Street.xlsx"
    entry = {
        "path": f"local/local_t9/raw/{name}",
        "declared_start": date(2024, 1, 1),
        "declared_end": date(2025, 12, 31),
    }
    cfg = make_cfg("local_t9", "local", files=[entry])
    folder = data_dirs.data / "local" / "local_t9" / "raw"
    folder.mkdir(parents=True)
    outside = tmp_path / "elsewhere.xlsx"
    outside.write_bytes(b"made-up bytes")
    (folder / name).symlink_to(outside)
    guard._confirmed.add(cfg.dataset_id)  # a passed guard, as the custodian's terminal gives

    with pytest.raises(PathRefused) as refused:
        integrity.preflight(cfg, allow_dirty=False)
    assert "Jane Doe" not in refused.value.message
    assert "Main Street" not in refused.value.message
    assert refused.value.message.endswith(": a file in local/local_t9/raw/")


# Reruns and rebuilds (decision 3; SD-8; SD-108)


def test_s1_9b_rerun_replaces_the_build(gate_cfg):
    first = pipeline.run(gate_cfg, seed=0)
    second = pipeline.run(gate_cfg, seed=0)

    runs = sorted(_rows(gate_cfg, "SELECT run_id, status FROM run"))
    assert runs == sorted([(first.run_id, "succeeded"), (second.run_id, "succeeded")])
    for table in ("orders", "split", "customer_calib"):
        query = f"SELECT DISTINCT run_id FROM {table}"  # noqa: S608 (fixed table names)
        assert _rows(gate_cfg, query) == [(second.run_id,)]


def test_s1_9b_empty_main_file_is_rebuilt(gate_cfg):
    main = paths.main_path(gate_cfg)
    main.parent.mkdir(parents=True, exist_ok=True)
    main.write_bytes(b"")

    outcome = pipeline.run(gate_cfg, seed=0)

    assert outcome.status == "succeeded"
    assert _rows(gate_cfg, "SELECT dataset_id FROM dataset") == [(GATE_ID,)]


def test_s1_9b_interrupted_main_file_is_rebuilt(gate_cfg):
    """A process killed while it built the schema leaves a hot journal; SQLite rolls it back."""
    main = paths.main_path(gate_cfg)
    main.parent.mkdir(parents=True, exist_ok=True)
    script = (
        "import os, sqlite3, sys\n"
        "conn = sqlite3.connect(sys.argv[1], isolation_level=None)\n"
        "conn.execute('PRAGMA journal_mode = DELETE')\n"
        "conn.execute('PRAGMA cache_size = 1')\n"
        "conn.execute('BEGIN IMMEDIATE')\n"
        "for i in range(60):\n"
        "    conn.execute(f'CREATE TABLE t{i} (v BLOB)')\n"
        "    conn.execute(f'INSERT INTO t{i} VALUES (zeroblob(4000))')\n"
        "os._exit(0)\n"
    )
    subprocess.run([sys.executable, "-c", script, str(main)], check=True)  # noqa: S603
    assert main.with_name(main.name + "-journal").is_file()

    outcome = pipeline.run(gate_cfg, seed=0)

    assert outcome.status == "succeeded"
    assert not main.with_name(main.name + "-journal").exists()
    with closing(db.connect(main, readonly=True)) as conn:
        names = {row[0] for row in conn.execute("SELECT name FROM sqlite_master")}
    assert "t0" not in names


def test_s1_9b_old_schema_file_is_set_aside(gate_cfg):
    _old_schema_file(gate_cfg, customer_rows=True)
    keys.create_key(gate_cfg)
    main = paths.main_path(gate_cfg)
    old_bytes = main.read_bytes()

    outcome = pipeline.run(gate_cfg, seed=0)

    assert outcome.status == "succeeded"
    kept = sorted(main.parent.glob(f"{main.name}.old-*"))
    assert len(kept) == 1
    assert kept[0].read_bytes() == old_bytes
    assert _rows(gate_cfg, "SELECT COUNT(*) FROM run") == [(1,)]


def test_s1_9b_rebuild_refused_without_the_key(gate_cfg):
    _old_schema_file(gate_cfg, customer_rows=True)
    main = paths.main_path(gate_cfg)
    old_bytes = main.read_bytes()
    assert not paths.key_path(gate_cfg).exists()

    with pytest.raises(KeyFileError, match="restore the key"):
        pipeline.run(gate_cfg, seed=0)
    assert main.read_bytes() == old_bytes
    assert not list(main.parent.glob(f"{main.name}.old-*"))


def test_s1_9b_rebuild_refuses_a_file_that_is_not_a_database(gate_cfg):
    main = paths.main_path(gate_cfg)
    main.parent.mkdir(parents=True, exist_ok=True)
    main.write_bytes(b"this is not a database " * 200)

    with pytest.raises(IntegrityFailure, match="not a SQLite database"):
        pipeline.run(gate_cfg, seed=0)
    assert main.read_bytes() == b"this is not a database " * 200


def test_s1_9b_frozen_file_is_never_rebuilt(gate_cfg):
    pipeline.run(gate_cfg, seed=0)
    freeze(gate_cfg)
    main = paths.main_path(gate_cfg)
    before = main.read_bytes()

    with pytest.raises(StageFrozenError):
        pipeline.run(gate_cfg, seed=0)
    assert main.read_bytes() == before

    with closing(db.connect(main, readonly=False)) as conn:
        conn.execute("UPDATE schema_version SET sha256 = ? WHERE stage = 1", ("0" * 64,))
    before = main.read_bytes()
    with pytest.raises(StageFrozenError):
        pipeline.run(gate_cfg, seed=0)
    assert main.read_bytes() == before
    assert not list(main.parent.glob(f"{main.name}.old-*"))


# Pre-run checks


def test_s1_9b_dirty_tree_needs_allow_dirty(gate_cfg, fake_git):
    fake_git(dirty=True)
    main = paths.main_path(gate_cfg)
    main.parent.mkdir(parents=True, exist_ok=True)
    main.write_bytes(b"")

    with pytest.raises(DirtyTreeError):
        pipeline.run(gate_cfg, seed=0)
    # The refusal comes before the rebuild, so the unusable file is still there.
    assert main.is_file()
    assert main.read_bytes() == b""

    outcome = pipeline.run(gate_cfg, seed=0, allow_dirty=True)
    assert _rows(
        gate_cfg, "SELECT allow_dirty, git_dirty FROM run WHERE run_id = ?", outcome.run_id
    ) == [(1, 1)]


def test_s1_9b_changed_config_is_refused(gate_cfg, make_cfg):
    pipeline.run(gate_cfg, seed=0)
    main = paths.main_path(gate_cfg)
    before = main.read_bytes()
    changed = gate_config(make_cfg, currency="EUR")

    with pytest.raises(IntegrityFailure, match="currency"):
        pipeline.run(changed, seed=0)
    assert main.read_bytes() == before


# Post-run checks (Table 3.13; SD-37)


def test_s1_9b_every_post_check_runs_and_passes(gate_cfg):
    outcome = pipeline.run(gate_cfg, seed=0)

    with closing(db.connect(paths.main_path(gate_cfg), readonly=True)) as conn:
        results = integrity.check_main(gate_cfg, conn, outcome.run_id, None, None)
    assert [r.check for r in results] == [
        "one_dataset_per_file",
        "rule_s",
        "sealed_hash",
        "no_personal_columns",
        "key_format",
        "ledger_chain",
        "report_clean",
        "coverage_set",
    ]
    assert all(r.passed for r in results), [r for r in results if not r.passed]


def test_s1_9b_personal_column_check_skips_sqlite_tables(gate_cfg):
    outcome = pipeline.run(gate_cfg, seed=0)
    main = paths.main_path(gate_cfg)
    with closing(db.connect(main, readonly=False)) as conn:
        # AUTOINCREMENT makes SQLite add its own table `sqlite_sequence`, with a column `name`.
        conn.execute("CREATE TABLE later_stage (id INTEGER PRIMARY KEY AUTOINCREMENT, v INTEGER)")
        conn.execute("INSERT INTO later_stage (v) VALUES (1)")

    def personal(conn):
        results = integrity.check_main(gate_cfg, conn, outcome.run_id, None, None)
        return next(r for r in results if r.check == "no_personal_columns")

    with closing(db.connect(main, readonly=True)) as conn:
        assert personal(conn).passed
    with closing(db.connect(main, readonly=False)) as conn:
        conn.execute("CREATE TABLE planted (buyer_phone TEXT)")
    with closing(db.connect(main, readonly=True)) as conn:
        result = personal(conn)
    assert not result.passed
    assert "planted.buyer_phone" in result.detail


def test_s1_9b_missing_coverage_fails_the_run(gate_cfg, monkeypatch):
    real_build = splits.build_splits

    def build_then_forget_coverage(run, *args, **kwargs):
        result = real_build(run, *args, **kwargs)
        with db.transaction(run.conn):
            run.conn.execute("UPDATE dataset SET coverage_start = NULL, coverage_end = NULL")
        return result

    monkeypatch.setattr(splits, "build_splits", build_then_forget_coverage)

    with pytest.raises(IntegrityFailure, match="coverage_set"):
        pipeline.run(gate_cfg, seed=0)
    assert _rows(gate_cfg, "SELECT status FROM run") == [("failed",)]


def _plant_other_run(cfg, conn, run_id):
    # A run of another dataset needs that dataset's row as its parent; keys go off to plant it.
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute(
        "INSERT INTO run (run_id, dataset_id, stage, step, increment, status, git_commit,"
        " git_dirty, allow_dirty, config_sha256, seed, lib_versions, started_at, finished_at)"
        " VALUES (?, 'pooled_t9', 1, 'run', 'S1.9b', 'succeeded', ?, 0, 0, ?, 0, '{}',"
        " '2026-12-05T00:00:00Z', '2026-12-05T00:01:00Z')",
        ("e" * 32, "c" * 40, "f" * 64),
    )


def _plant_late_order(cfg, conn, run_id):
    # The gate calibration ends on 1997-09-30; an order dated later breaks Rule S.
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.execute(
        "INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor, n_orders,"
        " n_orders_discounted, run_id) VALUES (999, ?, '1998-06-30', 100, 1, 0, ?)",
        ("b" * 64, run_id),
    )


def _plant_sealed_byte(cfg, conn, run_id):
    sealed = paths.sealed_path(cfg)
    sealed.write_bytes(sealed.read_bytes() + b"\x00")


def _plant_bad_key(cfg, conn, run_id):
    # The schema's CHECK refuses a bad key in its own tables, so the plant adds a table.
    conn.execute("CREATE TABLE planted_keys (customer_key TEXT)")
    conn.execute("INSERT INTO planted_keys VALUES ('NOT-A-KEY')")


def _plant_ledger_row(cfg, conn, run_id):
    # The gate dataset has no cleaning rules, so any ledger row breaks the chain it expects.
    conn.execute(
        "INSERT INTO cleaning_ledger (run_id, rule, seq, rows_in, rows_removed, rows_out)"
        " VALUES (?, 'R1_unattributed', 1, 10, 0, 10)",
        (run_id,),
    )


def _plant_report_edit(cfg, conn, run_id):
    md = paths.reports_dir(cfg) / "stage1_run.md"
    md.write_text(md.read_text(encoding="utf-8") + "\nAn edit after the run.\n", encoding="utf-8")


@pytest.mark.parametrize(
    ("check", "plant"),
    [
        ("one_dataset_per_file", _plant_other_run),
        ("rule_s", _plant_late_order),
        ("sealed_hash", _plant_sealed_byte),
        ("key_format", _plant_bad_key),
        ("ledger_chain", _plant_ledger_row),
        ("report_clean", _plant_report_edit),
    ],
)
def test_s1_9b_each_post_check_fails_when_its_rule_breaks(gate_cfg, check, plant):
    """`check_main` reports each planted break under its own check and nowhere else.

    `no_personal_columns` and `coverage_set` have their own tests above.
    """
    outcome = pipeline.run(gate_cfg, seed=0)
    with closing(db.connect(paths.main_path(gate_cfg), readonly=False)) as conn:
        plant(gate_cfg, conn, outcome.run_id)

    with closing(db.connect(paths.main_path(gate_cfg), readonly=True)) as conn:
        results = integrity.check_main(gate_cfg, conn, outcome.run_id, None, None)

    assert [r.check for r in results if not r.passed] == [check], results


def test_s1_9b_check_of_a_file_without_a_dataset_row_still_reports_every_check(gate_cfg, tmp_path):
    """A check that cannot be evaluated fails with its reason; it never stops the others."""
    bare = tmp_path / "bare.sqlite"
    with closing(sqlite3.connect(bare)) as conn:
        conn.executescript((db.SCHEMA_DIR / "stage1.sql").read_text(encoding="utf-8"))

    with closing(db.connect(bare, readonly=True)) as conn:
        results = integrity.check_main(gate_cfg, conn, None, None, None)

    assert len(results) == 8
    by_check = {r.check: r for r in results}
    assert not by_check["one_dataset_per_file"].passed
    assert not by_check["rule_s"].passed
    assert "dataset row" in by_check["rule_s"].detail
    assert not by_check["coverage_set"].passed
    assert "dataset row" in by_check["coverage_set"].detail


# Commands (decisions 1, 7 and 8)


def _command_config(tmp_path, make_cfg):
    folder = tmp_path / "config"
    (folder / "datasets").mkdir(parents=True)
    text = yaml.safe_dump(gate_yaml(make_cfg), sort_keys=False)
    (folder / "datasets" / f"{GATE_ID}.yaml").write_text(text, encoding="utf-8")
    return str(folder)


def test_s1_9b_commands_run_check_report_and_crosscheck(
    gate_cfg, make_cfg, tmp_path, capsys, restored_logging
):
    folder = _command_config(tmp_path, make_cfg)
    dataset = ["--dataset", GATE_ID, "--config-dir", folder]

    assert cli.main(["stage1", "run", *dataset], COMMANDS) == 0
    assert "succeeded" in capsys.readouterr().out
    assert cli.main(["stage1", "check", *dataset], COMMANDS) == 0
    shown = capsys.readouterr().out
    assert "rule_s" in shown
    assert "FAILED" not in shown
    assert cli.main(["stage1", "report", *dataset], COMMANDS) == 0
    report_md = (paths.reports_dir(gate_cfg) / "stage1_run.md").read_text(encoding="utf-8")
    assert capsys.readouterr().out == report_md
    assert cli.main(["stage1", "crosscheck", "--config-dir", folder], COMMANDS) == 0
    assert f"{GATE_ID} holds {GATE_ID} only" in capsys.readouterr().out


def test_s1_9b_report_of_a_failed_run_is_refused(
    gate_cfg, make_cfg, tmp_path, capsys, restored_logging, monkeypatch
):
    folder = _command_config(tmp_path, make_cfg)
    dataset = ["--dataset", GATE_ID, "--config-dir", folder]
    assert cli.main(["stage1", "run", *dataset], COMMANDS) == 0
    planted = integrity.CheckResult("rule_s", False, "planted for the test")
    monkeypatch.setattr(integrity, "check_main", lambda *args, **kwargs: [planted])
    assert cli.main(["stage1", "run", *dataset], COMMANDS) == 4
    capsys.readouterr()

    assert cli.main(["stage1", "report", *dataset], COMMANDS) == 4
    shown = capsys.readouterr()
    assert shown.out == ""
    assert "the newest Stage 1 run failed" in shown.err


@pytest.fixture
def restored_logging():
    """Undo what logs.setup adds to the root logger, so later tests start clean."""
    import logging

    root = logging.getLogger()
    handlers = list(root.handlers)
    filters = list(root.filters)
    level = root.level
    yield root
    for handler in list(root.handlers):
        if handler not in handlers:
            root.removeHandler(handler)
    root.filters[:] = filters
    root.setLevel(level)
