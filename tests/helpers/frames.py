"""Hand-made inputs for the split tests: months, order headers and whole sets of frames.

`months_info` builds the real `stage1.months.MonthsInfo` from a range of complete months, and
`stage_one` runs hand-made orders through the real S1.4 and S1.5 functions, so a split test
reads the same fields and frames as a run. Every value is made up at test time.
"""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import replace

import pandas as pd

from clvpipe.core import db, paths, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.stage1 import clean, occasions, splits
from clvpipe.stage1 import months as stage1_months
from clvpipe.stage1.canonical import FieldReport
from clvpipe.stage1.loaders import cdnow
from clvpipe.stage1.months import Coverage, MonthsInfo, Tier

Order = tuple[str, str, int]  # customer name, `YYYY-MM-DDTHH:MM:SS`, value in minor units


def months_info(first: str, last: str, tier: Tier | None = None) -> MonthsInfo:
    """Build the `MonthsInfo` of the complete months `first` to `last` (`YYYY-MM`, both included).

    The coverage runs from the first day of `first` to the last day of `last`. The tier follows
    from L unless `tier` is given, which also lets a test build a tier that disagrees with L.
    """
    start = pd.Period(first, freq="M").start_time.date()
    end = pd.Period(last, freq="M").end_time.date()
    info = stage1_months.months_info(Coverage(start, end, "observed"), "Asia/Manila")
    return info if tier is None else replace(info, tier=tier)


def order_header(
    orders_per_month: Mapping[str, int], *, customer_key: str | None = None
) -> pd.DataFrame:
    """Build an order-header frame with the given number of orders in each `YYYY-MM` month.

    Every order falls on the 15th of its month, and `order_date` is text (`YYYY-MM-DD`) as in
    `FRAMES.md` Section 5.1. Each order has its own customer unless `customer_key` is given, in
    which case one customer places them all, so the orders of a month are one customer-day.
    """
    rows = []
    for month, count in orders_per_month.items():
        for n in range(count):
            rows.append(
                {
                    "order_id": f"o-{month}-{n:04d}",
                    "customer_key": customer_key or f"syn_{month}_{n:04d}",
                    "order_date": f"{month}-15",
                }
            )
    return pd.DataFrame(rows, columns=["order_id", "customer_key", "order_date"], dtype="object")


def key_of(name: str) -> str:
    """Return a made-up 64-character key for a made-up customer name."""
    return hashlib.sha256(name.encode()).hexdigest()


def stage_one(
    orders: Iterable[Order], months: MonthsInfo, *, r5: bool = True
) -> tuple[splits.StageOneFrames, list[clean.LedgerEntry]]:
    """Run one-line orders through R1 to R5, the order header and the occasions.

    The steps and their order are those of SD-71. `r5=False` skips R5, as a benchmark cut does.
    """
    rows = [
        {
            "order_id": f"o{number:05d}",
            "customer_key": key_of(name),
            "order_timestamp": stamp,
            "order_status": "completed",
            "quantity": 1,
            "line_net_value": value,
            "sku_id": None,
            "product_category": None,
            "returned_quantity": pd.NA,
            **dict.fromkeys(occasions.DISCOUNT_FIELDS, pd.NA),
            "delivery_province": None,
            "order_completed_timestamp": None,
            "_src_file": 0,
            "_src_sheet": None,
            "_src_row": number + 2,
        }
        for number, (name, stamp, value) in enumerate(orders)
    ]
    whole = ["quantity", "line_net_value", "returned_quantity", *occasions.DISCOUNT_FIELDS]
    frame = pd.DataFrame(rows).astype(dict.fromkeys(whole, "Int64"))
    ledger: list[clean.LedgerEntry] = []
    li = clean.apply_rules(frame, ledger)
    li, oh = occasions.apply_r4_orders(li, occasions.build_order_header(li, {}), ledger)
    if r5:
        first, last = months.first_complete_month, months.last_complete_month
        complete = [] if first is None else [str(p) for p in pd.period_range(first, last, freq="M")]
        li = clean.apply_r5(li, ledger, complete)
        oh = oh[oh["order_id"].isin(set(li["order_id"]))].reset_index(drop=True)
    return splits.StageOneFrames(li, oh, occasions.build_occasions(oh)), ledger


def long_orders() -> list[Order]:
    """Return orders for the complete months 2020-01 to 2022-12 (L = 36, long tier).

    Selection: calibration 2020, holdout 2021. Reporting: calibration 2020 and 2021, holdout
    2022. P is (Jun, Jul), so the adversarial calibration ends on 2022-05-31 and its holdout is
    June and July 2022.
    """
    orders: list[Order] = []
    for year in (2020, 2021, 2022):
        orders += [("loyal", f"{year}-{month:02d}-10T09:00:00", 1100) for month in range(1, 13)]
        orders += [
            ("peak", f"{year}-06-10T10:00:00", 700),
            ("peak", f"{year}-06-20T10:00:00", 700),
            ("peak", f"{year}-07-10T10:00:00", 700),
        ]
    return orders + [
        ("once", "2020-03-05T08:00:00", 500),
        ("new_2021", "2021-04-08T08:00:00", 900),
        ("new_2021", "2021-09-09T08:00:00", 900),
        ("edge", "2021-11-05T08:00:00", 300),
        ("edge", "2021-12-31T23:30:00", 300),  # 23:30 on the reporting cutoff day
        ("midnight", "2021-11-05T08:00:00", 400),
        ("midnight", "2022-01-01T00:00:00", 400),  # the first instant of the holdout
        ("new_2022", "2022-03-03T08:00:00", 800),
        ("new_june", "2022-06-15T08:00:00", 600),
        ("new_sept", "2022-09-09T08:00:00", 200),  # after the adversarial holdout
    ]


def gate_batch(rows: Iterable[tuple[str, str, int]]) -> cdnow.CdnowBatch:
    """Return a CDNOW-like batch with one occasion per (customer, `YYYY-MM-DD`, value) row."""
    frame = pd.DataFrame(rows, columns=["name", "day", "value_minor"])
    frame["customer_key"] = frame["name"].map(key_of)
    frame["occasion_date"] = pd.to_datetime(frame["day"])
    frame = frame.sort_values(["occasion_date", "customer_key"], ignore_index=True)
    frame["occasion_id"] = range(1, len(frame) + 1)
    frame["n_orders"] = 1
    for column in ("n_orders_discounted", *occasions.MINOR_COLUMNS.values()):
        frame[column] = 0
    months = cdnow.MonthsInfo(
        cdnow.FIRST_MONTH,
        cdnow.LAST_MONTH,
        18,
        "gate",
        "published",
        cdnow.FIRST_COVERAGE_DAY,
        cdnow.LAST_COVERAGE_DAY,
    )
    return cdnow.CdnowBatch(frame.loc[:, list(occasions.OCCASION_COLUMNS)], months)


def gate_cfg(make_cfg: Callable[..., DatasetConfig]) -> DatasetConfig:
    """Return a gate dataset config like `cdnow.yaml`."""
    return make_cfg(
        "gate_t1",
        "gate",
        loader="cdnow",
        currency="USD",
        timezone="America/New_York",
        coverage_basis="published",
        files=[{"path": "public/gate_t1/raw/sample.txt", "sha256": "0" * 64}],
        column_map=None,
        status_map=None,
    )


def build(
    cfg: DatasetConfig,
    months: MonthsInfo | cdnow.MonthsInfo,
    frames: splits.StageOneFrames,
    ledger: list[clean.LedgerEntry],
    report: FieldReport | None = None,
) -> tuple[splits.SplitResult, str]:
    """Run `build_splits` inside a run context; return its result and the run ID."""
    with registry.run_context(
        cfg, stage=1, step="run", increment="S1.7", resolved_config={"test": "s1.7"}, seed=0
    ) as run:
        return splits.build_splits(run, frames, months, report, ledger), run.run_id


def build_orders(
    cfg: DatasetConfig, orders: Iterable[Order], first: str, last: str
) -> tuple[splits.SplitResult, str]:
    """Run hand-made orders over the complete months `first` to `last` through `build_splits`."""
    months = replace(months_info(first, last), coverage_basis=cfg.coverage_basis)
    frames, ledger = stage_one(orders, months)
    return build(cfg, months, frames, ledger, FieldReport(features_disabled=["regional_reading"]))


@contextmanager
def opened(cfg: DatasetConfig) -> Iterator[tuple[sqlite3.Connection, sqlite3.Connection | None]]:
    """Open the main file and, when it exists, the sealed file, both read-only."""
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as main:
        if not paths.sealed_path(cfg).exists():
            yield main, None
            return
        with closing(db.connect(paths.sealed_path(cfg), readonly=True)) as sealed:
            yield main, sealed


def freeze(cfg: DatasetConfig) -> None:
    """Write a freeze row the way Stage 2 will."""
    with closing(db.connect(paths.main_path(cfg), readonly=False)) as conn:
        conn.execute("CREATE TABLE freeze (id INTEGER PRIMARY KEY)")
        conn.execute("INSERT INTO freeze VALUES (1)")
