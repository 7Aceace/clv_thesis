"""The Data trace page, the traces under the steps of the Pipeline run page, and the card's rules.

A trace file is drawn from the file alone (`render_trace`): what it shows is read with
`clvpipe.trace.model.Trace.from_json`, and no code here knows a step. A new trace step therefore
appears on both pages as soon as its file exists. Only a file of the newest succeeded Stage 1 run
of the dataset shown is drawn; any other file is refused with its reason (UI-19).

The viewer writes trace files in one case only: after a `synthetic` run that it has just made
and that succeeded, once the run's log lines are no longer listened to, it calls
`clvpipe.trace.commands.run_step` for each Stage 1 step, with the source loaded once
(`write_run_traces`; SD-126 point 7). For any other dataset it reads what the terminal wrote.

A seller dataset (role `local`) opens to its counts only: no table, no Excel button and no other
download (SD-127 point 8). Every table is drawn with `st.table`, which offers no download, so the
Excel button is the only one.

The before-and-after card names the rules that removed an order from the removed tables of the
run's R1 to R5 trace files, only when all five are whole and match the ledger (`removed_by`).
Nothing here computes a count.

Basis: UI-19; UI-21 (3) to (6); SD-126; SD-127 point 8; docs/redefense/PLAN.md Section 3.6.
"""

from __future__ import annotations

import html
import re
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from contextlib import closing
from pathlib import Path

import pandas as pd
import streamlit as st

from clvpipe.core import config, db, guard, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import ClvError
from clvpipe.demo import public
from clvpipe.demo import source as demo_source
from clvpipe.demo.progress import RULES
from clvpipe.demo.source import DemoRefused
from clvpipe.trace import commands
from clvpipe.trace import source as trace_source
from clvpipe.trace.model import Count, Table, Trace, TraceFormatError
from clvpipe.trace.policy import REMOVED
from clvpipe.trace.writers import HEX64

TRACE_PAGE_ROWS = 20
LOCAL_ROLE = "local"
NO_FILE = "No trace file of this run"
FOLDER_UNREADABLE = "The trace folder of this run cannot be read."
STEP_NAME = re.compile(r"[a-z][a-z0-9_]*")  # how `trace/commands.py` names a step
OPEN_LABEL = "Trace of {step}"
EXCEL_LABEL = "Download the Excel file"
NO_EXCEL = "No Excel file beside this trace file."
OPEN_KEY = "trace_open"
COUNT_COLUMNS = ("count", "change", "before", "removed", "after", "recorded", "match")
MATCH_WORDS = {True: "match", False: "differs", None: "not recorded"}
MARK_FILL = "#ffe699"  # the fill of a removed row in the Excel file (`trace/writers.py`)
REMOVED_BY = "order not in the main file: removed by {rules}"
WRITE_SYNTHETIC_ONLY = (
    "The viewer writes trace files after a synthetic run only (SD-126 point 7). Write the trace"
    " files of this dataset in the terminal."
)
NOT_WRITTEN = "The trace of {step} was not written: {reason} Run it in the terminal:"
NO_RUN = "No succeeded Stage 1 run of {dataset} in this data folder yet. No trace file is shown."
NO_FILES = (
    "No trace file of run {run_id} yet. Write them in the terminal, with the same data folder:"
)
RUN_LINE = (
    "Run {run_id} of {dataset}, the newest succeeded Stage 1 run. Its trace files are in"
    " reports/trace/{run_id}/ of the dataset's folder."
)
# The rows of the Pipeline run page and the trace steps each opens, as UI-21 (3) names them:
# the build or upload row, the reading row, the "Hash usernames" sub-step and each rule row.
# UI-21 (3) says only that the later Stage 1 steps of RD-3 open "under the step they belong to",
# so they get a row here once the group has said which; until then they are not written after
# a run and show on the Data trace page only, when the terminal wrote them.
RUN_STEPS: dict[str, tuple[str, ...]] = {
    "build": ("export",),
    "read": ("read", "canonical"),
    "hash": ("hash",),
    **{rule: (f"r{n}",) for n, rule in enumerate(RULES, start=1)},
}
CARD_STEPS = tuple(RUN_STEPS[rule][0] for rule in RULES)  # r1 to r5, in the order of the rules


class TraceFileRefused(Exception):
    """A trace file that is not drawn; `reason` is the text the page shows."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


# ---------------------------------------------------------------------------------------------
# Finding and reading the files of a run


def session_config(dataset_id: str) -> DatasetConfig:
    """The config of a dataset the viewer may show: synthetic, a public upload or a seller one.

    A seller dataset (role `local`) meets the custodian guard first, as its other pages do.

    Basis: UI-3; UI-11; UI-15; SD-117; SD-118.
    """
    if dataset_id == demo_source.DATASET_ID:
        return demo_source.dataset_config(dataset_id)
    if dataset_id in public.PUBLIC_DATASETS:
        return public.dataset_config(dataset_id)
    cfg = config.load_dataset_config(dataset_id)
    if cfg.role != LOCAL_ROLE:
        raise DemoRefused(f"The viewer shows no trace of {dataset_id}.")
    guard.ensure_custodian(cfg)
    return cfg


def newest_run_id(cfg: DatasetConfig) -> str | None:
    """The ID of the newest Stage 1 run of `cfg`, or None when there is no run yet.

    The newest run decides, with no fallback to an older one: when it did not succeed, no trace
    file is shown, as no report of it is (UI-5; `local.newest_run`). The main file is opened
    read-only and only its `run` rows are read.

    Basis: UI-5; UI-19; SD-113; 3.3.5.
    """
    main = paths.main_path(cfg)
    if not main.is_file():
        return None
    with closing(db.connect(main, readonly=True)) as conn:
        try:
            row = conn.execute(
                "SELECT run_id, status FROM run WHERE stage = 1 AND step = 'run'"
                " ORDER BY rowid DESC LIMIT 1"
            ).fetchone()
        except sqlite3.OperationalError:  # a main file with no tables yet
            return None
    if row is None:
        return None
    if row[1] != "succeeded":
        raise DemoRefused(
            f"The newest Stage 1 run of {cfg.dataset_id} is {row[1]}. No trace file is shown."
        )
    return str(row[0])


def trace_folder(cfg: DatasetConfig, run_id: str) -> Path:
    """`reports/trace/<run_id>/` of the dataset's folder, where `run_step` writes.

    Basis: UI-19; SD-126; `trace/commands.py` (`run_step`).
    """
    return paths.reports_dir(cfg) / "trace" / run_id


def trace_files(cfg: DatasetConfig, run_id: str) -> list[Path]:
    """The trace files of a run: the steps of `commands.STEPS` in its order, then any other.

    A folder that cannot be read is refused with `FOLDER_UNREADABLE`, which names no path.

    Basis: UI-19.
    """
    folder = trace_folder(cfg, run_id)
    if not folder.is_dir():
        return []
    order = list(commands.STEPS)
    try:
        found = [
            p
            for p in folder.iterdir()
            if p.suffix == ".json" and not p.name.startswith(".") and p.is_file()
        ]
    except OSError as exc:  # a folder that cannot be read: its path is never shown
        raise TraceFileRefused(FOLDER_UNREADABLE) from exc
    return sorted(
        found, key=lambda p: (order.index(p.stem) if p.stem in order else len(order), p.stem)
    )


def load_trace(path: Path, cfg: DatasetConfig, run_id: str) -> Trace:
    """Read one trace file, or refuse it with the reason the page shows.

    Refused: a file that cannot be read, or is nested too deeply to be read; one that holds a
    64-character hash, which no trace writes; one that does not follow the format
    (`Trace.from_json`, which also refuses counts that do not add up and a match that does not
    follow from them); one whose step is not its file name, or whose step before or after is not
    a step name; one of another dataset or role; and one of another run than `run_id`, the newest
    succeeded run. A file holds no hash of itself, so a cell changed by hand in a file that
    still follows the format is not found.

    Basis: UI-19; SD-89; plan Section 3.4.
    """
    try:
        raw = path.read_bytes()
    except FileNotFoundError as exc:
        raise TraceFileRefused(NO_FILE) from exc
    except OSError as exc:
        raise TraceFileRefused(f"{path.name} cannot be read.") from exc
    if HEX64.search(raw.decode("utf-8", errors="replace")):
        raise TraceFileRefused(f"{path.name} holds a 64-character hash, so it is not shown.")
    try:
        trace = Trace.from_json(raw)
    except TraceFormatError as exc:
        raise TraceFileRefused(f"{path.name}: {exc.message}") from exc
    except RecursionError as exc:
        raise TraceFileRefused(f"{path.name} is nested too deeply to be read.") from exc
    if trace.step != path.stem:
        raise TraceFileRefused(f"{path.name} holds the step {trace.step}, not {path.stem}.")
    for neighbour in (trace.previous_step, trace.next_step):
        if neighbour is not None and not STEP_NAME.fullmatch(neighbour):
            raise TraceFileRefused(f"{path.name} names a step that is not a step name.")
    if (trace.dataset, trace.role) != (cfg.dataset_id, cfg.role):
        raise TraceFileRefused(
            f"{path.name} is a trace of {trace.dataset} ({trace.role}), not of"
            f" {cfg.dataset_id} ({cfg.role})."
        )
    if trace.source_run_id != run_id:
        raise TraceFileRefused(
            f"{path.name} shows run {trace.source_run_id}, not the newest succeeded run {run_id}."
            f" Write it again: {_command(cfg, trace.step)}"
        )
    return trace


def excel_file(path: Path) -> Path | None:
    """The Excel file that `run_step` writes beside a trace file, when it is there."""
    xlsx = path.with_suffix(".xlsx")
    try:
        return xlsx if xlsx.is_file() else None
    except OSError:
        return None


# ---------------------------------------------------------------------------------------------
# Drawing one file


def counts_frame(trace: Trace) -> pd.DataFrame:
    """The counts of a trace as the page shows them, one row each, every value as text.

    Basis: UI-19; Table 3.12 (`cleaning_ledger`).
    """
    return pd.DataFrame([_count_row(c) for c in trace.counts], columns=list(COUNT_COLUMNS))


def _count_row(c: Count) -> list[str]:
    recorded = "not recorded" if c.recorded is None else ", ".join(map(str, c.recorded))
    return [
        c.name, c.change, str(c.before), str(c.removed), str(c.after), recorded,
        MATCH_WORDS[c.match],
    ]  # fmt: skip


def page_rows(table: Table, page: int, size: int = TRACE_PAGE_ROWS) -> pd.DataFrame:
    """One page of a table's rows, each cell as text and a missing one empty.

    A page past the last one gives the last one.

    Basis: UI-19.
    """
    last = max(0, -(-len(table.rows) // size) - 1)
    page = min(max(page, 0), last)
    rows = table.rows[page * size : (page + 1) * size]
    shown = [["" if cell is None else str(cell) for cell in row] for row in rows]
    return pd.DataFrame(shown, columns=list(table.columns))


def removed_marks(frame: pd.DataFrame) -> pd.DataFrame:
    """The colour of each cell: the rows that say "yes" in the `removed` column are filled.

    Basis: UI-19; plan Section 3.6.
    """
    css = pd.DataFrame("", index=frame.index, columns=frame.columns)
    if REMOVED in frame.columns:
        css.loc[frame[REMOVED] == "yes", :] = f"background-color: {MARK_FILL};"
    return css


def render_trace(
    path: Path, cfg: DatasetConfig, run_id: str, *, key: str, links: bool = False
) -> None:
    """Draw one trace file from the file alone, or say why it is refused.

    The title, the basis, the pipeline functions, the run shown, the exact command, the step
    before and after (buttons that open their files when `links` is set and the file is
    there), the counts with the match against the recorded run, then the tables a page at a
    time with the removed rows coloured, the note on withheld rows, the notes and the Excel
    button. For a seller dataset only the counts and the note on withheld rows are drawn.
    Every text from the file is escaped before it reaches the page.

    Basis: UI-19; UI-21 (3); SD-126 points 3 to 5; SD-127 point 8.
    """
    try:
        trace = load_trace(path, cfg, run_id)
    except TraceFileRefused as exc:
        st.error(exc.reason)
        return
    counts_only = cfg.role == LOCAL_ROLE
    _line(trace.title, "cid-trace-title")
    _line(f"Basis: {trace.basis}")
    _line(f"Functions: {', '.join(trace.functions)}")
    dirty = ", with changes not committed" if trace.trace_dirty else ""
    _line(
        f"Run shown: {trace.source_run_id}, made by commit {trace.source_commit[:7]}. Shown by"
        f" commit {trace.trace_commit[:7]}{dirty}."
    )
    _line("The same trace in the terminal:")
    st.code(trace.command, language="bash")
    _neighbours(trace, path, key, links=links)
    st.table(counts_frame(trace), hide_index=True, border="horizontal")
    if not counts_only:
        for table in trace.tables:
            _table(table, f"{key}_{table.name}", run_id)
    if trace.withheld is not None:
        cutoff = f" ({trace.withheld.cutoff})" if trace.withheld.cutoff else ""
        rows = ", ".join(f"{name} {n:,}" for name, n in trace.withheld.rows.items())
        _line(f"{trace.withheld.reason}{cutoff}. Rows not shown: {rows or 'none'}.")
    if counts_only:
        return
    for note in trace.notes:
        _line(note)
    xlsx = excel_file(path)
    if xlsx is None:
        _line(NO_EXCEL)
        return
    try:
        data = xlsx.read_bytes()
    except OSError:  # its path is never shown
        _line(f"{xlsx.name} cannot be read.")
        return
    st.download_button(
        EXCEL_LABEL,
        data=data,
        file_name=f"{trace.dataset}_{trace.step}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        key=f"t_{key}_excel",
    )


def _neighbours(trace: Trace, path: Path, key: str, *, links: bool) -> None:
    """ "Input from" and "Output to": the step before and after, as the file names them."""
    before, after = st.columns(2)
    for column, words, step, end in (
        (before, "Input from", trace.previous_step, "the start"),
        (after, "Output to", trace.next_step, "the end"),
    ):
        with column:
            if step is None or not links or not path.with_name(f"{step}.json").is_file():
                _line(f"{words}: {step or end}")
                continue
            _line(f"{words}:")
            if st.button(step, key=f"t_{key}_go_{step}", type="tertiary"):
                st.session_state[OPEN_KEY] = step
                st.rerun()


def _table(table: Table, key: str, run_id: str) -> None:
    """One table a page at a time, with "Previous" and "Next"; removed rows coloured.

    The page shown is kept per run, so the trace of a new run opens at its first page.
    """
    state = f"t_{key}_{run_id}_page"
    pages = max(1, -(-len(table.rows) // TRACE_PAGE_ROWS))
    page = min(int(st.session_state.get(state, 0)), pages - 1)
    frame = page_rows(table, page)
    first = page * TRACE_PAGE_ROWS + 1
    shown = (
        f"rows {first:,} to {first + len(frame) - 1:,} of the {len(table.rows):,} shown"
        if len(frame)
        else "no row shown"
    )
    _line(f"{table.name}: {shown}, {table.rows_total:,} rows in all", "cid-trace-table")
    if REMOVED in frame.columns:
        st.table(
            frame.style.apply(removed_marks, axis=None).hide(axis="index"), border="horizontal"
        )
    else:
        st.table(frame, hide_index=True, border="horizontal")
    if pages == 1:
        return
    back, _gap, ahead = st.columns([1, 3, 1])
    with back:
        if st.button("Previous", key=f"t_{key}_previous", type="tertiary", disabled=page == 0):
            st.session_state[state] = page - 1
            st.rerun()
    with ahead:
        if st.button("Next", key=f"t_{key}_next", type="tertiary", disabled=page == pages - 1):
            st.session_state[state] = page + 1
            st.rerun()


def _line(text: str, css: str = "cid-trace-line") -> None:
    """One line of text from a trace file, escaped, so no value is read as markup."""
    st.markdown(
        f'<div class="{css}">{html.escape(text, quote=False)}</div>', unsafe_allow_html=True
    )


def _command(cfg: DatasetConfig, step: str) -> str:
    """The terminal command of a step, as `trace/commands.py` registers it."""
    return f"python -m clvpipe trace {step} --dataset {cfg.dataset_id}"


# ---------------------------------------------------------------------------------------------
# The Pipeline run page


def stage1_steps() -> tuple[str, ...]:
    """The trace steps the run page opens: the steps of `commands.STAGE1_STEPS` that have a row
    in `RUN_STEPS`, in the order of the pipeline.

    These are the steps the viewer writes after a synthetic run. A step of `RUN_STEPS` that is
    not in `commands.STAGE1_STEPS` has no Stage 1 command, so it is neither written nor shown;
    a Stage 2 step of `commands.STEPS` never runs on a Stage 1 run. A Stage 1 step with no row
    is not written either; its file, written in the terminal, shows on the Data trace page.

    Basis: UI-21 (3); SD-126 point 7.
    """
    named = {step for steps in RUN_STEPS.values() for step in steps}
    return tuple(step for step in commands.STAGE1_STEPS if step in named)


def write_run_traces(
    cfg: DatasetConfig, steps: Sequence[str], *, config_dir: Path | None = None
) -> dict[str, str | None]:
    """Write the trace of each step of the newest run of `synthetic`, from one loaded source.

    Each step is written by `commands.run_step`, the function behind the command, with the
    source `clvpipe.trace.source.load` returned once. Returns, per step, None when its two files
    were written, or the reason it was not; a step that fails stops no other step, and never
    the run, which has already succeeded.

    Basis: UI-19; UI-21 (3); SD-126 point 7; plan Section 3.6.
    """
    if cfg.role != "synthetic":
        raise DemoRefused(WRITE_SYNTHETIC_ONLY)
    try:
        loaded = trace_source.load(cfg, config_dir)
    except Exception as exc:  # noqa: BLE001  # every step fails for the same reason
        return dict.fromkeys(steps, _reason(exc))
    written: dict[str, str | None] = {}
    for step in steps:
        try:
            commands.run_step(cfg, step, config_dir=config_dir, loaded=loaded)
        except Exception as exc:  # noqa: BLE001  # shown under its row; the run stays succeeded
            written[step] = _reason(exc)
        else:
            written[step] = None
    return written


def step_openings(
    cfg: DatasetConfig, run_id: str, row: str, failed: Mapping[str, str | None]
) -> None:
    """Under one row of the run page, each trace file of the run that belongs to it.

    A step with no Stage 1 trace command (`commands.STAGE1_STEPS`) shows nothing. A step with a
    file of the run opens to the file, drawn by `render_trace`, even when the viewer failed to
    write it and the terminal wrote it since. A step with no file shows the reason the viewer
    did not write it and its terminal command, or else reads `NO_FILE`. Whether each expander
    is open is kept in the session under a key of the run and step, so it stays open when the
    page is drawn again in another place. A trace is drawn only inside an open expander, so a
    click on the page does not draw every closed trace again (Ayes, re-review of pull request
    86).

    Basis: UI-21 (3) and (4); UI-19.
    """
    for step in RUN_STEPS.get(row, ()):
        if step not in commands.STAGE1_STEPS:
            continue
        path = trace_folder(cfg, run_id) / f"{step}.json"
        try:
            there = path.is_file()
        except OSError:  # a folder that cannot be read: its path is never shown
            _line(FOLDER_UNREADABLE, "cid-trace-failed")
            continue
        reason = failed.get(step)
        if not there:
            if reason is None:
                _line(NO_FILE, "cid-trace-none")
            else:
                _line(NOT_WRITTEN.format(step=step, reason=reason), "cid-trace-failed")
                st.code(_command(cfg, step), language="bash")
            continue
        opened = st.expander(
            OPEN_LABEL.format(step=step), key=f"trace_open_{run_id}_{step}", on_change="rerun"
        )
        with opened:
            if opened.open:
                render_trace(path, cfg, run_id, key=f"run_{step}")


def removed_by(
    cfg: DatasetConfig,
    run_id: str,
    ledger: list[dict[str, object]],
    order_ids: Iterable[str],
) -> dict[str, tuple[str, ...]] | None:
    """The rules, R1 to R5 in order, whose removed table holds a line of each order.

    None unless, for run `run_id`, all five trace files R1 to R5 are drawn by `load_trace`, the
    `rows` count of each matches the run (`match`) and equals its row of the report's
    `cleaning_ledger`, and each removed table shows all of its `rows_total` rows, none cut at
    `ROW_LIMIT` and none withheld. An order found in no removed table is left out. The order IDs
    are matched trimmed, as Stage 1 stores them (SD-12). No count is made here.

    Basis: UI-21 (5) and (6); UI-13; SD-12; SD-71.
    """
    wanted = list(dict.fromkeys(str(o).strip() for o in order_ids))
    recorded = {
        str(e.get("rule")): (e.get("rows_in"), e.get("rows_removed"), e.get("rows_out"))
        for e in ledger
        if isinstance(e, dict)
    }
    held: dict[str, list[str]] = {order: [] for order in wanted}
    folder = trace_folder(cfg, run_id)
    for step, rule in zip(CARD_STEPS, RULES, strict=True):
        try:
            trace = load_trace(folder / f"{step}.json", cfg, run_id)
        except TraceFileRefused:
            return None
        rows = next((c for c in trace.counts if c.name == "rows"), None)
        if rows is None or rows.match is not True:
            return None
        if (rows.before, rows.removed, rows.after) != recorded.get(rule):
            return None
        table = next((t for t in trace.tables if t.name == REMOVED), None)
        if table is None or len(table.rows) != table.rows_total or "order_id" not in table.columns:
            return None
        if trace.withheld is not None and trace.withheld.rows.get(REMOVED, 0):
            return None
        i = table.columns.index("order_id")
        found = {str(row[i]).strip() for row in table.rows if row[i] is not None}
        for order in wanted:
            if order in found:
                held[order].append(rule.split("_")[0])
    return {order: tuple(rules) for order, rules in held.items() if rules}


def removed_words(rules: Sequence[str]) -> str:
    """The card's words for an order removed by `rules`: "... removed by R3 and R5".

    Basis: UI-21 (5); UI-13.
    """
    names = list(rules)
    listed = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"
    return REMOVED_BY.format(rules=listed)


# ---------------------------------------------------------------------------------------------
# The Data trace page


def data_trace_page(cfg: DatasetConfig) -> None:
    """The index of the newest succeeded run's trace files, and the one opened.

    There is no button that writes a trace (UI-19): the files are those the viewer wrote after
    the run, or the terminal.

    Basis: UI-19; SD-126 point 7.
    """
    try:
        run_id = newest_run_id(cfg)
    except DemoRefused as exc:
        st.error(exc.message)
        return
    if run_id is None:
        st.info(NO_RUN.format(dataset=cfg.dataset_id))
        return
    _line(RUN_LINE.format(run_id=run_id, dataset=cfg.dataset_id))
    try:
        files = trace_files(cfg, run_id)
    except TraceFileRefused as exc:
        st.error(exc.reason)
        return
    if not files:
        st.info(NO_FILES.format(run_id=run_id))
        st.code(_command(cfg, "<step>"), language="bash")
        return
    names = [p.stem for p in files]
    current = st.session_state.get(OPEN_KEY)
    if current not in names:
        current = names[0]
    index, shown = st.columns([1, 5], gap="medium")
    with index:
        for name in names:
            kind = "primary" if name == current else "tertiary"
            if st.button(name, key=f"trace_file_{name}", type=kind):
                st.session_state[OPEN_KEY] = name
                st.rerun()
    with shown:
        render_trace(
            trace_folder(cfg, run_id) / f"{current}.json", cfg, run_id, key=f"page_{current}",
            links=True,
        )  # fmt: skip


def _reason(exc: Exception) -> str:
    """The text shown when a trace is not written: a refusal's own message, else its type only.

    Basis: UI-5; 3.3.3.
    """
    if isinstance(exc, DemoRefused | ClvError):
        return exc.message
    return f"The trace stopped with {type(exc).__name__}; only the type of the error is shown."
