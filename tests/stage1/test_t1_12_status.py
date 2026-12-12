"""T1.12: every raw status is mapped (D1.2); an unmapped value stops the load and is listed.

The empty status (SD-86) and a null marker in the username (SD-104) are mapped by the
status map and the column map, so R2 and R1 remove those rows and the ledger counts them.
"""

from __future__ import annotations

import pytest
from helpers import files

from clvpipe.core import config
from clvpipe.core.errors import ParseFailure, UnmappedStatus
from clvpipe.stage1 import clean, loaders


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


# -- the empty status (SD-86) ----------------------------------------------------------------


def test_t1_12_an_empty_status_listed_as_removed_goes_to_r2(synthetic_cfg):
    """SD-86: a map that lists `""` under removed maps an empty status cell to removed.

    The empty cell, and a cell of spaces, which intake trims to empty, are counted under `""`,
    so the status counts add up to the rows read. R2 then removes the rows (FRAMES.md rule 3).
    """
    folder = files.raw_folder(synthetic_cfg)
    files.write_csv(folder / "orders.csv", files.rows(_lines(["Completed", "", "   "], "A")))
    batch = loaders.intake(
        synthetic_cfg, files.column_map(), files.status_map(removed=("Cancelled", ""))
    )
    assert batch.frame["order_status"].tolist() == ["completed", "removed", "removed"]
    assert batch.report.status_counts == {"": 2, "Completed": 1}
    assert sum(batch.report.status_counts.values()) == batch.report.files[0]["rows_read"]


def test_t1_12_an_empty_status_is_refused_when_the_map_does_not_list_it(synthetic_cfg):
    """SD-86: without `""` in the map, an empty status cell still stops the load (SD-17)."""
    folder = files.raw_folder(synthetic_cfg)
    files.write_csv(folder / "orders.csv", files.rows(_lines(["Completed", ""], "A")))
    with pytest.raises(ParseFailure) as refusal:
        loaders.intake(synthetic_cfg, files.column_map(), files.status_map())
    assert "order_status" in str(refusal.value)


def test_t1_12_an_empty_status_of_a_row_that_r1_removes_is_counted(synthetic_cfg):
    """SD-86: a row without a username keeps its empty status as `""`; R1 removes the row."""
    folder = files.raw_folder(synthetic_cfg)
    lines = [files.record("A001", "syn_a"), files.record("A002", "", status="")]
    files.write_csv(folder / "orders.csv", files.rows(lines))
    batch = loaders.intake(
        synthetic_cfg, files.column_map(), files.status_map(removed=("Cancelled", ""))
    )
    assert batch.frame["customer_key"].isna().tolist() == [False, True]
    assert batch.report.status_counts == {"": 1, "Completed": 1}


def test_t1_12_the_empty_status_is_refused_under_completed():
    """SD-86: a row without a status is never a purchase."""
    with pytest.raises(ValueError, match=r'completed: the empty status "" may be listed'):
        files.status_map(completed=("Completed", ""), removed=("Cancelled",))


@pytest.mark.parametrize("written", [" ", "  ", "\t"])
def test_t1_12_the_empty_status_must_be_written_exactly(written):
    """SD-86: a blank value is written `""`, never as spaces, under either list."""
    with pytest.raises(
        ValueError, match=r'removed: the empty status must be written exactly as ""'
    ):
        files.status_map(removed=("Cancelled", written))
    with pytest.raises(ValueError, match=r"completed: the empty status must be written exactly"):
        files.status_map(completed=("Completed", written), removed=())


# -- a null marker in the username (SD-104) --------------------------------------------------


def test_t1_12_a_listed_marker_in_the_username_reads_as_empty_and_r1_removes_it(synthetic_cfg):
    """SD-104: `empty` lists the marker text that stands for no username, here `#N/A`.

    The marker is compared after trimming, as every identifier is (SD-12). The row keeps its
    status and is counted, and R1 removes it because its customer key is None. A username that
    only contains the marker text is a real username.
    """
    folder = files.raw_folder(synthetic_cfg)
    lines = [
        files.record("A001", "syn_a"),
        files.record("A002", "#N/A"),
        files.record("A003", " #N/A ", status="Cancelled"),
        files.record("A004", "#N/A_fan"),
    ]
    files.write_csv(folder / "orders.csv", files.rows(lines))
    column_map = files.column_map(username={"source": files.USERNAME, "empty": ["#N/A"]})
    batch = loaders.intake(synthetic_cfg, column_map, files.status_map())
    assert batch.frame["customer_key"].isna().tolist() == [False, True, True, False]
    assert batch.report.status_counts == {"Cancelled": 1, "Completed": 3}
    ledger: list[clean.LedgerEntry] = []
    kept = clean.apply_rules(batch.frame, ledger)
    assert [(e.rule, e.rows_removed) for e in ledger][:2] == [
        ("R1_unattributed", 2),
        ("R2_status", 0),
    ]
    assert kept["order_id"].tolist() == ["A001", "A004"]


def test_t1_12_without_empty_the_marker_is_hashed_as_a_username(synthetic_cfg):
    """SD-104: the option is set per column map; a map without it reads `#N/A` as text."""
    folder = files.raw_folder(synthetic_cfg)
    files.write_csv(folder / "orders.csv", files.rows([files.record("A001", "#N/A")]))
    batch = loaders.intake(synthetic_cfg, files.column_map(), files.status_map())
    assert batch.frame["customer_key"].notna().all()


@pytest.mark.parametrize(
    ("field", "spec", "message"),
    [
        ("order_status", {"source": files.STATUS, "empty": ["#N/A"]}, "only on username"),
        ("username", {"source": files.USERNAME, "empty": [""]}, "must not be blank"),
        ("username", {"source": files.USERNAME, "empty": [" #N/A"]}, "without spaces"),
        ("username", {"source": files.USERNAME, "empty": []}, "at least 1 item"),
    ],
)
def test_t1_12_the_empty_option_is_refused_outside_its_rule(field, spec, message):
    """SD-104: `empty` is an option of the username field only, with trimmed, non-blank markers."""
    with pytest.raises(ValueError, match=message):
        files.column_map(**{field: spec})


def test_t1_12_a_map_without_empty_keeps_its_resolved_form():
    """SD-104: `empty` is written into the resolved config only when a map sets it, so the
    configuration hash of every dataset whose map does not use it stays as it was (SD-23)."""
    plain = config.load_column_map("shopee_order_report").model_dump(mode="json")
    assert all("empty" not in spec for spec in plain["fields"].values())
    marked = files.column_map(username={"source": files.USERNAME, "empty": ["#N/A"]})
    assert marked.model_dump(mode="json")["fields"]["username"]["empty"] == ["#N/A"]
