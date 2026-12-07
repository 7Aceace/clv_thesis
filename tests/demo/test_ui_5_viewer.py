"""UI-5 to UI-8 through the page itself, with `streamlit.testing.v1.AppTest`.

One module fixture presses the build button in an empty temporary data folder, which builds the
synthetic export and runs Stage 1. The tests then read what the page shows and compare it with
the report JSON that run wrote.

Basis: UI-5; UI-6; UI-7; UI-8; T1.26; SD-88; SD-89.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.core import hashing, registry
from clvpipe.core.errors import GateRefused
from clvpipe.demo import figures, source

APP = str(Path(source.__file__).with_name("app.py"))
HEX64 = re.compile(r"[0-9a-f]{64}")
FAKE = registry.GitState(commit="c" * 40, dirty=False)
TIMEOUT = 300


LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))


def _set_options(options) -> list[tuple[str, object]]:
    saved = [(name, st_config.get_option(name)) for name, _ in options]
    for name, value in options:
        st_config.set_option(name, value)
    return saved


def _page_text(at: AppTest) -> str:
    parts: list[str] = []
    for metric in at.metric:
        parts += [str(metric.label), str(metric.value)]
    for kind in (at.caption, at.markdown, at.info, at.warning, at.error, at.success, at.title):
        parts += [str(e.value) for e in kind]
    parts += [e.value.to_string() for e in at.table]
    return "\n".join(parts)


@pytest.fixture(scope="module")
def viewer(tmp_path_factory) -> Iterator[SimpleNamespace]:
    base = tmp_path_factory.mktemp("ui_5")
    data = base / "demo-data"
    data.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(data))
        patch.setenv("CLV_SECRETS_DIR", str(base / "demo-secrets"))
        patch.delenv("CLV_CUSTODIAN", raising=False)
        patch.setattr(registry, "git_state", lambda: FAKE)
        saved = _set_options(LOCAL_OPTIONS)
        at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
        empty_text = _page_text(at)
        open_disabled_before = at.button(key="open").disabled
        at.button(key="build").click().run()
        built_text = _page_text(at)
        open_disabled_after = at.button(key="open").disabled
        main = data / "public" / "synthetic" / "synthetic.sqlite"
        before = hashing.sha256_file(main)
        again = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
        again.button(key="open").click().run()
        report_path = data / "public" / "synthetic" / "reports" / "stage1_run.json"
        yield SimpleNamespace(
            empty_text=empty_text,
            built_text=built_text,
            open_disabled_before=open_disabled_before,
            open_disabled_after=open_disabled_after,
            at=again,
            text=_page_text(again),
            report=json.loads(report_path.read_text(encoding="utf-8")),
            main=main,
            main_before=before,
            main_after=hashing.sha256_file(main),
            data=data,
        )
        _set_options(saved)


def test_ui_6_empty_folder_shows_step_1_and_no_figure(viewer) -> None:
    assert "Step 1 of 2 · Build" in viewer.empty_text
    assert "Build the synthetic export" in viewer.empty_text
    assert "No Stage 1 run of synthetic in this data folder yet" in viewer.empty_text
    assert "source: counts." not in viewer.empty_text


def test_ui_6_open_my_dashboard_is_disabled_until_a_run_exists(viewer) -> None:
    assert viewer.open_disabled_before is True
    assert viewer.open_disabled_after is False
    assert "of synthetic succeeded" in viewer.built_text


def test_ui_6_step_2_shows_model_placeholders(viewer) -> None:
    assert "Step 2 of 2 · Results" in viewer.text
    assert "No valid gate pass in this data folder: no CDNOW main file. No results." in viewer.text
    assert "Not built yet. No results." in viewer.text


@pytest.mark.parametrize("which", ["empty_text", "text"])
def test_ui_8_banner_on_both_steps(viewer, which) -> None:
    text = getattr(viewer, which)
    assert "not the Stage 4 dashboard (S4.6), not Figure 3.8 and not the real upload" in text
    assert "Synthetic data only" in text


def test_ui_5_every_figure_equals_its_report_field(viewer) -> None:
    shown = {m.label: m.value for m in viewer.at.metric}
    for _block, label, field in figures.FIGURES:
        expected = figures.shown(figures.value_at(viewer.report, field))
        assert expected != figures.MISSING, field
        assert shown[label] == expected, field
        assert f"source: {field}" in viewer.text


def test_ui_5_ledger_and_splits_equal_the_report(viewer) -> None:
    ledger = figures.rows(viewer.report["cleaning_ledger"], figures.LEDGER_COLUMNS)
    tables = [t.value for t in viewer.at.table]
    assert any(t.to_dict("records") == ledger for t in tables)
    splits = figures.rows(viewer.report["splits"], figures.SPLIT_COLUMNS)
    assert any(t.to_dict("records") == splits for t in tables)


def test_ui_5_no_customer_key_and_no_64_hex_on_screen(viewer) -> None:
    assert HEX64.search(viewer.text) is None
    with closing(sqlite3.connect(f"{viewer.main.as_uri()}?mode=ro", uri=True)) as conn:
        keys = [r[0] for r in conn.execute("SELECT DISTINCT customer_key FROM customer_calib")]
    assert keys
    assert not any(key in viewer.text for key in keys)
    assert "customer_key" not in viewer.text


def test_ui_7_viewing_leaves_the_main_file_unchanged(viewer) -> None:
    assert viewer.main_before == viewer.main_after


def test_ui_5_page_refuses_without_local_server_options() -> None:
    saved = _set_options((("server.address", "192.0.2.1"), ("browser.gatherUsageStats", False)))
    try:
        at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    finally:
        _set_options(saved)
    assert "listens on 127.0.0.1 only" in _page_text(at)
    assert not at.metric


def _fake_cdnow_main(data_dirs) -> None:
    folder = data_dirs.data / "public" / "cdnow"
    folder.mkdir(parents=True)
    with closing(sqlite3.connect(folder / "cdnow.sqlite")) as conn:
        conn.executescript(
            "CREATE TABLE gate_check (param TEXT, published REAL, estimate REAL, difference REAL,"
            " tolerance REAL, tolerance_kind TEXT, passed INTEGER, run_id TEXT);"
            "INSERT INTO gate_check VALUES ('r', 1.0, 1.5, 0.5, 0.01, 'relative', 0, 'old');"
            "INSERT INTO gate_check VALUES ('r', 1.0, 1.0, 0.0, 0.01, 'relative', 1, 'new');"
        )


def test_ui_6_gate_table_comes_from_the_pass_require_gate_accepts(data_dirs, monkeypatch) -> None:
    _fake_cdnow_main(data_dirs)
    accepted = SimpleNamespace(run_id="new")
    monkeypatch.setattr(source.gate, "require_gate", lambda: accepted)
    run_id, rows = source.gate_rows()
    assert run_id == "new"
    assert rows == [
        {
            "param": "r",
            "published": 1.0,
            "estimate": 1.0,
            "difference": 0.0,
            "tolerance": 0.01,
            "tolerance_kind": "relative",
            "passed": 1,
        }
    ]


def test_ui_6_refused_gate_shows_its_reason_and_no_older_pass(data_dirs, monkeypatch) -> None:
    _fake_cdnow_main(data_dirs)
    reason = "the newest gate run has no pass (its status is failed). Run stage2 gate"

    def refuse():
        raise GateRefused(reason)

    monkeypatch.setattr(source.gate, "require_gate", refuse)
    with pytest.raises(source.DemoRefused) as caught:
        source.gate_rows()
    assert caught.value.message == f"No valid gate pass in this data folder: {reason}. No results."


def test_ui_6_no_cdnow_main_file_gives_none(data_dirs) -> None:
    assert source.gate_rows() is None
