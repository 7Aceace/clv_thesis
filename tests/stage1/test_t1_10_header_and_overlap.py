"""T1.10: the header row is found below title rows; overlapping exports concatenate for R3."""

from __future__ import annotations

import pytest
from helpers import files

from clvpipe.core.errors import FileContentRefused
from clvpipe.stage1 import formats, loaders

CANONICAL_LINE = ["order_id", "customer_key", "order_timestamp", "quantity", "line_net_value"]


def _titles(count: int) -> list[list[object]]:
    return [[f"Order report, title line {n}"] for n in range(1, count + 1)]


@pytest.mark.parametrize("title_rows", [1, 3, 19], ids=["one", "three", "header-in-row-20"])
def test_t1_10_header_found_below_title_rows(synthetic_cfg, title_rows):
    data = files.rows([files.record()], title_rows=_titles(title_rows))
    path = files.write_xlsx(files.raw_folder(synthetic_cfg) / "orders.xlsx", data)
    (table,) = formats.read_export(path, 0, synthetic_cfg, files.column_map())
    assert table.first_row == title_rows + 2
    assert len(table.rows) == 1


def test_t1_10_header_after_row_20_refused(synthetic_cfg):
    data = files.rows([files.record()], title_rows=_titles(20))
    path = files.write_xlsx(files.raw_folder(synthetic_cfg) / "orders.xlsx", data)
    with pytest.raises(FileContentRefused) as refusal:
        formats.read_export(path, 0, synthetic_cfg, files.column_map())
    shown = f"{files.rel(synthetic_cfg, 'orders.xlsx')}, sheet Orders"
    assert str(refusal.value) == (
        f"No header row with every required field was found in the first 20 rows of {shown}."
    )


def _overlapping_exports(cfg) -> loaders.CanonicalBatch:
    """Two exports whose date ranges overlap on order 250115AAA003."""
    shared = files.record("250115AAA003", "syn_gamma", created="2025-01-15 12:00")
    first = [
        files.record("250101AAA001", "syn_alpha"),
        files.record("250102AAA002", "syn_beta", created="2025-01-02 09:15"),
        shared,
    ]
    second = [shared, files.record("250201AAA004", "syn_alpha", created="2025-02-01 08:00")]
    folder = files.raw_folder(cfg)
    files.write_csv(folder / "export_a.csv", files.rows(first))
    files.write_csv(folder / "export_b.csv", files.rows(second))
    return loaders.intake(cfg, files.column_map(), files.status_map())


def test_t1_10_two_overlapping_files_concatenate(synthetic_cfg):
    batch = _overlapping_exports(synthetic_cfg)
    frame = batch.frame
    assert len(frame) == 5
    assert frame["_src_file"].tolist() == [0, 0, 0, 1, 1]
    assert frame["_src_row"].tolist() == [2, 3, 4, 2, 3]
    assert frame["order_id"].tolist().count("250115AAA003") == 2
    shared = frame[frame["order_id"] == "250115AAA003"][CANONICAL_LINE]
    assert len(shared.drop_duplicates()) == 1  # exact duplicates of the canonical line
    assert [f["rows_read"] for f in batch.report.files] == [3, 2]


def test_t1_10_overlap_removed_by_r3(synthetic_cfg):
    clean = pytest.importorskip("clvpipe.stage1.clean")  # R3 arrives with S1.4 (K-3)
    batch = _overlapping_exports(synthetic_cfg)
    ledger: list = []  # the ledger object is agreed at the S1.4 plan review (H-09)
    cleaned = clean.apply_rules(batch.frame, ledger)
    assert len(cleaned) == 4
    assert cleaned["order_id"].tolist().count("250115AAA003") == 1
