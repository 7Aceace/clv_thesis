"""T1.03: every run writes a ledger row with what is needed to reproduce it."""

from __future__ import annotations

import json
import re
import sqlite3

import pytest

from clvpipe.core import config, db, hashing, paths, registry
from clvpipe.core.errors import DirtyTreeError

PACKAGES = (
    "python",
    "sqlite",
    "pymc-marketing",
    "pymc",
    "pymc-extras",
    "pytensor",
    "numpy",
    "scipy",
    "pandas",
    "openpyxl",
    "scikit-learn",
    "kneed",
    "streamlit",
    "pyyaml",
    "pydantic",
    "arviz",
)
UTC_STAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")


def _run_rows(cfg) -> list[sqlite3.Row]:
    conn = db.connect(paths.main_path(cfg), readonly=True)
    conn.row_factory = sqlite3.Row
    try:
        return conn.execute("SELECT * FROM run ORDER BY started_at, run_id").fetchall()
    finally:
        conn.close()


def _resolved(cfg, seed: int) -> dict:
    return config.resolved_config(cfg, None, None, {"seed": seed})


def test_t1_03_run_row_records_commit_dirty_config_seed_versions_increment(synthetic_cfg, fake_git):
    state = fake_git(dirty=False)
    resolved = _resolved(synthetic_cfg, 7)
    with registry.run_context(
        synthetic_cfg,
        stage=1,
        step="intake",
        increment="S1.1",
        resolved_config=resolved,
        seed=7,
    ) as run:
        assert re.fullmatch(r"[0-9a-f]{32}", run.run_id)
        assert run.seed == 7

    (row,) = _run_rows(synthetic_cfg)
    assert row["run_id"] == run.run_id
    assert row["dataset_id"] == "synthetic_t1"
    assert row["stage"] == 1
    assert row["step"] == "intake"
    assert row["increment"] == "S1.1"
    assert row["status"] == "succeeded"
    assert row["git_commit"] == state.commit
    assert row["git_dirty"] == 0
    assert row["allow_dirty"] == 0
    assert row["config_sha256"] == hashing.config_sha256(resolved)
    assert row["seed"] == 7
    assert set(json.loads(row["lib_versions"])) == set(PACKAGES)
    assert UTC_STAMP.fullmatch(row["started_at"])
    assert UTC_STAMP.fullmatch(row["finished_at"])
    assert row["error_class"] is None


def test_t1_03_failing_step_marks_run_failed_and_reraises(synthetic_cfg, fake_git):
    with (
        pytest.raises(ValueError, match="step failed"),
        registry.run_context(
            synthetic_cfg,
            stage=1,
            step="intake",
            increment="S1.1",
            resolved_config=_resolved(synthetic_cfg, 0),
            seed=0,
        ),
    ):
        raise ValueError("step failed")

    (row,) = _run_rows(synthetic_cfg)
    assert row["status"] == "failed"
    assert row["error_class"] == "ValueError"
    assert UTC_STAMP.fullmatch(row["finished_at"])


def test_t1_03_dirty_tree_refused_without_allow_dirty(synthetic_cfg, fake_git):
    fake_git(dirty=True)
    with (
        pytest.raises(DirtyTreeError) as refusal,
        registry.run_context(
            synthetic_cfg,
            stage=1,
            step="intake",
            increment="S1.1",
            resolved_config=_resolved(synthetic_cfg, 0),
            seed=0,
        ),
    ):
        pass
    assert str(refusal.value) == (
        "The working tree has uncommitted changes. Commit them. "
        "--allow-dirty (recorded in the run row) works only for a step that takes it; "
        "freeze, report and seasonality do not."
    )
    assert not paths.main_path(synthetic_cfg).exists()


def test_t1_03_allow_dirty_is_recorded(synthetic_cfg, fake_git):
    fake_git(dirty=True)
    with registry.run_context(
        synthetic_cfg,
        stage=1,
        step="intake",
        increment="S1.1",
        resolved_config=_resolved(synthetic_cfg, 0),
        seed=0,
        allow_dirty=True,
    ):
        pass

    (row,) = _run_rows(synthetic_cfg)
    assert row["git_dirty"] == 1
    assert row["allow_dirty"] == 1
    assert row["status"] == "succeeded"


def test_t1_03_failed_commit_at_exit_marks_run_failed(synthetic_cfg, fake_git):
    # The step leaves a transaction open that breaks a deferred foreign key, so COMMIT fails.
    with (
        pytest.raises(sqlite3.IntegrityError, match="FOREIGN KEY"),
        registry.run_context(
            synthetic_cfg,
            stage=1,
            step="intake",
            increment="S1.1",
            resolved_config=_resolved(synthetic_cfg, 0),
            seed=0,
        ) as run,
    ):
        run.conn.execute("BEGIN IMMEDIATE")
        run.conn.execute(
            "INSERT INTO line_item (order_id, line_no, customer_key, order_timestamp,"
            " order_status, quantity, line_net_value, run_id)"
            " VALUES ('NO_SUCH_ORDER', 1, ?, '2024-03-01T10:00:00', 'completed', 1, 100, ?)",
            ("a" * 64, run.run_id),
        )

    (row,) = _run_rows(synthetic_cfg)
    assert row["status"] == "failed"
    assert row["error_class"] == "IntegrityError"
    assert UTC_STAMP.fullmatch(row["finished_at"])
