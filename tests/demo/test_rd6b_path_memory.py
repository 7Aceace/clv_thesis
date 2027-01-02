"""RD-6b follow-up, issue 93: the path row keeps the links and counts of each trace file in
memory, and one click draws the Data trace page once.

One module fixture builds the synthetic export, runs Stage 1 in a temporary data folder and
writes every Stage 1 trace step with `clvpipe.trace.commands.run_step`. Each test works on its
own copy, so its files are new to the memory of the path row. Spies count the calls of
`tracepage.load_trace`, by the path read, and the draws of the page; nothing in the viewer is
changed by them.

Basis: docs/redefense/PLAN.md Section 3.6 (RD-6b); UI-19; issue 93.
"""

from __future__ import annotations

import os
from collections import Counter
from collections.abc import Callable
from dataclasses import fields, replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers.traces import (
    copy_run,
    finished_run,
    folders,
    local_server,
    read_trace,
    screen_text,
    write_trace,
)
from streamlit.testing.v1 import AppTest

from clvpipe.demo import source, tracepage
from clvpipe.trace import commands
from clvpipe.trace.model import Table

APP = str(Path(source.__file__).with_name("app.py"))
TIMEOUT = 300
TRACE_STEP = 7  # the page number of the Data trace page in `app._page`
# A file the test makes unreadable stays readable to root, and Windows has no such mode.
POSIX_USER = pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0, reason="needs file modes and a user who is not root"
)


@pytest.fixture(scope="module")
def run(tmp_path_factory) -> SimpleNamespace:
    return finished_run(tmp_path_factory.mktemp("rd_6b_memory") / "run", 7)


@pytest.fixture
def own(run, tmp_path) -> SimpleNamespace:
    """A copy of the run that the test may change, with paths the memory has never seen."""
    return copy_run(run, tmp_path)


def _spy_loads(patch: pytest.MonkeyPatch, loads: list[Path]) -> None:
    """Record each call of `tracepage.load_trace` by the path it reads, then make the call."""
    real = tracepage.load_trace

    def counted(path, cfg, run_id):
        loads.append(Path(path).resolve())
        return real(path, cfg, run_id)

    patch.setattr(tracepage, "load_trace", counted)


def _spy_draws(patch: pytest.MonkeyPatch, draws: list[str]) -> None:
    """Record each draw of the Data trace page, then draw it."""
    real = tracepage.data_trace_page

    def counted(cfg):
        draws.append(cfg.dataset_id)
        return real(cfg)

    patch.setattr(tracepage, "data_trace_page", counted)


def _click(
    run: SimpleNamespace,
    key: str,
    opened: str | None = None,
    between: Callable[[], object] | None = None,
) -> tuple[AppTest, list[Path], list[str]]:
    """Draw the Data trace page, open `opened` from the index if given, run `between` if given,
    then press `key`.

    Returns the page, the files read while the click was handled, and the draws it made.
    """
    loads: list[Path] = []
    draws: list[str] = []
    with folders(run) as patch, local_server():
        _spy_loads(patch, loads)
        _spy_draws(patch, draws)
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.run()
        if opened is not None:
            at.button(key=f"trace_file_{opened}").click().run()
        if between is not None:
            between()
        loads.clear()
        draws.clear()
        at.button(key=key).click().run()
    return at, loads, draws


def _calls_file(run: SimpleNamespace) -> Path:
    """A calls file of the run in the agreed format, made from its `r1` trace by the test."""
    rows = ((0, "clvpipe.stage1.clean.apply_rules", "1834 rows", None, "1717 rows", 0.1),)
    table = Table("calls", tracepage.CALLS_COLUMNS, len(rows), rows)
    calls = replace(
        read_trace(run.folder / "r1.json"),
        step="calls_stage1",
        title="Function calls of Stage 1",
        functions=(),
        command="python -m clvpipe trace calls-stage1 --dataset synthetic",
        previous_step=None,
        next_step=None,
        counts=(),
        tables=(table,),
        withheld=None,
        notes=("Made up by the test.",),
    )
    write_trace(run.folder / "calls_stage1.json", calls)
    return run.folder / "calls_stage1.json"


def _path(run: SimpleNamespace) -> tracepage.TracePath:
    with folders(run):
        return tracepage.trace_path(run.cfg, run.run_id)


def _placed(path: tracepage.TracePath) -> dict[str, tracepage.PathStep]:
    """Every step of the path view by name: on the main path or apart."""
    steps = [p for segment in path.main for p in segment] + list(path.apart)
    return {p.step: p for p in steps}


def _same_size(path: Path) -> bytes:
    """The bytes of a trace file with the case of its title turned, so its size stays."""
    raw = path.read_bytes()
    title = read_trace(path).title.encode("ascii")
    changed = raw.replace(title, title.swapcase(), 1)
    assert changed != raw and len(changed) == len(raw)
    return changed


# ---------------------------------------------------------------------------------------------
# One click


@pytest.mark.parametrize("calls", [False, True], ids=["no calls file", "a calls file"])
def test_rd6b_one_click_loads_each_file_at_most_once(own, calls) -> None:
    if calls:
        _calls_file(own)
    at, loads, _draws = _click(own, "trace_file_r2")
    assert not at.exception
    assert read_trace(own.folder / "r2.json").title in screen_text(at)
    assert loads, "the opened file is read as before"
    assert max(Counter(loads).values()) == 1, Counter(loads)
    assert loads.count((own.folder / "r2.json").resolve()) == 1
    if calls:
        assert (own.folder / "calls_stage1.json").resolve() in loads


@pytest.mark.parametrize(
    ("opened", "key", "shown"),
    [
        (None, "trace_file_r2", "r2"),
        ("r2", "t_page_r2_go_r3", "r3"),
        ("r2", "t_page_r2_before_next", "before: rows 21 to 40"),
    ],
    ids=["an index button", "a neighbour button", "the next page of a table"],
)
def test_rd6b_one_click_draws_the_page_once(own, opened, key, shown) -> None:
    at, loads, draws = _click(own, key, opened)
    assert not at.exception
    assert draws == ["synthetic"]
    assert max(Counter(loads).values()) == 1, Counter(loads)
    text = screen_text(at)
    if shown in commands.STAGE1_STEPS:
        assert read_trace(own.folder / f"{shown}.json").title in text
    else:
        assert shown in text


# ---------------------------------------------------------------------------------------------
# A file gone after the page is drawn (Andre's review of pull request 98, point 4)


def _first_file(run: SimpleNamespace) -> Path:
    """The file the page opens when no file of this run is chosen: the first of the index."""
    with folders(run):
        return tracepage.trace_files(run.cfg, run.run_id)[0]


@pytest.mark.parametrize(
    ("opened", "key", "gone"),
    [(None, "trace_file_r2", "r2"), ("r2", "t_page_r2_go_r3", "r3")],
    ids=["an index button", "a neighbour button"],
)
def test_rd6b_a_file_gone_after_the_draw_shows_no_trace_file(own, opened, key, gone) -> None:
    first_title = read_trace(_first_file(own)).title
    at, _loads, _draws = _click(own, key, opened, between=(own.folder / f"{gone}.json").unlink)
    assert not at.exception
    text = screen_text(at)
    assert tracepage.NO_FILE in text
    assert first_title not in text, "the page must not show another step's trace"


def test_rd6b_a_name_not_chosen_for_this_run_opens_the_first_file(own) -> None:
    (own.folder / "peak.json").unlink()
    first_title = read_trace(_first_file(own)).title
    with folders(own), local_server():
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.session_state[tracepage.OPEN_KEY] = "peak"  # kept from another run, as on a new run
        at.run()
    assert not at.exception
    text = screen_text(at)
    assert first_title in text
    assert tracepage.NO_FILE not in text


# ---------------------------------------------------------------------------------------------
# What the path row keeps, and when a file is read again


def test_rd6b_the_path_row_keeps_links_and_counts_not_tables(own) -> None:
    assert {f.name for f in fields(tracepage.LinksAndCounts)} == {
        "step", "previous_step", "next_step", "counts"
    }  # fmt: skip
    placed = _placed(_path(own))
    assert set(placed) == set(commands.STAGE1_STEPS)
    for step, shown in placed.items():
        assert isinstance(shown.trace, tracepage.LinksAndCounts)
        full = read_trace(own.folder / f"{step}.json")
        assert shown.trace == tracepage.LinksAndCounts(
            full.step, full.previous_step, full.next_step, full.counts
        )


def test_rd6b_an_unchanged_file_is_not_read_again(own) -> None:
    loads: list[Path] = []
    with folders(own) as patch:
        _spy_loads(patch, loads)
        first = tracepage.trace_path(own.cfg, own.run_id)
        assert sorted(loads) == sorted(
            (own.folder / f"{s}.json").resolve() for s in commands.STAGE1_STEPS
        )
        loads.clear()
        second = tracepage.trace_path(own.cfg, own.run_id)
    assert loads == []
    assert second == first


@pytest.mark.parametrize(
    "how", ["a new size", "the same size and a new time", "replaced with its old time and size"]
)
def test_rd6b_a_file_changed_after_the_first_load_is_read_again(own, how) -> None:
    target = own.folder / "r2.json"
    loads: list[Path] = []
    with folders(own) as patch:
        _spy_loads(patch, loads)
        tracepage.trace_path(own.cfg, own.run_id)
        loads.clear()
        old = target.stat()
        if how == "a new size":
            trace = read_trace(target)
            first = trace.counts[0]
            moved = replace(first, before=first.before + 1, removed=first.removed + 1)
            write_trace(target, replace(trace, counts=(moved, *trace.counts[1:])))
            assert target.stat().st_size != old.st_size
        elif how == "the same size and a new time":
            target.write_bytes(_same_size(target))
            os.utime(target, ns=(old.st_atime_ns, old.st_mtime_ns + 1_000_000_000))
        else:  # another file put in its place, with the size and the modified time of the old
            spare = target.with_name("r2.json.new")
            spare.write_bytes(_same_size(target))
            os.utime(spare, ns=(old.st_atime_ns, old.st_mtime_ns))
            os.replace(spare, target)
            now = target.stat()
            assert (now.st_size, now.st_mtime_ns) == (old.st_size, old.st_mtime_ns)
        path = tracepage.trace_path(own.cfg, own.run_id)
    assert loads == [target.resolve()]
    assert _placed(path)["r2"].trace.counts == read_trace(target).counts


@pytest.mark.parametrize("how", ["another run", "a 64-character hash"])
def test_rd6b_a_changed_file_that_no_longer_passes_is_refused(own, how) -> None:
    target = own.folder / "r2.json"
    original = target.read_bytes()
    trace = read_trace(target)
    loads: list[Path] = []
    with folders(own) as patch:
        _spy_loads(patch, loads)
        before = _placed(tracepage.trace_path(own.cfg, own.run_id))["r2"]
        assert before.trace is not None and before.refused is None
        loads.clear()
        if how == "another run":
            write_trace(target, replace(trace, source_run_id="f" * 32))
            reason = "f" * 32
        else:
            write_trace(target, replace(trace, notes=(*trace.notes, "a" * 64)))
            reason = "64-character"
        refused = _placed(tracepage.trace_path(own.cfg, own.run_id))["r2"]
        assert loads == [target.resolve()]
        assert refused.trace is None
        assert refused.refused is not None and reason in refused.refused
        target.write_bytes(original)  # the file passes again, so the refusal is not kept
        os.utime(target, ns=(target.stat().st_atime_ns, target.stat().st_mtime_ns + 10**9))
        again = _placed(tracepage.trace_path(own.cfg, own.run_id))["r2"]
    assert again.refused is None and again.trace is not None


@POSIX_USER
def test_rd6b_a_file_that_could_not_be_read_is_read_again(own) -> None:
    target = own.folder / "r2.json"
    target.chmod(0)
    try:
        refused = _placed(_path(own))["r2"]
    finally:
        target.chmod(0o600)
    assert refused.trace is None
    assert refused.refused == "r2.json cannot be read."
    assert _placed(_path(own))["r2"].trace is not None


def test_rd6b_a_new_run_reads_its_own_files(own) -> None:
    second = "f" * 32
    with folders(own):
        folder = tracepage.trace_folder(own.cfg, second)
    folder.mkdir(parents=True)
    for step in commands.STAGE1_STEPS:
        trace = read_trace(own.folder / f"{step}.json")
        write_trace(folder / f"{step}.json", replace(trace, source_run_id=second))
    # a file of the first run copied into the new folder with its bytes, size and time
    (folder / "r1.json").write_bytes((own.folder / "r1.json").read_bytes())
    old = (own.folder / "r1.json").stat()
    os.utime(folder / "r1.json", ns=(old.st_atime_ns, old.st_mtime_ns))
    loads: list[Path] = []
    with folders(own) as patch:
        _spy_loads(patch, loads)
        tracepage.trace_path(own.cfg, own.run_id)  # the first run's files, now in memory
        loads.clear()
        path = tracepage.trace_path(own.cfg, second)
    assert sorted(loads) == sorted((folder / f"{s}.json").resolve() for s in commands.STAGE1_STEPS)
    placed = _placed(path)
    assert placed["r1"].trace is None
    assert placed["r1"].refused is not None and f"shows run {own.run_id}" in placed["r1"].refused
    assert all(p.trace is not None for step, p in placed.items() if step != "r1")
