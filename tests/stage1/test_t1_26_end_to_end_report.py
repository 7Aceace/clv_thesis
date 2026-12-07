"""T1.26 end to end: a full Stage 1 run of the synthetic dataset writes an aggregate report.

The writer-level part of T1.26 is `test_t1_26_report.py` (S1.9a, SD-94). These tests run the
whole chain once through `pipeline.run` on the seeded synthetic export in a temporary data
folder, then read what it left behind.

Basis: 3.2.11; 3.2.12 (Table 3.13); 3.3.5; T1.26; SD-88; SD-89; SD-94.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from types import SimpleNamespace

import pytest
from helpers.runs import synthetic_export

from clvpipe.core import config, db, paths, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import integrity, pipeline

HEX64 = re.compile(r"[0-9a-f]{64}")
FAKE = registry.GitState(commit="c" * 40, dirty=False)


@pytest.fixture(scope="module")
def synthetic_run(tmp_path_factory) -> Iterator[SimpleNamespace]:
    """Run Stage 1 once on the synthetic export; the run takes a few seconds."""
    data = tmp_path_factory.mktemp("t1_26") / "thesis-data"
    data.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(data))
        patch.setenv("CLV_SECRETS_DIR", str(data.parent / "thesis-secrets"))
        patch.setattr(registry, "git_state", lambda: FAKE)
        synthetic_export(data)
        cfg = config.load_dataset_config("synthetic")
        outcome = pipeline.run(cfg, seed=0)
        yield SimpleNamespace(
            cfg=cfg,
            outcome=outcome,
            main=paths.main_path(cfg),
            json_text=outcome.report_json.read_text(encoding="utf-8"),
            md_text=outcome.report_md.read_text(encoding="utf-8"),
        )


def _rows(main, sql: str, *params: object) -> list[tuple]:
    with closing(db.connect(main, readonly=True)) as conn:
        return conn.execute(sql, params).fetchall()


def test_t1_26_synthetic_run_writes_json_and_markdown(synthetic_run) -> None:
    outcome = synthetic_run.outcome
    assert outcome.status == "succeeded"
    assert outcome.report_json == paths.reports_dir(synthetic_run.cfg) / "stage1_run.json"
    assert outcome.report_md == paths.reports_dir(synthetic_run.cfg) / "stage1_run.md"
    assert json.loads(synthetic_run.json_text)["run"]["run_id"] == outcome.run_id
    status = _rows(synthetic_run.main, "SELECT status FROM run WHERE run_id = ?", outcome.run_id)
    assert status == [("succeeded",)]
    kinds = _rows(
        synthetic_run.main,
        "SELECT kind FROM artifact WHERE run_id = ? ORDER BY kind",
        outcome.run_id,
    )
    assert ("report_json",) in kinds
    assert ("report_md",) in kinds


def test_t1_26_markdown_has_no_64_hex_string(synthetic_run) -> None:
    """The sealed hash shows as its 12-character prefix (SD-89 replaces the pack's `sha256:`)."""
    assert HEX64.search(synthetic_run.md_text) is None
    stored = _rows(
        synthetic_run.main, "SELECT sealed_sha256 FROM split WHERE sealed_sha256 IS NOT NULL"
    )
    assert stored[0][0][:12] in synthetic_run.md_text


def test_t1_26_json_holds_hash_prefixes_only(synthetic_run) -> None:
    """Replaces the pack's full-hash test: S1.9a reports 12-character prefixes (SD-89)."""
    assert HEX64.search(synthetic_run.json_text) is None
    keys: list[tuple[str, object]] = []

    def walk(value: object) -> None:
        if isinstance(value, dict):
            for key, item in value.items():
                keys.append((key, item))
                walk(item)
        elif isinstance(value, list):
            for item in value:
                walk(item)

    walk(json.loads(synthetic_run.json_text))
    assert not [key for key, _ in keys if key.endswith("_sha256")]
    prefixes = {key: item for key, item in keys if key.endswith("_sha256_prefix") and item}
    assert prefixes
    assert all(re.fullmatch(r"[0-9a-f]{12}", item) for item in prefixes.values())
    stored = _rows(
        synthetic_run.main,
        "SELECT sealed_sha256 FROM split WHERE sealed_sha256 IS NOT NULL",
    )
    assert prefixes["sealed_sha256_prefix"] == stored[0][0][:12]


def test_t1_26_report_has_no_customer_level_row(synthetic_run) -> None:
    keys = [
        row[0]
        for row in _rows(synthetic_run.main, "SELECT DISTINCT customer_key FROM customer_calib")
    ]
    assert keys
    for key in keys:
        assert key not in synthetic_run.json_text
        assert key[:12] not in synthetic_run.json_text
        assert key not in synthetic_run.md_text
    n_customers = len(keys)
    assert len(synthetic_run.json_text.splitlines()) < n_customers


def test_t1_26_failed_post_check_marks_run_failed(data_dirs, fake_git, monkeypatch) -> None:
    synthetic_export(data_dirs.data)
    cfg = config.load_dataset_config("synthetic")
    planted = integrity.CheckResult("rule_s", False, "planted for the test")
    monkeypatch.setattr(integrity, "check_main", lambda *args, **kwargs: [planted])

    with pytest.raises(IntegrityFailure, match="rule_s: planted for the test"):
        pipeline.run(cfg, seed=0)

    with closing(sqlite3.connect(paths.main_path(cfg))) as conn:
        rows = conn.execute("SELECT status, error_class FROM run").fetchall()
    assert rows == [("failed", "IntegrityFailure")]
    # The files stay on disk for inspection (pack 9.7).
    assert (paths.reports_dir(cfg) / "stage1_run.json").is_file()
