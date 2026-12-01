"""T1.12: every raw status is mapped (D1.2); an unmapped value stops the load and is listed."""

from __future__ import annotations

import pytest
from helpers import files

from clvpipe.core.errors import UnmappedStatus
from clvpipe.stage1 import loaders


def _lines(statuses, prefix):
    return [
        files.record(f"{prefix}{n:03d}", f"syn_{prefix.lower()}{n}", status=status)
        for n, status in enumerate(statuses)
    ]


def test_t1_12_unmapped_status_stops_load_and_lists_every_value(synthetic_cfg):
    folder = files.raw_folder(synthetic_cfg)
    first = ["Completed", "Shipping", "To ship", "Unpaid", " Completed ", "Shipping"]
    second = ["To ship", "Shipping", "To ship", "Cancelled", "completed"]
    files.write_csv(folder / "export_a.csv", files.rows(_lines(first, "A")))
    files.write_csv(folder / "export_b.csv", files.rows(_lines(second, "B")))
    with pytest.raises(UnmappedStatus) as refusal:
        loaders.intake(synthetic_cfg, files.column_map(), files.status_map())
    # Counted across both files; sorted by count, largest first, then by value. Matching trims
    # whitespace and keeps case, so " Completed " is mapped and "completed" is not.
    assert str(refusal.value) == (
        "Unmapped order status values: Shipping (3), To ship (3), Unpaid (1), completed (1). "
        "Add each to config/status_maps/shopee.yaml as completed or removed (D1.2)."
    )


def test_t1_12_removed_status_passes_to_r2(synthetic_cfg):
    folder = files.raw_folder(synthetic_cfg)
    files.write_csv(folder / "orders.csv", files.rows(_lines(["Completed", "Cancelled"], "A")))
    batch = loaders.intake(synthetic_cfg, files.column_map(), files.status_map())
    assert batch.frame["order_status"].tolist() == ["completed", "removed"]
    assert batch.report.status_counts == {"Cancelled": 1, "Completed": 1}
