"""Writers for small synthetic export fixtures: `.xlsx`, `.csv` and `.zip`.

Every value is made up at test time. Usernames carry the `syn_` prefix. The receiver, phone
and address columns hold planted values that the privacy tests search for afterwards, to show
that a column outside the column map is never read.

The header text is the Shopee Seller Centre header row the seller sent on 26 Nov 2026 (header
only, no data rows; H-03), so a fixture looks like a seller export without being one. The
repository column map reads the same text (`test_repo_shopee_map_matches_the_fixture_header`).
"""

from __future__ import annotations

import csv
import io
import zipfile
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path

import openpyxl

from clvpipe.core import paths
from clvpipe.core.config import ColumnMap, DatasetConfig, StatusMap

ORDER_ID = "Order ID"
USERNAME = "Username (Buyer)"
RECEIVER = "Receiver Name"
PHONE = "Phone Number"
ADDRESS = "Delivery Address"
CREATED = "Order Creation Date"
STATUS = "Order Status"
SKU = "SKU Reference No."
QUANTITY = "Quantity"
DEAL_PRICE = "Deal Price"
RETURNED = "Returned quantity"
SELLER_VOUCHER = "Seller Voucher(PHP)"
SHOPEE_VOUCHER = "Shopee Voucher(PHP)"
BUNDLE = "Seller Bundle Discount(PHP)"
COIN = "Coin Cashback Voucher Amount Sponsored by Seller"
CARD = "Credit Card Discount Total(PHP)"
PROVINCE = "Province"
COMPLETED = "Order Complete Time"

PLANTED_RECEIVER = "Planted Receiver Person"
PLANTED_PHONE = "09171234567"
PLANTED_ADDRESS = "12 Planted Street, Barangay Fixture"
PLANTED_VALUES = (PLANTED_RECEIVER, PLANTED_PHONE, PLANTED_ADDRESS)

HEADER = (
    ORDER_ID,
    USERNAME,
    RECEIVER,
    PHONE,
    ADDRESS,
    CREATED,
    STATUS,
    SKU,
    QUANTITY,
    DEAL_PRICE,
    RETURNED,
    SELLER_VOUCHER,
    SHOPEE_VOUCHER,
    BUNDLE,
    COIN,
    CARD,
    PROVINCE,
    COMPLETED,
)

TIME_FORMAT = "%Y-%m-%d %H:%M"

FIELDS: dict[str, dict[str, object]] = {
    "order_id": {"source": ORDER_ID},
    "username": {"source": USERNAME},
    "order_timestamp": {"source": CREATED, "format": TIME_FORMAT},
    "order_status": {"source": STATUS},
    "quantity": {"source": QUANTITY},
    "line_net_value": {"derive": "product", "sources": [DEAL_PRICE, QUANTITY], "level": "line"},
    "sku_id": {"source": SKU},
    "returned_quantity": {"source": RETURNED},
    "platform_voucher_value": {"source": SHOPEE_VOUCHER, "level": "order"},
    "seller_voucher_value": {"source": SELLER_VOUCHER, "level": "order"},
    "bundle_discount_value": {"source": BUNDLE, "level": "order"},
    "coin_cashback_value": {"source": COIN, "level": "order"},
    "card_discount_value": {"source": CARD, "level": "order"},
    "delivery_province": {"source": PROVINCE},
    "order_completed_timestamp": {"source": COMPLETED, "format": TIME_FORMAT},
}

REQUIRED = (
    "order_id",
    "username",
    "order_timestamp",
    "order_status",
    "quantity",
    "line_net_value",
)

# Recommended fields of the fixture map and the dependent each one disables (Section 4.3).
# product_category has no column in the fixture, so category_breadth_feature is always off.
RECOMMENDED = {
    "sku_id": "replenishment_layer",
    "returned_quantity": "return_rate_screen",
    "platform_voucher_value": "voucher_attachment_feature:platform",
    "seller_voucher_value": "voucher_attachment_feature:seller",
    "bundle_discount_value": "voucher_attachment_feature:bundle",
    "coin_cashback_value": "voucher_attachment_feature:coin",
    "card_discount_value": "voucher_attachment_feature:card",
    "delivery_province": "regional_reading",
    "order_completed_timestamp": "late_return_detection",
}
ALWAYS_DISABLED = "category_breadth_feature"


def column_map(drop: Iterable[str] = (), **changes: Mapping[str, object]) -> ColumnMap:
    """Return the fixture column map without the `drop` fields and with `changes` applied."""
    dropped = set(drop)
    fields = {name: dict(spec) for name, spec in FIELDS.items() if name not in dropped}
    for name, spec in changes.items():
        fields[name] = dict(spec)
    return ColumnMap.model_validate({"fields": fields})


def status_map(
    completed: Sequence[str] = ("Completed",), removed: Sequence[str] = ("Cancelled",)
) -> StatusMap:
    """Return a status map for the fixture statuses."""
    return StatusMap.model_validate({"completed": list(completed), "removed": list(removed)})


def record(
    order_id: str = "250101AAA001",
    username: object = "syn_alpha",
    *,
    created: object = "2025-01-01 10:30",
    status: object = "Completed",
    quantity: object = "1",
    deal_price: object = "100.00",
    sku: object = "SKU-001",
    **extra: object,
) -> dict[str, object]:
    """Return one export line keyed by header text, planted personal values included.

    `extra` sets any other header by its text, for example `{files.SELLER_VOUCHER: "5.00"}`
    passed as `**{files.SELLER_VOUCHER: "5.00"}`.
    """
    line: dict[str, object] = {
        ORDER_ID: order_id,
        USERNAME: username,
        RECEIVER: PLANTED_RECEIVER,
        PHONE: PLANTED_PHONE,
        ADDRESS: PLANTED_ADDRESS,
        CREATED: created,
        STATUS: status,
        SKU: sku,
        QUANTITY: quantity,
        DEAL_PRICE: deal_price,
        RETURNED: "0",
        SELLER_VOUCHER: "0.00",
        SHOPEE_VOUCHER: "0.00",
        BUNDLE: "0.00",
        COIN: "0.00",
        CARD: "0.00",
        PROVINCE: "Camarines Sur",
        COMPLETED: "2025-01-05 09:00",
    }
    line.update(extra)
    return line


def rows(
    records: Iterable[Mapping[str, object]],
    header: Sequence[str] = HEADER,
    title_rows: Iterable[Sequence[object]] = (),
) -> list[list[object]]:
    """Return title rows, then the header, then one row per record in header order."""
    out = [list(title) for title in title_rows]
    out.append(list(header))
    out.extend([line.get(name) for name in header] for line in records)
    return out


def xlsx_bytes(sheets: Mapping[str, Sequence[Sequence[object]]]) -> bytes:
    """Return a workbook holding one sheet per entry, in the given order."""
    book = openpyxl.Workbook()
    book.remove(book.active)
    for name, data in sheets.items():
        sheet = book.create_sheet(name)
        for row in data:
            sheet.append(list(row))
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def write_xlsx(
    path: Path,
    data: Sequence[Sequence[object]] | None = None,
    *,
    sheets: Mapping[str, Sequence[Sequence[object]]] | None = None,
) -> Path:
    """Write `data` to a sheet named `Orders`, or write every sheet of `sheets`."""
    book = sheets if sheets is not None else {"Orders": data or []}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(xlsx_bytes(book))
    return path


def csv_bytes(
    data: Sequence[Sequence[object]],
    *,
    delimiter: str = ",",
    encoding: str = "utf-8",
    bom: bool = False,
) -> bytes:
    """Return `data` as delimited text in `encoding`, with a UTF-8 byte-order mark if asked."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, delimiter=delimiter, lineterminator="\r\n")
    for row in data:
        writer.writerow(["" if cell is None else cell for cell in row])
    body = buffer.getvalue().encode(encoding)
    return (b"\xef\xbb\xbf" + body) if bom else body


def write_csv(
    path: Path,
    data: Sequence[Sequence[object]],
    *,
    delimiter: str = ",",
    encoding: str = "utf-8",
    bom: bool = False,
) -> Path:
    """Write `data` as a delimited text file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(csv_bytes(data, delimiter=delimiter, encoding=encoding, bom=bom))
    return path


def write_zip(path: Path, members: Mapping[str, bytes], *, encrypted: Iterable[str] = ()) -> Path:
    """Write an archive with one member per entry; a name ending in `/` is a folder entry.

    Members named in `encrypted` get the encryption bit set in their local and central
    headers afterwards, which is what a reader checks before it would ask for a password. The
    standard writer clears that bit, so the bytes are patched after writing.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, content in members.items():
            archive.writestr(name, b"" if name.endswith("/") else content)
    flagged = set(encrypted)
    if flagged:
        data = bytearray(path.read_bytes())
        start = 0
        while (start := data.find(b"PK\x01\x02", start)) >= 0:
            name_length = int.from_bytes(data[start + 28 : start + 30], "little")
            name = data[start + 46 : start + 46 + name_length].decode("utf-8")
            if name in flagged:
                local = int.from_bytes(data[start + 42 : start + 46], "little")
                for offset in (start + 8, local + 6):
                    flags = int.from_bytes(data[offset : offset + 2], "little") | 0x1
                    data[offset : offset + 2] = flags.to_bytes(2, "little")
            start += 46 + name_length
        path.write_bytes(bytes(data))
    return path


def raw_folder(cfg: DatasetConfig) -> Path:
    """Return the dataset's raw export folder under the temporary data folder, created."""
    folder = paths.data_dir() / cfg.files[0].path
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def rel(cfg: DatasetConfig, name: str) -> str:
    """Return the path of `name` in the raw folder, relative to the data folder."""
    return f"{cfg.files[0].path.rstrip('/')}/{name}"
