"""RD-6b follow-up, issue 94: the path row lists only the Stage 1 steps that apply to the
dataset, and Ayes's two tests from the review of pull request 91.

One module fixture builds the synthetic export, runs Stage 1 in a temporary data folder and
writes every Stage 1 trace step with `clvpipe.trace.commands.run_step`. A public or seller run
is played by a copy of that run under the role `benchmark` or `local`: its trace files are
written again with that role, and the policy comes from `policy.decide` on the copy's own main
file, as the viewer reads it. A seller copy passes the guard as the custodian's terminal would,
through `guard._confirmed`, and `CLV_CUSTODIAN` is never set.

Basis: docs/redefense/PLAN.md Section 3.6 (RD-6b); UI-19; SD-126; SD-127; issue 94.
"""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers.traces import (
    copy_run,
    finished_run,
    folders,
    local_server,
    plain,
    read_trace,
    write_trace,
)
from streamlit.testing.v1 import AppTest

from clvpipe.core import guard, paths
from clvpipe.demo import source, tracepage
from clvpipe.trace import commands
from clvpipe.trace.model import Withheld

APP = str(Path(source.__file__).with_name("app.py"))
TIMEOUT = 300
TRACE_STEP = 7  # the page number of the Data trace page in `app._page`
MAIN = (
    "export", "read", "canonical", "r1", "r2", "r3", "r4", "r5", "occasions", "splits", "rfmt",
)  # fmt: skip
ARROW = '<span class="cid-path-arrow">→</span>'
PATH_START = '<div class="cid-path">'  # how `_path_row` opens the path row
ROW = re.compile(r'<div class="cid-path-row">(.*?)</div>')
# A folder the test makes unreadable stays readable to root, and Windows has no such mode.
POSIX_USER = pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0, reason="needs file modes and a user who is not root"
)


@pytest.fixture(scope="module")
def run(tmp_path_factory) -> SimpleNamespace:
    return finished_run(tmp_path_factory.mktemp("rd_6b_steps") / "run", 7)


@pytest.fixture
def own(run, tmp_path) -> SimpleNamespace:
    """A copy of the run that the test may change."""
    return copy_run(run, tmp_path)


def _shown_steps(path: tracepage.TracePath) -> set[str]:
    """Every step the path row names: on the main path, apart, or not run yet."""
    on_path = {p.step for segment in path.main for p in segment}
    return on_path | {p.step for p in path.apart} | set(path.not_run)


def _played(own: SimpleNamespace, role: str) -> SimpleNamespace:
    """The copy as a run of another role: its trace files written again under `role`, with no
    `export` file and `read` naming no step before it, as `trace read` writes for such a run.

    A seller copy also gets its main file under `local/`, and its traces show counts only.
    """
    cfg = own.cfg.model_copy(update={"role": role})
    with folders(own):
        folder = tracepage.trace_folder(cfg, own.run_id)
        main = paths.main_path(cfg)
    folder.mkdir(parents=True, exist_ok=True)
    if not main.exists():
        main.parent.mkdir(parents=True, exist_ok=True)
        with folders(own):
            shutil.copy2(paths.main_path(own.cfg), main)
    for step in commands.STAGE1_STEPS:
        if step in ("export", "journey") and role == "local":
            continue  # a seller run has neither file: the trace refuses both
        trace = replace(read_trace(own.folder / f"{step}.json"), role=role)
        if step == "read":
            trace = replace(trace, previous_step=None)
        if role == "local":
            rows = {t.name: t.rows_total for t in trace.tables}
            withheld = Withheld("Only counts are shown for this dataset", None, rows)
            trace = replace(trace, tables=(), withheld=withheld, notes=())
        write_trace(folder / f"{step}.json", trace)
    if role != "local":
        (folder / "export.json").unlink(missing_ok=True)
    return SimpleNamespace(cfg=cfg, folder=folder, main=main)


def _path_of(own: SimpleNamespace, cfg) -> tracepage.TracePath:
    with folders(own) as patch:
        patch.setattr(guard, "_confirmed", {cfg.dataset_id})  # a passed guard
        return tracepage.trace_path(cfg, own.run_id)


def _no_reporting_split(main: Path) -> None:
    """Take the reporting split out of a copied main file, as a dataset too short to have one."""
    with closing(sqlite3.connect(main)) as conn, conn:
        conn.execute("DELETE FROM split WHERE split_id = 'reporting'")


def _page(run: SimpleNamespace) -> AppTest:
    with folders(run), local_server():
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.run()
    return at


def _path_html(at: AppTest) -> str:
    """The HTML of the path row, or "" when the page draws none; the page's styles are left out."""
    found = [str(m.value) for m in at.markdown if str(m.value).startswith(PATH_START)]
    assert len(found) <= 1
    return found[0] if found else ""


# ---------------------------------------------------------------------------------------------
# The steps that apply


def test_rd6b_a_public_run_lists_no_export(own) -> None:
    public = _played(own, "benchmark")
    path = _path_of(own, public.cfg)
    assert "export" not in _shown_steps(path)
    assert [[p.step for p in segment] for segment in path.main] == [list(MAIN[1:])]
    # no Stage 2 run yet: the two Stage 2 steps the page draws read "not run yet" (RD-6c)
    assert path.not_run == ("validate", "deploy")
    assert "journey" in {p.step for p in path.apart}  # a public run with a reporting split


def test_rd6b_a_role_local_run_lists_no_export_and_no_journey(own) -> None:
    seller = _played(own, "local")
    path = _path_of(own, seller.cfg)
    shown = _shown_steps(path)
    assert "export" not in shown and "journey" not in shown
    assert [[p.step for p in segment] for segment in path.main] == [list(MAIN[1:])]
    # no Stage 2 run yet: the two Stage 2 steps the page draws read "not run yet" (RD-6c)
    assert path.not_run == ("validate", "deploy")


@pytest.mark.parametrize("split", [True, False], ids=["a reporting split", "no reporting split"])
def test_rd6b_journey_follows_the_main_file_of_a_public_run(own, split) -> None:
    public = _played(own, "benchmark")
    if not split:
        _no_reporting_split(public.main)
    shown = _shown_steps(_path_of(own, public.cfg))
    assert ("journey" in shown) is split
    assert "export" not in shown


def test_rd6b_a_synthetic_run_with_no_export_file_still_reads_not_run_yet(own) -> None:
    (own.folder / "export.json").unlink()
    path = _path_of(own, own.cfg)
    first = path.main[0][0]
    assert (first.step, first.trace, first.refused) == ("export", None, None)
    assert [p.step for p in path.main[0]] == list(MAIN)
    at = _page(own)
    assert not at.exception
    assert f"export {tracepage.NOT_RUN}" in " ".join(plain(_path_html(at)).split())


# ---------------------------------------------------------------------------------------------
# Ayes's two tests (review of pull request 91)


@POSIX_USER
def test_rd6b_an_unreadable_trace_folder_shows_no_path(own) -> None:
    own.folder.chmod(0)
    try:
        with folders(own):
            with pytest.raises(tracepage.TraceFileRefused) as path_refused:
                tracepage.trace_path(own.cfg, own.run_id)
            with pytest.raises(tracepage.TraceFileRefused) as calls_refused:
                tracepage.load_calls(own.cfg, own.run_id)
        at = _page(own)
    finally:
        own.folder.chmod(0o700)
    assert path_refused.value.reason == tracepage.FOLDER_UNREADABLE
    assert calls_refused.value.reason == tracepage.FOLDER_UNREADABLE
    assert not at.exception
    assert _path_html(at) == ""
    assert any(tracepage.FOLDER_UNREADABLE in plain(e.value) for e in at.error)


def test_rd6b_no_arrow_follows_a_row_that_ends_at_a_gap(own) -> None:
    for step in ("r2", "r3", "rfmt"):  # rows that end at r2 and at rfmt, both not run yet
        (own.folder / f"{step}.json").unlink()
    path = _path_of(own, own.cfg)
    ends = [segment[-1] for segment in path.main]
    assert [(p.step, p.trace) for p in ends] == [("r2", None), ("rfmt", None)]
    at = _page(own)
    assert not at.exception
    rows = ROW.findall(_path_html(at))
    assert len(rows) >= 2
    for row in rows[:2]:
        assert not row.endswith(ARROW), row
        assert "fit" not in plain(row).split()
