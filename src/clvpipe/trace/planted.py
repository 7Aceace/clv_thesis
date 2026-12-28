"""What the builder of the synthetic export says it planted, beside what Stage 1 reads.

The builder writes `fixtures/manifest.json` beside the export. Any difference that the export can
show is refused, because the manifest is then not the one of this export. The seed cannot be
checked, and of some cases only that the order is there.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import pandas as pd

from clvpipe.core import paths
from clvpipe.core.errors import IntegrityFailure
from clvpipe.trace.checks import DIGEST_LENGTH
from clvpipe.trace.model import TraceRefused
from clvpipe.trace.raw import LABEL
from clvpipe.trace.source import Source

FIXTURES = "fixtures/"
FILES = {"a": "shopee_like_a.xlsx", "b": "shopee_like_b.xlsx"}  # the keys of `n_rows`
MONTHS = ("complete_months", "partial_first_month", "partial_last_month")
STATUSES = {  # the label that the builder writes for each status case
    "status_cancelled": "Cancelled",
    "status_returned": "Returned",
    "status_refunded": "Refunded",
    "status_unpaid": "Unpaid",
    "status_in_transit": "Shipping",
}
CLAIMS = (  # the cases whose claim the rows of one order can show
    "multi_line_orders",
    *STATUSES,
    "zero_value_line",
    "missing_username",
    "duplicate_row",
    "overlap_window",
    "midnight_spanning",
    "month_end_2330",
    "completed_with_partial_return",
    "order_level_voucher",
    "peak_11_11",
    "peak_12_12",
    "peak_june_school",
)
_MONTH = re.compile(r"[0-9]{4}-[0-9]{2}")


@dataclass(frozen=True)
class Manifest:
    """The parts of the builder's manifest that the export can be compared with.

    Basis: Stage 1 SPEC Section 8; T1.08.
    """

    seed: int
    coverage: tuple[datetime, datetime]
    orders: int
    rows: Mapping[str, int]
    cases: Mapping[str, Sequence[str]]
    digest: str

    @classmethod
    def from_json(cls, data: bytes) -> Manifest:
        """Read the builder's manifest and refuse one it would not write."""
        try:
            found: dict[str, Any] = json.loads(data)
            start, end = map(datetime.fromisoformat, found["coverage"])
            if start.tzinfo or end.tzinfo:
                raise ValueError("the export has no time zone")
            return cls(
                int(found["seed"]),
                (start, end),
                int(found["n_orders"]),
                {name: int(found["n_rows"][key]) for key, name in FILES.items()},
                {case: [str(v) for v in values] for case, values in found["edge_cases"].items()},
                hashlib.sha256(data).hexdigest()[:DIGEST_LENGTH],
            )
        except (KeyError, TypeError, ValueError, AttributeError) as exc:
            raise IntegrityFailure(
                "trace_export", "manifest.json is not one that the builder writes"
            ) from exc


@dataclass(frozen=True)
class Planted:
    """The manifest beside the export: one row per item, and one per planted case."""

    items: pd.DataFrame
    cases: pd.DataFrame
    orders: int
    seed: int
    digest: str


def compare(source: Source, rows: pd.DataFrame) -> Planted:
    """Compare the manifest with the rows Stage 1 reads, and refuse any difference.

    Basis: Stage 1 SPEC Section 8; SD-126; PANEL_COMMENTS.md (PC-3).
    """
    folder = paths.data_dir() / source.cfg.files[0].path / FIXTURES
    path = paths.assert_outside_repo(folder / "manifest.json")
    if not path.is_file():
        raise TraceRefused("The export has no fixtures/manifest.json. Build the export again.")
    manifest = Manifest.from_json(path.read_bytes())
    files = {name.rsplit("/", 1)[-1]: i for i, name in enumerate(source.files)}
    as_planted = set(files) == set(manifest.rows) and len(source.files) == len(files)
    per_file = rows["_src_file"].value_counts()
    stamps = rows["order_timestamp"].dropna()
    first, last = map(datetime.fromisoformat, (stamps.min(), stamps.max()))
    start, end = manifest.coverage
    orders = int(rows["order_id"].nunique())
    items: list[tuple[str, object, object, bool]] = [
        ("first day", str(start), str(first), start <= first and _month(start) == _month(first)),
        ("last day", str(end), str(last), last <= end and _month(end) == _month(last)),
        ("files", len(manifest.rows), len(source.files), as_planted),
        ("orders", manifest.orders, orders, manifest.orders == orders),
    ]
    for name, number in manifest.rows.items():
        read = int(per_file.get(files.get(name, -1), 0))
        items.append((f"rows {name}", number, read, number == read))
    different = [item for item, _, _, agrees in items if not agrees]
    different += [case for case in (*CLAIMS, *MONTHS) if not manifest.cases.get(case)]
    shows = _claims(rows)
    cases = []
    for case, value, kind, read in _cases(
        manifest, rows, {name: int(per_file.get(i, 0)) for name, i in files.items()}
    ):
        claimed = case in CLAIMS
        if read == 0 or (claimed and (kind != "order" or not shows.at[value, case])):
            different.append(case)
        checked = "no" if read is None else "the claim" if claimed else "it is there"
        cases.append((case, value, kind, read, checked))
    if different:
        names = ", ".join(dict.fromkeys(different))
        raise IntegrityFailure("trace_export", f"the manifest and the export differ in: {names}")
    marked = [
        (item, plan, read, "inside" if item.endswith("day") else "equal")
        for item, plan, read, _ in items
    ]
    return Planted(
        pd.DataFrame(marked, columns=["item", "planted", "read", "check"], dtype=object),
        pd.DataFrame(
            cases, columns=["case", "planted", "kind", "rows_read", "checked"], dtype=object
        ),
        orders,
        manifest.seed,
        manifest.digest,
    )


def _month(day: datetime) -> tuple[int, int]:
    return day.year, day.month


def _claims(rows: pd.DataFrame) -> pd.DataFrame:
    """Return, for each order, whether its rows show what each case of `CLAIMS` says.

    The canonical status is only completed or removed, so the five status cases also ask for the
    export's own label.

    Basis: Stage 1 SPEC Section 8 (edge cases); Table 3.4.
    """
    stamp = pd.to_datetime(rows["order_timestamp"])
    time, day = stamp.dt.strftime("%H:%M"), stamp.dt.strftime("%m-%d")
    removed = rows["order_status"] == "removed"
    line = [c for c in rows.columns if c != "_src_row"]
    in_file = rows.groupby(["order_id", "_src_file"])["_src_row"].transform("size")
    files = rows.groupby("order_id")["_src_file"].transform("nunique")
    shown = {
        "multi_line_orders": in_file > 1,
        **{case: removed & (rows[LABEL] == label) for case, label in STATUSES.items()},
        "zero_value_line": rows["line_net_value"] == 0,
        "missing_username": rows["customer_key"].isna(),
        "duplicate_row": rows.duplicated(line, keep=False),
        "overlap_window": files > 1,
        "midnight_spanning": time == "23:58",
        "month_end_2330": (time == "23:30") & stamp.dt.is_month_end,
        "completed_with_partial_return": ~removed & (rows["returned_quantity"] > 0),
        "order_level_voucher": rows["platform_voucher_value"] > 0,
        "peak_11_11": day.between("11-09", "11-13"),
        "peak_12_12": day.between("12-10", "12-14"),
        "peak_june_school": day.between("06-01", "06-15"),
    }
    frame = pd.DataFrame(shown).fillna(False).astype(bool)
    return frame.groupby(rows["order_id"]).any()


def _cases(
    manifest: Manifest, rows: pd.DataFrame, files: Mapping[str, int]
) -> list[tuple[str, str, str, int | None]]:
    """Return each planted order, month or file with the number of rows that are read from it."""
    by_order = rows["order_id"].value_counts()
    by_month = rows["order_timestamp"].str.slice(0, 7).value_counts()
    out: list[tuple[str, str, str, int | None]] = []
    for case, values in manifest.cases.items():
        for value in values:
            if value.startswith(FIXTURES):
                out.append((case, value, "file not read", None))
            elif value.endswith((".xlsx", ".csv")):
                out.append((case, value, "file", files.get(value, 0)))
            elif _MONTH.fullmatch(value):
                out.append((case, value, "month", int(by_month.get(value, 0))))
            else:
                out.append((case, value, "order", int(by_order.get(value, 0))))
    return out
