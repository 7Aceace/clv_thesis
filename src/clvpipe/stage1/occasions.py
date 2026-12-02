"""Line items to orders, R4 for orders, and orders to customer-day occasions.

`build_order_header` groups the cleaned line items by `order_id` (Table 3.1). Its
`value_minor` is the sum of the line values less every seller-funded discount, each taken
once, whatever its level (D1.1, SD-4, SD-72). `apply_r4_orders` removes an order at 0 or
less after that subtraction under R4, before R5, and counts its lines in the one R4 ledger
entry (SD-71). `build_occasions` groups the orders by customer and local calendar day (D1.5)
and numbers the occasions by date, then customer. Log lines carry counts only, never a row
value.

The order of a run: coverage from the parsed order dates (`months.observed_dates`, SD-78),
`clean.apply_rules`, `build_order_header`, `apply_r4_orders`, complete months,
`clean.apply_r5`, the orders whose lines R5 kept, then `build_occasions`. The S1.9b runner
chains them.

Basis: Table 3.1; Section 3.2.3; Section 3.2.5; Stage 1 SPEC Section 4.6, which K-8 departs
from; D1.1; D1.5; D1.13; SD-4; SD-72.
"""

from __future__ import annotations

import logging
from collections.abc import Mapping

import numpy as np
import pandas as pd

from clvpipe.core.errors import IntegrityFailure

log = logging.getLogger(__name__)

DISCOUNT_FIELDS = (
    "platform_voucher_value",
    "seller_voucher_value",
    "bundle_discount_value",
    "coin_cashback_value",
    "card_discount_value",
)
MINOR_COLUMNS = {f: f.removesuffix("_value") + "_minor" for f in DISCOUNT_FIELDS}
# Seller voucher, seller bundle and seller-absorbed coin cashback (Stage 1 SPEC, D1.1).
# Platform vouchers and card discounts do not reduce the seller's value.
SELLER_FUNDED = ("seller_voucher_value", "bundle_discount_value", "coin_cashback_value")
ORDER_HEADER_COLUMNS = (
    "order_id",
    "customer_key",
    "order_ts",
    "order_date",
    "n_lines",
    "value_minor",
    *MINOR_COLUMNS.values(),
    "is_discounted",
)
OCCASION_COLUMNS = (
    "occasion_id",
    "customer_key",
    "occasion_date",
    "value_minor",
    "n_orders",
    "n_orders_discounted",
    *MINOR_COLUMNS.values(),
)
R4 = "R4_non_positive"  # the name in clean.RULE_NAMES (S1.4)
_INTS = ["n_lines", "value_minor", *MINOR_COLUMNS.values(), "is_discounted"]


def _check_one_customer_and_day(li: pd.DataFrame) -> None:
    """Refuse an order whose lines name more than one customer or fall on more than one day.

    Lines of one order may carry different times on one local day: Online Retail II stamps 64
    invoices up to two minutes apart. Every later step reads only an order's date or month
    (occasions, R5, the splits, `rfm_t`), so one day per order keeps whole orders together
    under R5 (SD-69) and on one side of every cutoff. One counts-only log line gives the
    number of orders with more than one time and the largest gap inside one order, so two
    orders that share an ID on one day stay visible. A timestamp is local naive text, so its
    first ten characters are its local day.

    Basis: Table 3.1; Section 3.2.5; D1.5; D1.14; SD-69; SD-73.
    """
    customers = li["customer_key"].groupby(li["order_id"]).nunique(dropna=False)
    spread = int((customers > 1).sum())
    if spread:
        raise IntegrityFailure("order_header", f"{spread} orders hold more than one customer")
    day = li["order_timestamp"].str.slice(0, 10)
    spread = int((day.groupby(li["order_id"]).nunique(dropna=False) > 1).sum())
    if spread:
        raise IntegrityFailure(
            "order_header", f"{spread} orders hold lines on more than one local day"
        )
    stamp = pd.to_datetime(li["order_timestamp"], format="%Y-%m-%dT%H:%M:%S")
    grouped = stamp.groupby(li["order_id"])
    several = int((grouped.nunique() > 1).sum())
    gap = int((grouped.max() - grouped.min()).max().total_seconds())
    log.info(
        "order_header: %d orders hold more than one time on one day; largest gap %d s",
        several,
        gap,
    )


def build_order_header(li: pd.DataFrame, level_map: Mapping[str, str]) -> pd.DataFrame:
    """Group cleaned line items into orders, one row per `order_id`, sorted by `order_id`.

    A discount field with level `order` repeats one value on every line of the order and is
    taken once; a field with level `line` is summed. A field the column map lacks is 0.
    `value_minor` is the sum of `line_net_value`, which is price times quantity (FRAMES.md
    rule 7), less each seller-funded field (`SELLER_FUNDED`) as taken, whatever its level.
    `is_discounted` is 1 when any of the five fields is nonzero. Every line of an order must
    name one customer and fall on one local day, and every line must hold the same value of
    an order-level field; otherwise the order is refused (SD-73). `order_ts` is the earliest
    time of the order's lines. Orders at 0 or less are kept here; `apply_r4_orders` removes
    them.

    Basis: Table 3.1; Stage 1 SPEC Section 4.6 with K-8; Section 1.4; D1.1; D1.13; SD-4;
    SD-72; SD-73.
    """
    if li.empty:
        return _empty(
            ORDER_HEADER_COLUMNS, text=("order_id", "customer_key", "order_ts", "order_date")
        )
    _check_one_customer_and_day(li)
    by_order = li.groupby("order_id", sort=True)
    out = by_order.agg(
        customer_key=("customer_key", "first"),
        order_ts=("order_timestamp", "min"),
        n_lines=("order_id", "size"),
        line_total=("line_net_value", "sum"),
    )
    out["order_date"] = out["order_ts"].str.slice(0, 10)
    subtract = pd.Series(0, index=out.index, dtype="int64")
    for field in DISCOUNT_FIELDS:
        cells = li[field].fillna(0).astype("int64")
        level = level_map.get(field)
        if level == "order":
            spread = int((cells.groupby(li["order_id"]).nunique() > 1).sum())
            if spread:
                raise IntegrityFailure(
                    "order_header",
                    f"{spread} orders hold more than one {field} on their lines; a field of "
                    "level order repeats one value on every line (SD-73)",
                )
            taken = cells.groupby(li["order_id"]).first()
        elif level == "line":
            taken = cells.groupby(li["order_id"]).sum()
        elif level is None and not cells.any():
            taken = pd.Series(0, index=out.index, dtype="int64")
        else:
            raise IntegrityFailure("order_header", f"{field} holds values but has level {level!r}")
        taken = taken.reindex(out.index).astype("int64")
        if field in SELLER_FUNDED:
            subtract = subtract + taken
        out[MINOR_COLUMNS[field]] = taken
    out["value_minor"] = out["line_total"].astype("int64") - subtract
    out["is_discounted"] = (out[list(MINOR_COLUMNS.values())] > 0).any(axis=1).astype("int64")
    out = out.reset_index()
    return out.loc[:, list(ORDER_HEADER_COLUMNS)].astype(dict.fromkeys(_INTS, "int64"))


def apply_r4_orders(
    li: pd.DataFrame, oh: pd.DataFrame, ledger: list
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Remove the orders at 0 or less after SD-4 and their lines, counted under R4.

    `li` and `ledger` are what `clean.apply_rules` returned, and `oh` is
    `build_order_header(li, ...)`. The schema keeps one ledger row per rule, so the removed
    lines are added to the R4 entry, which must be the last; R5 then reads the rows this
    leaves. The ledger is changed in place only when an order is removed.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R4); H-10; SD-4; SD-71.
    """
    if len(ledger) != 4 or ledger[-1].rule != R4 or ledger[-1].rows_out != len(li):
        raise IntegrityFailure(
            "cleaning_ledger",
            f"R4 for orders needs the four entries of apply_rules ending at {len(li)} rows",
        )
    if set(oh["order_id"]) != set(li["order_id"]):
        raise IntegrityFailure("order_header", "R4 for orders needs the orders of these line items")
    bad = oh["value_minor"].le(0).to_numpy(dtype=bool)
    if not bad.any():
        return li, oh
    drop = li["order_id"].isin(set(oh.loc[bad, "order_id"])).to_numpy(dtype=bool)
    ledger[-1] = ledger[-1]._replace(rows_removed=ledger[-1].rows_removed + int(drop.sum()))
    log.info(
        "%s removed %d orders at or below 0 after SD-4 (%d lines)",
        R4,
        int(bad.sum()),
        int(drop.sum()),
    )
    kept = li.loc[~drop].reset_index(drop=True)
    kept.attrs = dict(li.attrs)
    return kept, oh.loc[~bad].reset_index(drop=True)


def build_occasions(oh: pd.DataFrame) -> pd.DataFrame:
    """Group orders by (`customer_key`, `order_date`) into customer-day occasions.

    `value_minor` and the five discount columns are sums, `n_orders` counts the orders and
    `n_orders_discounted` those with `is_discounted`. `occasion_date` is the local order date
    at midnight. `occasion_id` runs from 1 after sorting by (`occasion_date`,
    `customer_key`). The columns are those of the CDNOW loader's occasions (SD-74). An order
    at 0 or less is refused, because `apply_r4_orders` removes it first.

    Basis: Section 3.2.5; Stage 1 SPEC Section 4.6; D1.5; Equation 17; SD-71; SD-74.
    """
    low = int(oh["value_minor"].le(0).sum())
    if low:
        raise IntegrityFailure(
            "orders", f"{low} orders are at 0 or less; R4 for orders removes them first"
        )
    if oh.empty:
        return _empty(OCCASION_COLUMNS, text=("customer_key",), dates=("occasion_date",))
    frame = oh.assign(occasion_date=pd.to_datetime(oh["order_date"], format="%Y-%m-%d"))
    sums = {c: (c, "sum") for c in MINOR_COLUMNS.values()}
    out = (
        frame.groupby(["customer_key", "occasion_date"], sort=False)
        .agg(
            value_minor=("value_minor", "sum"),
            n_orders=("order_id", "size"),
            n_orders_discounted=("is_discounted", "sum"),
            **sums,
        )
        .reset_index()
        .sort_values(["occasion_date", "customer_key"], kind="mergesort")
        .reset_index(drop=True)
    )
    out["occasion_id"] = np.arange(1, len(out) + 1, dtype="int64")
    ints = [c for c in OCCASION_COLUMNS if c not in ("customer_key", "occasion_date")]
    return out.loc[:, list(OCCASION_COLUMNS)].astype(dict.fromkeys(ints, "int64"))


def _empty(
    columns: tuple[str, ...], *, text: tuple[str, ...], dates: tuple[str, ...] = ()
) -> pd.DataFrame:
    """Return a frame with no rows and the columns and types of a full one.

    An empty input still hands S1.6 and S1.7 the frame shape of `FRAMES.md` Section 5.

    Basis: H-11; SD-74.
    """

    def dtype(c: str) -> str:
        """Return the in-memory type of column `c`: text, a zone-less date, or `int64`.

        Basis: SD-74; FRAMES.md Section 5.
        """
        return "object" if c in text else "datetime64[ns]" if c in dates else "int64"

    return pd.DataFrame({c: pd.Series(dtype=dtype(c)) for c in columns})
