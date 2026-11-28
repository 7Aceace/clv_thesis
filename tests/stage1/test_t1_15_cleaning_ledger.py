"""T1.15: the ledger rows chain, each rule removes exactly its planted rows, and the last
rows_out equals the rows that leave cleaning.

The frame is built by hand to the canonical frame contract (FRAMES.md Section 1), so these
tests do not wait for the S1.3 loader. Each planted row is named by its (_src_file, _src_row)
pair, which no rule reads for anything but R3's keep-first order. The run over the S1.2
fixture is added once S1.3 is on main.
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

import pandas as pd
import pytest

from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import clean

SCHEMA = Path(__file__).resolve().parents[2] / "docs" / "stages" / "stage1" / "schema.sql"
KEY_A = "a" * 64
KEY_B = "b" * 64

TEXT = [
    "order_id",
    "customer_key",
    "order_timestamp",
    "order_status",
    "sku_id",
    "product_category",
    "delivery_province",
    "order_completed_timestamp",
]
INTS = [
    "quantity",
    "line_net_value",
    "returned_quantity",
    "platform_voucher_value",
    "seller_voucher_value",
    "bundle_discount_value",
    "coin_cashback_value",
    "card_discount_value",
]
COLUMNS = [
    "order_id",
    "customer_key",
    "order_timestamp",
    "order_status",
    "quantity",
    "line_net_value",
    "sku_id",
    "product_category",
    "returned_quantity",
    "platform_voucher_value",
    "seller_voucher_value",
    "bundle_discount_value",
    "coin_cashback_value",
    "card_discount_value",
    "delivery_province",
    "order_completed_timestamp",
    "_src_file",
    "_src_sheet",
    "_src_row",
]


def _line(src: tuple[int, int], **fields: object) -> dict[str, object]:
    row: dict[str, object] = {
        "order_id": "250115AAA001",
        "customer_key": KEY_A,
        "order_timestamp": "2025-01-15T12:00:00",
        "order_status": "completed",
        "quantity": 1,
        "line_net_value": 25000,
        "sku_id": "SKU-1",
        "product_category": None,
        "returned_quantity": 0,
        "platform_voucher_value": 0,
        "seller_voucher_value": 0,
        "bundle_discount_value": pd.NA,
        "coin_cashback_value": pd.NA,
        "card_discount_value": pd.NA,
        "delivery_province": None,
        "order_completed_timestamp": None,
        "_src_file": src[0],
        "_src_sheet": "Orders",
        "_src_row": src[1],
    }
    row.update(fields)
    return row


def _frame(lines: list[dict[str, object]]) -> pd.DataFrame:
    df = pd.DataFrame(lines, columns=COLUMNS)
    for col in TEXT:
        df[col] = df[col].astype(object).where(df[col].notna(), None)
    for col in INTS:
        df[col] = df[col].astype("Int64")
    for col in ("_src_file", "_src_row"):
        df[col] = df[col].astype("int64")
    df.attrs["money_levels"] = {"line_net_value": "line"}
    return df


# Planted rows: (_src_file, _src_row) -> the rule that must remove it, or None to keep it.
PLANTED: dict[tuple[int, int], str | None] = {
    (0, 2): None,  # order A1, first line
    (0, 3): None,  # order A1, second line (another SKU)
    (0, 4): "R1_unattributed",  # empty order_id
    (0, 5): "R1_unattributed",  # empty username, other required cells empty too (SD-52)
    (0, 6): "R1_unattributed",  # an exact copy of (0, 5): R1 takes both, R3 sees neither
    (0, 7): "R2_status",  # removed status
    (0, 8): "R2_status",  # removed status and quantity 0: R2 comes first
    (0, 9): "R3_duplicate",  # duplicate of (0, 3) inside one file
    (0, 10): "R4_non_positive",  # quantity 0
    (0, 11): "R4_non_positive",  # line value below 0
    (0, 12): "R4_non_positive",  # line value 0
    (0, 13): None,  # order B1
    (1, 2): "R3_duplicate",  # duplicate of (0, 2) from an overlapping second export
    (1, 3): None,  # like (0, 2) but another SKU: not an exact duplicate, kept
}


def _planted_frame() -> pd.DataFrame:
    empty_buyer = {
        "customer_key": None,
        "order_timestamp": None,
        "order_status": None,
        "quantity": pd.NA,
        "line_net_value": pd.NA,
    }
    lines = [
        _line((0, 2)),
        _line((0, 3), sku_id="SKU-2"),
        _line((0, 4), order_id=None),
        _line((0, 5), **empty_buyer),
        _line((0, 6), **empty_buyer),
        _line((0, 7), order_id="250116AAA002", order_status="removed"),
        _line((0, 8), order_id="250116AAA003", order_status="removed", quantity=0),
        _line((0, 9), sku_id="SKU-2"),
        _line((0, 10), order_id="250117AAA004", quantity=0),
        _line((0, 11), order_id="250117AAA005", line_net_value=-500),
        _line((0, 12), order_id="250117AAA006", line_net_value=0),
        _line((0, 13), order_id="250118BBB001", customer_key=KEY_B),
        _line((1, 2)),
        _line((1, 3), sku_id="SKU-3"),
    ]
    return _frame(lines)


def _keys(df: pd.DataFrame) -> set[tuple[int, int]]:
    return set(zip(df["_src_file"], df["_src_row"], strict=True))


def _expected(rule: str | None) -> set[tuple[int, int]]:
    return {src for src, r in PLANTED.items() if r == rule}


def test_t1_15_ledger_rows_chain_and_balance() -> None:
    ledger: list = []
    out = clean.apply_rules(_planted_frame(), ledger)
    assert [e.seq for e in ledger] == [1, 2, 3, 4]
    assert ledger[0].rows_in == len(PLANTED)
    for before, after in zip(ledger, ledger[1:], strict=False):
        assert after.rows_in == before.rows_out
    for e in ledger:
        assert e.rows_out == e.rows_in - e.rows_removed
    assert ledger[-1].rows_out == len(out)


def test_t1_15_each_rule_removes_exactly_its_planted_rows() -> None:
    ledger: list = []
    out = clean.apply_rules(_planted_frame(), ledger)
    removed = {e.rule: e.rows_removed for e in ledger}
    for rule in clean.RULE_NAMES[:4]:
        assert removed[rule] == len(_expected(rule)), rule
    assert _keys(out) == _expected(None)


def test_t1_15_each_rule_mask_names_its_rows() -> None:
    df = _planted_frame()
    for rule, mask_of in clean.RULES:
        mask = mask_of(df)
        assert _keys(df[mask]) == _expected(rule), rule
        df = df[~mask]


def test_t1_15_rules_run_in_order_r1_to_r4() -> None:
    ledger: list = []
    clean.apply_rules(_planted_frame(), ledger)
    assert [e.rule for e in ledger] == list(clean.RULE_NAMES[:4])
    assert [name for name, _ in clean.RULES] == list(clean.RULE_NAMES[:4])


def test_t1_15_rule_names_match_the_schema_check() -> None:
    sql = SCHEMA.read_text(encoding="utf-8")
    check = re.search(r"CHECK \(rule IN \(([^)]*)\)\)", sql)
    assert check is not None
    names = tuple(re.findall(r"'([^']+)'", check.group(1)))
    assert names == clean.RULE_NAMES


def test_t1_15_entries_unpack_for_the_ledger_insert() -> None:
    ledger: list = []
    clean.apply_rules(_planted_frame(), ledger)
    # The insert loop of CORE_INTERFACE.md Section 4 unpacks four values from each entry.
    rows = [(rule, seq, n_in, n_removed, n_in - n_removed) for rule, seq, n_in, n_removed in ledger]
    assert [r[4] for r in rows] == [e.rows_out for e in ledger]


def test_t1_15_line_no_ranks_kept_lines_within_each_order() -> None:
    ledger: list = []
    out = clean.apply_rules(_planted_frame(), ledger)
    got = {
        src: n
        for src, n in zip(
            zip(out["_src_file"], out["_src_row"], strict=True), out["line_no"], strict=True
        )
    }
    assert got == {(0, 2): 1, (0, 3): 2, (1, 3): 3, (0, 13): 1}
    assert out["line_no"].dtype == "int64"


def test_t1_15_line_no_follows_source_order_not_frame_order() -> None:
    df = _planted_frame().iloc[::-1].reset_index(drop=True)
    out = clean.apply_rules(df, [])
    a1 = out[out["order_id"] == "250115AAA001"].sort_values("line_no")
    assert list(zip(a1["_src_file"], a1["_src_row"], strict=True)) == [(0, 2), (0, 3), (1, 3)]


def test_t1_15_r3_keeps_the_first_copy_in_source_order() -> None:
    df = _planted_frame().iloc[::-1].reset_index(drop=True)
    out = clean.apply_rules(df, [])
    assert _keys(out) == _expected(None)


def test_t1_15_input_frame_is_left_unchanged() -> None:
    df = _planted_frame()
    before = df.copy()
    clean.apply_rules(df, [])
    pd.testing.assert_frame_equal(df, before)
    assert "line_no" not in df.columns


def test_t1_15_columns_and_attrs_carry_through() -> None:
    out = clean.apply_rules(_planted_frame(), [])
    assert list(out.columns) == [*COLUMNS, "line_no"]
    assert out.attrs["money_levels"] == {"line_net_value": "line"}
    assert out.index.tolist() == list(range(len(out)))


def test_t1_15_an_empty_frame_gives_four_zero_rows() -> None:
    ledger: list = []
    out = clean.apply_rules(_frame([]), ledger)
    assert len(out) == 0
    assert [(e.rows_in, e.rows_removed, e.rows_out) for e in ledger] == [(0, 0, 0)] * 4


def test_t1_15_a_ledger_that_already_holds_rows_is_refused() -> None:
    ledger: list = []
    clean.apply_rules(_planted_frame(), ledger)
    with pytest.raises(IntegrityFailure, match="cleaning_ledger"):
        clean.apply_rules(_planted_frame(), ledger)


def test_t1_15_the_log_holds_counts_only(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="clvpipe.stage1.clean"):
        clean.apply_rules(_planted_frame(), [])
    text = caplog.text
    assert "R1_unattributed" in text
    for value in (KEY_A, KEY_B, "250115AAA001", "SKU-1"):
        assert value not in text


def test_t1_15_r5_hook_removes_rows_outside_complete_months() -> None:
    lines = [
        _line((0, 2), order_timestamp="2024-12-31T23:30:00"),
        _line((0, 3), order_id="250101AAA002", order_timestamp="2025-01-01T00:00:00"),
        _line((0, 4), order_id="250131AAA003", order_timestamp="2025-01-31T23:59:59"),
        _line((0, 5), order_id="250201AAA004", order_timestamp="2025-02-01T08:00:00"),
    ]
    ledger: list = []
    df = clean.apply_rules(_frame(lines), ledger)
    out = clean.apply_r5(df, ledger, ["2025-01"])
    assert _keys(out) == {(0, 3), (0, 4)}
    last = ledger[-1]
    assert (last.rule, last.seq) == ("R5_outside_months", 5)
    assert (last.rows_in, last.rows_removed, last.rows_out) == (4, 2, 2)
    assert last.rows_in == ledger[-2].rows_out


def test_t1_15_r5_refuses_a_ledger_that_does_not_end_at_r4() -> None:
    df = clean.apply_rules(_planted_frame(), [])
    with pytest.raises(IntegrityFailure, match="cleaning_ledger"):
        clean.apply_r5(df, [], ["2025-01"])
    ledger: list = []
    clean.apply_rules(_planted_frame(), ledger)
    with pytest.raises(IntegrityFailure, match="cleaning_ledger"):
        clean.apply_r5(df.iloc[1:], ledger, ["2025-01"])


def test_t1_15_check_ledger_ties_the_last_rows_out_to_the_rows_written() -> None:
    ledger: list = []
    out = clean.apply_rules(_planted_frame(), ledger)
    clean.check_ledger(ledger, rows_written=len(out))
    with pytest.raises(IntegrityFailure, match="cleaning_ledger"):
        clean.check_ledger(ledger, rows_written=len(out) - 1)


def test_t1_15_check_ledger_refuses_a_broken_chain() -> None:
    ledger: list = []
    clean.apply_rules(_planted_frame(), ledger)
    broken = [*ledger[:2], ledger[2]._replace(rows_in=ledger[2].rows_in + 1), ledger[3]]
    with pytest.raises(IntegrityFailure, match="cleaning_ledger"):
        clean.check_ledger(broken, rows_written=ledger[-1].rows_out)
