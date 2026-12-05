"""T1.27: two Stage 1 runs on the same input give the same table contents.

Both runs read the same seeded synthetic export with the same key, each in its own data
folder. A table's content hash covers every row, sorted, without the columns that hold a run
ID, a time, or the hash of a file that itself holds run IDs and times: `split.sealed_sha256`
and `artifact.sha256`. Everything else must match row for row.

Basis: 3.2.11 (reproducibility); 3.2.12; T1.27; Section 4.7 (determinism).
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers.runs import synthetic_export, write_key

from clvpipe.core import config, hashing, paths, registry
from clvpipe.stage1 import pipeline

KEY = bytes(range(32))
FAKE = registry.GitState(commit="d" * 40, dirty=False)
# Columns that differ between two correct runs: run IDs, times, and the hashes of files that
# themselves hold run IDs and times.
VARYING = {"run_id", "started_at", "finished_at", "created_at", "applied_at"}
FILE_HASHES = {("split", "sealed_sha256"), ("artifact", "sha256")}


def _content_hashes(path: Path) -> dict[str, str]:
    """Return one SHA-256 per table over its sorted rows, without the varying columns."""
    uri = f"{path.resolve().as_uri()}?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
                " AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        hashes = {}
        for table in tables:
            columns = [
                row[1]
                for row in conn.execute(f'PRAGMA table_info("{table}")')
                if row[1] not in VARYING and (table, row[1]) not in FILE_HASHES
            ]
            listed = ", ".join(f'"{column}"' for column in columns)
            rows = conn.execute(f'SELECT {listed} FROM "{table}"').fetchall()  # noqa: S608
            text = "\n".join(repr(row) for row in sorted(rows, key=repr))
            hashes[table] = hashlib.sha256(f"{columns}\n{text}".encode()).hexdigest()
    return hashes


@pytest.fixture(scope="module")
def two_runs(tmp_path_factory) -> Iterator[list[SimpleNamespace]]:
    """Run Stage 1 twice, each in its own data folder, with the same export and key."""
    runs = []
    for name in ("first", "second"):
        data = tmp_path_factory.mktemp(f"t1_27_{name}") / "thesis-data"
        data.mkdir()
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(data))
            patch.setenv("CLV_SECRETS_DIR", str(data.parent / "thesis-secrets"))
            patch.setattr(registry, "git_state", lambda: FAKE)
            synthetic_export(data)
            cfg = config.load_dataset_config("synthetic")
            write_key(cfg, KEY)
            outcome = pipeline.run(cfg, seed=0)
            runs.append(
                SimpleNamespace(
                    run_id=outcome.run_id,
                    main=paths.main_path(cfg),
                    sealed=paths.sealed_path(cfg),
                )
            )
    yield runs


def test_t1_27_two_runs_same_table_content_hashes_main(two_runs) -> None:
    first, second = two_runs
    assert first.run_id != second.run_id
    assert hashing.sha256_file(first.main) != hashing.sha256_file(second.main)
    first_hashes = _content_hashes(first.main)
    assert {"order_header", "line_item", "orders", "split", "customer_calib"} <= set(first_hashes)
    assert first_hashes == _content_hashes(second.main)


def test_t1_27_two_runs_same_table_content_hashes_sealed(two_runs) -> None:
    first, second = two_runs
    assert first.sealed.is_file()
    assert second.sealed.is_file()
    first_hashes = _content_hashes(first.sealed)
    assert {"holdout_orders", "holdout_actual"} <= set(first_hashes)
    assert first_hashes == _content_hashes(second.sealed)
