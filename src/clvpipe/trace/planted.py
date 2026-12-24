"""What the builder of the synthetic export says it planted, beside what Stage 1 reads.

The builder writes `fixtures/manifest.json` beside the export. Any difference between the two is
refused, because the manifest is then not the one of this export.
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
from clvpipe.trace.source import Source

FIXTURES = "fixtures/"
FILES = {"a": "shopee_like_a.xlsx", "b": "shopee_like_b.xlsx"}  # the keys of `n_rows`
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
        try:
            found: dict[str, Any] = json.loads(data)
            start, end = map(datetime.fromisoformat, found["coverage"])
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
    per_file = rows["_src_file"].value_counts()
    stamps = rows["order_timestamp"].dropna()
    first, last = stamps.min(), stamps.max()
    start, end = manifest.coverage
    items: list[tuple[str, object, object, bool]] = [
        ("first day", str(start), first, start <= datetime.fromisoformat(first)),
        ("last day", str(end), last, datetime.fromisoformat(last) <= end),
    ]
    orders = int(rows["order_id"].nunique())
    items.append(("orders", manifest.orders, orders, manifest.orders == orders))
    for name, number in manifest.rows.items():
        read = int(per_file.get(files.get(name, -1), 0))
        items.append((f"rows {name}", number, read, number == read))
    different = [item for item, _, _, agrees in items if not agrees]
    cases = _cases(manifest, rows, {name: int(per_file.get(i, 0)) for name, i in files.items()})
    missing = [case for case, _, kind, read in cases if read == 0 and kind in ("order", "file")]
    if different or missing:
        names = ", ".join(dict.fromkeys(different + missing))
        raise IntegrityFailure("trace_export", f"the manifest and the export differ in: {names}")
    marked = [(item, plan, read, "yes") for item, plan, read, _ in items]
    return Planted(
        pd.DataFrame(marked, columns=["item", "planted", "read", "agrees"], dtype=object),
        pd.DataFrame(cases, columns=["case", "planted", "kind", "rows_read"], dtype=object),
        orders,
        manifest.seed,
        manifest.digest,
    )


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
