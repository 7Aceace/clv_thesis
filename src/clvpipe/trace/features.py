"""The steps from the cleaned lines to the customer features, one at a time.

`grouped` turns lines into orders and occasions, and `split` divides them at the reporting
cutoff. `sealed` checks the sealed file, `peak` shows how the peak window was chosen, `rfmt` sets
five customers beside their occasions, and `journey` follows six rows through every step.

Each step works the rows out again with the pipeline's own functions and compares them with the
main file. The rows after the cutoff come from the export and the subtraction, never from the
sealed file.

Table names: `order_header` holds one row per order, and `orders` one row per occasion.
"""

from __future__ import annotations

import io
import random
import sqlite3
from collections.abc import Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import dataclass, replace
from fractions import Fraction

import numpy as np
import pandas as pd
from matplotlib.figure import Figure

from clvpipe.core import db, hashing
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import canonical, clean, integrity, months, occasions, splits
from clvpipe.stage1.features import rfm_t
from clvpipe.trace import cleaning, policy
from clvpipe.trace.checks import frame_digest, require_main, require_recorded
from clvpipe.trace.cleaning import Part, make_trace, show
from clvpipe.trace.model import Count, Table, Trace, TraceRefused, Withheld
from clvpipe.trace.raw import LABEL, RAW, joined, read_raw
from clvpipe.trace.source import Source

NO_CUTOFF = "9999-12-31"  # as in splits._divide, for a dataset without a split
KEYS = {  # what identifies a row of each table of the main file
    "line_item": ("order_id", "line_no"),
    "order_header": ("order_id",),
    "orders": ("occasion_id",),
    "customer_calib": ("split_id", "customer_key"),
}
FIGURES = ["customer_key", "x", "t_x", "t_cal", "m_x_amt"]
RULES = {
    "r1": "R1_unattributed",
    "r2": "R2_status",
    "r3": "R3_duplicate",
    "r4": "R4_non_positive",
    "r5": "R5_outside_months",
}
KEPT = "kept"
UNITS = "t_x and t_cal are in weeks."
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e3e3e3"


@dataclass(frozen=True)
class Frames:
    """The lines, the orders and the occasions of the same purchases, with days as text.

    Basis: Section 3.2.5; FRAMES.md Section 5.
    """

    lines: pd.DataFrame
    orders: pd.DataFrame
    occasions: pd.DataFrame

    def until(self, day: str) -> Frames:
        """Return the rows dated up to a day.

        Basis: Section 3.2.5; D1.6; D1.14.
        """
        return Frames(
            self.lines[self.lines["order_timestamp"].str.slice(0, 10) <= day],
            self.orders[self.orders["order_date"] <= day],
            self.occasions[self.occasions["occasion_date"] <= day],
        )


@dataclass(frozen=True)
class Division:
    """The rows after R5, those of the main file, and the windows that divide them.

    `stored` is the recorded row of each split. `lines` is what the run recorded about the lines:
    those after the last rule, those not in the main file, and those in it.

    Basis: Section 3.2.5; Table 3.7; Table 3.12 (`split`).
    """

    every: Frames
    main: Frames
    windows: tuple[splits.Window, ...]
    peak: splits.PeakResult
    stored: Mapping[str, Mapping[str, object]]
    lines: tuple[int, int, int]

    @property
    def reporting(self) -> splits.Window:
        return next(w for w in self.windows if w.split_id == "reporting")

    @property
    def cutoff(self) -> str:
        return self.reporting.calib_end.isoformat()


def grouped(source: Source) -> Trace:
    """Show the lines grouped into orders, and the orders of one customer and day into one.

    Basis: Section 3.2.5; Stage 1 SPEC Section 4.6; D1.1; D1.5.
    """
    every = _after_the_rules(source)
    with _main_file(source) as conn:
        stored = _split_rows(conn)
        _require_frames(conn, every.until(_cutoff(stored)))
    lines, orders, days = map(len, (every.lines, every.orders, every.occasions))
    return make_trace(
        source,
        "occasions",
        "Occasions: lines into orders, and orders of one day into one purchase",
        functions=("occasions.build_order_header", "occasions.build_occasions"),
        basis="Section 3.2.5",
        chain=("r5" if source.cfg.r5 else "r4", "splits" if stored else None),
        digests=(frame_digest(every.lines), frame_digest(every.occasions)),
        counts=[
            Count("rows", lines, lines - days, days, change="merged"),
            Count("lines into orders", lines, lines - orders, orders, change="merged"),
            Count("orders into occasions", orders, orders - days, days, change="merged"),
        ],
        shown=show(
            source,
            [
                Part("orders", every.orders, "order_date"),
                Part("merged", _merged(every), "order_date"),
                Part("occasions", every.occasions, "occasion_date"),
            ],
            files=False,
        ),
        notes=[
            "An occasion is one customer on one day, so two orders on one day count once. The"
            " table merged holds the orders of such days, beside the occasion they become.",
            "An order is worth its lines less the discounts that the seller pays.",
        ],
    )


def split(source: Source) -> Trace:
    """Show the windows, and how many rows the main file keeps and the sealed file takes.

    Basis: Section 3.2.5; Table 3.7; Table 3.13; D1.6; D1.8; SD-7.
    """
    with _main_file(source) as conn:
        divided = _divide(source, conn)
    scored = [w for w in divided.windows if w.split_id in splits.MAIN_CALIB]
    customers = [_customers(divided, w) for w in scored]
    if any(
        divided.stored[w.split_id][name] is not None
        for w in divided.windows
        if w not in scored
        for name in ("n_customers_calib", "n_new_in_holdout")
    ):
        raise IntegrityFailure("trace_windows", "a split without features has a customer count")
    columns = [
        "split_id", "calib_start", "calib_end", "holdout_start", "holdout_end", "calib_months",
        "holdout_months", "calib_ref", "skipped_reason", "n_customers_calib", "n_new_in_holdout",
    ]  # fmt: skip
    rows = [divided.stored[w.split_id] for w in divided.windows]
    windows = pd.DataFrame([[r[c] for c in columns] for r in rows], columns=columns, dtype=object)
    tables, withheld, notes = show(
        source, [Part("windows", windows, "calib_start")], money=False, files=False
    )
    if tables:
        tables = (*tables, _pairs(divided.peak))
    return make_trace(
        source,
        "splits",
        "Splits: the windows, and the rows kept for fitting and sealed for the test",
        functions=(
            "splits.build_splits",
            "splits.plan_windows",
            "splits.peak_window",
            "splits.adversarial_plan",
        ),
        basis="Section 3.2.5; Table 3.7",
        chain=("occasions", "rfmt"),
        digests=_digests(divided),
        counts=[*_kept_and_sealed(divided), *sorted(customers, key=lambda c: c.name)],
        shown=(tables, withheld, notes),
        notes=[
            "The middle column is what the main file does not hold: the rows after the reporting"
            " cutoff, which Stage 1 wrote to the sealed file. The trace subtracts and does not"
            " open that file.",
            "The middle column of customers is those whose first purchase is in the holdout. They"
            " are not scored.",
            *(
                ["The selection holdout ends at the reporting cutoff, so none of it is sealed."]
                if "selection" in divided.stored
                else []
            ),
            *_why_no_peak(divided.peak),
        ],
    )


def sealed(source: Source) -> Trace:
    """Show Stage 1's own check of the sealed file, and whether the model is frozen.

    Stage 1 hashes the file as bytes and compares it with the hash on the split row. Nothing here
    reads the file.

    Basis: Section 3.2.5; Section 3.2.12; Table 3.13; SD-112; SD-126; PANEL_COMMENTS.md (PC-2).
    """
    with _main_file(source) as conn:
        divided = _divide(source, conn)
        results = {
            r.check: r for r in integrity.check_main(source.cfg, conn, source.run_id, None, None)
        }
        frozen = "not frozen"
        if db.has_freeze(conn):
            found = conn.execute("SELECT created_at FROM freeze").fetchone()[0]
            frozen = f"frozen at {found}"
    for name in ("rule_s", "sealed_hash"):
        if not results[name].passed:
            raise IntegrityFailure(name, results[name].detail)
    recorded = divided.stored["reporting"]["sealed_sha256"]
    if recorded is None:  # the check passes when there is neither a hash nor a file
        raise IntegrityFailure("sealed_hash", "the reporting split row holds no hash")
    return make_trace(
        source,
        "sealed",
        "Sealed: the test period is stored apart and has not changed",
        functions=("integrity.check_main",),
        basis="Section 3.2.5; Section 3.2.12; Table 3.13",
        chain=("occasions", None),
        digests=_digests(divided),
        counts=_kept_and_sealed(divided),
        shown=((), None, ()),
        notes=[
            f"Recorded by the run: sha256:{str(recorded)[:12]}.",
            f"Now: {results['sealed_hash'].detail}.",
            f"Main file: {results['rule_s'].detail}.",
            f"Model: {frozen}. Stage 2 refuses to read the sealed file before the freeze.",
            "The middle column is the sealed rows. A hash that matches shows that the file has not"
            " changed since Stage 1 wrote it.",
        ],
    )


def peak(source: Source) -> Trace:
    """Show the orders per month of the reporting calibration and the pair of months chosen.

    Basis: Section 3.2.5; D1.8; SD-6; SD-98; SD-127; PANEL_COMMENTS.md (PC-4, PC-11).
    """
    with _main_file(source) as conn:
        divided = _divide(source, conn)
    orders = divided.main.orders
    calibration = _calibration_months(divided.reporting)
    per_month = orders["order_date"].str.slice(0, 7).value_counts()
    found = {str(m): int(per_month.get(str(m), 0)) for m in calibration}
    years = sorted({m.year for m in calibration})
    table = pd.DataFrame(
        [
            [name, *(found.get(f"{year}-{number:02d}") for year in years)]
            for number, name in enumerate(policy.MONTH_NAMES, 1)
        ],
        columns=["month", *(f"y{year}" for year in years)],
        dtype=object,
    )
    counted = sum(found.values())
    return make_trace(
        source,
        "peak",
        "Peak window: the two neighbouring months with the most orders on average",
        functions=("splits.peak_window",),
        basis="Section 3.2.5",
        chain=("splits", None),
        digests=(frame_digest(orders), frame_digest(table)),
        counts=[Count("orders", len(orders), len(orders) - counted, counted)],
        shown=((policy.make_peak_table("months", table), _pairs(divided.peak)), None, ()),
        notes=[
            "Each order counts once, in the month of its date. Only the months of the reporting"
            " calibration are counted; the others are blank.",
            "A pair is averaged over the complete calendar years. December and January are averaged"
            " over each December that a January of the calibration follows.",
            "The content code of the input covers the orders. The code that splits passes on covers"
            " the occasions, so the two differ.",
            *_why_no_peak(divided.peak),
        ],
    )


def peak_chart(trace: Trace) -> bytes | None:
    """Draw the orders per month from the tables of `trace peak`, as a PNG image.

    The months that the average of the peak window counts have a second colour. A seller's chart
    does not name the dataset. The same trace gives the same bytes. A trace without the tables
    gives None.

    Basis: Section 3.2.5; Section 3.2.11; Section 3.3.4; PANEL_COMMENTS.md (PC-4).
    """
    tables = {t.name: t for t in trace.tables}
    if trace.step != "peak" or "months" not in tables:
        return None
    months_table, pairs = tables["months"], tables["pairs"]
    bars = [
        (number, column[1:], row[at])
        for at, column in enumerate(months_table.columns[1:], 1)
        for number, row in enumerate(months_table.rows, 1)
        if row[at] is not None
    ]
    pair = next((row for row in pairs.rows if row[pairs.columns.index("chosen")] == "yes"), None)
    chosen = _averaged(bars, pair)
    window = [int(n) for n in str(pair[0]).split("-")] if pair else []
    figure = Figure(figsize=(10, 4.5), dpi=150, facecolor="white", layout="constrained")
    axes = figure.subplots()
    for label, colour, wanted in (
        ("Other months", BLUE, False),
        (
            f"Peak window: {' and '.join(policy.MONTH_NAMES[n - 1] for n in window)}"
            " of the years averaged",
            ORANGE,
            True,
        ),
    ):
        places = [i for i in range(len(bars)) if (i in chosen) is wanted]
        heights = [bars[i][2] for i in places]
        if not places:
            continue
        drawn = axes.bar(places, heights, width=0.6, color=colour, label=label, zorder=2)
        if wanted:
            # upright, so that the labels of two neighbouring bars stay apart over many months
            axes.bar_label(drawn, padding=2, color=INK, fontsize=8, rotation=90)
    if pair:
        axes.legend(frameon=False, loc="upper left", labelcolor=INK, fontsize=9)
    ticks = [i for i, (number, _, _) in enumerate(bars) if number % 3 == 1]
    axes.set_xticks(
        ticks, [f"{policy.MONTH_NAMES[bars[i][0] - 1][:3]}\n{bars[i][1]}" for i in ticks]
    )
    # the room above the tallest bar holds its upright label below the legend
    axes.set_ylim(0, max([1, *(height for _, _, height in bars)]) * 1.45)
    axes.yaxis.get_major_locator().set_params(integer=True)
    axes.set_ylabel("Orders", color=MUTED)
    of = "" if trace.role == "local" else f" ({trace.dataset})"
    axes.set_title(f"Orders per month, reporting calibration{of}", loc="left", color=INK)
    axes.grid(axis="y", color=GRID, linewidth=0.8, zorder=0)
    axes.tick_params(colors=MUTED, length=0)
    axes.spines[["top", "right", "left"]].set_visible(False)
    axes.spines["bottom"].set_color(GRID)
    out = io.BytesIO()
    figure.savefig(out, format="png", metadata={"Software": None})
    return out.getvalue()


def _averaged(bars: list[tuple[int, str, int]], pair: tuple | None) -> set[int]:
    """Return which bars the average of the chosen pair counts.

    Those are the pairs of the complete calendar years, or each December with the January after
    it. The bars must give the average of the table, or the chart is refused.

    Basis: Section 3.2.5; D1.8.
    """
    if pair is None:
        return set()
    first, second = (int(n) for n in str(pair[0]).split("-"))
    at = {(int(year), number): i for i, (number, year, _) in enumerate(bars)}
    years = sorted({year for year, _ in at})
    if first == 12:
        found = [((y, 12), (y + 1, 1)) for y in years]
        found = [(a, b) for a, b in found if a in at and b in at]
    else:
        whole = [y for y in years if all((y, n) in at for n in range(1, 13))]
        found = [((y, first), (y, second)) for y in whole]
    chosen = {at[month] for months_of_pair in found for month in months_of_pair}
    total = sum(bars[i][2] for i in chosen)
    if not found or Fraction(total, len(found)) != Fraction(str(pair[1])):
        raise IntegrityFailure("trace_peak", "the bars do not give the average of the peak window")
    return chosen


def rfmt(source: Source) -> Trace:
    """Show five customers' occasions beside the features made from them, and every customer.

    Basis: Section 3.2.3 (Equations 24 to 27); Section 3.2.5; Table 3.12 (`customer_calib`);
    SD-127.
    """
    with _main_file(source) as conn:
        divided = _divide(source, conn)
        features = _features(source, conn, divided)
        everyone = features[["customer_key", "split_id", *FIGURES[1:]]]
        # the columns that `trace fit` reads, in its order, so that both show the same content code
        passed_on = features[["split_id", *FIGURES]]
        if source.policy.kind == "counts_only":
            table = policy.make_local_table("customers", everyone, conn=conn)
    main = divided.main
    five = _five_customers(divided, features)
    own = main.occasions[main.occasions["customer_key"].isin(five["customer_key"])]
    first = ~own.duplicated("customer_key")  # the occasions run by date
    own = own.assign(counted=np.where(first, "first", "repeat"))
    own = own[["customer_key", "occasion_date", "counted", "value_minor", "n_orders"]]
    place = own["customer_key"].map({key: i for i, key in enumerate(five["customer_key"])})
    own = own.loc[place.sort_values(kind="mergesort").index]
    if source.policy.kind == "counts_only":
        reason = "The occasions of a customer are not shown for this dataset"
        shown = ((table,), Withheld(reason, None, {"occasions": len(main.occasions)}), ())
    else:
        ends = {w.split_id: w.calib_end.isoformat() for w in divided.windows}
        shown = show(
            source,
            [
                Part("five", five, pd.Series(divided.cutoff, index=five.index, dtype=object)),
                Part("occasions", own, "occasion_date"),
                Part("customers", everyone, everyone["split_id"].map(ends)),
            ],
            files=False,
        )
    counts = []
    for window in divided.windows:
        if window.split_id not in splits.MAIN_CALIB:
            continue
        before = len(main.until(window.calib_end.isoformat()).occasions)
        after = int((features["split_id"] == window.split_id).sum())
        recorded = int(divided.stored[window.split_id]["n_customers_calib"])  # type: ignore[call-overload]
        name = "rows" if window.split_id == "reporting" else f"{window.split_id} rows"
        count = Count(
            name, before, before - after, after, (before, before - recorded, recorded), "merged"
        )
        require_recorded("rfmt", count)
        counts.append(count)
    return make_trace(
        source,
        "rfmt",
        "RFM-T: the occasions of a customer and the four features made from them",
        functions=("features.rfm_t",),
        basis="Section 3.2.3 (Equations 24 to 27)",
        chain=("splits", "fit"),
        digests=(frame_digest(main.occasions), frame_digest(passed_on)),
        counts=sorted(counts, key=lambda c: c.name != "rows"),
        shown=shown,
        notes=[
            "x counts the occasions after the first. t_x runs from the first occasion to the last,"
            f" and t_cal from the first to the end of the calibration. {UNITS}",
            f"m_x_amt is the average value of the occasions after the first, in"
            f" {source.cfg.currency}. It is 0 when there are none.",
            "The Output line counts the customers of the reporting split, and its content code"
            " covers the customers of every split.",
        ],
    )


def journey(source: Source) -> Trace:
    """Follow one row that each rule removes, and one that is kept, from the export to a customer.

    Basis: Section 3.2.1.2; Section 3.2.3; Section 3.2.5; SD-126; docs/redefense/PLAN.md 3.2.
    """
    if not policy.step_applies("journey", source.cfg, source.policy):
        raise TraceRefused(
            f"trace journey shows rows of the export; {source.cfg.dataset_id} gives counts only."
        )
    with _main_file(source) as conn:
        divided = _divide(source, conn)
        features = _features(source, conn, divided)
    features = features[features["split_id"] == "reporting"]
    rows = joined(source)
    gone = _removed_rows(source)
    fate = pd.Series(KEPT, index=rows.index, dtype=object)
    for name, removed in gone.items():
        fate[cleaning.is_in(rows, removed)] = f"removed by {name}"
    picked, notes = _pick(source, divided, features, rows, fate)
    main, days = divided.main, rows[cleaning.DAY]
    parts: dict[str, list[pd.DataFrame]] = {
        name: [] for name in ("picked", "excel", "lines", "order", "occasion", "customer")
    }
    hidden = {RAW + header for header in read_raw(source).inputs["username"]}
    cells = [c for c in rows.columns if c.startswith(RAW) and c not in hidden]
    for name, at in picked.items():
        row = rows.loc[[at]]
        place = row[clean.SOURCE_ORDER]
        why = pd.DataFrame(
            {"what_happens": fate[at], "why": _why(source, name, row), "order_id": row["order_id"]}
        )
        parts["picked"].append(pd.concat([why, place], axis=1).assign(journey=name))
        parts["excel"].append(row[[*clean.SOURCE_ORDER, *cells]].assign(journey=name))
        same = rows.index == at
        if name != "r1":  # a row with no order or no buyer leads nowhere
            same |= (rows["order_id"] == row["order_id"].iloc[0]).to_numpy(dtype=bool)
        lines = rows.loc[same, list(source.frame.columns)]
        lines.insert(0, "what_happens", fate[same])
        parts["lines"].append(lines.assign(journey=name))
        if name == "r1":
            continue
        order = main.orders[main.orders["order_id"] == row["order_id"].iloc[0]]
        keys = order[["customer_key", "order_date"]].set_axis(
            ["customer_key", "occasion_date"], axis=1
        )
        parts["order"].append(order.assign(journey=name))
        parts["occasion"].append(main.occasions.merge(keys).assign(journey=name))
        of_buyer = features["customer_key"] == row["customer_key"].iloc[0]
        parts["customer"].append(features.loc[of_buyer, FIGURES].assign(journey=name))
    dated = {"order": "order_date", "occasion": "occasion_date"}
    shown = []
    for name, frames in parts.items():
        frame = pd.concat(frames) if frames else pd.DataFrame({"journey": []}, dtype=object)
        frame = frame[["journey", *(c for c in frame.columns if c != "journey")]]
        day: str | pd.Series = dated.get(name, "")
        if name in ("picked", "excel", "lines"):
            day = days.loc[frame.index]
        elif name == "customer" or day not in frame.columns:
            day = pd.Series(divided.cutoff, index=frame.index, dtype=object)
        shown.append(Part(name, frame, day, as_is=True))
    kept = int(KEPT in picked)
    trace = make_trace(
        source,
        "journey",
        "Journey: six rows of the export, from the file to the customer's features",
        functions=(
            "clean.apply_rules",
            "occasions.apply_r4_orders",
            "clean.apply_r5",
            "occasions.build_occasions",
            "features.rfm_t",
        ),
        basis="Section 3.2.1.2; Section 3.2.3; Section 3.2.5",
        chain=(None, None),
        digests=(frame_digest(shown[1].frame), frame_digest(shown[5].frame)),
        counts=[Count("rows picked", len(picked), len(picked) - kept, kept)],
        shown=show(source, shown),
        notes=[
            "The column journey says which row is followed: one removed by each rule, and one kept."
            " The rules work on rows, so an order can lose one row and keep another.",
            "The table customer holds the buyer's features, made from the orders that were kept."
            f" {UNITS} m_x_amt is in {source.cfg.currency}.",
            *notes,
        ],
    )
    if source.seed is None:
        return trace
    return replace(trace, command=f"{trace.command} --seed {source.seed}")


# The rows, worked out again and compared with the main file


@contextmanager
def _main_file(source: Source) -> Iterator[sqlite3.Connection]:
    """Open the main file read-only, and refuse it when another run has built it since the load.

    Basis: 3.2.11; 3.2.12; 3.3.3; SD-95.
    """
    with closing(db.open_main(source.cfg, readonly=True)) as conn:
        if integrity.build_run_id(conn) != source.run_id:
            raise IntegrityFailure("trace_run", "another run built the main file meanwhile")
        yield conn


def _after_the_rules(source: Source) -> Frames:
    """Return the lines after the last rule, their orders and their occasions.

    Basis: Section 3.2.3; Section 3.2.5; SD-71; SD-73.
    """
    if "after_the_rules" in source.memo:
        return source.memo["after_the_rules"]  # type: ignore[return-value]
    cleaning.replay(source)  # the counts of R1 to R3 must agree first
    lines = cleaning.after_r5(source)
    recorded = _lines_after_the_rules(source)
    if recorded != len(lines):
        raise IntegrityFailure(
            "trace_counts", f"the rules keep {len(lines)} rows now and {recorded} in the run"
        )
    header = cleaning.clean_orders(source).kept_orders
    header = header[header["order_id"].isin(lines["order_id"])].reset_index(drop=True)
    days = occasions.build_occasions(header)
    days = days.assign(occasion_date=days["occasion_date"].dt.strftime("%Y-%m-%d"))
    result = Frames(lines, header, days)
    source.memo["after_the_rules"] = result
    return result


def _lines_after_the_rules(source: Source) -> int:
    rule = RULES["r5" if source.cfg.r5 else "r4"]
    if rule not in source.ledger:
        raise IntegrityFailure("trace_counts", f"the run's ledger has no entry {rule}")
    return source.ledger[rule][2]


def _split_rows(conn: sqlite3.Connection) -> dict[str, dict[str, object]]:
    found = conn.execute("SELECT * FROM split")
    columns = [column[0] for column in found.description]
    rows = [dict(zip(columns, row, strict=True)) for row in found]
    return {str(row["split_id"]): row for row in rows}


def _cutoff(stored: Mapping[str, Mapping[str, object]]) -> str:
    return str(stored["reporting"]["calib_end"]) if "reporting" in stored else NO_CUTOFF


def _require_frames(conn: sqlite3.Connection, main: Frames) -> None:
    """Refuse when a table of the main file differs from the replayed rows up to the cutoff.

    Basis: Table 3.13; D1.6; SD-126.
    """
    for table, frame in (
        ("line_item", main.lines),
        ("order_header", main.orders),
        ("orders", main.occasions),
    ):
        require_main(conn, table, frame, KEYS[table])


def _divide(source: Source, conn: sqlite3.Connection) -> Division:
    """Plan the windows again, divide the rows at the cutoff and compare both with the main file.

    Basis: Section 3.2.5; Table 3.7; Table 3.13; D1.6; D1.8; SD-96.
    """
    cfg, stored = source.cfg, _split_rows(conn)
    coverage = months.coverage(cfg, months.observed_dates(source.frame))
    info = months.months_info(coverage, cfg.timezone, role=cfg.role)
    windows = splits.plan_windows(info, cfg.role).windows
    if not windows and not stored:
        raise TraceRefused(f"{cfg.dataset_id} has no split, so there is nothing to show.")
    if not windows or "reporting" not in stored:
        raise IntegrityFailure("trace_windows", "the run and the plan disagree on having a split")
    every = _after_the_rules(source)
    main = every.until(_cutoff(stored))
    _require_frames(conn, main)
    reporting = next(w for w in windows if w.split_id == "reporting")
    found = splits.peak_window(main.orders, _calibration_months(reporting))
    adversarial = splits.adversarial_plan(info, found, cfg.role)
    windows = windows if adversarial is None else (*windows, adversarial)
    if set(stored) != {w.split_id for w in windows}:
        raise IntegrityFailure("trace_windows", "the run and the plan do not have the same splits")
    for window in windows:
        planned = {name: splits._cell(value) for name, value in vars(window).items()}
        planned["tier"] = info.tier
        if any(stored[window.split_id][name] != value for name, value in planned.items()):
            raise IntegrityFailure("trace_windows", f"the {window.split_id} window differs")
    row = stored["reporting"]
    pair = None if found.pair is None else splits._pair_text(found.pair)
    basis = hashing.canonical_json(found.basis).decode("utf-8")
    if (row["peak_window"], row["peak_window_basis"]) != (pair, basis):
        raise IntegrityFailure("trace_peak", "the peak window or its averages differ from the run")
    total = _lines_after_the_rules(source)
    kept = conn.execute("SELECT count(*) FROM line_item").fetchone()[0]
    return Division(every, main, windows, found, stored, (total, total - kept, kept))


def _features(source: Source, conn: sqlite3.Connection, divided: Division) -> pd.DataFrame:
    """Return the features of every split in the main file, once they equal `customer_calib`.

    Basis: Section 3.2.3; Table 3.12 (`customer_calib`); D1.7.
    """
    exp = source.cfg.minor_unit_exp
    frame = pd.concat(
        [
            rfm_t(divided.main.occasions, w.calib_end, minor_unit_exp=exp).assign(
                split_id=w.split_id
            )
            for w in divided.windows
            if w.split_id in splits.MAIN_CALIB
        ],
        ignore_index=True,
    )
    frame = frame.sort_values(list(KEYS["customer_calib"]), ignore_index=True)
    require_main(conn, "customer_calib", frame, KEYS["customer_calib"])
    return frame


def _calibration_months(window: splits.Window) -> list[pd.Period]:
    return list(pd.period_range(window.calib_start, window.calib_end, freq="M"))


# What the steps show


def _digests(divided: Division) -> tuple[str, str]:
    return frame_digest(divided.every.occasions), frame_digest(divided.main.occasions)


def _kept_and_sealed(divided: Division) -> list[Count]:
    """Return the rows after R5, those not in the main file and those in it, for each table.

    The sealed counts go into the trace only, never into a log line.

    Basis: Section 3.2.5; D1.6; SD-7.
    """
    every, main = divided.every, divided.main
    counts = []
    for name, before, after, recorded in (
        ("occasions", len(every.occasions), len(main.occasions), None),
        ("orders", len(every.orders), len(main.orders), None),
        ("lines", len(every.lines), len(main.lines), divided.lines),
    ):
        counts.append(Count(name, before, before - after, after, recorded, "none"))
        require_recorded("splits", counts[-1])
    return counts


def _customers(divided: Division, window: splits.Window) -> Count:
    """Return the customers of a window, those first seen in its holdout, and those it scores.

    Basis: Section 3.2.3; Section 3.2.5; Table 3.12 (`split`).
    """
    reporting = window.split_id == "reporting"
    days = (divided.every if reporting else divided.main).occasions
    first = days.groupby("customer_key")["occasion_date"].min()
    scored = int((first <= window.calib_end.isoformat()).sum())
    row = divided.stored[window.split_id]
    known, new = int(row["n_customers_calib"]), int(row["n_new_in_holdout"])  # type: ignore[call-overload]
    count = Count(
        "customers" if reporting else f"{window.split_id} customers",
        len(first), len(first) - scored, scored, (known + new, new, known), "none",
    )  # fmt: skip
    require_recorded("splits", count)
    return count


def _merged(every: Frames) -> pd.DataFrame:
    """Return the orders of each day on which a customer ordered more than once."""
    days = every.occasions.loc[
        every.occasions["n_orders"] >= 2, ["occasion_id", "customer_key", "occasion_date"]
    ].rename(columns={"occasion_date": "order_date"})
    rows = days.merge(every.orders, on=["customer_key", "order_date"], validate="one_to_many")
    first = ["occasion_id", "order_id", "order_date", "value_minor"]
    return rows[[*first, *(c for c in every.orders.columns if c not in first)]]


def _pairs(found: splits.PeakResult) -> Table:
    """Return the average of each pair of months, as stored and as a decimal number.

    Basis: Section 3.2.5; D1.8; SD-6.
    """
    chosen = None if found.pair is None else splits._pair_text(found.pair)
    rows = [
        [pair, average, float(Fraction(average)), "yes" if pair == chosen else None]
        for pair, average in sorted(found.basis.items())
    ]
    columns = ["pair", "average", "average_decimal", "chosen"]
    return policy.make_peak_table("pairs", pd.DataFrame(rows, columns=columns, dtype=object))


def _why_no_peak(found: splits.PeakResult) -> list[str]:
    if found.pair is not None:
        return []
    return [
        "There is no peak window, because no complete calendar year lies inside the reporting"
        " calibration."
    ]


def _five_customers(divided: Division, features: pd.DataFrame) -> pd.DataFrame:
    """Return five customers of the reporting split and why each was picked.

    The candidates run by their first line in the export and never by key, because a key differs
    on each laptop.

    Basis: Section 3.2.3; 3.2.12.
    """
    table = features.loc[features["split_id"] == "reporting", FIGURES].set_index("customer_key")
    lines = divided.main.lines
    table = table.loc[lines.loc[clean._source_order(lines), "customer_key"].drop_duplicates()]
    days = divided.main.occasions
    several = days.loc[days["n_orders"] >= 2, "customer_key"]
    chosen: dict[str, str] = {}
    for why, mask in (
        ("no repeat", table["x"] == 0),
        ("one repeat", table["x"] == 1),
        ("two repeats", table["x"] == 2),
        ("two orders on one day", table.index.isin(several)),
        ("the most repeats", table["x"] == table["x"].max()),
    ):
        key = next((k for k in table.index[mask] if k not in chosen), None)
        if key is not None:
            chosen[key] = why
    for key in table.index:
        if len(chosen) == min(5, len(table)):
            break
        chosen.setdefault(key, "the next in the export")
    five = table.loc[list(chosen)].reset_index()
    five.insert(0, "why", pd.Series(list(chosen.values()), dtype=object))
    return five


def _removed_rows(source: Source) -> dict[str, pd.DataFrame]:
    """Return the rows that each of R1 to R5 removes, where R4 is lines and orders.

    Basis: Section 3.2.3; Table 3.1; SD-71.
    """
    steps, kept = cleaning.replay(source), cleaning.clean_orders(source).kept
    gone = {name: steps[RULES[name]].removed for name in ("r1", "r2", "r3")}
    before = steps[RULES["r4"]].before
    gone["r4"] = before[~cleaning.is_in(before, kept)]
    gone["r5"] = kept[~cleaning.is_in(kept, cleaning.after_r5(source))]
    return gone


def _pick(
    source: Source,
    divided: Division,
    features: pd.DataFrame,
    rows: pd.DataFrame,
    fate: pd.Series,
) -> tuple[dict[str, int], list[str]]:
    """Return the index of the row that each journey follows, and a note for each without one.

    A removed row whose buyer has features is preferred. So is a kept row of a day with two
    orders whose buyer has two repeats or more, then one whose buyer has a repeat.

    Basis: Section 3.2.5; SD-126.
    """
    seed = source.cfg.seed if source.seed is None else source.seed
    rows = rows.loc[clean._source_order(rows)]
    rows = rows[rows[cleaning.DAY].str.slice(0, 10).le(divided.cutoff).fillna(False).astype(bool)]
    repeats = rows["customer_key"].map(features.set_index("customer_key")["x"])
    days = divided.main.occasions
    several = days.loc[days["n_orders"] >= 2, ["customer_key", "occasion_date"]]
    purchases = pd.MultiIndex.from_arrays(
        [rows["customer_key"], rows[cleaning.DAY].str.slice(0, 10)]
    )
    merged = purchases.isin(pd.MultiIndex.from_frame(several))
    picked, notes = {}, []
    for name in (*RULES, KEPT):
        mine = fate[rows.index] == (KEPT if name == KEPT else f"removed by {name}")
        wishes = [merged & (repeats >= 2), repeats >= 1] if name == KEPT else [repeats.notna()]
        pools = [rows.index[mine & wish] for wish in wishes] + [rows.index[mine]]
        pool = next((p for p in pools if len(p)), None)
        if pool is None:
            notes.append(f"{name} removes no row dated up to the cutoff, so it has no journey.")
            continue
        # Not a secret: the seed must give the same row again.
        chance = random.Random(f"{seed}:{name}")  # noqa: S311
        picked[name] = int(pool[chance.randrange(len(pool))])
    return picked, notes


def _why(source: Source, name: str, row: pd.DataFrame) -> str | None:
    """Say why the rule removes the row, in words short enough for a terminal column.

    Basis: Section 3.2.3; Table 3.1.
    """
    if name == "r1":
        return "no order ID" if row["order_id"].isna().iloc[0] else "no buyer"
    if name == "r2":
        return canonical.status_label(row[LABEL].fillna("").iloc[0])
    if name == "r3":
        step = cleaning.replay(source)[RULES["r3"]]
        copy = cleaning.first_copies(step)[cleaning.is_in(step.before, row)].iloc[0]
        sheet = "" if copy["_src_sheet"] == row["_src_sheet"].iloc[0] else copy["_src_sheet"]
        where = f", sheet {sheet}" if sheet else ""
        return f"copies file {copy['_src_file']} row {copy['_src_row']}{where}"
    if name == "r4":
        step = cleaning.replay(source)[RULES["r4"]]
        bad = bool(step.mask[cleaning.is_in(step.before, row)][0])
        return cleaning.BAD_LINE if bad else cleaning.BAD_ORDER
    return "outside the months" if name == "r5" else None
