"""Synthetic Shopee-like order export built from a seed.

A made-up Seller Centre order export that the Stage 1 tests run against, so no seller data is
needed on a development laptop. Every buyer, product and amount is invented, and usernames
carry the ``syn_`` prefix. Only the 60 column names are real: they are the header row of the
seller's export, copied character for character.

``build(seed, path)`` writes byte-identical files for the same seed on the same machine
(T1.08). One ``random.Random(seed)`` drives a fixed generation order; workbook properties and
the timestamps of every zip entry inside each ``.xlsx`` are fixed values, never the clock.

Files written into ``path`` (``FILES``, relative to ``path``). Only the two export workbooks
sit at the top, so a dataset folder read without recursion takes the export and nothing else.
The copy, the single-purpose fixtures and the manifest sit in ``fixtures/`` (SD-65; thesis
Section 3.2.2: no dataset is pooled with a copy of itself):

    shopee_like_a.xlsx                        window A, 15 Jun 2021 to 30 Jun 2023, two title rows
    shopee_like_b.xlsx                        window B, 1 May 2023 to 9 Jan 2025, two title rows
    fixtures/shopee_like.csv                  every order once, UTF-8 byte-order mark, semicolons
    fixtures/shopee_like_unknown_status.xlsx  separate fixture holding one unknown status value
    fixtures/shopee_like_missing_sku.xlsx     separate fixture without "SKU Reference No."
    fixtures/shopee_like_completed_only.xlsx  Completed orders only, so R2 removes nothing
    fixtures/manifest.json                    the order IDs or months behind each edge case

Edge cases (``EDGE_CASES``; Stage 1 SPEC Section 8 and the member plan, Section 3):

    multi_line_orders        orders with 2 to 4 lines
    same_day_repeat          one buyer with two orders on one day
    month_end_2330           orders at 23:30 on a month end, including the selection
                             cutoff (31 Dec 2022), the reporting cutoff (31 Dec 2023) and
                             31 Oct 2024, the day before a Nov to Dec peak window opens
    midnight_spanning        created at 23:58, paid at 00:04 the next day
    status_cancelled         non-completed statuses that R2 removes
    status_returned
    status_refunded
    status_unpaid
    status_in_transit
    unknown_status           only in shopee_like_unknown_status.xlsx
    overlap_window           orders inside both window A and window B, removed by R3
    duplicate_row            one line written twice inside file A, removed by R3
    order_level_voucher      a Shopee Voucher repeated on every line of a multi-line order,
                             the per-order pattern the seller confirmed
    zero_value_line          a line with Deal Price 0, removed by R4
    missing_username         an empty buyer username, removed by R1
    case_variant_usernames   syn_CaseBuyer and syn_casebuyer, kept apart under D1.3
    space_variant_usernames  "syn_spacebuyer " and "syn_spacebuyer", merged under D1.3
    peak_11_11               extra orders from 9 to 13 November every year
    peak_12_12               extra orders from 10 to 14 December every year
    peak_june_school         a smaller peak from 1 to 15 June (school opening)
    partial_first_month      June 2021 starts on the 15th, dropped by R5
    partial_last_month       January 2025 ends on the 9th, dropped by R5
    title_rows               two title rows above the header in both window files
    csv_bom_semicolon        shopee_like.csv
    complete_months          42 complete months, Jul 2021 to Dec 2024, so every split kind
                             of the long tier is exercised
    new_buyers_every_month   first orders in every complete month, so every holdout holds
                             buyers whose first purchase falls inside it
    missing_recommended_col  shopee_like_missing_sku.xlsx lacks "SKU Reference No."
    completed_with_partial_return  a Completed order with one returned unit
    completed_only_export    shopee_like_completed_only.xlsx

The status texts in ``STATUS`` are placeholders under the D1.2 default (Shopee "Completed"
only). They are replaced by the values of the seller's "Order Status" column once those are
listed, and ``config/status_maps/shopee.yaml`` lists each removed one. The seller's export
carries 0 in every seller voucher, bundle, coin cashback and card discount cell, so the
builder does too; only the Shopee Voucher carries amounts. Personal columns hold planted fake
values (``PLANTED_PREFIXES``) so the privacy tests can show they are never read.

Basis: Stage 1 SPEC Section 8, Sections 4.2 and 4.3 (Tables 3.3 and 3.4), Section 4.5 (rules
R1 to R5); D1.2; D1.3.
"""

from __future__ import annotations

import csv
import io
import json
import random
import re
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

from openpyxl import Workbook

HEADERS = [
    "Order ID",
    "Order Status",
    "Shipped by Advance Fulfilment",
    "Hot Listing",
    "Return / Refund Status",
    "Tracking Number*",
    "Shipping Option",
    "Shipment Method",
    "Estimated Ship Out Date",
    "Ship Time",
    "Order Creation Date",
    "Order Paid Time",
    "Parent SKU Reference No.",
    "Product Name",
    "SKU Reference No.",
    "Variation Name",
    "Original Price",
    "Deal Price",
    "Quantity",
    "Returned quantity",
    "Product Subtotal",
    "Total Discount(PHP)",
    "Price Discount(from Seller)(PHP)",
    "Shopee Rebate(PHP)",
    "SKU Total Weight",
    "Number of Items in Order",
    "Order Total Weight",
    "Seller Voucher(PHP)",
    "Coin Cashback Voucher Amount Sponsored by Seller",
    "Shopee Voucher(PHP)",
    "Bundle Deals Indicator(Y/N)",
    "Shopee Bundle Discount(PHP)",
    "Seller Bundle Discount(PHP)",
    "Shopee Coins Offset(PHP)",
    "Credit Card Discount Total(PHP)",
    "Products' Price Paid by Buyer (PHP)",
    "Buyer Paid Shipping Fee",
    "Shipping Rebate Estimate",
    "Reverse Shipping Fee",
    "Service Fee",
    "Grand Total",
    "Estimated Shipping Fee",
    "Username (Buyer)",
    "Receiver Name",
    "Phone Number",
    "Delivery Address",
    "Town",
    "District",
    "City",
    "Province",
    "Country",
    "Zip Code",
    "Remark from buyer",
    "Order Complete Time",
    "Note",
    "Invoice request type",
    "Invoice type",
    "Name",
    "Business number",
    "Address",
]

STATUS = {
    "completed": "Completed",
    "cancelled": "Cancelled",
    "returned": "Returned",
    "refunded": "Refunded",
    "unpaid": "Unpaid",
    "in_transit": "Shipping",
}
UNKNOWN_STATUS = "Pending Review"

EDGE_CASES = (
    "multi_line_orders",
    "same_day_repeat",
    "month_end_2330",
    "midnight_spanning",
    "status_cancelled",
    "status_returned",
    "status_refunded",
    "status_unpaid",
    "status_in_transit",
    "unknown_status",
    "overlap_window",
    "duplicate_row",
    "order_level_voucher",
    "zero_value_line",
    "missing_username",
    "case_variant_usernames",
    "space_variant_usernames",
    "peak_11_11",
    "peak_12_12",
    "peak_june_school",
    "partial_first_month",
    "partial_last_month",
    "title_rows",
    "csv_bom_semicolon",
    "complete_months",
    "new_buyers_every_month",
    "missing_recommended_col",
    "completed_with_partial_return",
    "completed_only_export",
)

FIXTURES_DIR = "fixtures"
FILES = (
    "shopee_like_a.xlsx",
    "shopee_like_b.xlsx",
    "fixtures/shopee_like.csv",
    "fixtures/shopee_like_unknown_status.xlsx",
    "fixtures/shopee_like_missing_sku.xlsx",
    "fixtures/shopee_like_completed_only.xlsx",
    "fixtures/manifest.json",
)

PLANTED_PREFIXES = {
    "Receiver Name": "SYN Receiver ",
    "Phone Number": "0900",
    "Delivery Address": "SYN Address ",
}

COVER_START = datetime(2021, 6, 15, 0, 0)
COVER_END = datetime(2025, 1, 9, 23, 59)
WINDOW_A = (COVER_START, datetime(2023, 6, 30, 23, 59))
WINDOW_B = (datetime(2023, 5, 1, 0, 0), COVER_END)
FIXED_STAMP = datetime(2026, 1, 1, 0, 0)
ZIP_STAMP = (1980, 1, 1, 0, 0, 0)
TITLE_ROWS = [["Order Report (synthetic)"], ["Built by tests/synthetic/shopee_like.py"]]
FMT = "%Y-%m-%d %H:%M"

# (parent SKU, SKU, product, variation, price in PHP, weight in kg); all invented.
CATALOGUE = [
    ("SYN-ROD", "SYN-ROD-6", "Synthetic Spinning Rod", "6 ft", 899.00, 0.40),
    ("SYN-ROD", "SYN-ROD-7", "Synthetic Spinning Rod", "7 ft", 1049.00, 0.45),
    ("SYN-REEL", "SYN-REEL-2K", "Synthetic Reel", "2000", 1299.00, 0.30),
    ("SYN-REEL", "SYN-REEL-3K", "Synthetic Reel", "3000", 1399.00, 0.32),
    ("SYN-LINE", "SYN-LINE-10", "Synthetic Braided Line", "10 lb", 249.00, 0.05),
    ("SYN-LINE", "SYN-LINE-20", "Synthetic Braided Line", "20 lb", 279.00, 0.05),
    ("SYN-HOOK", "SYN-HOOK-S", "Synthetic Hook Set", "Small", 89.00, 0.02),
    ("SYN-HOOK", "SYN-HOOK-L", "Synthetic Hook Set", "Large", 99.00, 0.02),
    ("SYN-LURE", "SYN-LURE-R", "Synthetic Soft Lure", "Red", 149.00, 0.03),
    ("SYN-LURE", "SYN-LURE-G", "Synthetic Soft Lure", "Green", 149.00, 0.03),
    ("SYN-BOX", "SYN-BOX-1", "Synthetic Tackle Box", "", 499.00, 0.60),
    ("SYN-SINK", "SYN-SINK-5", "Synthetic Sinker Pack", "5 g", 59.00, 0.05),
]
PROVINCES = ["Negros Oriental", "Cebu", "Metro Manila", "Bohol", "Davao del Sur", "Iloilo"]


def _next_month(first: date) -> date:
    return date(first.year + first.month // 12, first.month % 12 + 1, 1)


def _months(start: datetime, end: datetime) -> list[date]:
    """First day of every month that [start, end] touches."""
    out, d = [], date(start.year, start.month, 1)
    while d <= end.date():
        out.append(d)
        d = _next_month(d)
    return out


def _complete_months() -> list[date]:
    """Months whose first and last day both lie inside the coverage.

    Basis: Stage 1 SPEC Section 4.7; D1.14.
    """
    last_day = COVER_END.date()
    return [
        m
        for m in _months(COVER_START, COVER_END)
        if COVER_START.date() <= m and _next_month(m) - timedelta(days=1) <= last_day
    ]


class _Builder:
    """Generates the orders in a fixed sequence from one seeded generator."""

    def __init__(self, seed: int) -> None:
        self.rng = random.Random(seed)  # noqa: S311  seeded test data, not a security use
        self.orders: list[dict] = []
        self.cases: dict[str, list[str]] = {}
        self.users: list[str] = []
        self.first: dict[str, datetime] = {}
        self._n = 0

    def mark(self, case: str, key: str) -> None:
        self.cases.setdefault(case, []).append(key)

    def _time_on(self, day: date) -> datetime:
        hour = self.rng.randint(8, 22)
        return datetime(day.year, day.month, day.day, hour, self.rng.randint(0, 59))

    def _random_day(self, lo: datetime, hi: datetime) -> date:
        return lo.date() + timedelta(days=self.rng.randint(0, (hi.date() - lo.date()).days))

    def order(
        self,
        username: str,
        created: datetime,
        status: str = "completed",
        n_lines: int | None = None,
        shopee_voucher: float | None = None,
        zero_line: bool = False,
        paid: datetime | None = None,
    ) -> dict:
        self._n += 1
        oid = f"SYN{created:%y%m%d}{self._n:05d}"
        if n_lines is None:
            n_lines = self.rng.choices([1, 2, 3, 4], weights=[60, 25, 10, 5])[0]
        if shopee_voucher is None:
            use = self.rng.random() < 0.15
            shopee_voucher = self.rng.choice([10.0, 30.0]) if use else 0.0
        lines = []
        for i, (psku, sku, name, var, price, kg) in enumerate(self.rng.sample(CATALOGUE, n_lines)):
            qty = self.rng.choices([1, 2, 3], weights=[70, 20, 10])[0]
            zero = zero_line and i == n_lines - 1
            marked_up = self.rng.random() < 0.2
            original = price if zero or not marked_up else round(price * 1.2, 2)
            lines.append(
                {
                    "psku": psku,
                    "sku": sku,
                    "name": name,
                    "var": var,
                    "qty": qty,
                    "deal": 0.0 if zero else price,
                    "original": original,
                    "kg": kg,
                }
            )
        o = {
            "order_id": oid,
            "username": username,
            "created": created,
            "status": status,
            "paid": paid if paid is not None else created + timedelta(minutes=3),
            "shopee_voucher": shopee_voucher,
            "province": self.rng.choice(PROVINCES),
            "lines": lines,
        }
        self.orders.append(o)
        if n_lines > 1:
            self.mark("multi_line_orders", oid)
            if shopee_voucher > 0:
                self.mark("order_level_voucher", oid)
        return o

    def background(self) -> None:
        """Four to eight new buyers start in every month; each repeats until dropping out."""
        complete = set(_complete_months())
        cid = 0
        for m in _months(COVER_START, COVER_END):
            nxt = _next_month(m)
            lo = max(COVER_START, datetime(m.year, m.month, 1))
            hi = min(COVER_END, datetime(nxt.year, nxt.month, 1) - timedelta(minutes=1))
            for _ in range(4 + self.rng.randint(0, 4)):
                cid += 1
                user = f"syn_{cid:05d}{self.rng.choice('abcdefghjkmnpqrstuvwxyz')}"
                t = self._time_on(self._random_day(lo, hi))
                self.first[user] = t
                first = True
                while t <= COVER_END:
                    o = self.order(user, t, status=self._background_status(t))
                    if first and m in complete:
                        self.mark("new_buyers_every_month", o["order_id"])
                    first = False
                    if self.rng.random() < 0.3:
                        break
                    gap = timedelta(days=self.rng.expovariate(1 / 70))
                    t = self._time_on((t + gap).date())
        self.users = sorted({o["username"] for o in self.orders})

    def _background_status(self, t: datetime) -> str:
        if (COVER_END - t).days < 7:
            return "in_transit" if self.rng.random() < 0.5 else "completed"
        r = self.rng.random()
        for limit, status in ((0.05, "cancelled"), (0.06, "unpaid"), (0.075, "returned")):
            if r < limit:
                return status
        return "refunded" if r < 0.09 else "completed"

    def peaks(self) -> None:
        """Extra orders from existing buyers around 11.11, 12.12 and the June school opening.

        A buyer counts as existing once their first order precedes the window, so a peak
        order never moves a buyer's first purchase (Equations 24 and 26) or the count of
        new customers in a holdout.

        Basis: thesis Sections 3.2.3, 3.2.5 and 3.2.9; Stage 1 SPEC Section 8.
        """
        windows = (
            ("peak_11_11", 11, 9, 13, 40),
            ("peak_12_12", 12, 10, 14, 40),
            ("peak_june_school", 6, 1, 15, 15),
        )
        for year in range(COVER_START.year, COVER_END.year + 1):
            for case, month, d0, d1, count in windows:
                lo, hi = datetime(year, month, d0), datetime(year, month, d1, 23, 59)
                if lo < COVER_START or hi > COVER_END:
                    continue
                existing = [u for u in self.users if self.first[u] < lo]
                for _ in range(count):
                    day = self._random_day(lo, hi)
                    o = self.order(self.rng.choice(existing), self._time_on(day))
                    self.mark(case, o["order_id"])

    def edge_cases(self) -> None:
        """Hand-placed orders whose IDs the manifest names."""
        for t, n in ((datetime(2023, 3, 14, 10, 5), 1), (datetime(2023, 3, 14, 16, 40), 2)):
            self.mark("same_day_repeat", self.order("syn_sameday", t, n_lines=n)["order_id"])
        for y, m, d in ((2022, 2, 28), (2022, 12, 31), (2023, 12, 31), (2024, 10, 31)):
            o = self.order(f"syn_monthend{y}{m:02d}", datetime(y, m, d, 23, 30), n_lines=1)
            self.mark("month_end_2330", o["order_id"])
        o = self.order(
            "syn_midnight",
            datetime(2022, 10, 31, 23, 58),
            n_lines=1,
            paid=datetime(2022, 11, 1, 0, 4),
        )
        self.mark("midnight_spanning", o["order_id"])
        for status in ("cancelled", "returned", "refunded", "unpaid"):
            o = self.order(f"syn_{status}", datetime(2022, 5, 10, 14, 0), status, n_lines=1)
            self.mark(f"status_{status}", o["order_id"])
        o = self.order("syn_intransit", datetime(2025, 1, 8, 9, 0), "in_transit", n_lines=1)
        self.mark("status_in_transit", o["order_id"])
        o = self.order("syn_zeroline", datetime(2022, 9, 9, 12, 0), n_lines=2, zero_line=True)
        self.mark("zero_value_line", o["order_id"])
        o = self.order("", datetime(2022, 7, 7, 15, 0), n_lines=1)
        self.mark("missing_username", o["order_id"])
        for user, month in (("syn_CaseBuyer", 4), ("syn_casebuyer", 6)):
            o = self.order(user, datetime(2022, month, 2, 11, 0), n_lines=1)
            self.mark("case_variant_usernames", o["order_id"])
        for user, month in (("syn_spacebuyer ", 4), ("syn_spacebuyer", 6)):
            o = self.order(user, datetime(2022, month, 3, 11, 0), n_lines=1)
            self.mark("space_variant_usernames", o["order_id"])
        self.order("syn_voucher", datetime(2023, 2, 2, 13, 0), n_lines=3, shopee_voucher=30.0)
        o = self.order("syn_duplicate", datetime(2022, 3, 3, 9, 30), n_lines=1)
        self.mark("duplicate_row", o["order_id"])
        o = self.order("syn_partialreturn", datetime(2023, 9, 9, 10, 0), n_lines=2)
        o["partial_return"] = True
        self.mark("completed_with_partial_return", o["order_id"])

    def rows(self, o: dict, status_text: str | None = None) -> list[dict]:
        """The export lines of one order; order-level amounts repeat on every line."""
        n_items = sum(ln["qty"] for ln in o["lines"])
        weight = round(sum(ln["kg"] * ln["qty"] for ln in o["lines"]), 2)
        subtotal_all = sum(ln["deal"] * ln["qty"] for ln in o["lines"])
        voucher = o["shopee_voucher"]
        paid_by_buyer = round(max(subtotal_all - voucher, 0), 2)
        status = status_text or STATUS[o["status"]]
        done = o["status"] == "completed"
        refunded = o["status"] in ("returned", "refunded")
        tag = o["order_id"][-5:]
        created = o["created"]
        out = []
        for k, ln in enumerate(o["lines"]):
            partial = bool(o.get("partial_return")) and k == 0
            returned = ln["qty"] if o["status"] == "returned" else int(partial)
            price_disc = round((ln["original"] - ln["deal"]) * ln["qty"], 2)
            r = dict.fromkeys(HEADERS, "")
            r.update(
                {
                    "Order ID": o["order_id"],
                    "Order Status": status,
                    "Shipped by Advance Fulfilment": "N",
                    "Hot Listing": "N",
                    "Return / Refund Status": "Approved" if refunded or partial else "",
                    "Tracking Number*": f"SYNTRK{tag}",
                    "Shipping Option": "Standard Local",
                    "Shipment Method": "Drop-off",
                    "Estimated Ship Out Date": (created + timedelta(days=2)).strftime(FMT),
                    "Ship Time": (created + timedelta(days=1)).strftime(FMT) if done else "",
                    "Order Creation Date": created.strftime(FMT),
                    "Order Paid Time": "" if o["status"] == "unpaid" else o["paid"].strftime(FMT),
                    "Parent SKU Reference No.": ln["psku"],
                    "Product Name": ln["name"],
                    "SKU Reference No.": ln["sku"],
                    "Variation Name": ln["var"],
                    "Original Price": ln["original"],
                    "Deal Price": ln["deal"],
                    "Quantity": ln["qty"],
                    "Returned quantity": returned,
                    "Product Subtotal": round(ln["deal"] * ln["qty"], 2),
                    "Total Discount(PHP)": round(price_disc + voucher, 2),
                    "Price Discount(from Seller)(PHP)": price_disc,
                    "Shopee Rebate(PHP)": 0.0,
                    "SKU Total Weight": round(ln["kg"] * ln["qty"], 2),
                    "Number of Items in Order": n_items,
                    "Order Total Weight": weight,
                    "Seller Voucher(PHP)": 0.0,
                    "Coin Cashback Voucher Amount Sponsored by Seller": 0.0,
                    "Shopee Voucher(PHP)": voucher,
                    "Bundle Deals Indicator(Y/N)": "N",
                    "Shopee Bundle Discount(PHP)": 0.0,
                    "Seller Bundle Discount(PHP)": 0.0,
                    "Shopee Coins Offset(PHP)": 0.0,
                    "Credit Card Discount Total(PHP)": 0.0,
                    "Products' Price Paid by Buyer (PHP)": paid_by_buyer,
                    "Buyer Paid Shipping Fee": 45.0,
                    "Shipping Rebate Estimate": 0.0,
                    "Reverse Shipping Fee": 0.0,
                    "Service Fee": round(subtotal_all * 0.05, 2),
                    "Grand Total": round(paid_by_buyer + 45.0, 2),
                    "Estimated Shipping Fee": 45.0,
                    "Username (Buyer)": o["username"],
                    "Receiver Name": PLANTED_PREFIXES["Receiver Name"] + tag,
                    "Phone Number": PLANTED_PREFIXES["Phone Number"] + "0000000",
                    "Delivery Address": PLANTED_PREFIXES["Delivery Address"] + tag,
                    "Town": "Synthetic Town",
                    "District": "Synthetic District",
                    "City": "Synthetic City",
                    "Province": o["province"],
                    "Country": "PH",
                    "Zip Code": "0000",
                    "Order Complete Time": (
                        (created + timedelta(days=5)).strftime(FMT) if done else ""
                    ),
                }
            )
            out.append(r)
        return out


def _normalise_zip(path: Path) -> None:
    """Rewrite an .xlsx with fixed entry times and order, so its bytes depend on content only.

    openpyxl writes the save time into ``dcterms:modified`` whatever the workbook property
    says, so that element is overwritten with the fixed stamp as well.
    """
    with zipfile.ZipFile(path) as z:
        members = [(i.filename, z.read(i.filename)) for i in z.infolist()]
    stamp = FIXED_STAMP.strftime("%Y-%m-%dT%H:%M:%SZ").encode()
    pattern = rb"(<dcterms:modified[^>]*>)[^<]*"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in members:
            if name == "docProps/core.xml":
                data = re.sub(pattern, rb"\g<1>" + stamp, data)
            info = zipfile.ZipInfo(name, date_time=ZIP_STAMP)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            z.writestr(info, data)


def _write_xlsx(path: Path, rows: list[dict], headers: list[str], title_rows: bool) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "orders"
    wb.properties.creator = "shopee_like.py"
    wb.properties.created = FIXED_STAMP
    wb.properties.modified = FIXED_STAMP
    if title_rows:
        for t in TITLE_ROWS:
            ws.append(t)
    ws.append(headers)
    for r in rows:
        ws.append([r[h] for h in headers])
    wb.save(path)
    _normalise_zip(path)


def _write_csv(path: Path, rows: list[dict]) -> None:
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow(HEADERS)
    for r in rows:
        w.writerow([r[h] for h in HEADERS])
    path.write_bytes(b"\xef\xbb\xbf" + buf.getvalue().encode("utf-8"))


def _inside(o: dict, window: tuple[datetime, datetime]) -> bool:
    return window[0] <= o["created"] <= window[1]


def build(seed: int, path: str | Path) -> dict:
    """Write the synthetic export files into ``path`` and return the manifest.

    The manifest names the order IDs, months or files behind every edge case, so later tests
    (T1.15, T1.16, T1.19 to T1.22) can assert exactly the planted counts. Those counts cover
    the planted orders only: the background also produces removed statuses, so an R2 test
    counts them from the files. The manifest holds made-up values only and is also written
    as ``manifest.json``.

    Basis: Stage 1 SPEC Section 8; T1.08.
    """
    out = Path(path)
    out.mkdir(parents=True, exist_ok=True)
    b = _Builder(seed)
    b.background()
    b.peaks()
    b.edge_cases()
    b.orders.sort(key=lambda o: (o["created"], o["order_id"]))

    rows_a: list[dict] = []
    rows_b: list[dict] = []
    rows_all: list[dict] = []
    dup_id = b.cases["duplicate_row"][0]
    for o in b.orders:
        rows = b.rows(o)
        rows_all += rows
        if _inside(o, WINDOW_A):
            rows_a += rows
            if o["order_id"] == dup_id:
                rows_a += rows[:1]
        if _inside(o, WINDOW_B):
            rows_b += rows
        if _inside(o, WINDOW_A) and _inside(o, WINDOW_B):
            b.mark("overlap_window", o["order_id"])

    _write_xlsx(out / "shopee_like_a.xlsx", rows_a, HEADERS, title_rows=True)
    _write_xlsx(out / "shopee_like_b.xlsx", rows_b, HEADERS, title_rows=True)
    side = out / FIXTURES_DIR
    side.mkdir(exist_ok=True)
    _write_csv(side / "shopee_like.csv", rows_all)

    small = b.orders[:50]
    unknown_rows: list[dict] = []
    for i, o in enumerate(small):
        unknown_rows += b.rows(o, status_text=UNKNOWN_STATUS if i == 0 else None)
    b.mark("unknown_status", small[0]["order_id"])
    _write_xlsx(side / "shopee_like_unknown_status.xlsx", unknown_rows, HEADERS, False)
    no_sku = [h for h in HEADERS if h != "SKU Reference No."]
    sku_rows = [r for o in small for r in b.rows(o)]
    _write_xlsx(side / "shopee_like_missing_sku.xlsx", sku_rows, no_sku, False)
    done = [r for o in b.orders if o["status"] == "completed" for r in b.rows(o)]
    _write_xlsx(side / "shopee_like_completed_only.xlsx", done, HEADERS, True)

    complete = [m.strftime("%Y-%m") for m in _complete_months()]
    b.cases.update(
        {
            "partial_first_month": [COVER_START.strftime("%Y-%m")],
            "partial_last_month": [COVER_END.strftime("%Y-%m")],
            "title_rows": ["shopee_like_a.xlsx", "shopee_like_b.xlsx"],
            "csv_bom_semicolon": ["fixtures/shopee_like.csv"],
            "complete_months": complete,
            "missing_recommended_col": ["fixtures/shopee_like_missing_sku.xlsx"],
            "completed_only_export": ["fixtures/shopee_like_completed_only.xlsx"],
        }
    )
    manifest = {
        "seed": seed,
        "coverage": [COVER_START.strftime(FMT), COVER_END.strftime(FMT)],
        "window_a": [WINDOW_A[0].strftime(FMT), WINDOW_A[1].strftime(FMT)],
        "window_b": [WINDOW_B[0].strftime(FMT), WINDOW_B[1].strftime(FMT)],
        "complete_months": complete,
        "n_orders": len(b.orders),
        "n_rows": {"a": len(rows_a), "b": len(rows_b), "csv": len(rows_all)},
        "edge_cases": {k: sorted(set(v)) for k, v in sorted(b.cases.items())},
    }
    (side / "manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8", newline="\n"
    )
    return manifest
