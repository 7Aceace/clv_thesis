"""T1.28: a cross-dataset report opens each main file read-only and finds exactly one
dataset_id per file.

Each test builds main files for synthetic configs in a temporary data folder.
"""

from __future__ import annotations

import pytest

from clvpipe.core import db, hashing, paths
from clvpipe.core.errors import IntegrityFailure, MainFileMissing
from clvpipe.stage1 import report


def _make(make_cfg, dataset_id: str):
    cfg = make_cfg(dataset_id, "synthetic")
    db.open_main(cfg, create=True).close()
    return cfg


def test_t1_28_crosscheck_finds_one_dataset_id_per_file(data_dirs, make_cfg) -> None:
    cfgs = [_make(make_cfg, "alpha_t28"), _make(make_cfg, "beta_t28")]
    assert report.crosscheck(cfgs) == {"alpha_t28": "alpha_t28", "beta_t28": "beta_t28"}


def test_t1_28_crosscheck_opens_every_file_read_only(data_dirs, make_cfg, monkeypatch) -> None:
    cfgs = [_make(make_cfg, "alpha_t28"), _make(make_cfg, "beta_t28")]
    before = [hashing.sha256_file(paths.main_path(cfg)) for cfg in cfgs]
    calls = []
    real_open = db.open_main

    def spy(dataset, *, readonly=False, create=False):
        calls.append((readonly, create))
        return real_open(dataset, readonly=readonly, create=create)

    monkeypatch.setattr(db, "open_main", spy)
    report.crosscheck(cfgs)
    assert calls == [(True, False), (True, False)]
    assert [hashing.sha256_file(paths.main_path(cfg)) for cfg in cfgs] == before


def test_t1_28_a_file_with_a_second_dataset_row_is_refused(data_dirs, make_cfg) -> None:
    cfg = _make(make_cfg, "alpha_t28")
    conn = db.open_main(cfg)
    with db.transaction(conn):
        # The schema's trigger refuses a second row, so the test removes it to plant one.
        conn.execute("DROP TRIGGER dataset_one_row")
        conn.execute(
            "INSERT INTO dataset (dataset_id, file_kind, role, loader, source, currency,"
            " minor_unit_exp, timezone, coverage_basis, created_at) VALUES ('pooled_t28',"
            " 'main', 'synthetic', 'shopee', 'x', 'PHP', 2, 'Asia/Manila', 'declared', 'now')"
        )
    conn.close()
    with pytest.raises(IntegrityFailure, match="one_dataset_per_file"):
        report.crosscheck([cfg])


def test_t1_28_a_missing_main_file_is_refused(data_dirs, make_cfg) -> None:
    cfg = make_cfg("missing_t28", "synthetic")
    with pytest.raises(MainFileMissing):
        report.crosscheck([cfg])
