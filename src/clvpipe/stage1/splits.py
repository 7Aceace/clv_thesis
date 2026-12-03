"""Calibration and holdout windows, the peak window P, and the main and sealed files.

Three pure functions decide every window before any frame is divided: `plan_windows` (Table
3.7), `peak_window` (P) and `adversarial_plan`. They read only the first and last complete
month, `L` and `tier` of a `MonthsInfo` (FRAMES.md Section 5.3) and the `order_date` column of
an order-header frame. `build_splits` then divides the frames at the reporting cutoff, writes
the sealed file once, and writes the main file in one transaction that `assert_rule_s` checks
before it commits. Log lines carry counts of the main file only.

Basis: 3.2.5; 3.2.12; Table 3.7 (Calibration and Holdout Windows); Table 3.13 (Integrity Rules
Enforced by the Project Database); D1.6; D1.8; H-11; SD-6; SD-7; SD-8; SD-75.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from fractions import Fraction
from itertools import pairwise
from typing import TYPE_CHECKING, Literal, get_args

import pandas as pd

from clvpipe.core import db, hashing, sealed
from clvpipe.core.config import DatasetConfig, Role
from clvpipe.core.errors import (
    IntegrityFailure,
    RuleSViolation,
    SealedWriteRefused,
    StageFrozenError,
)
from clvpipe.stage1 import clean
from clvpipe.stage1 import months as stage1_months
from clvpipe.stage1.features import rfm_t
from clvpipe.stage1.months import MonthsInfo, Tier

if TYPE_CHECKING:
    from clvpipe.core.registry import RunHandle
    from clvpipe.stage1.canonical import FieldReport

log = logging.getLogger(__name__)

SplitId = Literal["selection", "reporting", "adversarial", "gate"]

HOLDOUT_MONTHS = 12
GATE_CALIBRATION = (date(1997, 1, 1), date(1997, 9, 30))
GATE_HOLDOUT = (date(1997, 10, 1), date(1998, 6, 30))
ADVERSARIAL_ROLES = frozenset({"local", "synthetic"})
PEAK_PAIRS = tuple((month, month % 12 + 1) for month in range(1, 13))  # (1, 2) ... (12, 1)
NO_COMPLETE_YEAR = "no_complete_calendar_year"
PEAK_CROSSES_BOUNDARY = "peak_crosses_holdout_boundary"
FIRST_SPLIT = {"long": "selection", "short": "reporting", "gate": "gate"}  # holds share_x0
MAIN_CALIB = ("selection", "reporting", "gate")
DATE_COLUMN = {
    "line_item": "substr(order_timestamp, 1, 10)",
    "order_header": "order_date",
    "orders": "occasion_date",
    "holdout_orders": "occasion_date",
}
# The data tables a rerun replaces, children before parents; run, artifact and
# cleaning_ledger rows of earlier runs stay (SD-8).
DATA_TABLES = (
    "holdout_actual",
    "customer_calib",
    "customer_full",
    "split",
    "line_item",
    "order_header",
    "orders",
    "holdout_orders",
)


@dataclass(frozen=True)
class Window:
    """One row of the `split` table, before its statistics exist."""

    split_id: SplitId
    calib_start: date
    calib_end: date
    holdout_start: date | None
    holdout_end: date | None
    calib_months: int | None
    holdout_months: int | None
    calib_ref: str | None = None
    skipped_reason: str | None = None


@dataclass(frozen=True)
class WindowPlan:
    """The tier, the reporting cutoff and the windows that follow from L."""

    tier: str
    rep_cut: date | None
    windows: tuple[Window, ...]


@dataclass(frozen=True)
class PeakResult:
    """The peak window P and the exact average of every pair that qualifies."""

    pair: tuple[int, int] | None
    basis: dict[str, str]
    reason: str | None


@dataclass(frozen=True)
class StageOneFrames:
    """The frames of FRAMES.md Section 5; the gate dataset has occasions only.

    Basis: H-11; H-13; SD-74; SD-102.
    """

    line_items: pd.DataFrame | None
    order_header: pd.DataFrame | None
    occasions: pd.DataFrame


@dataclass(frozen=True)
class SealedSummary:
    """What the sealed file holds, checked while its writer was open.

    `rows` counts holdout rows, so no caller logs, prints or reports it (SD-7); it serves the
    checks of the run alone. `max_dates_ok` is True in every summary: a sealed row dated on or
    before the cutoff raises `SealedWriteRefused`, and no summary is returned.

    Basis: Table 3.13 (Integrity Rules Enforced by the Project Database); D1.6; SD-7.
    """

    rows: dict[str, int]
    max_dates_ok: bool


@dataclass(frozen=True)
class SplitResult:
    """The windows with the adversarial one, P, the sealed file and the main row counts.

    `peak` is None for a dataset without a reporting calibration.

    Basis: 3.2.5; Table 3.12 (Tables of the Project Database); D1.6; SD-102.
    """

    plan: WindowPlan
    peak: PeakResult | None
    sealed_sha256: str | None
    sealed: SealedSummary | None
    main_rows: dict[str, int]


@dataclass(frozen=True)
class _Statistics:
    """The customer statistics of one window and its counts."""

    calib: pd.DataFrame
    actual: pd.DataFrame
    n_new_in_holdout: int
    share_x0: float | None


def plan_windows(months: MonthsInfo, role: str) -> WindowPlan:
    """Return the selection, reporting or gate windows for the complete months.

    Months run m_1 to m_L. The reporting split calibrates on m_1 to m_(L-12) and holds out
    m_(L-11) to m_L; a long tier adds the selection split, m_1 to m_(L-24) with holdout
    m_(L-23) to m_(L-12). Tier gate gets the fixed CDNOW window, and its calibration end is
    the cutoff after which rows go to the sealed file (SD-97). Tiers too_short and none get
    no split and no cutoff (SD-82). The adversarial window needs P and comes from
    `adversarial_plan`.

    Basis: 3.2.5; Table 3.7 (Calibration and Holdout Windows); 3.2.1.3; SD-82; SD-97.
    """
    periods = _checked_months(months, role)
    if months.tier == "gate":
        gate = Window("gate", *GATE_CALIBRATION, *GATE_HOLDOUT, None, None)
        return WindowPlan(months.tier, GATE_CALIBRATION[1], (gate,))
    if months.tier not in ("long", "short"):
        return WindowPlan(months.tier, None, ())

    reporting = _conventional("reporting", periods, months.L - HOLDOUT_MONTHS)
    windows = (reporting,)
    if months.tier == "long":
        windows = (_conventional("selection", periods, months.L - 2 * HOLDOUT_MONTHS), reporting)
    return WindowPlan(months.tier, reporting.calib_end, windows)


def peak_window(order_header: pd.DataFrame, calib_months: Sequence[pd.Period]) -> PeakResult:
    """Return the peak window P of the reporting calibration.

    Orders are counted, one per order-header row, by the month of `order_date`; months
    outside `calib_months` are never read. A pair (Jan, Feb) to (Nov, Dec) is averaged over
    the complete calendar years inside the calibration; (Dec, Jan) over every year whose
    December and following January both lie inside it. A pair with no qualifying year is
    left out. Averages are exact fractions; the highest wins, and a tie goes to the pair that
    starts earliest from January, with (Dec, Jan) last. With no complete calendar year, P is
    undefined and no average is stored (SD-98).

    Basis: 3.2.5; D1.8; SD-6; SD-98.
    """
    calib = {pd.Period(p, freq="M") for p in calib_months}
    dates = pd.to_datetime(order_header["order_date"], errors="raise")
    if getattr(dates.dt, "tz", None) is not None:
        raise ValueError("order_date must be a timezone-naive local date.")
    if dates.isna().any():
        raise ValueError("order_date must not be empty.")
    counts = dates.dt.to_period("M").value_counts()
    orders = {month: int(n) for month, n in counts.items() if month in calib}

    years = sorted({p.year for p in calib})
    complete = [y for y in years if all(_month(y, m) in calib for m in range(1, 13))]
    if not complete:
        return PeakResult(pair=None, basis={}, reason=NO_COMPLETE_YEAR)

    basis: dict[str, str] = {}
    best: tuple[int, int] | None = None
    best_average: Fraction | None = None
    for first, second in PEAK_PAIRS:
        if first == 12:
            pair_years = [(_month(y, 12), _month(y + 1, 1)) for y in years]
            pair_years = [(a, b) for a, b in pair_years if a in calib and b in calib]
        else:
            pair_years = [(_month(y, first), _month(y, second)) for y in complete]
        if not pair_years:
            continue
        total = sum(orders.get(a, 0) + orders.get(b, 0) for a, b in pair_years)
        average = Fraction(total, len(pair_years))
        basis[_pair_text((first, second))] = str(average)
        if best_average is None or average > best_average:
            best, best_average = (first, second), average
    return PeakResult(pair=best, basis=basis, reason=None)


def adversarial_plan(months: MonthsInfo, peak: PeakResult, role: str) -> Window | None:
    """Return the adversarial window, a skipped one, or None when the split does not apply.

    The split runs only for a long tier with role local or synthetic. Inside the twelve
    months of the reporting holdout, P occurs whole at most once: the calibration ends the
    day before that occurrence starts and the holdout is its two months. When P opens the
    reporting holdout, `calib_ref` is "reporting", so the reporting calibration is reused.
    When P starts in the last holdout month it has no whole occurrence, and the window is
    skipped with its calibration kept at m_1 to the reporting cutoff (SD-96).

    Basis: 3.2.5; Table 3.7 (Calibration and Holdout Windows); SD-96.
    """
    periods = _checked_months(months, role)
    if months.tier != "long" or role not in ADVERSARIAL_ROLES:
        return None
    if peak.pair is None:
        raise ValueError("A long tier always has a peak window, but P is undefined here.")
    first, second = peak.pair
    if not 1 <= first <= 12 or second != first % 12 + 1:
        raise ValueError(f"P must be two consecutive calendar months, not {peak.pair}.")

    n_calib = months.L - HOLDOUT_MONTHS
    holdout = periods[n_calib:]
    calib_start = _first_day(periods[0])
    starts = [i for i, (a, b) in enumerate(pairwise(holdout)) if (a.month, b.month) == peak.pair]
    if not starts:
        rep_cut = _last_day(periods[n_calib - 1])
        return Window(
            "adversarial", calib_start, rep_cut, None, None, n_calib, None,
            skipped_reason=PEAK_CROSSES_BOUNDARY,
        )  # fmt: skip
    (i,) = starts
    return Window(
        "adversarial", calib_start, _first_day(holdout[i]) - timedelta(days=1),
        _first_day(holdout[i]), _last_day(holdout[i + 1]), n_calib + i, 2,
        calib_ref="reporting" if i == 0 else None,
    )  # fmt: skip


def build_splits(
    run: RunHandle,
    frames: StageOneFrames,
    months: MonthsInfo,
    field_report: FieldReport | None,
    ledger: Sequence[clean.LedgerEntry],
) -> SplitResult:
    """Write the sealed file, then the main file, and return what was written.

    Every statistics table is computed in memory first. The sealed file is finished before the
    main transaction commits, so a main commit that fails leaves a stored hash that no longer
    matches, which Stage 2 refuses and a rerun repairs. A rerun replaces the data tables of
    the main file and is refused once a freeze row exists.

    Basis: 3.2.5; 3.2.12; Table 3.13 (Integrity Rules Enforced by the Project Database); D1.6;
    H-09; SD-7; SD-8; SD-70; SD-100 to SD-102.
    """
    cfg, conn = run.cfg, run.conn
    if conn.in_transaction:
        raise RuntimeError("build_splits needs a connection with no open transaction")
    if db.has_freeze(conn):
        raise StageFrozenError(cfg.dataset_id)
    periods = _checked_months(months, cfg.role)
    _check_frames(frames, periods, months, cfg, ledger)

    plan, peak = plan_windows(months, cfg.role), None
    if months.tier in ("long", "short"):
        peak = peak_window(frames.order_header, periods[: months.L - HOLDOUT_MONTHS])
        adversarial = adversarial_plan(months, peak, cfg.role)
        if adversarial is not None:
            plan = replace(plan, windows=(*plan.windows, adversarial))
    main_part, sealed_part = _divide(frames, plan.rep_cut)
    statistics = {
        window.split_id: _statistics(
            window,
            main_part["orders"] if window.split_id == "selection" else frames.occasions,
            cfg.minor_unit_exp,
        )
        for window in plan.windows
        if window.skipped_reason is None
    }
    full = _full_window(frames.occasions, periods, cfg)

    digest, summary = None, None
    if plan.windows:
        with sealed.open_sealed_writer(cfg, conn) as writer:
            rows = _split_rows(plan, peak, statistics, months.tier, sealed_copy=True)
            summary = _write_sealed(writer.conn, run, plan, rows, sealed_part, statistics, full)
        digest = writer.sha256
    rows = _split_rows(plan, peak, statistics, months.tier, sealed_sha256=digest)
    disabled = [] if field_report is None else sorted(field_report.features_disabled)
    with db.transaction(conn):
        if db.has_freeze(conn):
            raise StageFrozenError(cfg.dataset_id)
        for table in DATA_TABLES:
            conn.execute(f"DELETE FROM {table}")  # noqa: S608
        main_rows = _write_main(conn, run.run_id, rows, main_part, statistics)
        if not plan.windows:
            main_rows["customer_full"] = _insert(conn, "customer_full", full, run.run_id)
        main_rows["cleaning_ledger"] = _insert_ledger(conn, run.run_id, ledger)
        stage1_months.record_months(conn, months)
        conn.execute(
            "UPDATE dataset SET features_disabled = ?",
            (hashing.canonical_json(disabled).decode("utf-8"),),
        )
        assert_rule_s(conn)
        if ledger:
            in_sealed = summary.rows["line_item"] if summary is not None else 0
            clean.check_ledger(ledger, main_rows["line_item"] + in_sealed)
    log.info("%s: tier %s, main rows %s", cfg.dataset_id, months.tier, main_rows)
    return SplitResult(plan, peak, digest, summary, main_rows)


def assert_rule_s(conn: sqlite3.Connection) -> None:
    """Refuse a main file that holds anything from after the reporting cutoff.

    Every dated row is on or before the cutoff, the holdout tables are empty, and only the
    selection split has holdout counts in the main file. The full window is in the main file
    only for a dataset without a split. The adversarial row holds no count, because its
    calibration can run past the cutoff.

    Basis: 3.2.5; Table 3.13 (Integrity Rules Enforced by the Project Database); D1.6; SD-7;
    SD-97; SD-100.
    """
    tier = conn.execute("SELECT tier FROM dataset").fetchone()[0]
    row = conn.execute(
        "SELECT calib_end FROM split WHERE split_id IN ('reporting', 'gate')"
    ).fetchone()
    if (row is None) == (tier in FIRST_SPLIT):
        raise IntegrityFailure("rule_s", f"tier {tier} and its reporting or gate row disagree")
    cutoff = "the reporting cutoff" if row is None else row[0]
    calib = ", ".join(f"'{split_id}'" for split_id in MAIN_CALIB)
    checks = [
        ("holdout_orders", "1"),
        ("holdout_actual", "split_id <> 'selection'"),
        ("customer_calib", f"split_id NOT IN ({calib})"),
        (
            "split",
            "split_id = 'adversarial' AND (n_customers_calib IS NOT NULL"
            " OR n_new_in_holdout IS NOT NULL OR share_x0 IS NOT NULL)",
        ),
    ]
    if row is not None:
        checks.append(("customer_full", "1"))
        dated = ("line_item", "order_header", "orders")
        checks += [(table, f"{DATE_COLUMN[table]} > '{cutoff}'") for table in dated]
    for table, where in checks:
        n_rows = _count(conn, table, where)
        if n_rows:
            raise RuleSViolation(table, n_rows, cutoff)


def _check_frames(
    frames: StageOneFrames,
    periods: tuple[pd.Period, ...],
    months: MonthsInfo,
    cfg: DatasetConfig,
    ledger: Sequence[clean.LedgerEntry],
) -> None:
    """Refuse frames, months and a ledger that do not come from one run, by count only.

    The gate dataset has occasions only (H-13). Every other dataset has line items, orders and
    occasions that name the same orders, and a ledger that ends at the line items. Outside a
    benchmark cut, which skips R5, every occasion lies inside the complete months.

    Basis: 3.2.5; Table 3.13 (Integrity Rules Enforced by the Project Database); H-09; H-11;
    H-13; SD-71; SD-82; SD-102.
    """
    li, oh, occ = frames.line_items, frames.order_header, frames.occasions
    if cfg.role == "gate":
        if li is not None or oh is not None or ledger:
            raise IntegrityFailure("split_builder", "a gate dataset has occasions only")
    else:
        if li is None or oh is None:
            raise IntegrityFailure("split_builder", "line items and order headers are missing")
        if set(li["order_id"]) != set(oh["order_id"]) or not oh["order_id"].is_unique:
            raise IntegrityFailure(
                "split_builder",
                f"order_header holds {len(oh)} orders,"
                f" the line items name {li['order_id'].nunique()}",
            )
        n_orders = int(occ["n_orders"].sum())
        if n_orders != len(oh):
            raise IntegrityFailure(
                "split_builder", f"the occasions hold {n_orders} orders, order_header {len(oh)}"
            )
        clean.check_ledger(ledger, len(li))
    if months.tier != "none":
        month = occ["occasion_date"].dt.strftime("%Y-%m")
        outside = int((~month.isin([str(p) for p in periods])).sum())
        if outside:
            raise IntegrityFailure(
                "split_builder", f"{outside} occasions lie outside the complete months"
            )


def _divide(
    frames: StageOneFrames, cutoff: date | None
) -> tuple[dict[str, pd.DataFrame], dict[str, pd.DataFrame]]:
    """Return the rows up to the cutoff and the rows after it, per table, in key order.

    The day of a row is its local date, so an order at 23:30 on the cutoff day stays in the
    main part. Without a cutoff every row is in the main part.

    Basis: 3.2.5; D1.6; D1.14.
    """
    occ = frames.occasions.sort_values("occasion_id")
    tables = {"orders": (occ, occ["occasion_date"].dt.strftime("%Y-%m-%d"))}
    if frames.line_items is not None and frames.order_header is not None:
        li = frames.line_items.sort_values(["order_id", "line_no"])
        oh = frames.order_header.sort_values("order_id")
        tables["order_header"] = (oh, oh["order_date"])
        tables["line_item"] = (li, li["order_timestamp"].str.slice(0, 10))
    last = "9999-12-31" if cutoff is None else cutoff.isoformat()
    main_part = {name: frame[day <= last] for name, (frame, day) in tables.items()}
    sealed_part = {name: frame[day > last] for name, (frame, day) in tables.items()}
    sealed_part["holdout_orders"] = sealed_part.pop("orders")
    return main_part, sealed_part


def _statistics(window: Window, occ: pd.DataFrame, minor_unit_exp: int) -> _Statistics:
    """Return the customer statistics of one window, its new customers and its share of x = 0.

    A new customer has an occasion in the holdout window and none on or before the calibration
    end, which is whom the library drops.

    Basis: 3.2.4; 3.2.5; Equations 2, 3, 11 to 14; Table 3.5; Stage 1 SPEC 4.8 and 4.9.
    """
    table = rfm_t(occ, window.calib_end, window.holdout_end, minor_unit_exp=minor_unit_exp)
    first = occ.groupby("customer_key")["occasion_date"].min()
    after = first > pd.Timestamp(window.calib_end)
    return _Statistics(
        calib=table.drop(columns="y").assign(split_id=window.split_id),
        actual=table.loc[:, ["customer_key", "y"]].assign(split_id=window.split_id),
        n_new_in_holdout=int((after & (first <= pd.Timestamp(window.holdout_end))).sum()),
        share_x0=float((table["x"] == 0).mean()) if len(table) else None,
    )


def _full_window(
    occ: pd.DataFrame, periods: tuple[pd.Period, ...], cfg: DatasetConfig
) -> pd.DataFrame:
    """Return the statistics of the whole window, without a holdout.

    The window ends on the last day of m_L, or on the last day of a benchmark cut. Without a
    complete month R5 has removed every row, so no customer is returned.

    Basis: 3.2.5; Equations 2, 3, 11 to 14; D1.6; D1.16; SD-101; SD-102.
    """
    if cfg.role == "benchmark_cut":
        if cfg.benchmark_cut is None:
            raise IntegrityFailure("split_builder", f"{cfg.dataset_id} has no benchmark cut")
        end = cfg.benchmark_cut.end
    elif periods:
        end = _last_day(periods[-1])
    else:
        occ, end = occ.iloc[:0], date.max
    return rfm_t(occ, end, minor_unit_exp=cfg.minor_unit_exp)


def _split_rows(
    plan: WindowPlan,
    peak: PeakResult | None,
    statistics: dict[str, _Statistics],
    tier: str,
    *,
    sealed_copy: bool = False,
    sealed_sha256: str | None = None,
) -> list[dict[str, object]]:
    """Return the `split` rows of the main file, or their copies for the sealed file.

    P and its averages sit on the reporting row, the sealed file's hash on the reporting or
    gate row, and share_x0 on the first calibration. The adversarial counts appear in the
    sealed copy only.

    Basis: 3.2.5; Table 3.12 (Tables of the Project Database); D1.8; SD-6; SD-100.
    """
    rows: list[dict[str, object]] = []
    for window in plan.windows:
        row: dict[str, object] = {
            "split_id": window.split_id,
            "tier": tier,
            "calib_start": window.calib_start,
            "calib_end": window.calib_end,
            "holdout_start": window.holdout_start,
            "holdout_end": window.holdout_end,
            "calib_months": window.calib_months,
            "holdout_months": window.holdout_months,
            "calib_ref": window.calib_ref,
            "skipped": int(window.skipped_reason is not None),
            "skipped_reason": window.skipped_reason,
        }
        if window.split_id == "reporting" and peak is not None:
            row["peak_window"] = None if peak.pair is None else _pair_text(peak.pair)
            row["peak_window_basis"] = hashing.canonical_json(peak.basis).decode("utf-8")
        found = statistics.get(window.split_id)
        if found is not None and (sealed_copy or window.split_id != "adversarial"):
            row["n_customers_calib"] = len(found.calib)
            row["n_new_in_holdout"] = found.n_new_in_holdout
            if window.split_id == FIRST_SPLIT[tier]:
                row["share_x0"] = found.share_x0
        if window.split_id in ("reporting", "gate"):
            row["sealed_sha256"] = sealed_sha256
        rows.append(row)
    return rows


def _write_sealed(
    conn: sqlite3.Connection,
    run: RunHandle,
    plan: WindowPlan,
    split_rows: list[dict[str, object]],
    part: dict[str, pd.DataFrame],
    statistics: dict[str, _Statistics],
    full: pd.DataFrame,
) -> SealedSummary:
    """Fill the open sealed file and check it before it is put in place.

    It receives a copy of the run and split rows, the rows after the cutoff, the holdout counts
    of every split but selection, the adversarial calibration unless it is the reporting one,
    and the full window.

    Basis: 3.2.5; 3.2.12; Table 3.13 (Integrity Rules Enforced by the Project Database); D1.6.
    """
    reused = {w.split_id for w in plan.windows if w.calib_ref is not None}
    with db.transaction(conn):
        _copy_run(run.conn, conn, run.run_id)
        _insert_splits(conn, split_rows, run.run_id)
        rows = {"line_item": 0, "order_header": 0, "customer_calib": 0, "holdout_actual": 0}
        for table, frame in part.items():
            rows[table] = _insert(conn, table, frame, run.run_id)
        for split_id, found in statistics.items():
            if split_id == "selection":
                continue
            rows["holdout_actual"] += _insert(conn, "holdout_actual", found.actual, run.run_id)
            if split_id not in (*MAIN_CALIB, *reused):
                rows["customer_calib"] += _insert(conn, "customer_calib", found.calib, run.run_id)
        rows["customer_full"] = _insert(conn, "customer_full", full, run.run_id)

    for table in ("line_item", "order_header", "holdout_orders"):
        early = _count(conn, table, f"{DATE_COLUMN[table]} <= '{plan.rep_cut}'")
        if early:
            raise SealedWriteRefused(
                run.cfg.dataset_id, f"{table} holds {early} rows dated on or before the cutoff"
            )
    if _count(conn, "orders", "1") or _count(conn, "dataset", "1") != 1:
        raise SealedWriteRefused(
            run.cfg.dataset_id, "the sealed file holds main occasions or not one dataset row"
        )
    return SealedSummary(rows=rows, max_dates_ok=True)


def _write_main(
    conn: sqlite3.Connection,
    run_id: str,
    split_rows: list[dict[str, object]],
    part: dict[str, pd.DataFrame],
    statistics: dict[str, _Statistics],
) -> dict[str, int]:
    """Insert the main part, the split rows and the statistics that may be in the main file.

    Basis: 3.2.5; 3.2.12; D1.6.
    """
    rows = {"line_item": 0, "order_header": 0, "customer_calib": 0, "holdout_actual": 0}
    for table, frame in part.items():
        rows[table] = _insert(conn, table, frame, run_id)
    rows["split"] = _insert_splits(conn, split_rows, run_id)
    for split_id, found in statistics.items():
        if split_id in MAIN_CALIB:
            rows["customer_calib"] += _insert(conn, "customer_calib", found.calib, run_id)
        if split_id == "selection":
            rows["holdout_actual"] += _insert(conn, "holdout_actual", found.actual, run_id)
    return rows


def _insert(conn: sqlite3.Connection, table: str, frame: pd.DataFrame, run_id: str) -> int:
    """Insert the table's own columns of a frame under the run, and return the row count.

    A column outside the table, such as a source helper, is never written; a column that the
    table needs and the frame lacks is refused by the frame lookup.

    Basis: Table 3.12 (Tables of the Project Database); 3.2.11.
    """
    columns = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
    wanted = [column for column in columns if column != "run_id"]
    names, marks = ", ".join([*wanted, "run_id"]), ", ".join("?" * (len(wanted) + 1))
    values = frame.loc[:, wanted].itertuples(index=False, name=None)
    conn.executemany(
        f"INSERT INTO {table} ({names}) VALUES ({marks})",  # noqa: S608
        ([*map(_cell, row), run_id] for row in values),
    )
    return len(frame)


def _insert_splits(conn: sqlite3.Connection, rows: list[dict[str, object]], run_id: str) -> int:
    """Insert the split rows; a reused calibration follows the row it names.

    Basis: Table 3.12 (Tables of the Project Database).
    """
    for row in rows:
        names, marks = ", ".join([*row, "run_id"]), ", ".join("?" * (len(row) + 1))
        conn.execute(
            f"INSERT INTO split ({names}) VALUES ({marks})",  # noqa: S608
            [*map(_cell, row.values()), run_id],
        )
    return len(rows)


def _insert_ledger(
    conn: sqlite3.Connection, run_id: str, ledger: Sequence[clean.LedgerEntry]
) -> int:
    """Insert the run's ledger entries beside those of earlier runs.

    Basis: Table 3.12 (`cleaning_ledger`); H-09; SD-8; SD-70.
    """
    conn.executemany(
        "INSERT INTO cleaning_ledger (run_id, rule, seq, rows_in, rows_removed, rows_out)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        [(run_id, *entry, entry.rows_out) for entry in ledger],
    )
    return len(ledger)


def _copy_run(source: sqlite3.Connection, target: sqlite3.Connection, run_id: str) -> None:
    """Copy the run row as it stands, so the sealed rows name the run that wrote them.

    The values are read and written by column name, never by position.

    Basis: 3.2.11; Table 3.12 (Tables of the Project Database); SD-102.
    """
    columns = [row[1] for row in target.execute("PRAGMA table_info(run)")]
    names, marks = ", ".join(columns), ", ".join("?" * len(columns))
    row = source.execute(
        f"SELECT {names} FROM run WHERE run_id = ?",  # noqa: S608
        (run_id,),
    ).fetchone()
    target.execute(f"INSERT INTO run ({names}) VALUES ({marks})", row)  # noqa: S608


def _count(conn: sqlite3.Connection, table: str, where: str) -> int:
    """Return how many rows of a table meet a condition built from module constants."""
    return conn.execute(f"SELECT count(*) FROM {table} WHERE {where}").fetchone()[0]  # noqa: S608


def _cell(value: object) -> object:
    """Return a value as SQLite stores it: None for missing, ISO text for a day, a plain number.

    Basis: D1.7; D1.14; Table 3.12 (Tables of the Project Database).
    """
    if value is None or pd.isna(value):
        return None
    if isinstance(value, date):  # a Timestamp is a date
        return value.strftime("%Y-%m-%d")
    return value.item() if hasattr(value, "item") else value


def _pair_text(pair: tuple[int, int]) -> str:
    """Return a pair of calendar months as `peak_window` stores it, such as `11-12`.

    Basis: Table 3.12 (`split.peak_window`).
    """
    return f"{pair[0]:02d}-{pair[1]:02d}"


def _checked_months(months: MonthsInfo, role: str) -> tuple[pd.Period, ...]:
    """Return m_1 to m_L after checking them against L, the tier thresholds and the role.

    The months run without a gap from the first to the last complete month; a dataset with no
    complete month has neither and gives no month. The tier comes from S1.5; a tier that
    disagrees with L would give a calibration under twelve months. Tier gate belongs to role
    gate alone, and tier none to role benchmark_cut alone. The gate window is fixed, so tier
    gate also needs exactly the months of that window, January 1997 to June 1998.

    Basis: Stage 1 SPEC 4.7; 3.2.5; 3.2.1.3; H-11; SD-75; SD-82; SD-97.
    """
    first, last = months.first_complete_month, months.last_complete_month
    if (first is None) != (last is None):
        raise ValueError("MonthsInfo holds only one of its first and last complete month.")
    periods = () if first is None else tuple(pd.period_range(first, last, freq="M"))
    if len(periods) != months.L:
        raise ValueError(f"MonthsInfo spans {len(periods)} months but L is {months.L}.")
    if months.tier not in get_args(Tier):
        raise ValueError(f"Unknown tier {months.tier!r}.")
    if role not in get_args(Role):
        raise ValueError(f"Unknown role {role!r}.")
    if (months.tier == "gate") != (role == "gate"):
        raise ValueError(f"The tier {months.tier!r} with role {role!r}: gate needs both.")
    gate = tuple(pd.period_range(GATE_CALIBRATION[0], GATE_HOLDOUT[1], freq="M"))
    if months.tier == "gate" and periods != gate:
        raise ValueError(f"The gate months are {gate[0]} to {gate[-1]}, not {first} to {last}.")
    if (months.tier == "none") != (role == "benchmark_cut"):
        raise ValueError(f"The tier {months.tier!r} with role {role!r}: none needs both.")
    sized = months.tier in ("long", "short", "too_short")
    if sized and months.tier != stage1_months.tier(months.L):
        raise ValueError(f"The tier {months.tier!r} does not match L = {months.L}.")
    return periods


def _conventional(split_id: SplitId, periods: tuple[pd.Period, ...], n_calib: int) -> Window:
    """Return a window that calibrates on m_1 to m_n and holds out the next twelve months.

    Basis: 3.2.5; Table 3.7 (Calibration and Holdout Windows).
    """
    holdout = periods[n_calib : n_calib + HOLDOUT_MONTHS]
    return Window(
        split_id, _first_day(periods[0]), _last_day(periods[n_calib - 1]),
        _first_day(holdout[0]), _last_day(holdout[-1]), n_calib, HOLDOUT_MONTHS,
    )  # fmt: skip


def _month(year: int, month: int) -> pd.Period:
    """Return one calendar month as a monthly period."""
    return pd.Period(year=year, month=month, freq="M")


def _first_day(month: pd.Period) -> date:
    """Return the first day of a month."""
    return month.start_time.date()


def _last_day(month: pd.Period) -> date:
    """Return the last day of a month."""
    return month.end_time.date()
