"""T1.28 over the data folder: every public main file holds exactly one dataset.

`report.crosscheck` (S1.9a, `test_t1_28_crosscheck.py`) checks a list of configs. These tests
check `integrity.cross_dataset_report`, which finds the main files under `public/` itself,
opens each one read-only and also checks that every run row names the file's dataset.

Basis: Table 3.13 (datasets never mix); 3.2.12; D1.15; T1.28; SD-94.
"""

from __future__ import annotations

import pytest
import yaml

from clvpipe.core import db, hashing, paths
from clvpipe.stage1 import integrity

SECOND_DATASET = (
    "INSERT INTO dataset (dataset_id, file_kind, role, loader, source, currency,"
    " minor_unit_exp, timezone, coverage_basis, created_at) VALUES ('pooled_t28', 'main',"
    " 'synthetic', 'shopee', 'x', 'PHP', 2, 'Asia/Manila', 'declared', 'now')"
)


def _config_dir(tmp_path, cfgs) -> object:
    folder = tmp_path / "config"
    (folder / "datasets").mkdir(parents=True)
    for cfg in cfgs:
        fields = cfg.model_dump(mode="json", exclude_defaults=True)
        text = yaml.safe_dump(fields, sort_keys=False)
        (folder / "datasets" / f"{cfg.dataset_id}.yaml").write_text(text, encoding="utf-8")
    return folder


def _main_files(make_cfg, *ids: str):
    cfgs = [make_cfg(dataset_id, "synthetic") for dataset_id in ids]
    for cfg in cfgs:
        db.open_main(cfg, create=True).close()
    return cfgs


def test_t1_28_crosscheck_finds_one_dataset_per_main_file(data_dirs, make_cfg, tmp_path) -> None:
    cfgs = _main_files(make_cfg, "alpha_t28", "beta_t28")
    results = integrity.cross_dataset_report(data_dirs.data, _config_dir(tmp_path, cfgs))
    assert [r.check for r in results] == ["one_dataset_per_file"] * 2
    assert all(r.passed for r in results)
    assert [r.detail for r in results] == [
        "alpha_t28 holds alpha_t28 only",
        "beta_t28 holds beta_t28 only",
    ]


def test_t1_28_crosscheck_connections_are_readonly(
    data_dirs, make_cfg, tmp_path, monkeypatch
) -> None:
    cfgs = _main_files(make_cfg, "alpha_t28", "beta_t28")
    config_dir = _config_dir(tmp_path, cfgs)
    before = [hashing.sha256_file(paths.main_path(cfg)) for cfg in cfgs]
    opened = []
    real_connect = db.connect

    def spy(path, *, readonly):
        opened.append(readonly)
        return real_connect(path, readonly=readonly)

    monkeypatch.setattr(db, "connect", spy)
    integrity.cross_dataset_report(data_dirs.data, config_dir)
    assert opened
    assert all(opened)
    assert [hashing.sha256_file(paths.main_path(cfg)) for cfg in cfgs] == before


@pytest.mark.parametrize("plant", ["dataset_row", "run_row"])
def test_t1_28_planted_second_dataset_detected(data_dirs, make_cfg, tmp_path, plant) -> None:
    (cfg,) = _main_files(make_cfg, "alpha_t28")
    conn = db.open_main(cfg)
    if plant == "dataset_row":
        with db.transaction(conn):
            # The schema's trigger refuses a second dataset row, so the test removes it.
            conn.execute("DROP TRIGGER dataset_one_row")
            conn.execute(SECOND_DATASET)
    else:
        # A run of another dataset needs that dataset's row as its parent; keys go off to plant it.
        conn.execute("PRAGMA foreign_keys = OFF")
        with db.transaction(conn):
            conn.execute(
                "INSERT INTO run (run_id, dataset_id, stage, step, increment, status, git_commit,"
                " git_dirty, allow_dirty, config_sha256, seed, lib_versions, started_at,"
                " finished_at) VALUES (?, 'pooled_t28', 1, 'run', 'S1.9b', 'succeeded', ?, 0,"
                " 0, ?, 0, '{}', '2026-12-05T00:00:00Z', '2026-12-05T00:01:00Z')",
                ("e" * 32, "c" * 40, "f" * 64),
            )
    conn.close()

    results = integrity.cross_dataset_report(data_dirs.data, _config_dir(tmp_path, [cfg]))

    assert [r.check for r in results] == ["one_dataset_per_file"]
    assert not results[0].passed
    expected = "2 dataset rows" if plant == "dataset_row" else "a run of pooled_t28"
    assert expected in results[0].detail
