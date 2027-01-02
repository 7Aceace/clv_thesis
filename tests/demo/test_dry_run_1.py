"""The viewer defects of the first dry run of the redefense demo (30 December 2026).

D1: a build or an upload into a frozen folder is refused before the export is replaced.
D2: a frozen folder's newest run opens without a build. D3: a page refresh keeps the page.
D12: a new page opens at its top. All in temporary folders with made-up data.

Basis: UI-23 (11); UI-3; UI-11; UI-15; SD-128.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qsl

import pytest
import streamlit as st
from streamlit import config as st_config
from streamlit.delta_generator import DeltaGenerator
from streamlit.testing.v1 import AppTest

from clvpipe.core import paths, registry
from clvpipe.core.errors import StageFrozenError
from clvpipe.demo import app, local, public, source, tracepage
from clvpipe.stage1 import report as report_module
from clvpipe.trace import commands

APP = str(Path(source.__file__).with_name("app.py"))
FAKE = registry.GitState(commit="c" * 40, dirty=False)
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
TIMEOUT = 300


def _folders(patch: pytest.MonkeyPatch, base: Path) -> Path:
    data = base / "demo-data"
    data.mkdir()
    patch.setenv("CLV_DATA_DIR", str(data))
    patch.setenv("CLV_SECRETS_DIR", str(base / "demo-secrets"))
    patch.delenv("CLV_CUSTODIAN", raising=False)
    patch.setattr(registry, "git_state", lambda: FAKE)
    return data


def _freeze(main: Path) -> None:
    """Give a main file the freeze row that `db.has_freeze` looks for."""
    with closing(sqlite3.connect(main)) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS freeze (run_id TEXT)")
        conn.execute("INSERT INTO freeze VALUES ('made up')")
        conn.commit()


def _digests(folder: Path) -> dict[str, str]:
    return {
        p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(folder.rglob("*"))
        if p.is_file()
    }


@pytest.fixture
def options() -> Iterator[None]:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    yield
    for name, value in saved:
        st_config.set_option(name, value)


@pytest.fixture(scope="module")
def frozen(tmp_path_factory) -> Iterator[SimpleNamespace]:
    """A demo folder that holds one succeeded synthetic run and then a freeze row."""
    base = tmp_path_factory.mktemp("dry_run_1")
    with pytest.MonkeyPatch.context() as patch:
        data = _folders(patch, base)
        outcome = source.build_and_run(11)
        main = paths.main_path(source.dataset_config(source.DATASET_ID))
        _freeze(main)
        raw = data / "public" / "synthetic" / "raw"
        yield SimpleNamespace(data=data, raw=raw, main=main, run_id=outcome.run_id)


def test_d1_a_build_into_a_frozen_folder_writes_nothing(frozen) -> None:
    before = _digests(frozen.raw)
    with pytest.raises(StageFrozenError, match="frozen by a Stage 2 freeze row"):
        source.build_and_run(7)
    assert _digests(frozen.raw) == before


def test_d1_a_main_file_that_cannot_be_read_refuses_before_the_build(tmp_path, monkeypatch) -> None:
    data = _folders(monkeypatch, tmp_path)
    main = paths.main_path(source.dataset_config(source.DATASET_ID))
    main.parent.mkdir(parents=True)
    main.write_bytes(b"not a database " * 100)
    with pytest.raises(source.DemoRefused, match="cannot be opened and read"):
        source.build_and_run(11)
    assert not (data / "public" / "synthetic" / "raw").exists()


@pytest.mark.parametrize("empty", [True, False])
def test_d1_an_empty_or_missing_main_file_does_not_refuse(tmp_path, monkeypatch, empty) -> None:
    _folders(monkeypatch, tmp_path)
    cfg = source.dataset_config(source.DATASET_ID)
    main = paths.main_path(cfg)
    main.parent.mkdir(parents=True)
    if empty:
        main.write_bytes(b"")
    source.refuse_frozen(cfg)
    assert main.exists() == empty


def test_d1_a_public_upload_into_a_frozen_folder_writes_nothing(tmp_path, monkeypatch) -> None:
    data = _folders(monkeypatch, tmp_path)
    cfg = public.dataset_config("online_retail_ii")
    spec = public.pinned_file(cfg)
    made_up = b"made-up bytes"
    stand_in = SimpleNamespace(path=spec.path, sha256=hashlib.sha256(made_up).hexdigest())
    monkeypatch.setattr(public, "pinned_file", lambda _cfg: stand_in)
    main = paths.main_path(cfg)
    main.parent.mkdir(parents=True)
    _freeze(main)
    target = data / spec.path
    target.parent.mkdir(parents=True)
    target.write_bytes(b"the export the recorded run read")
    with pytest.raises(StageFrozenError):
        public.ingest_public("online_retail_ii", [(Path(spec.path).name, made_up)])
    assert target.read_bytes() == b"the export the recorded run read"


def test_d1_a_seller_upload_into_a_frozen_folder_keeps_the_export(tmp_path, monkeypatch) -> None:
    data = _folders(monkeypatch, tmp_path)
    monkeypatch.setattr(local.guard, "_confirmed", {"ato"})
    monkeypatch.setattr(local, "check_upload_coverage", lambda _cfg, _names: None)
    source.demo_folders()  # marks the folder as the demo's before local/ is made
    cfg = local.config.load_dataset_config("ato")
    main = paths.main_path(cfg)
    main.parent.mkdir(parents=True)
    _freeze(main)
    raw = data / cfg.files[0].path
    raw.mkdir(parents=True)
    (raw / "earlier.xlsx").write_bytes(b"made-up earlier upload")
    with pytest.raises(StageFrozenError):
        local.ingest_upload("ato", [("new.xlsx", b"made up")])
    assert _digests(raw) == {"earlier.xlsx": hashlib.sha256(b"made-up earlier upload").hexdigest()}


def test_d2_a_frozen_folder_opens_its_newest_run_without_a_build(frozen, options) -> None:
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    assert not at.exception
    at.button(key="open_newest").click().run()
    assert not at.exception
    keys = {b.key for b in at.button}
    assert {"open_results", "open_trace"} <= keys
    text = "\n".join(str(m.value) for m in at.markdown)
    assert frozen.run_id in text or "Stage 1 steps" in text


def test_d2_a_folder_that_is_not_frozen_shows_no_new_button(tmp_path, monkeypatch, options) -> None:
    _folders(monkeypatch, tmp_path)
    source.build_and_run(11)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    assert {b.key for b in at.button} == {"build", "upload_page"}


def _script(at: AppTest) -> str:
    """The page script the run drew, or nothing."""
    return "".join(e.proto.body for e in at.get("html") if app.SCROLL_MARK in e.proto.body)


def test_d3_a_refresh_keeps_the_page(frozen, options) -> None:
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.session_state["step"] = 7
    at.run()
    assert not at.exception
    assert "history.replaceState" in _script(at)
    assert "'?page=trace'" in _script(at)
    again = AppTest.from_file(APP, default_timeout=TIMEOUT)
    again.query_params["page"] = "trace"
    again.run()
    assert not again.exception
    assert again.session_state["step"] == 7
    assert again.button(key="back_trace")


@pytest.mark.parametrize("name", list(app.PAGE_NAMES.values()))
def test_d3_a_refresh_in_an_empty_folder_shows_the_page(tmp_path, monkeypatch, options, name):
    _folders(monkeypatch, tmp_path)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.query_params["page"] = name
    at.run()
    assert not at.exception


@pytest.mark.parametrize("value", ["upload", "nonsense", ""])
def test_d3_an_unknown_page_name_opens_step_1(frozen, options, value) -> None:
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.query_params["page"] = value
    at.run()
    assert not at.exception
    assert at.session_state["step"] == 1


def test_d3_a_change_of_page_adds_no_history_entry(frozen, options) -> None:
    # Writing `st.query_params` pushes a history entry, and Back then reruns the script,
    # which stops a build half way and leaves its run failed. The server never writes it.
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.session_state["step"] = 5
    at.run()
    at.button(key="open_results").click().run()
    assert not at.exception
    assert "'?page=results'" in _script(at)
    assert "page" not in at.query_params


def test_d3_an_upload_page_writes_no_page_name(tmp_path, monkeypatch, options) -> None:
    _folders(monkeypatch, tmp_path)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.session_state["step"] = 7
    at.session_state["mode"] = "upload"
    at.run()
    assert not at.exception
    assert "location.pathname + '')" in _script(at)


def test_d12_a_new_page_scrolls_to_the_top_once(frozen, options) -> None:
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.session_state["step"] = 5
    at.run()
    assert not at.exception

    def scrolls() -> int:
        return sum(app.SCROLL_MARK in str(e.proto) for e in at.get("html"))

    assert scrolls() == 1
    at.run()  # the same page again: no scroll
    assert scrolls() == 0
    at.button(key="open_results").click().run()
    assert scrolls() == 1


@pytest.mark.parametrize("name", ["clvpipe.stage1.clean", "clvpipe.trace.source", "arviz"])
def test_d11_a_trace_command_holds_back_info_lines_and_keeps_warnings(name, caplog) -> None:
    logger = logging.getLogger(name)
    with caplog.at_level(logging.INFO):
        with commands._quiet():
            logger.info("held back")
            logger.warning("still shown")
        logger.info("shown again")
    assert [r.getMessage() for r in caplog.records] == ["still shown", "shown again"]


def test_d7_a_redraw_of_the_run_page_does_not_read_the_export_again(
    frozen, options, monkeypatch
) -> None:
    calls = []
    real = source.sample_rows
    monkeypatch.setattr(source, "sample_rows", lambda pick: calls.append(pick) or real(pick))
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.session_state["step"] = 5
    at.run()
    at.run()
    assert not at.exception
    assert len(calls) == 1
    os.utime(next(p for p in frozen.raw.glob("*.xlsx")))  # the export changed: read it again
    at.run()
    assert len(calls) == 2


def test_d3_a_typed_address_does_not_unlock_stage_2(frozen, options) -> None:
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.query_params["page"] = "stage2"
    at.run()
    assert not at.exception
    assert at.session_state["step"] == 2  # the results page, where "Proceed to Stage 2" is
    assert "stage2_open" not in at.session_state


@pytest.mark.parametrize(("name", "step"), [("results", 4), ("trace", 4), ("seller", 3)])
def test_d3_a_custodian_start_still_opens_on_the_upload_page(
    frozen, options, monkeypatch, name, step
) -> None:
    monkeypatch.setenv("CLV_CUSTODIAN", "1")
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.query_params["page"] = name
    at.run()
    assert not at.exception
    assert at.session_state["step"] == step


def test_d7_a_closed_trace_is_not_read_or_drawn(frozen, options) -> None:
    commands.run_step(source.dataset_config(source.DATASET_ID), "r1")
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.session_state["step"] = 5
    at.run()
    assert not at.exception
    assert [e.label for e in at.expander] == [tracepage.OPEN_LABEL.format(step="r1")]
    assert not at.expander[0].markdown
    at.session_state[f"trace_open_{frozen.run_id}_r1"] = True
    at.run()
    assert not at.exception
    assert any("Basis:" in m.value for m in at.expander[0].markdown)


def test_d7_a_closed_trace_keeps_nothing_of_the_live_rows(tmp_path, monkeypatch, options) -> None:
    _folders(monkeypatch, tmp_path)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.button(key="build").click().run()
    assert not at.exception
    assert at.expander
    assert not any(e.markdown for e in at.expander)


def test_d7_the_live_rows_go_after_the_finished_ones_are_drawn(
    tmp_path, monkeypatch, options
) -> None:
    # With neither on the page it is for a moment no longer than the window, and the browser
    # takes a reader who scrolled down during the run to the top.
    _folders(monkeypatch, tmp_path)
    events: list[str] = []
    openings, empty = tracepage.step_openings, DeltaGenerator.empty

    def drawn(*args, **kwargs):
        events.append("finished row")
        return openings(*args, **kwargs)

    def emptied(self, *args, **kwargs):  # a slot's own `empty`; `st.empty` is bound already
        events.append("live rows emptied")
        return empty(self, *args, **kwargs)

    monkeypatch.setattr(tracepage, "step_openings", drawn)
    monkeypatch.setattr(DeltaGenerator, "empty", emptied)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.button(key="build").click().run()
    assert not at.exception
    assert events.count("live rows emptied") == 1
    assert events.count("finished row") > 1
    assert events[-1] == "live rows emptied"


def test_d12_no_substring_rule_of_the_stylesheet_catches_the_script_slot() -> None:
    parts = re.findall(r'\[class\*="([^"]+)"\]', app.STYLE)
    assert "st-key-page_" in parts
    assert not any(part in f"st-key-{app.SCRIPT_SLOT}" for part in parts)
    # The wrapper of the container is what the column gives a gap to.
    assert f'stLayoutWrapper"]:has(> .st-key-{app.SCRIPT_SLOT}) {{position: absolute' in app.STYLE


def test_d3_a_section_link_carries_the_query_streamlit_holds() -> None:
    body = app.PAGE_SCRIPT.format(step=3, query="?page=results")
    # What Streamlit holds is read before the address is first changed.
    assert body.index("window.cidKnown = location.search") < body.index("'?page=results'")
    assert "if (event.target.closest('a[href^=\"#\"]')) cidName(cidKnown); }, true);" in body
    assert (
        "addEventListener('popstate', () => { cidKnown = location.search; cidName(cidQuery); });"
        in body
    )


def test_d3_a_click_with_a_modifier_key_leaves_the_address_alone() -> None:
    # Such a click opens the link elsewhere, so no move follows to put the page's name back.
    body = app.PAGE_SCRIPT.format(step=3, query="?page=results")
    leave = "if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;"
    assert body.index("addEventListener('click'") < body.index(leave) < body.index("closest(")


def _named(body: str) -> str:
    """The query that a script of the page writes into the address."""
    return re.search(r"window\.cidQuery = '([^']*)'", body).group(1)


@pytest.mark.parametrize("moment", ["before its run row", "after its run row"])
def test_d3_a_refresh_during_a_build_opens_step_1(tmp_path, monkeypatch, options, moment) -> None:
    # The folder already holds a succeeded run, which a refresh must not show as the new one
    # (Andre, pull request 104, 1 January 2027).
    _folders(monkeypatch, tmp_path)
    source.build_and_run(11)
    written: list[str] = []
    during: list[str] = []
    html, build, report = DeltaGenerator.html, source.build_and_run, report_module.write_report

    def wrote(self, body, *args, **kwargs):
        written.append(body)
        return html(self, body, *args, **kwargs)

    def building(*args, **kwargs):
        if moment == "before its run row":
            during.append(_named(written[-1]))
        return build(*args, **kwargs)

    def reporting(*args, **kwargs):
        if moment == "after its run row":
            during.append(_named(written[-1]))
        return report(*args, **kwargs)

    monkeypatch.setattr(DeltaGenerator, "html", wrote)
    monkeypatch.setattr(source, "build_and_run", building)
    monkeypatch.setattr(report_module, "write_report", reporting)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.button(key="build").click().run()
    assert not at.exception
    (address,) = during
    again = AppTest.from_file(APP, default_timeout=TIMEOUT)
    for name, value in parse_qsl(address.removeprefix("?")):  # the refresh sends what was written
        again.query_params[name] = value
    again.run()
    assert again.session_state["step"] == 1
    assert address == ""


def test_d3_the_run_page_is_named_once_its_run_has_succeeded(
    tmp_path, monkeypatch, options
) -> None:
    _folders(monkeypatch, tmp_path)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.button(key="build").click().run()
    assert not at.exception
    (body,) = [e.proto.body for e in at.get("html") if "<script>" in e.proto.body]
    assert _named(body) == "?page=run"
    assert "scrollTo" not in body  # the reader keeps the place scrolled to during the run


def test_d3_a_click_before_the_page_is_named_still_names_it(tmp_path, monkeypatch, options) -> None:
    # The finished rows can be clicked while the sample below them is still being read. The
    # click starts the script again, and that redraw has no pending work.
    _folders(monkeypatch, tmp_path)
    real = source.sample_rows
    clicks = ["a trace opened"]

    def reading(pick):
        sample = real(pick)
        if clicks:
            clicks.pop()
            st.rerun()  # what the click does to the script that is running
        return sample

    monkeypatch.setattr(source, "sample_rows", reading)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.button(key="build").click().run()
    assert not at.exception
    assert not clicks
    (body,) = [e.proto.body for e in at.get("html") if "<script>" in e.proto.body]
    assert _named(body) == "?page=run"


def test_d3_a_failed_build_does_not_name_the_run_page(tmp_path, monkeypatch, options) -> None:
    _folders(monkeypatch, tmp_path)
    source.build_and_run(11)

    def refuse(*_args, **_kwargs):
        raise source.DemoRefused("made up by the test")

    monkeypatch.setattr(source, "build_and_run", refuse)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.button(key="build").click().run()
    assert not at.exception
    (body,) = [e.proto.body for e in at.get("html") if "<script>" in e.proto.body]
    assert _named(body) == ""
    at.run()  # drawn again, the page shows the run before, still without a name
    assert not [e for e in at.get("html") if "?page=run" in e.proto.body]


def test_d3_a_failed_build_is_not_named_for_the_run_before_it(
    tmp_path, monkeypatch, options
) -> None:
    # The reader leaves the run page after its run has succeeded and before it is named, and a
    # later build fails: the name that was due must not go to the page of the failed build
    # (Ecie, pull request 104, 1 January 2027).
    _folders(monkeypatch, tmp_path)
    real = source.sample_rows
    leaves = ["back to step 1"]

    def reading(pick):
        sample = real(pick)
        if leaves:
            leaves.pop()
            st.session_state["step"] = 1  # what "Back to step 1" does
            st.rerun()
        return sample

    def refuse(*_args, **_kwargs):
        raise source.DemoRefused("made up by the test")

    monkeypatch.setattr(source, "sample_rows", reading)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    at.button(key="build").click().run()
    assert not at.exception
    assert at.session_state["step"] == 1
    assert app.NAME_DUE in at.session_state  # the run succeeded and its page was never named
    monkeypatch.setattr(source, "build_and_run", refuse)
    at.button(key="build").click().run()
    assert not at.exception
    at.run()  # drawn again, the page shows the run before, still without a name
    assert at.session_state["step"] == 5
    assert not [e for e in at.get("html") if "?page=run" in e.proto.body]
