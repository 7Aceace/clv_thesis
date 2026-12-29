"""UI-19: the "Data trace" page renders any trace file of the newest run from the file alone.

One module fixture builds the synthetic export, runs Stage 1 in a temporary data folder and
writes every trace step with `clvpipe.trace.commands.run_step`. A test that changes a file
works on its own copy. A seller dataset is played by the synthetic config with role `local`,
and its file by a trace of that run with the role `local` and no tables, as the trace writes
one for a dataset that gives counts only (`trace/policy.py`).

Basis: UI-19; UI-21 (3); SD-126; SD-127 point 8; plan Section 3.4.
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import closing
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
    table_text,
    write_trace,
)
from streamlit.testing.v1 import AppTest

from clvpipe.core import config, paths
from clvpipe.core.errors import CustodianRefused
from clvpipe.demo import source, tracepage
from clvpipe.trace import commands
from clvpipe.trace.model import Withheld

APP = str(Path(source.__file__).with_name("app.py"))
TIMEOUT = 300
TRACE_STEP = 7  # the page number of the Data trace page in `app._page`
# A file the test makes unreadable stays readable to root, and Windows has no such mode.
POSIX_USER = pytest.mark.skipif(
    os.name != "posix" or os.geteuid() == 0, reason="needs file modes and a user who is not root"
)


@pytest.fixture(scope="module")
def run(tmp_path_factory) -> SimpleNamespace:
    return finished_run(tmp_path_factory.mktemp("ui_19") / "run", 7)


@pytest.fixture
def own(run, tmp_path) -> SimpleNamespace:
    """A copy of the run that the test may change."""
    return copy_run(run, tmp_path)


def _page(run: SimpleNamespace, open_step: str | None = None, *clicks: str) -> AppTest:
    """The Data trace page of the synthetic mode, with one file opened and buttons pressed."""
    with folders(run), local_server():
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.run()
        if open_step is not None:
            at.button(key=f"trace_file_{open_step}").click().run()
        for key in clicks:
            at.button(key=key).click().run()
    return at


def _render(path: str, dataset: str, role: str, run_id: str) -> None:
    """One trace file drawn by the renderer alone, as both pages draw it."""
    from pathlib import Path

    from clvpipe.core import config
    from clvpipe.demo import tracepage

    cfg = config.load_dataset_config(dataset).model_copy(update={"role": role})
    tracepage.render_trace(Path(path), cfg, run_id, key="t")


def _rendered(run: SimpleNamespace, path: Path, role: str = "synthetic") -> AppTest:
    with folders(run), local_server():
        at = AppTest.from_function(
            _render, args=(str(path), "synthetic", role, run.run_id), default_timeout=TIMEOUT
        )
        at.run()
    return at


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _counts_rows(data: dict) -> list[list[str]]:
    """The counts table as the page writes it, from the JSON."""
    out = []
    for c in data["counts"]:
        recorded = "not recorded" if c["recorded"] is None else ", ".join(map(str, c["recorded"]))
        match = {True: "match", False: "differs", None: "not recorded"}[c["match"]]
        out.append(
            [c["name"], c["change"], str(c["before"]), str(c["removed"]), str(c["after"]),
             recorded, match]
        )  # fmt: skip
    return out


def _shown(frame: pd.DataFrame) -> list[list[str]]:
    return [[str(v) for v in row] for row in frame.astype(str).itertuples(index=False)]


# ---------------------------------------------------------------------------------------------
# Figures, tables and the Excel button


@pytest.mark.parametrize("step", ["r2", "hash", "r4"])
def test_ui_19_each_figure_on_screen_equals_the_json(run, step) -> None:
    path = run.folder / f"{step}.json"
    data = _json(path)
    at = _page(run, step)
    assert not at.exception
    text = screen_text(at)
    assert data["title"] in text
    assert data["basis"] in text
    for name in data["functions"]:
        assert name in text
    # The step's own command, then the one that writes the calls shown under it (RD-6b); this
    # run has no calls file.
    calls = "python -m clvpipe trace calls-stage1 --dataset synthetic"
    assert [c.value for c in at.code] == [data["command"], calls]
    assert data["source_run_id"] in text
    for note in data["notes"]:
        assert note in text
    assert _shown(at.table[0].value) == _counts_rows(data)
    assert list(at.table[0].value.columns) == list(tracepage.COUNT_COLUMNS)
    for shown, table in zip(at.table[1:], data["tables"], strict=True):
        assert list(shown.value.columns) == table["columns"]
        assert _shown(shown.value) == table_text(table["rows"][: tracepage.TRACE_PAGE_ROWS])
        assert f"{table['rows_total']:,}" in text
    for neighbour in (data["previous_step"], data["next_step"]):
        if neighbour is not None:
            assert at.button(key=f"t_page_{step}_go_{neighbour}").label == neighbour


def test_ui_19_tables_page_through_all_rows(run) -> None:
    data = _json(run.folder / "r2.json")
    before = next(t for t in data["tables"] if t["name"] == "before")
    rows, size = table_text(before["rows"]), tracepage.TRACE_PAGE_ROWS
    at = _page(run, "r2", "t_page_r2_before_next", "t_page_r2_before_next")
    shown = next(t for t in at.table[1:] if list(t.value.columns) == before["columns"])
    assert _shown(shown.value) == rows[2 * size : 3 * size]
    at = _page(
        run, "r2", "t_page_r2_before_next", "t_page_r2_before_next", "t_page_r2_before_previous"
    )
    shown = next(t for t in at.table[1:] if list(t.value.columns) == before["columns"])
    assert _shown(shown.value) == rows[size : 2 * size]
    # Every page together holds every row, once.
    table = read_trace(run.folder / "r2.json").tables[0]
    pages = -(-len(table.rows) // size)
    joined = pd.concat([tracepage.page_rows(table, p) for p in range(pages)])
    assert _shown(joined) == table_text(table.rows)
    assert tracepage.page_rows(table, pages + 3).equals(tracepage.page_rows(table, pages - 1))


def test_ui_19_the_removed_rows_are_coloured(run) -> None:
    table = next(t for t in read_trace(run.folder / "r1.json").tables if t.name == "before")
    removed_at = [i for i, row in enumerate(table.rows) if row[0] == "yes"]
    assert removed_at
    page = removed_at[0] // tracepage.TRACE_PAGE_ROWS
    frame = tracepage.page_rows(table, page)
    css = tracepage.removed_marks(frame)
    marked = {i for i in range(len(frame)) if all(css.iloc[i])}
    assert marked == {
        i - page * tracepage.TRACE_PAGE_ROWS
        for i in removed_at
        if i // tracepage.TRACE_PAGE_ROWS == page
    }
    assert not any(any(css.iloc[i]) for i in range(len(frame)) if i not in marked)


def test_ui_19_the_excel_button_offers_the_steps_own_file(run) -> None:
    at = _page(run, "r1")
    buttons = at.get("download_button")
    assert len(buttons) == 1
    assert buttons[0].proto.label == tracepage.EXCEL_LABEL
    assert (run.folder / "r1.xlsx").is_file()
    assert tracepage.excel_file(run.folder / "r1.json") == run.folder / "r1.xlsx"


def test_ui_19_no_64_character_key_on_screen(run) -> None:
    for step in ("hash", "r1", "canonical"):
        text = screen_text(_page(run, step))
        assert not HEX64.search(text), step


# ---------------------------------------------------------------------------------------------
# The index of the newest run, and what is refused


def test_ui_19_the_page_lists_the_newest_runs_files_and_has_no_run_button(run) -> None:
    at = _page(run)
    assert not at.exception
    files = [
        b.key.removeprefix("trace_file_") for b in at.button if str(b.key).startswith("trace_file_")
    ]
    assert files == list(commands.STAGE1_STEPS)
    with folders(run):
        listed = tracepage.trace_files(run.cfg, run.run_id)
    assert listed == [run.folder / f"{s}.json" for s in commands.STAGE1_STEPS]
    assert not any("Run this step" in str(b.label) for b in at.button)
    assert run.run_id in screen_text(at)


def test_ui_19_an_unknown_future_step_renders(own) -> None:
    future = replace(
        read_trace(own.folder / "r5.json"),
        step="zz_future",
        title="A step this viewer has no code for",
        previous_step="r5",
        next_step=None,
        notes=("Made up by the test.",),
    )
    write_trace(own.folder / "zz_future.json", future)
    at = _page(own, "zz_future")
    assert not at.exception
    text = screen_text(at)
    assert "A step this viewer has no code for" in text
    assert "Made up by the test." in text
    assert _shown(at.table[0].value) == _counts_rows(_json(own.folder / "zz_future.json"))
    with folders(own):
        assert tracepage.trace_files(own.cfg, own.run_id)[-1].name == "zz_future.json"


def test_ui_19_a_file_of_another_run_is_refused_with_its_reason(own) -> None:
    other = "f" * 32
    write_trace(
        own.folder / "r1.json", replace(read_trace(own.folder / "r1.json"), source_run_id=other)
    )
    with folders(own), pytest.raises(tracepage.TraceFileRefused, match=f"shows run {other}"):
        tracepage.load_trace(own.folder / "r1.json", own.cfg, own.run_id)
    at = _page(own, "r1")
    assert not at.exception
    assert any(f"shows run {other}" in e.value for e in at.error)
    assert not at.table


def _changed(path: Path, how: str) -> str:
    """Change a trace file one way and return a part of the reason it is refused for."""
    data = _json(path)
    if how == "sum":
        data["counts"][0]["after"] += 1
        path.write_text(json.dumps(data), encoding="utf-8")
        return "counts do not add up"
    if how == "match":
        data["counts"][0]["match"] = not data["counts"][0]["match"]
        path.write_text(json.dumps(data), encoding="utf-8")
        return "the match does not follow"
    if how == "step":
        path.write_bytes(path.with_name("r2.json").read_bytes())
        return "holds the step r2"
    if how == "dataset":
        data["dataset"] = "online_retail_ii"
        path.write_text(json.dumps(data), encoding="utf-8")
        return "is a trace of online_retail_ii"
    if how == "key":
        data["notes"].append("a" * 64)
        path.write_text(json.dumps(data), encoding="utf-8")
        return "64-character"
    path.write_bytes(b"\xff not json")
    return "it is not JSON"


@pytest.mark.parametrize("how", ["sum", "match", "step", "dataset", "key", "json"])
def test_ui_19_a_changed_file_is_refused_with_its_reason(own, how) -> None:
    path = own.folder / "r1.json"
    reason = _changed(path, how)
    with pytest.raises(tracepage.TraceFileRefused) as refused:
        tracepage.load_trace(path, own.cfg, own.run_id)
    assert reason in refused.value.reason
    at = _page(own, "r1")
    assert not at.exception
    assert any(reason in e.value for e in at.error)
    assert not at.table
    assert not at.get("download_button")
    assert not HEX64.search(screen_text(at))


def test_ui_19_nothing_is_shown_when_the_newest_run_did_not_succeed(own) -> None:
    with folders(own), closing(sqlite3.connect(paths.main_path(own.cfg))) as conn:
        columns = [r[1] for r in conn.execute("PRAGMA table_info(run)")]
        values = ", ".join(
            {"run_id": "?", "status": "'failed'", "error_class": "'IntegrityFailure'"}.get(c, c)
            for c in columns
        )
        conn.execute(
            f"INSERT INTO run ({', '.join(columns)}) SELECT {values} FROM run WHERE run_id = ?",  # noqa: S608
            ("e" * 32, own.run_id),
        )
        conn.commit()
    with folders(own), pytest.raises(source.DemoRefused, match="is failed"):
        tracepage.newest_run_id(own.cfg)
    at = _page(own)
    assert not at.exception
    assert any("is failed" in e.value for e in at.error)
    assert not [b for b in at.button if str(b.key).startswith("trace_file_")]


# ---------------------------------------------------------------------------------------------
# A seller dataset: counts only


def _seller_file(run: SimpleNamespace, *, with_tables: bool) -> Path:
    """The R1 trace as a seller run gives it: role local, counts only, every row withheld."""
    trace = read_trace(run.folder / "r1.json")
    rows = {t.name: t.rows_total for t in trace.tables}
    seller = replace(
        trace,
        role="local",
        tables=trace.tables if with_tables else (),
        withheld=Withheld("Only counts are shown for this dataset", None, rows),
        notes=() if not with_tables else trace.notes,
    )
    path = run.folder / "seller" / "r1.json"
    path.parent.mkdir()
    write_trace(path, seller)
    path.with_suffix(".xlsx").write_bytes((run.folder / "r1.xlsx").read_bytes())
    return path


@pytest.mark.parametrize("with_tables", [False, True])
def test_ui_19_a_seller_file_shows_counts_only(own, with_tables) -> None:
    path = _seller_file(own, with_tables=with_tables)
    at = _rendered(own, path, role="local")
    assert not at.exception
    assert len(at.table) == 1  # the counts, and no row table
    assert _shown(at.table[0].value) == _counts_rows(_json(path))
    assert not at.get("download_button")
    assert not at.get("dataframe")
    text = screen_text(at)
    assert "Only counts are shown for this dataset" in text
    assert "SYN" not in text  # no order ID of a row
    assert not HEX64.search(text)


def test_ui_19_the_renderer_refuses_a_file_of_another_role(own) -> None:
    path = _seller_file(own, with_tables=True)
    at = _rendered(own, path, role="synthetic")
    assert not at.exception
    assert any("is a trace of synthetic (local)" in plain(e.value) for e in at.error)
    assert not at.table


# ---------------------------------------------------------------------------------------------
# Review of pull request 86: a new run, a broken main file, the guard, and files that crash


def _shown_run(files: dict[str, str]) -> None:
    """One trace file of the run the session names, drawn as the run page draws `r2`."""
    from pathlib import Path

    import streamlit as st

    from clvpipe.core import config
    from clvpipe.demo import tracepage

    run_id = st.session_state.get("shown_run", next(iter(files)))
    cfg = config.load_dataset_config("synthetic")
    tracepage.render_trace(Path(files[run_id]), cfg, run_id, key="run_r2")


def test_ui_19_a_new_run_opens_each_table_at_its_first_page(own) -> None:
    second = "f" * 32
    trace = read_trace(own.folder / "r2.json")
    with folders(own):
        folder = tracepage.trace_folder(own.cfg, second)
    folder.mkdir(parents=True)
    write_trace(folder / "r2.json", replace(trace, source_run_id=second))
    before = next(t for t in trace.tables if t.name == "before")
    assert len(before.rows) > tracepage.TRACE_PAGE_ROWS
    files = {own.run_id: str(own.folder / "r2.json"), second: str(folder / "r2.json")}
    with folders(own), local_server():
        at = AppTest.from_function(_shown_run, args=(files,), default_timeout=TIMEOUT).run()
        at.button(key="t_run_r2_before_next").click().run()
        assert "before: rows 21 to 40" in screen_text(at)
        at.session_state["shown_run"] = second
        at.run()
    assert not at.exception
    text = screen_text(at)
    assert second in text
    assert "before: rows 1 to 20" in text


def test_ui_19_a_main_file_that_is_no_database_shows_only_the_error_type(own) -> None:
    with folders(own):
        main = paths.main_path(own.cfg)
    main.write_bytes(b"not a database " * 200)
    at = _page(own)
    assert not at.exception
    assert any("DatabaseError" in plain(e.value) for e in at.error)
    assert str(own.data) not in screen_text(at)


def test_ui_19_a_seller_dataset_meets_the_custodian_guard(monkeypatch) -> None:
    seller = config.load_dataset_config("synthetic").model_copy(
        update={"dataset_id": "seller_t", "role": "local"}
    )
    monkeypatch.setattr(config, "load_dataset_config", lambda *_args, **_kwargs: seller)
    monkeypatch.delenv("CLV_CUSTODIAN", raising=False)
    with pytest.raises(CustodianRefused, match="CLV_CUSTODIAN is not set to 1"):
        tracepage.session_config("seller_t")


@POSIX_USER
def test_ui_19_an_unreadable_excel_file_is_refused_without_its_path(own) -> None:
    xlsx = own.folder / "r1.xlsx"
    xlsx.chmod(0)
    try:
        at = _page(own, "r1")
    finally:
        xlsx.chmod(0o600)
    assert not at.exception
    assert not at.get("download_button")
    text = screen_text(at)
    assert "r1.xlsx cannot be read" in text
    assert str(own.data) not in text


@POSIX_USER
def test_ui_19_an_unreadable_trace_folder_is_refused_without_its_path(own) -> None:
    own.folder.chmod(0)
    try:
        at = _page(own)
    finally:
        own.folder.chmod(0o700)
    assert not at.exception
    assert any(tracepage.FOLDER_UNREADABLE in plain(e.value) for e in at.error)
    assert str(own.data) not in screen_text(at)


@pytest.mark.parametrize("field", ["previous_step", "next_step"])
def test_ui_19_a_neighbour_that_is_no_step_name_is_refused(own, field) -> None:
    path = own.folder / "r2.json"
    data = _json(path)
    data[field] = "r1/x"
    path.write_text(json.dumps(data), encoding="utf-8")
    with folders(own), pytest.raises(tracepage.TraceFileRefused, match="is not a step name"):
        tracepage.load_trace(path, own.cfg, own.run_id)
    at = _page(own, "r2")
    assert not at.exception
    assert any("is not a step name" in plain(e.value) for e in at.error)


def test_ui_19_a_file_nested_too_deeply_is_refused(own) -> None:
    path = own.folder / "r1.json"
    path.write_text("[" * 200_000 + "]" * 200_000, encoding="utf-8")
    with folders(own), pytest.raises(tracepage.TraceFileRefused, match="nested too deeply"):
        tracepage.load_trace(path, own.cfg, own.run_id)
    at = _page(own, "r1")
    assert not at.exception
    assert any("nested too deeply" in plain(e.value) for e in at.error)
