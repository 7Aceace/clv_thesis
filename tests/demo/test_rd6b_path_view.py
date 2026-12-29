"""RD-6b: the path view of the Data trace page, and the function calls under a chosen step.

One module fixture builds the synthetic export, runs Stage 1 in a temporary data folder and
writes every Stage 1 trace step with `clvpipe.trace.commands.run_step`. A test that changes a
file works on its own copy.

The calls file of RD-9 is not on `main` yet, so these tests write a small one in the format agreed
with Andre and Ayes on 28 December 2026: the trace format of plan Section 3.4, step
`calls_stage1`, with one table `calls` of the columns depth, function, input, from, output and
time, written by `trace calls-stage1` into the folder of the newest succeeded run with that run's
ID (UI-19). Its rows are made up by the test.

Basis: docs/redefense/PLAN.md Sections 3.4 to 3.6 (RD-6b); UI-19.
"""

from __future__ import annotations

import json
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from helpers.traces import (
    HEX64,
    copy_run,
    finished_run,
    folders,
    local_server,
    plain,
    read_trace,
    screen_text,
    write_trace,
)
from streamlit.testing.v1 import AppTest

from clvpipe.demo import source, tracepage
from clvpipe.trace import commands
from clvpipe.trace.model import Table, Withheld

APP = str(Path(source.__file__).with_name("app.py"))
TIMEOUT = 300
TRACE_STEP = 7  # the page number of the Data trace page in `app._page`
MAIN = (
    "export", "read", "canonical", "r1", "r2", "r3", "r4", "r5", "occasions", "splits", "rfmt",
)  # fmt: skip
APART = ("hash", "sealed", "peak", "journey")
FILTERED = "filtered in the pipeline"
CALLS_COMMAND = "python -m clvpipe trace calls-stage1 --dataset synthetic"  # RD-9's command
S1 = "clvpipe.stage1."
# Made-up calls in the format RD-9 is to write; `from` holds a function, the filtered note or null.
CALL_ROWS: tuple[tuple[object, ...], ...] = (
    (0, S1 + "canonical.to_canonical", "2 tables", None, "1797 rows", 0.41),
    (0, S1 + "clean.apply_rules", "1797 rows", S1 + "canonical.to_canonical", "1617 rows", 0.12),
    (1, S1 + "clean.r1_unattributed", "1797 rows", S1 + "canonical.to_canonical", "1 marked", 0.01),
    (1, S1 + "clean.r2_status", "1796 rows", FILTERED, "117 marked", 0.02),
    (1, S1 + "clean.r3_duplicate", "1679 rows", FILTERED, "61 marked", 0.02),
    (1, S1 + "clean.r4_non_positive", "1618 rows", FILTERED, "1 marked", 0.01),
    (0, S1 + "occasions.build_order_header", "1617 rows", S1 + "clean.apply_rules", "1036 orders",
     0.05),
    (0, S1 + "clean.apply_r5", "1617 rows", S1 + "clean.apply_rules", "1598 rows", 0.03),
    (0, S1 + "occasions.build_occasions", "1023 orders", FILTERED, "1004 occasions", 0.04),
    (0, S1 + "splits.build_splits", "1598 lines", None, "6 tables", 0.20),
    (1, S1 + "features.rfm_t", "1004 occasions", S1 + "occasions.build_occasions",
     "195 customers", 0.06),
)  # fmt: skip


@pytest.fixture(scope="module")
def run(tmp_path_factory) -> SimpleNamespace:
    return finished_run(tmp_path_factory.mktemp("rd_6b") / "run", 7)


@pytest.fixture
def own(run, tmp_path) -> SimpleNamespace:
    """A copy of the run that the test may change."""
    return copy_run(run, tmp_path)


def _calls(run: SimpleNamespace, rows=CALL_ROWS, columns=None, **changes):
    """A calls file of the run, made from the run's `r1` trace so every other field is valid."""
    columns = tracepage.CALLS_COLUMNS if columns is None else columns
    base = read_trace(run.folder / "r1.json")
    table = Table("calls", tuple(columns), len(rows), tuple(tuple(r) for r in rows))
    trace = replace(
        base,
        step="calls_stage1",
        title="Function calls of Stage 1",
        functions=(),
        basis="docs/redefense/PLAN.md Section 3.5",
        command="python -m clvpipe trace calls-stage1 --dataset synthetic",
        previous_step=None,
        next_step=None,
        counts=(),
        tables=(table,),
        withheld=None,
        notes=("Made up by the test: 167,436 calls in all, 11 shown.",),
    )
    write_trace(run.folder / "calls_stage1.json", replace(trace, **changes))
    return run.folder / "calls_stage1.json"


def _traces(run: SimpleNamespace, steps=commands.STAGE1_STEPS) -> dict:
    return {s: read_trace(run.folder / f"{s}.json") for s in steps}


def _steps(segment) -> list[str]:
    return [p.step for p in segment]


def _page(run: SimpleNamespace, open_step: str | None = None) -> AppTest:
    """The Data trace page of the synthetic mode, with one file opened from the index."""
    with folders(run), local_server():
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.run()
        if open_step is not None:
            at.button(key=f"trace_file_{open_step}").click().run()
    return at


def _path_text(at: AppTest) -> str:
    """The text of the path row, as the reader sees it, with each run of spaces as one."""
    shown = [plain(m.value) for m in at.markdown if "cid-path" in str(m.value)]
    return "\n".join(" ".join(text.split()) for text in shown)


def _calls_table(at: AppTest) -> pd.DataFrame:
    found = [t.value for t in at.table if list(t.value.columns) == list(tracepage.CALLS_COLUMNS)]
    assert len(found) == 1
    return found[0]


# ---------------------------------------------------------------------------------------------
# The order of the steps


def test_rd6b_the_order_follows_previous_and_next_step(run) -> None:
    path = tracepage.path_order(_traces(run))
    assert [_steps(s) for s in path.main] == [list(MAIN)]
    assert path.beyond == "fit"
    assert _steps(path.apart) == list(APART)
    assert path.not_run == ()
    for segment in path.main:
        for before, after in zip(segment, segment[1:], strict=False):
            assert before.trace.next_step == after.step
            assert after.trace.previous_step == before.step
    links = {p.step: (p.trace.previous_step, p.trace.next_step) for p in path.apart}
    assert links == {
        "hash": ("canonical", "r1"),
        "sealed": ("occasions", None),
        "peak": ("splits", None),
        "journey": (None, None),
    }


def test_rd6b_the_order_comes_from_the_files_not_the_step_list(run) -> None:
    reversed_steps = tuple(reversed(commands.STAGE1_STEPS))
    path = tracepage.path_order(_traces(run), reversed_steps)
    assert [_steps(s) for s in path.main] == [list(MAIN)]
    assert path.beyond == "fit"
    assert sorted(_steps(path.apart)) == sorted(APART)
    r1 = read_trace(run.folder / "r1.json")

    def made_up(step, before, after):
        return replace(r1, step=step, previous_step=before, next_step=after)

    traces = {
        "a": made_up("a", None, "b"),
        "b": made_up("b", "a", "c"),
        "c": made_up("c", "b", None),
        "d": made_up("d", "a", "c"),  # a branch: a and c name b, not d
    }
    path = tracepage.path_order(traces, ("c", "d", "b", "a"))
    assert [_steps(s) for s in path.main] == [["a", "b", "c"]]
    assert _steps(path.apart) == ["d"]
    assert path.beyond is None


def test_rd6b_a_missing_step_reads_not_run_yet(run) -> None:
    traces = _traces(run)
    del traces["r3"], traces["hash"]
    path = tracepage.path_order(traces)
    assert [_steps(s) for s in path.main] == [list(MAIN)]
    r3 = next(p for p in path.main[0] if p.step == "r3")
    assert r3.trace is None and r3.refused is None
    assert "hash" not in _steps(path.apart)
    assert path.not_run == ("hash",)


def test_rd6b_two_missing_steps_fill_in_no_link(run) -> None:
    traces = _traces(run)
    del traces["r2"], traces["r3"]
    path = tracepage.path_order(traces)
    cut = MAIN.index("r3")
    assert [_steps(s) for s in path.main] == [list(MAIN[:cut]), list(MAIN[cut:])]
    assert path.not_run == ()


VIEWER = ("export", "read", "canonical", "hash", "r1", "r2", "r3", "r4", "r5")  # `RUN_STEPS`


def _only(run: SimpleNamespace, present) -> dict:
    """The files of the run with only `present` there, as `trace_path` gives them: None for each
    step with no file."""
    return {s: (t if s in present else None) for s, t in _traces(run).items()}


def _shape(path) -> tuple[list[list[str]], list[str], list[str]]:
    return [_steps(s) for s in path.main], _steps(path.apart), list(path.not_run)


def _but(*left_out: str) -> tuple[str, ...]:
    return tuple(s for s in MAIN if s not in left_out)


# For each Stage 1 step left out in turn: the main path, the steps apart, and the steps not run
# and named by no file (Andre's review of pull request 91, point 1). A file stands on the main
# path only when the file of a step it names names it back (point 2): with `read` left out,
# `export` has no such file, and with `splits` left out, neither has `rfmt`, whose next step
# `fit` has no Stage 1 file.
EACH_LEFT_OUT = {
    "export": ([list(MAIN)], list(APART), []),
    "read": ([list(_but("export"))], ["export", *APART], []),
    "canonical": ([list(MAIN)], list(APART), []),
    "hash": ([list(MAIN)], ["sealed", "peak", "journey"], ["hash"]),
    "r1": ([list(MAIN)], list(APART), []),
    "r2": ([list(MAIN)], list(APART), []),
    "r3": ([list(MAIN)], list(APART), []),
    "r4": ([list(MAIN)], list(APART), []),
    "r5": ([list(MAIN)], list(APART), []),
    "occasions": ([list(MAIN)], list(APART), []),
    "splits": ([list(_but("rfmt"))], ["hash", "sealed", "peak", "rfmt", "journey"], []),
    "sealed": ([list(MAIN)], ["hash", "peak", "journey"], ["sealed"]),
    "peak": ([list(MAIN)], ["hash", "sealed", "journey"], ["peak"]),
    "rfmt": ([list(MAIN)], list(APART), []),
    "journey": ([list(MAIN)], ["hash", "sealed", "peak"], ["journey"]),
}


@pytest.mark.parametrize("left_out", commands.STAGE1_STEPS)
def test_rd6b_each_step_left_out_in_turn(run, left_out) -> None:
    assert set(EACH_LEFT_OUT) == set(commands.STAGE1_STEPS)
    present = set(commands.STAGE1_STEPS) - {left_out}
    path = tracepage.path_order(_only(run, present))
    assert _shape(path) == EACH_LEFT_OUT[left_out]
    on_path = [p for segment in path.main for p in segment]
    assert all(p.trace is None for p in on_path if p.step == left_out)
    assert path.beyond == (None if left_out in ("splits", "rfmt") else "fit")


TO_OCCASIONS = ["export", "read", "canonical", "r1", "r2", "r3", "r4", "r5", "occasions"]
# Andre's review of pull request 91: point 1, the files a viewer build leaves with `trace peak`
# and `trace rfmt` run in the terminal, and the three cases of point 2, with the `r2` case of
# the reply to it.
SOME_FILES = {
    "the viewer's nine, peak and rfmt": (
        {*VIEWER, "peak", "rfmt"},
        ([TO_OCCASIONS], ["hash", "peak", "rfmt"], ["splits", "sealed", "journey"]),
    ),
    "the viewer's nine and sealed": (
        {*VIEWER, "sealed"},
        ([TO_OCCASIONS], ["hash", "sealed"], ["splits", "peak", "rfmt", "journey"]),
    ),
    "the viewer's nine and peak": (
        {*VIEWER, "peak"},
        ([TO_OCCASIONS], ["hash", "peak"], ["splits", "sealed", "rfmt", "journey"]),
    ),
    "all but canonical and r1": (
        set(commands.STAGE1_STEPS) - {"canonical", "r1"},
        ([list(MAIN[:3]), list(MAIN[3:])], list(APART), []),
    ),
    "all but r1 and r3": (
        set(commands.STAGE1_STEPS) - {"r1", "r3"},
        (
            [list(MAIN[:4]), list(MAIN[5:])],
            ["hash", "r2", "sealed", "peak", "journey"],
            [],
        ),
    ),
}


@pytest.mark.parametrize("case", SOME_FILES)
def test_rd6b_a_branch_stays_off_the_main_path_when_files_are_missing(run, case) -> None:
    present, shape = SOME_FILES[case]
    path = tracepage.path_order(_only(run, present))
    assert _shape(path) == shape
    for segment in path.main:  # every arrow is a link that a file of the two steps gives
        for before, after in zip(segment, segment[1:], strict=False):
            if before.trace is not None:
                assert before.trace.next_step == after.step
            if after.trace is not None:
                assert after.trace.previous_step == before.step


def test_rd6b_two_files_that_name_one_missing_step_each_start_a_row(run) -> None:
    r1 = read_trace(run.folder / "r1.json")

    def made_up(step, before, after):
        return replace(r1, step=step, previous_step=before, next_step=after)

    traces = {  # b has no file, and both c and d name it before them, each confirmed after
        "z": made_up("z", None, "a"),
        "a": made_up("a", "z", "b"),
        "c": made_up("c", "b", "e"),
        "e": made_up("e", "c", None),
        "d": made_up("d", "b", "f"),
        "f": made_up("f", "d", None),
    }
    path = tracepage.path_order(traces, ("z", "a", "b", "c", "d", "e", "f"))
    assert [_steps(s) for s in path.main] == [["z", "a", "b"], ["c", "e"], ["d", "f"]]
    assert path.apart == () and path.not_run == ()


@pytest.mark.parametrize("kept", ["all but occasions", "the viewer's nine, peak and rfmt"])
def test_rd6b_the_page_opens_its_files_when_steps_are_missing(own, kept) -> None:
    present = (
        set(commands.STAGE1_STEPS) - {"occasions"}
        if kept == "all but occasions"
        else {*VIEWER, "peak", "rfmt"}
    )
    for step in set(commands.STAGE1_STEPS) - present:
        (own.folder / f"{step}.json").unlink()
    at = _page(own)
    assert not at.exception
    assert "IndexError" not in screen_text(at)
    assert _path_text(at)
    keys = {str(b.key) for b in at.button}
    assert {f"trace_file_{s}" for s in present} <= keys
    opened = _page(own, "rfmt")
    assert not opened.exception
    assert read_trace(own.folder / "rfmt.json").title in screen_text(opened)


def test_rd6b_a_refused_file_keeps_its_place_and_reads_refused(own) -> None:
    r1 = read_trace(own.folder / "r1.json")
    write_trace(own.folder / "r1.json", replace(r1, source_run_id="f" * 32))
    with folders(own):
        path = tracepage.trace_path(own.cfg, own.run_id)
    assert [_steps(s) for s in path.main] == [list(MAIN)]
    shown = next(p for p in path.main[0] if p.step == "r1")
    assert shown.trace is None
    assert shown.refused is not None and "f" * 32 in shown.refused
    at = _page(own)
    assert not at.exception
    assert f"r1 {tracepage.REFUSED}" in _path_text(at)


# ---------------------------------------------------------------------------------------------
# The path row on the page


def test_rd6b_the_page_draws_the_path_with_rows_in_and_out(run) -> None:
    at = _page(run)
    assert not at.exception
    text = _path_text(at)
    for step in MAIN + APART:
        first = read_trace(run.folder / f"{step}.json").counts[0]
        assert f"{step} {first.name} {first.before:,} in, {first.after:,} out" in text
    positions = [text.index(f"{step} ") for step in MAIN]
    assert positions == sorted(positions)
    assert "hash: from canonical, to r1" in text
    assert "sealed: from occasions" in text
    assert "peak: from splits" in text
    assert "journey: no links" in text


def test_rd6b_a_missing_step_reads_not_run_yet_on_the_page(own) -> None:
    (own.folder / "r3.json").unlink()
    (own.folder / "peak.json").unlink()
    at = _page(own)
    assert not at.exception
    text = _path_text(at)
    assert f"r3 {tracepage.NOT_RUN}" in text
    assert f"peak {tracepage.NOT_RUN}" in text
    assert text.index("r2 ") < text.index(f"r3 {tracepage.NOT_RUN}") < text.index("r4 ")


def test_rd6b_a_step_outside_stage1_is_plain_text(run) -> None:
    at = _page(run)
    text = _path_text(at)
    assert "→ fit" in text
    assert f"fit {tracepage.NOT_RUN}" not in text
    assert not any(str(b.key) == "trace_file_fit" for b in at.button)


def test_rd6b_the_path_row_offers_no_button(run) -> None:
    at = _page(run)
    keys = {str(b.key) for b in at.button}
    assert not any(k.startswith("trace_path") for k in keys)


def _seller_page() -> None:
    """The Data trace page of a seller dataset, played by synthetic with the role `local`."""
    from clvpipe.core import config
    from clvpipe.demo import tracepage

    cfg = config.load_dataset_config("synthetic").model_copy(update={"role": "local"})
    tracepage.data_trace_page(cfg)


def test_rd6b_a_seller_path_row_shows_names_counts_and_links_only(own) -> None:
    seller = own.cfg.model_copy(update={"role": "local"})
    with folders(own):
        target = tracepage.trace_folder(seller, own.run_id)  # a seller's files sit under local/
    target.mkdir(parents=True)
    allowed = [tracepage.PATH_TITLE, tracepage.PATH_APART, "→", "fit"]
    for step in commands.STAGE1_STEPS:
        trace = read_trace(own.folder / f"{step}.json")
        rows = {t.name: t.rows_total for t in trace.tables}
        withheld = Withheld("Only counts are shown for this dataset", None, rows)
        trace = replace(trace, role="local", tables=(), withheld=withheld, notes=())
        write_trace(target / f"{step}.json", trace)
        first = trace.counts[0]
        allowed.append(f"{step} {first.name} {first.before:,} in, {first.after:,} out")
        if step in APART:
            before, after = trace.previous_step, trace.next_step
            named = ([f"from {before}"] if before else []) + ([f"to {after}"] if after else [])
            allowed.append(f"{step}: {', '.join(named) or 'no links'}")
    calls = _calls(own)  # a calls file is there too, and a seller page still draws no calls
    seller_calls = replace(read_trace(calls), role="local", notes=("A note of the calls file.",))
    write_trace(target / calls.name, seller_calls)
    with folders(own) as patch, local_server():
        patch.setattr(tracepage, "newest_run_id", lambda cfg: own.run_id)
        at = AppTest.from_function(_seller_page, default_timeout=TIMEOUT).run()
    assert not at.exception
    text = _path_text(at)
    assert text
    left = text
    for piece in sorted(allowed, key=len, reverse=True):  # longest first, so no piece splits
        left = left.replace(piece, " ")
    assert left.split() == [], left  # nothing in the path row but names, counts and links
    shown = screen_text(at)
    assert tracepage.CALLS_TITLE not in shown
    assert tracepage.NO_CALLS not in shown
    assert CALLS_COMMAND not in shown
    assert "A note of the calls file." not in shown
    assert not [t for t in at.table if list(t.value.columns) == list(tracepage.CALLS_COLUMNS)]
    assert len(at.table) == 1  # the counts of the file opened, and no row table
    assert not at.get("download_button")
    assert not HEX64.search(shown)


# ---------------------------------------------------------------------------------------------
# The function calls under a chosen step


def test_rd6b_each_from_on_screen_equals_the_file(own) -> None:
    path = _calls(own)
    rows = json.loads(path.read_text(encoding="utf-8"))["tables"][0]["rows"]
    column = tracepage.CALLS_COLUMNS.index("from")
    for step in ("r2", "occasions", "rfmt"):
        functions = read_trace(own.folder / f"{step}.json").functions
        at = _page(own, step)
        assert not at.exception
        shown = _calls_table(at)
        mine = [r for r in rows if r[1] in functions or _inside(rows, r, functions)]
        assert len(shown) == len(mine) > 0
        assert list(shown["from"]) == ["" if r[column] is None else r[column] for r in mine]
    at = _page(own, "occasions")
    assert FILTERED in list(_calls_table(at)["from"])


def _inside(rows: list, row: list, functions: tuple[str, ...]) -> bool:
    """Whether `row` is nested inside a row of one of `functions`, from the depths alone."""
    i = rows.index(row)
    for j in range(i - 1, -1, -1):
        if rows[j][0] < row[0]:
            if rows[j][1] in functions:
                return True
            row = rows[j]
    return False


def test_rd6b_calls_nest_by_depth_under_their_step(own) -> None:
    _calls(own)
    at = _page(own, "r2")
    shown = _calls_table(at)
    expected = CALL_ROWS[1:6]  # apply_rules and the four rules nested inside it
    assert list(shown["depth"]) == [str(r[0]) for r in expected]
    indent = tracepage.CALL_INDENT
    assert list(shown["function"]) == [indent * r[0] + r[1] for r in expected]
    assert list(shown["input"]) == [r[2] for r in expected]
    assert list(shown["output"]) == [r[4] for r in expected]
    assert list(shown["time"]) == [str(r[5]) for r in expected]
    at = _page(own, "rfmt")
    assert list(_calls_table(at)["function"]) == [indent + S1 + "features.rfm_t"]


def test_rd6b_step_calls_keeps_the_file_order(run) -> None:
    table = Table("calls", tracepage.CALLS_COLUMNS, len(CALL_ROWS), CALL_ROWS)
    functions = (S1 + "clean.r2_status", S1 + "clean.apply_rules")
    assert tracepage.step_calls(table, functions).rows == CALL_ROWS[1:6]
    assert tracepage.step_calls(table, ("clvpipe.stage1.none",)).rows == ()


def test_rd6b_the_calls_files_notes_are_shown(own) -> None:
    notes = (
        "Recorded during a replay of this run in a temporary folder; its ledger and tables"
        " match the run.",
        "Made up by the test: 167,436 calls in all, 11 shown.",
    )
    _calls(own, notes=notes)
    at = _page(own, "r2")
    assert not at.exception
    text = screen_text(at)
    for note in notes:
        assert note in text


def test_rd6b_the_page_renders_with_no_calls_file(run) -> None:
    at = _page(run, "r2")
    assert not at.exception
    text = screen_text(at)
    assert tracepage.NO_CALLS in text
    assert CALLS_COMMAND in text
    assert "trace calls_stage1" not in text
    assert not [t for t in at.table if list(t.value.columns) == list(tracepage.CALLS_COLUMNS)]
    assert _path_text(at)  # the path is drawn with no calls


def test_rd6b_the_calls_file_is_not_in_the_file_list(own) -> None:
    _calls(own)
    with folders(own):
        listed = tracepage.trace_files(own.cfg, own.run_id)
    assert [p.stem for p in listed] == list(commands.STAGE1_STEPS)
    at = _page(own)
    assert not at.exception
    assert not any(str(b.key) == "trace_file_calls_stage1" for b in at.button)


@pytest.mark.parametrize("how", ["another run", "no calls table", "other columns", "bad depth"])
def test_rd6b_a_calls_file_of_another_shape_or_run_is_refused(own, how) -> None:
    if how == "another run":
        _calls(own, source_run_id="f" * 32)
        reason = f"Write it again: {CALLS_COMMAND}"
    elif how == "no calls table":
        _calls(own, tables=())
        reason = tracepage.CALLS_SHAPE
    elif how == "other columns":
        _calls(own, columns=("depth", "function", "input", "source", "output", "time"))
        reason = tracepage.CALLS_SHAPE
    else:
        _calls(own, rows=((-1, *CALL_ROWS[0][1:]),))
        reason = tracepage.CALLS_SHAPE
    with folders(own), pytest.raises(tracepage.TraceFileRefused) as refused:
        tracepage.load_calls(own.cfg, own.run_id)
    assert reason in refused.value.reason
    at = _page(own, "r2")
    assert not at.exception
    assert reason in "\n".join(plain(e.value) for e in at.error)
    assert not [t for t in at.table if list(t.value.columns) == list(tracepage.CALLS_COLUMNS)]
