"""T1.16: two orders by one customer on one day give one occasion with n_orders = 2; an
order-level voucher repeated on three lines counts once; is_discounted follows any nonzero
discount field.

Most tests use line items built by hand to the canonical frame contract (FRAMES.md Section
1) as cleaning leaves them, with `line_no`. They also cover the S1.5 decisions in
DECISIONS.md: SD-4 subtracts the seller-funded discounts reported per order once (H-10), the
D1.1 list names them (SD-72), an order at 0 or less after SD-4 is removed under R4 before R5
(SD-71), and an order whose lines disagree is refused (SD-73). The tests
that pass a cleaning ledger need `stage1.clean` from S1.4 and skip until it is on main. The
last test runs the S1.2 export through the loader, cleaning, R5 and the occasions.
"""

from __future__ import annotations

import logging
import sqlite3

import pandas as pd
import pytest
from helpers import files
from synthetic import shopee_like

from clvpipe.core import config, db
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import features, loaders, months, occasions
from clvpipe.stage1.loaders import cdnow

KEY_A = "a" * 64
KEY_B = "b" * 64
KEY_C = "c" * 64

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
ALL_ORDER = dict.fromkeys(occasions.DISCOUNT_FIELDS, "order")
# The occasions columns of the CDNOW loader on main, so S1.7 reads one frame shape from both
# (SD-74).
OCCASION_COLUMNS = list(cdnow._OCCASION_COLUMNS)


def _lines(*rows: dict) -> pd.DataFrame:
    """Line items as `clean.apply_rules` returns them: completed, positive, with `line_no`."""
    out = []
    numbers: dict[str, int] = {}
    for row in rows:
        oid = row["order_id"]
        numbers[oid] = numbers.get(oid, 0) + 1
        base = dict.fromkeys(TEXT) | dict.fromkeys(INTS, pd.NA)
        base |= {"customer_key": KEY_A, "order_status": "completed", "quantity": 1}
        base |= {"line_no": numbers[oid]} | row
        out.append(base)
    df = pd.DataFrame(out, columns=[*TEXT, *INTS, "line_no"])
    df[TEXT] = df[TEXT].astype(object).where(df[TEXT].notna(), None)
    df[INTS] = df[INTS].astype("Int64")
    df["line_no"] = df["line_no"].astype("int64")
    df.attrs["money_levels"] = {"line_net_value": "line", **ALL_ORDER}
    return df


def _row(oid: str, ts: str, value: int, key: str = KEY_A, **money: int) -> dict:
    return {
        "order_id": oid,
        "customer_key": key,
        "order_timestamp": ts,
        "line_net_value": value,
    } | money


def _header(*rows: dict, levels: dict | None = None) -> pd.DataFrame:
    li = _lines(*rows)
    return occasions.build_order_header(li, levels or li.attrs["money_levels"])


# -- order_header ------------------------------------------------------------------------


def test_t1_16_an_order_level_voucher_repeated_on_three_lines_counts_once() -> None:
    oh = _header(
        _row("O1", "2024-03-01T10:00:00", 500, platform_voucher_value=3000),
        _row("O1", "2024-03-01T10:00:00", 700, platform_voucher_value=3000),
        _row("O1", "2024-03-01T10:00:00", 800, platform_voucher_value=3000),
    )
    assert len(oh) == 1
    o = oh.iloc[0]
    assert (o["n_lines"], o["platform_voucher_minor"]) == (3, 3000)
    # A platform voucher does not reduce the seller's value (D1.1).
    assert o["value_minor"] == 2000


def test_t1_16_a_line_level_seller_discount_is_summed_and_subtracted_once() -> None:
    levels = {**ALL_ORDER, "seller_voucher_value": "line", "platform_voucher_value": "line"}
    oh = _header(
        _row("O1", "2024-03-01T10:00:00", 500, seller_voucher_value=50, platform_voucher_value=9),
        _row("O1", "2024-03-01T10:00:00", 700, seller_voucher_value=70, platform_voucher_value=9),
        levels=levels,
    )
    # line_net_value is price times quantity (FRAMES.md rule 7), so every seller-funded field
    # is subtracted at the order, whatever its level (SD-72); a platform voucher never is.
    o = oh.iloc[0]
    assert (o["seller_voucher_minor"], o["platform_voucher_minor"]) == (120, 18)
    assert o["value_minor"] == 1200 - 120


def test_t1_16_seller_funded_order_discounts_are_subtracted_once() -> None:
    oh = _header(
        _row(
            "O1", "2024-03-01T10:00:00", 5000, seller_voucher_value=1000, bundle_discount_value=500
        ),
        _row(
            "O1", "2024-03-01T10:00:00", 3000, seller_voucher_value=1000, bundle_discount_value=500
        ),
        _row("O2", "2024-03-02T10:00:00", 4000, coin_cashback_value=300, card_discount_value=900),
    )
    by_id = oh.set_index("order_id")["value_minor"]
    # SD-4 and the D1.1 list: seller voucher, seller bundle and seller-absorbed coin cashback
    # are subtracted once per order; the card discount is not.
    assert by_id["O1"] == 8000 - 1000 - 500
    assert by_id["O2"] == 4000 - 300


@pytest.mark.parametrize("field", list(occasions.DISCOUNT_FIELDS))
def test_t1_16_is_discounted_follows_any_nonzero_discount_field(field: str) -> None:
    oh = _header(
        _row("O1", "2024-03-01T10:00:00", 5000, **{field: 100}),
        _row("O2", "2024-03-01T11:00:00", 5000, **{field: 0}),
        _row("O3", "2024-03-01T12:00:00", 5000),
    )
    assert oh.set_index("order_id")["is_discounted"].to_dict() == {"O1": 1, "O2": 0, "O3": 0}


def _schema_columns(table: str) -> list[str]:
    """The columns of `table` in the shipped Stage 1 schema, in declared order."""
    conn = sqlite3.connect(":memory:")
    try:
        db.migrate(conn, [1])
        return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
    finally:
        conn.close()


def test_t1_16_order_header_columns_follow_the_schema() -> None:
    # Read from the schema that ships, not from occasions.ORDER_HEADER_COLUMNS, so a change to
    # either side fails here; the writer adds run_id.
    oh = _header(_row("O1", "2024-03-01T23:58:00", 500))
    assert list(oh.columns) == [c for c in _schema_columns("order_header") if c != "run_id"]
    o = oh.iloc[0]
    assert (o["order_ts"], o["order_date"]) == ("2024-03-01T23:58:00", "2024-03-01")
    assert oh["value_minor"].dtype == "int64"


def test_t1_16_a_field_the_map_lacks_counts_as_0() -> None:
    li = _lines(_row("O1", "2024-03-01T10:00:00", 500))
    oh = occasions.build_order_header(li, {"line_net_value": "line"})
    assert oh.iloc[0][list(occasions.MINOR_COLUMNS.values())].tolist() == [0, 0, 0, 0, 0]


@pytest.mark.parametrize(
    ("rows", "words"),
    [
        (
            [_row("O1", "2024-03-01T10:00:00", 5), _row("O1", "2024-03-01T10:00:00", 5, KEY_B)],
            "customer",
        ),
        (
            [_row("O1", "2024-03-01T10:00:00", 5), _row("O1", "2024-03-02T10:00:00", 5)],
            "more than one local day",
        ),
        (
            # Twenty seconds apart but across midnight: the rule is the day, not a gap.
            [_row("O1", "2024-03-31T23:59:50", 5), _row("O1", "2024-04-01T00:00:10", 5)],
            "more than one local day",
        ),
        (
            [
                _row("O1", "2024-03-01T10:00:00", 5, seller_voucher_value=100),
                _row("O1", "2024-03-01T10:00:00", 5, seller_voucher_value=90),
            ],
            "seller_voucher_value",
        ),
    ],
)
def test_t1_16_an_order_whose_lines_disagree_is_refused(rows: list, words: str) -> None:
    with pytest.raises(IntegrityFailure, match=words):
        _header(*rows)


@pytest.mark.parametrize(
    "times",
    [
        ("2024-03-01T10:02:00", "2024-03-01T10:00:00"),
        ("2024-03-01T10:00:00", "2024-03-01T10:02:00"),
    ],
)
def test_t1_16_an_order_with_two_times_on_one_day_takes_the_earliest(times: tuple) -> None:
    # Online Retail II stamps some invoice lines a minute or two apart (SD-73, revised).
    oh = _header(_row("O1", times[0], 500), _row("O1", times[1], 700), _row("O2", times[1], 9))
    o = oh.set_index("order_id").loc["O1"]
    assert (o["order_ts"], o["order_date"]) == ("2024-03-01T10:00:00", "2024-03-01")
    assert (o["n_lines"], o["value_minor"]) == (2, 1200)


def test_t1_16_orders_with_two_times_are_logged_as_counts(caplog) -> None:
    with caplog.at_level(logging.INFO, logger="clvpipe.stage1.occasions"):
        _header(
            _row("O1", "2024-03-01T10:00:00", 5),
            _row("O1", "2024-03-01T10:02:00", 5),
            _row("O2", "2024-03-01T11:00:00", 5),
            _row("O2", "2024-03-01T11:00:30", 5),
            _row("O3", "2024-03-01T12:00:00", 5),
        )
    assert "2 orders hold more than one time on one day; largest gap 120 s" in caplog.text
    assert "O1" not in caplog.text and "O2" not in caplog.text


def test_t1_16_an_order_with_one_time_logs_no_gap(caplog) -> None:
    with caplog.at_level(logging.INFO, logger="clvpipe.stage1.occasions"):
        _header(_row("O1", "2024-03-01T10:00:00", 5), _row("O1", "2024-03-01T10:00:00", 5))
    assert "0 orders hold more than one time on one day; largest gap 0 s" in caplog.text


def test_t1_16_a_discount_with_values_but_no_level_is_refused() -> None:
    li = _lines(_row("O1", "2024-03-01T10:00:00", 500, seller_voucher_value=100))
    with pytest.raises(IntegrityFailure, match="seller_voucher_value"):
        occasions.build_order_header(li, {"line_net_value": "line"})


# -- occasions ---------------------------------------------------------------------------


def test_t1_16_two_orders_by_one_customer_on_one_day_give_one_occasion() -> None:
    oh = _header(
        _row("O1", "2023-03-14T10:05:00", 500, platform_voucher_value=100),
        _row("O2", "2023-03-14T16:40:00", 700),
        _row("O2", "2023-03-14T16:40:00", 300),
    )
    occ = occasions.build_occasions(oh)
    assert len(occ) == 1
    o = occ.iloc[0]
    assert (o["n_orders"], o["n_orders_discounted"], o["value_minor"]) == (2, 1, 1500)
    assert o["platform_voucher_minor"] == 100


def test_t1_16_a_customer_day_is_a_local_calendar_day() -> None:
    # Created at 23:58 and 00:04 the next morning, local time (D1.5, D1.14): two days.
    oh = _header(
        _row("O1", "2022-10-31T23:58:00", 500),
        _row("O2", "2022-11-01T00:04:00", 500),
    )
    occ = occasions.build_occasions(oh)
    assert occ["occasion_date"].tolist() == [pd.Timestamp("2022-10-31"), pd.Timestamp("2022-11-01")]


def test_t1_16_occasion_ids_follow_date_then_customer() -> None:
    oh = _header(
        _row("O1", "2024-03-02T09:00:00", 500, KEY_A),
        _row("O2", "2024-03-01T09:00:00", 500, KEY_C),
        _row("O3", "2024-03-01T18:00:00", 500, KEY_B),
        _row("O4", "2024-03-02T08:00:00", 500, KEY_B),
    )
    occ = occasions.build_occasions(oh.iloc[::-1])
    got = list(
        zip(occ["occasion_id"], occ["occasion_date"].dt.day, occ["customer_key"], strict=True)
    )
    assert got == [(1, 1, KEY_B), (2, 1, KEY_C), (3, 2, KEY_A), (4, 2, KEY_B)]


def test_t1_16_occasion_columns_match_the_cdnow_loader() -> None:
    occ = occasions.build_occasions(_header(_row("O1", "2024-03-01T10:00:00", 500)))
    assert list(occ.columns) == OCCASION_COLUMNS
    assert pd.api.types.is_datetime64_dtype(occ["occasion_date"])
    assert occ["occasion_date"].dt.tz is None
    assert (occ["occasion_date"] == occ["occasion_date"].dt.normalize()).all()
    assert all(
        occ[c].dtype == "int64"
        for c in OCCASION_COLUMNS
        if c not in ("customer_key", "occasion_date")
    )


def test_t1_16_occasions_pass_the_s1_6_input_check() -> None:
    oh = _header(
        _row("O1", "2024-01-05T10:00:00", 500, KEY_A),
        _row("O2", "2024-02-05T10:00:00", 700, KEY_A),
        _row("O3", "2024-01-20T10:00:00", 900, KEY_B),
    )
    rfm = features.rfm_t(occasions.build_occasions(oh), "2024-03-31", minor_unit_exp=2)
    assert len(rfm) == 2


def test_t1_16_build_occasions_refuses_an_order_at_0_or_less() -> None:
    oh = _header(_row("O1", "2024-03-01T10:00:00", 500, seller_voucher_value=500))
    with pytest.raises(IntegrityFailure, match="R4"):
        occasions.build_occasions(oh)


# -- R4 for orders (SD-71) -----------------------------------------------------------------


def _cleaned(*rows: dict) -> tuple[pd.DataFrame, list]:
    clean = pytest.importorskip("clvpipe.stage1.clean")  # S1.4, pull request 15
    ledger: list = []
    raw = _lines(*rows).drop(columns="line_no")
    raw["_src_file"] = 0
    raw["_src_sheet"] = None
    raw["_src_row"] = range(2, len(raw) + 2)
    return clean.apply_rules(raw, ledger), ledger


def test_t1_16_r4_for_orders_uses_the_r4_name_of_clean() -> None:
    clean = pytest.importorskip("clvpipe.stage1.clean")
    assert clean.RULE_NAMES[3] == occasions.R4


def test_t1_16_r4_removes_an_order_at_0_or_less_after_sd_4(caplog) -> None:
    li, ledger = _cleaned(
        _row("FREE", "2024-03-01T10:00:00", 400, seller_voucher_value=1000),
        _row("FREE", "2024-03-01T10:00:00", 600, seller_voucher_value=1000),
        _row("ONE", "2024-03-01T11:00:00", 1001, KEY_B, seller_voucher_value=1000),
        _row("PAID", "2024-03-02T10:00:00", 500, KEY_C),
    )
    oh = occasions.build_order_header(li, li.attrs["money_levels"])
    before = ledger[3]
    with caplog.at_level(logging.INFO, logger="clvpipe.stage1.occasions"):
        li2, oh2 = occasions.apply_r4_orders(li, oh, ledger)
    assert sorted(oh2["order_id"]) == ["ONE", "PAID"]
    assert sorted(set(li2["order_id"])) == ["ONE", "PAID"]
    assert len(ledger) == 4 and ledger[3].rule == "R4_non_positive"
    assert ledger[3].rows_removed == before.rows_removed + 2
    assert ledger[3].rows_out == len(li2) == 2
    assert "FREE" not in caplog.text and "1 order" in caplog.text


def test_t1_16_r4_for_orders_keeps_the_ledger_chained_through_r5() -> None:
    clean = pytest.importorskip("clvpipe.stage1.clean")
    li, ledger = _cleaned(
        _row("FREE", "2024-03-01T10:00:00", 400, seller_voucher_value=400),
        _row("MAR", "2024-03-05T10:00:00", 500, KEY_B),
        _row("APR", "2024-04-05T10:00:00", 500, KEY_C),
    )
    oh = occasions.build_order_header(li, li.attrs["money_levels"])
    li, oh = occasions.apply_r4_orders(li, oh, ledger)
    li = clean.apply_r5(li, ledger, ["2024-03"])
    clean.check_ledger(ledger, len(li))
    assert [e.rows_out for e in ledger] == [3, 3, 3, 2, 1]
    assert li["order_id"].tolist() == ["MAR"]


def test_t1_16_r4_for_orders_needs_the_ledger_of_apply_rules() -> None:
    li, ledger = _cleaned(_row("O1", "2024-03-01T10:00:00", 500))
    oh = occasions.build_order_header(li, li.attrs["money_levels"])
    with pytest.raises(IntegrityFailure, match="R4"):
        occasions.apply_r4_orders(li, oh, ledger[:3])
    with pytest.raises(IntegrityFailure, match="R4"):
        occasions.apply_r4_orders(li.iloc[:0], oh, ledger)


def test_t1_16_r4_for_orders_removes_nothing_when_every_order_is_positive() -> None:
    li, ledger = _cleaned(_row("O1", "2024-03-01T10:00:00", 500, seller_voucher_value=499))
    oh = occasions.build_order_header(li, li.attrs["money_levels"])
    before = list(ledger)
    li2, oh2 = occasions.apply_r4_orders(li, oh, ledger)
    assert ledger == before
    assert len(li2) == len(oh2) == 1


# -- the S1.2 export ------------------------------------------------------------------------


def test_t1_16_the_s1_2_export_gives_its_planted_occasions(synthetic_cfg, make_cfg) -> None:
    clean = pytest.importorskip("clvpipe.stage1.clean")
    folder = files.raw_folder(synthetic_cfg)
    manifest = shopee_like.build(7, folder)
    batch = loaders.intake(
        synthetic_cfg,
        config.load_column_map(synthetic_cfg.column_map),
        config.load_status_map(synthetic_cfg.status_map),
    )
    # Observed coverage reads every parsed order date, before cleaning (SD-78).
    cfg = make_cfg("synthetic_obs", "synthetic", coverage_basis="observed")
    days = months.observed_dates(batch.frame)
    ledger: list = []
    li = clean.apply_rules(batch.frame, ledger)
    oh = occasions.build_order_header(li, li.attrs["money_levels"])
    li, oh = occasions.apply_r4_orders(li, oh, ledger)
    complete = months.complete_months(months.coverage(cfg, days), cfg.timezone)
    assert complete == manifest["complete_months"]
    li = clean.apply_r5(li, ledger, complete)
    oh = oh[oh["order_id"].isin(set(li["order_id"]))]
    clean.check_ledger(ledger, len(li))
    occ = occasions.build_occasions(oh)
    cases = manifest["edge_cases"]

    same_day = oh[oh["order_id"].isin(cases["same_day_repeat"])]
    assert len(same_day) == 2
    row = occ[occ["customer_key"] == same_day["customer_key"].iloc[0]]
    row = row[row["occasion_date"] == pd.Timestamp("2023-03-14")]
    assert row["n_orders"].tolist() == [2]

    voucher = li[li["order_id"].isin(cases["order_level_voucher"])]
    once = voucher.groupby("order_id")["platform_voucher_value"].first()
    got = oh.set_index("order_id").loc[once.index, "platform_voucher_minor"]
    assert (got == once.astype("int64")).all()
    assert (voucher.groupby("order_id").size() > 1).any()

    assert occ["n_orders"].sum() == len(oh)
    assert occ["value_minor"].sum() == oh["value_minor"].sum()
    assert {f"{d:%Y-%m}" for d in occ["occasion_date"]} <= set(complete)
    assert occ["occasion_id"].tolist() == list(range(1, len(occ) + 1))
