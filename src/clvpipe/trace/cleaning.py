"""The steps from the export to the last cleaning rule, one at a time.

`export`, `read`, `canonical` and `hashed` show what the loader read and made of it. `r1` to `r5`
show the rules.

`replay` applies the pipeline's own rules, `stage1.clean.RULES`, one by one and keeps the rows
before and after each. It then runs `stage1.clean.apply_rules`, the function that a Stage 1 run
calls, and refuses when the two do not end at the same rows.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import canonical as intake
from clvpipe.stage1 import clean, months, occasions, pseudonymize
from clvpipe.trace import planted, policy
from clvpipe.trace.checks import frame_digest, require_recorded, require_same_rows
from clvpipe.trace.model import Count, Table, Trace, TraceRefused, Withheld
from clvpipe.trace.raw import LABEL, NAME, RAW, joined, read_raw
from clvpipe.trace.source import Source

DAY = "order_timestamp"
SAME_FILE, OTHER_FILE = "within one file", "across files"
BAD_LINE, BAD_ORDER = "line at 0 or less", "order at 0 or less"


@dataclass(frozen=True)
class Part:
    """One table to show: its rows, what dates them and which of them the step removes.

    `as_is` keeps the order of its columns; otherwise the place in the export comes first.
    """

    name: str
    frame: pd.DataFrame
    day: str | pd.Series | None = DAY
    removed: np.ndarray | None = None
    as_is: bool = False


@dataclass(frozen=True)
class RuleStep:
    """The rows one rule read and which of them it removes.

    Basis: Section 3.2.3; Table 3.1.
    """

    before: pd.DataFrame
    mask: np.ndarray

    @property
    def removed(self) -> pd.DataFrame:
        return self.before.loc[self.mask]

    @property
    def after(self) -> pd.DataFrame:
        return self.before.loc[~self.mask].reset_index(drop=True)


def replay(source: Source) -> Mapping[str, RuleStep]:
    """Return what R1 to R4 each read and removed, by rule name.

    The counts of R1 to R3 must equal the run's ledger. The ledger entry of R4 also counts the
    lines of orders worth 0 or less, which `occasions.apply_r4_orders` removes later, so only
    the rows R4 reads are compared here.

    Basis: Section 3.2.3; Table 3.1; Table 3.12 (`cleaning_ledger`); SD-71.
    """
    if "replay" in source.memo:
        return source.memo["replay"]  # type: ignore[return-value]
    entries: list[clean.LedgerEntry] = []
    applied = clean.apply_rules(source.frame, entries)
    steps: dict[str, RuleStep] = {}
    rows = source.frame.reset_index(drop=True)
    for rule, removes in clean.RULES:
        steps[rule] = RuleStep(rows, removes(rows).to_numpy(dtype=bool))
        rows = steps[rule].after
    require_same_rows("the replay", rows, "apply_rules", applied.drop(columns="line_no"))
    for entry in entries:
        recorded = source.ledger.get(entry.rule)
        if recorded is None:
            raise IntegrityFailure("trace_counts", f"the run's ledger has no entry {entry.rule}")
        count = _count(steps[entry.rule], recorded)
        if entry.rule != "R4_non_positive":
            require_recorded(entry.rule, count)
        elif recorded[0] != count.before or recorded[1] < count.removed:
            raise IntegrityFailure("trace_counts", f"{entry.rule} does not agree with the ledger")
    source.memo["replay"] = steps
    return steps


def r1(source: Source) -> Trace:
    """Show rule R1: rows with no order ID or no buyer.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R1); SD-52.
    """
    rule = "R1_unattributed"
    step = replay(source)[rule]
    count = _count(step, source.ledger[rule])
    tables, withheld, notes = _tables(source, step)
    return Trace(
        step="r1",
        title="R1: remove rows with no order ID or no buyer",
        dataset=source.cfg.dataset_id,
        role=source.cfg.role,
        functions=("clvpipe.stage1.clean.apply_rules", "clvpipe.stage1.clean.r1_unattributed"),
        basis="Section 3.2.3; Table 3.1 (R1)",
        command=f"python -m clvpipe trace r1 --dataset {source.cfg.dataset_id}",
        previous_step="canonical",
        next_step="r2",
        source_run_id=source.run_id,
        source_commit=source.run_commit,
        trace_commit=source.trace_git.commit,
        trace_dirty=source.trace_git.dirty,
        input_digest=frame_digest(step.before),
        output_digest=frame_digest(step.after),
        counts=(count,),
        tables=tables,
        withheld=withheld,
        notes=notes,
    )


def _count(step: RuleStep, recorded: tuple[int, int, int]) -> Count:
    before, removed = len(step.before), int(step.mask.sum())
    return Count("rows", before, removed, before - removed, recorded)


def _tables(
    source: Source, step: RuleStep
) -> tuple[tuple[Table, ...], Withheld | None, tuple[str, ...]]:
    """Return the tables before, removed and after, what is withheld, and the notes."""
    return show(source, _parts(step))


def _parts(step: RuleStep) -> list[Part]:
    return [
        Part("before", step.before, removed=step.mask),
        Part("removed", step.removed),
        Part("after", step.after),
    ]


def show(
    source: Source, parts: Sequence[Part], *, money: bool = True, files: bool = True
) -> tuple[tuple[Table, ...], Withheld | None, tuple[str, ...]]:
    """Return the tables that may be shown, what is withheld, and the notes.

    `money` says that the tables hold money in minor units, and `files` that they name the export
    files by number. A note then explains each.

    Basis: 3.2.5; C-25; SD-117; SD-126.
    """
    rule = source.policy
    if rule.kind == "counts_only":
        return (), Withheld(rule.reason, None, {p.name: len(p.frame) for p in parts}), ()
    tables, hidden = [], {}
    for part in parts:
        frame = part.frame if part.as_is else _source_first(part.frame)
        table, hidden[part.name] = policy.make_table(
            rule, part.name, frame, day=part.day, removed=part.removed
        )
        tables.append(table)
    withheld = None
    if rule.kind == "until_cutoff":
        withheld = Withheld(rule.reason, rule.cutoff, hidden)
    notes = []
    if money:
        exp = source.cfg.minor_unit_exp
        notes.append(f"Money is in minor units: {10**exp} is {source.cfg.currency} 1.")
    if files:
        notes += [f"_src_file {i} is {name}." for i, name in enumerate(source.files)]
    notes += [
        f"{t.name}: the first {len(t.rows):,} rows are kept of {t.rows_total - hidden[t.name]:,}."
        for t in tables
        if len(t.rows) < t.rows_total - hidden[t.name]
    ]
    return tuple(tables), withheld, tuple(notes)


def _source_first(frame: pd.DataFrame) -> pd.DataFrame:
    """Put the file, sheet and row number first, so a row can be found in the export.

    Basis: FRAMES.md Section 1.
    """
    if not set(clean.SOURCE_ORDER) <= set(frame.columns):
        return frame  # one row per order, or a planted case
    rest = [c for c in frame.columns if c not in clean.SOURCE_ORDER]
    return frame[[*clean.SOURCE_ORDER, *rest]]


def make_trace(
    source: Source,
    step: str,
    title: str,
    *,
    functions: tuple[str, ...],
    basis: str,
    chain: tuple[str | None, str | None],
    digests: tuple[str, str],
    counts: Sequence[Count],
    shown: tuple[tuple[Table, ...], Withheld | None, tuple[str, ...]],
    notes: Sequence[str] = (),
) -> Trace:
    """Return the trace of a step, with the run and the code it shows.

    `notes` are added for every dataset, so they never hold a value of the export.
    """
    tables, withheld, own_notes = shown
    return Trace(
        step=step,
        title=title,
        dataset=source.cfg.dataset_id,
        role=source.cfg.role,
        functions=tuple(f"clvpipe.stage1.{name}" for name in functions),
        basis=basis,
        command=f"python -m clvpipe trace {step} --dataset {source.cfg.dataset_id}",
        previous_step=chain[0],
        next_step=chain[1],
        source_run_id=source.run_id,
        source_commit=source.run_commit,
        trace_commit=source.trace_git.commit,
        trace_dirty=source.trace_git.dirty,
        input_digest=digests[0],
        output_digest=digests[1],
        counts=tuple(counts),
        tables=tables,
        withheld=withheld,
        notes=(*notes, *own_notes),
    )


def _less(name: str, before: int, removed: int) -> Count:
    return Count(name, before, removed, before - removed)


def _require_start(source: Source) -> None:
    """Refuse when the run gave R1 another number of rows than the loader gives now.

    Basis: Table 3.12 (`cleaning_ledger`); Table 3.13; SD-126.
    """
    recorded = source.ledger.get("R1_unattributed")
    if recorded is None or recorded[0] != len(source.frame):
        raise IntegrityFailure(
            "trace_counts",
            f"the loader gives {len(source.frame)} rows and the run's ledger does not start there",
        )


def export(source: Source) -> Trace:
    """Show what the builder of the synthetic export says it planted beside what is read.

    Basis: Stage 1 SPEC Section 8; SD-126; PANEL_COMMENTS.md (PC-3).
    """
    if not policy.step_applies("export", source.cfg, source.policy):
        raise TraceRefused("trace export is for synthetic data: only that export has a manifest.")
    _require_start(source)
    raw = read_raw(source)
    found = planted.compare(source, joined(source))
    parts = [Part("planted", found.items, None), Part("cases", found.cases, None)]
    return make_trace(
        source,
        "export",
        "Export: what the builder planted and what Stage 1 reads",
        functions=("formats.read_export",),
        basis="Stage 1 SPEC Section 8; Table 3.3",
        chain=(None, "read"),
        digests=(found.digest, frame_digest(raw.frame)),
        counts=[
            Count("rows", len(source.frame), 0, len(source.frame), change="none"),
            Count("orders", found.orders, 0, found.orders, change="none"),
        ],
        shown=show(source, parts, money=False),
        notes=[
            f"The builder used seed {found.seed}. The export does not hold it, so it is not"
            " checked.",
            "Stage 1 does not read the files in fixtures/.",
        ],
    )


def read(source: Source) -> Trace:
    """Show the rows of each file and sheet as the export holds them, mapped columns only.

    Basis: Table 3.3; stage SPEC 4.3 (allowlist); SD-51.
    """
    _require_start(source)
    raw = read_raw(source)
    in_file = Counter(number for number, _, _ in raw.sheets)
    seen: Counter[int] = Counter()
    counts = [_less("rows", len(raw.frame), int(raw.blank.sum()))]
    for number, size, blank in raw.sheets:
        seen[number] += 1
        name = f"file {number}" + (f" sheet {seen[number]}" if in_file[number] > 1 else "")
        counts.append(_less(name, size, blank))
    own = raw.frame.drop(columns=[NAME, LABEL])
    kept = own.loc[~raw.blank]
    days = raw.frame[clean.SOURCE_ORDER].merge(
        source.frame[[*clean.SOURCE_ORDER, DAY]], on=clean.SOURCE_ORDER, how="left"
    )[DAY]
    return make_trace(
        source,
        "read",
        "Read: the rows of the export, before any change",
        functions=(
            f"loaders.{source.cfg.loader}.load",
            "loaders.intake",
            "formats.read_export",
        ),
        basis="Table 3.3; Table 3.4",
        chain=("export" if source.cfg.role == "synthetic" else None, "canonical"),
        digests=(frame_digest(raw.frame), frame_digest(kept)),
        counts=counts,
        shown=show(source, [Part("after", kept, days.loc[~raw.blank])], money=False),
        notes=["Only the columns that the column map names are read. Blank rows are skipped."],
    )


def canonical(source: Source) -> Trace:
    """Show the export's own cells beside the canonical fields that are made from them.

    Basis: Table 3.4; Section 4.3; Section 4.4; D1.1; D1.7; D1.16.
    """
    _require_start(source)
    raw, rows = read_raw(source), joined(source)
    columns, notes = list(clean.SOURCE_ORDER), []
    for field, headers in raw.inputs.items():
        columns += [c for h in headers if (c := RAW + h) in rows.columns and c not in columns]
        columns.append("customer_key" if field == "username" else field)
        spec = raw.column_map.fields[field]
        if spec.derive is not None:
            notes.append(f"{field} is made by {spec.derive} from: {', '.join(headers)}.")
    before = int((~raw.blank).sum())
    outside = before - len(source.frame)
    cut = Count("rows", before, outside, len(source.frame), None, "removed" if outside else "none")
    return make_trace(
        source,
        "canonical",
        "Canonical: each cell of the export and the field made from it",
        functions=("canonical.to_canonical",),
        basis="Table 3.4; Section 3.2.1.2",
        chain=("read", "r1"),
        digests=(
            frame_digest(raw.frame.loc[~raw.blank].drop(columns=[NAME, LABEL])),
            frame_digest(source.frame),
        ),
        counts=[cut],
        shown=show(source, [Part("fields", rows[columns]), Part("after", source.frame)]),
        notes=notes,
    )


def hashed(source: Source) -> Trace:
    """Show each username beside the customer key that the loader gave its row.

    The key is the loader's own; nothing is hashed here. A name with two keys, two names with one
    key, or an empty name with a key is refused.

    Basis: 3.2.12 (keyed hash); 3.2.1.2; stage SPEC 4.4; D1.3; SD-104; SD-126 point 5.
    """
    _require_start(source)
    rows = joined(source)
    names = rows[clean.SOURCE_ORDER].assign(
        raw_name=rows[RAW + read_raw(source).inputs["username"][0]],
        read_as=rows[NAME],
        normalized=rows[NAME].map(
            lambda v: None if v is None else pseudonymize.normalize(v) or None
        ),
        customer_key=rows["customer_key"],
    )
    named = names.loc[names["normalized"].notna()]
    pairs = named[["normalized", "customer_key"]].drop_duplicates()
    if (
        not names["normalized"].isna().equals(names["customer_key"].isna())
        or pairs["normalized"].duplicated().any()
        or pairs["customer_key"].duplicated().any()
    ):
        raise IntegrityFailure("trace_hash", "a name and its key do not go one to one")
    printed = named["raw_name"].astype(str)  # the number 13085.0 and the text "13085.0" are two
    spellings = len(pd.DataFrame({"raw": printed, "name": named["normalized"]}).drop_duplicates())
    several = int((named.groupby("normalized")["_src_file"].nunique() > 1).sum())
    digest = frame_digest(source.frame)
    return make_trace(
        source,
        "hash",
        "Hash: each username and the customer key it becomes",
        functions=("pseudonymize.normalize", "pseudonymize.hash_usernames"),
        basis="Section 3.2.12; Section 3.2.1.2",
        chain=("canonical", "r1"),
        digests=(digest, digest),
        counts=[
            Count("rows", len(names), 0, len(names), change="none"),
            Count("names hashed", len(names), len(names) - len(named), len(named), change="none"),
            Count(
                "different names", spellings, spellings - len(pairs), len(pairs), change="merged"
            ),
            Count(
                "names in several files", len(pairs), len(pairs) - several, several, change="none"
            ),
        ],
        shown=show(source, [Part("names", names, rows[DAY])], money=False),
        notes=[
            "The loader hashes while it makes the canonical rows. A row with an empty name gets no"
            " key, and R1 removes it.",
            "Different names: spellings in the files, spellings that share a key with another,"
            " and names.",
            "Names in several files: all names, those in one file, and those in more than one.",
        ],
    )


def r2(source: Source) -> Trace:
    """Show rule R2: rows whose status is not a completed purchase, by the export's own label.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R2); D1.2; SD-86; SD-90.
    """
    rule = "R2_status"
    step = replay(source)[rule]
    labels = step.before[clean.SOURCE_ORDER].merge(
        joined(source)[[*clean.SOURCE_ORDER, LABEL]], on=clean.SOURCE_ORDER, how="left"
    )[LABEL]
    labels = labels.fillna("").map(intake.status_label)
    before, removed = labels.value_counts(), labels[step.mask].value_counts()
    return make_trace(
        source,
        "r2",
        "R2: remove rows that are not a completed purchase",
        functions=("clean.apply_rules", "clean.r2_status"),
        basis="Section 3.2.3; Table 3.1 (R2)",
        chain=("r1", "r3"),
        digests=(frame_digest(step.before), frame_digest(step.after)),
        counts=[
            _count(step, source.ledger[rule]),
            *(
                _less(name, int(before[name]), int(removed.get(name, 0)))
                for name in sorted(before.index)
            ),
        ],
        shown=_tables(source, RuleStep(_with(step.before, {LABEL: labels}), step.mask)),
    )


def r3(source: Source) -> Trace:
    """Show rule R3: each repeated line beside the place of the copy that is kept.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R3); FRAMES.md rule 5; SD-77.
    """
    rule = "R3_duplicate"
    step = replay(source)[rule]
    kept = first_copies(step)
    same = (kept["_src_file"] == step.before["_src_file"]).to_numpy(dtype=bool)
    within, total = int((step.mask & same).sum()), len(step.before)
    copies = {f"kept{name}": kept[name] for name in clean.SOURCE_ORDER}
    copies["copy"] = pd.Series(np.where(same, SAME_FILE, OTHER_FILE), index=kept.index)
    before, removed, after = _parts(step)
    removed = Part("removed", _with(step.before, copies).loc[step.mask])
    return make_trace(
        source,
        "r3",
        "R3: remove lines that repeat a line already read",
        functions=("clean.apply_rules", "clean.r3_duplicate"),
        basis="Section 3.2.3; Table 3.1 (R3)",
        chain=("r2", "r4"),
        digests=(frame_digest(step.before), frame_digest(step.after)),
        counts=[
            _count(step, source.ledger[rule]),
            _less(SAME_FILE, total, within),
            _less(OTHER_FILE, total - within, int(step.mask.sum()) - within),
        ],
        shown=show(source, [before, removed, after]),
    )


def r4(source: Source) -> Trace:
    """Show rule R4: lines at 0 or less, then the lines of orders at 0 or less.

    Basis: Section 3.2.3; Table 3.1; Stage 1 SPEC Section 4.5 (R4); H-10; SD-4; SD-71.
    """
    rule = "R4_non_positive"
    lines, cleaned = replay(source)[rule], clean_orders(source)
    removed = ~is_in(lines.before, cleaned.kept)
    of_orders = removed & ~lines.mask
    step = RuleStep(lines.before, removed)
    unnumbered = cleaned.kept.drop(columns="line_no")
    require_same_rows("trace r4", step.after, "apply_r4_orders", unnumbered)
    count = _count(step, source.ledger[rule])
    require_recorded(rule, count)
    bad = ~cleaned.orders["order_id"].isin(cleaned.kept_orders["order_id"]).to_numpy(dtype=bool)
    why = pd.Series(np.select([lines.mask, of_orders], [BAD_LINE, BAD_ORDER], ""), dtype=object)
    before, gone, _ = _parts(RuleStep(_with(step.before, {"why": why.replace("", None)}), removed))
    n_lines = int(lines.mask.sum())
    n_orders = lines.before["order_id"].nunique()
    return make_trace(
        source,
        "r4",
        "R4: remove lines and orders worth 0 or less",
        functions=(
            "clean.apply_rules",
            "clean.r4_non_positive",
            "occasions.build_order_header",
            "occasions.apply_r4_orders",
        ),
        basis="Section 3.2.3; Table 3.1 (R4)",
        chain=("r3", "r5" if source.cfg.r5 else "occasions"),
        digests=(frame_digest(step.before), frame_digest(cleaned.kept)),
        counts=[
            count,
            _less("lines at 0 or less", count.before, n_lines),
            _less("lines of orders at 0 or less", count.before - n_lines, int(of_orders.sum())),
            _less("orders", n_orders, n_orders - len(cleaned.kept_orders)),
        ],
        shown=show(
            source,
            [
                before,
                gone,
                Part("after", cleaned.kept),
                Part("orders", cleaned.orders, "order_date", bad),
            ],
        ),
        notes=[
            "An order is worth its lines less the discounts that the seller pays. The table orders"
            " holds the orders that still have a line after the lines at 0 or less are gone.",
        ],
    )


def r5(source: Source) -> Trace:
    """Show rule R5: rows outside the complete months, by month.

    A dataset that gives counts only shows the total alone. The months of the removed rows and
    the first and last day say when the seller's data starts and ends, and SD-127 names neither.

    Basis: Section 3.2.3; Section 3.2.5; Table 3.1; Stage 1 SPEC Section 4.5 (R5); D1.4; D1.14;
    SD-127.
    """
    rule, cfg = "R5_outside_months", source.cfg
    if not policy.step_applies("r5", cfg, source.policy):
        raise TraceRefused(f"{cfg.dataset_id} has no rule R5, so there is nothing to show.")
    replay(source)  # the counts of R1 to R3 must agree before R5 is shown
    cleaned = clean_orders(source)
    coverage = months.coverage(cfg, months.observed_dates(source.frame))
    complete = months.complete_months(coverage, cfg.timezone)
    after = after_r5(source)
    step = RuleStep(cleaned.kept, ~is_in(cleaned.kept, after))
    require_same_rows("trace r5", step.after, "apply_r5", after)
    if rule not in source.ledger:
        raise IntegrityFailure("trace_counts", f"the run's ledger has no entry {rule}")
    count = _count(step, source.ledger[rule])
    require_recorded(rule, count)
    note = (
        f"The data covers {coverage.start} to {coverage.end} ({coverage.basis}). Complete"
        f" months: {len(complete)}" + (f", {complete[0]} to {complete[-1]}." if complete else ".")
    )
    by_month = step.removed[DAY].str.slice(0, 7).value_counts().sort_index()
    months_removed = [_less(str(m), int(n), int(n)) for m, n in by_month.items()]
    total_only = source.policy.kind == "counts_only"
    return make_trace(
        source,
        "r5",
        "R5: remove rows outside the complete months",
        functions=(
            "months.observed_dates",
            "months.coverage",
            "months.complete_months",
            "clean.apply_r5",
        ),
        basis="Section 3.2.3; Section 3.2.5; Table 3.1 (R5)",
        chain=("r4", "occasions"),
        digests=(frame_digest(step.before), frame_digest(after)),
        counts=[count] if total_only else [count, *months_removed],
        shown=_tables(source, step),
        notes=[] if total_only else [note],
    )


@dataclass(frozen=True)
class CleanOrders:
    """What the run held after R4: the kept lines, and the orders before and after the rule.

    Basis: SD-71.
    """

    kept: pd.DataFrame
    orders: pd.DataFrame
    kept_orders: pd.DataFrame
    ledger: tuple[clean.LedgerEntry, ...]


def clean_orders(source: Source) -> CleanOrders:
    """Apply R1 to R4 with the pipeline's functions, in the order of `stage1.pipeline`.

    Basis: SD-71; SD-72.
    """
    if "clean_orders" in source.memo:
        return source.memo["clean_orders"]  # type: ignore[return-value]
    ledger: list[clean.LedgerEntry] = []
    lines = clean.apply_rules(source.frame, ledger)
    orders = occasions.build_order_header(lines, source.frame.attrs["money_levels"])
    kept, kept_orders = occasions.apply_r4_orders(lines, orders, ledger)
    result = CleanOrders(kept, orders, kept_orders, tuple(ledger))
    source.memo["clean_orders"] = result
    return result


def after_r5(source: Source) -> pd.DataFrame:
    """Return the lines that every rule keeps; without rule R5, those that R4 keeps.

    Basis: SD-71; D1.4; D1.16.
    """
    if "after_r5" in source.memo:
        return source.memo["after_r5"]  # type: ignore[return-value]
    cfg, cleaned = source.cfg, clean_orders(source)
    lines = cleaned.kept
    if cfg.r5:
        coverage = months.coverage(cfg, months.observed_dates(source.frame))
        complete = months.complete_months(coverage, cfg.timezone)
        lines = clean.apply_r5(lines, list(cleaned.ledger), complete)
    source.memo["after_r5"] = lines
    return lines


def first_copies(step: RuleStep) -> pd.DataFrame:
    """Return, for each row R3 read, the source position of the first equal line.

    The groups must remove the rows that `r3_duplicate` removes, or the trace stops.

    Basis: FRAMES.md rule 5; SD-16; SD-77.
    """
    rows = step.before.loc[clean._source_order(step.before)]
    line = [c for c in rows.columns if c not in clean.SOURCE_ORDER]
    group = rows.groupby(line, dropna=False, sort=False).ngroup()
    first = group.index.to_series().groupby(group).transform("first").reindex(step.before.index)
    if not np.array_equal(first.to_numpy() != step.before.index.to_numpy(), step.mask):
        raise IntegrityFailure("trace_copies", "a removed line has no kept copy")
    kept = step.before.loc[first, clean.SOURCE_ORDER]
    return kept.set_axis(step.before.index)


def is_in(rows: pd.DataFrame, others: pd.DataFrame) -> np.ndarray:
    """Return which rows are among the others, by their position in the export."""

    def places(frame: pd.DataFrame) -> pd.MultiIndex:
        return pd.MultiIndex.from_frame(frame[clean.SOURCE_ORDER].fillna({"_src_sheet": ""}))

    return places(rows).isin(places(others))


def _with(frame: pd.DataFrame, columns: Mapping[str, pd.Series]) -> pd.DataFrame:
    """Return the frame with columns added in front, where a terminal has room to show them."""
    return pd.concat([pd.DataFrame(dict(columns), index=frame.index), frame], axis=1)
