"""UI-5 to UI-9 through the page itself, with `streamlit.testing.v1.AppTest`.

One module fixture presses the build button in an empty temporary data folder, which builds the
synthetic export and runs Stage 1. The tests then read what the page shows and compare it with
the report JSON that run wrote.

Basis: UI-5; UI-6; UI-7; UI-8; UI-9; T1.26; SD-88; SD-89.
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
from clvpipe.demo import app, figures, source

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
        # A tile's field is its help text, the info mark beside its label (UI-5 as amended).
        parts += [str(metric.label), str(metric.value), str(metric.help)]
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
        empty_keys = {b.key for b in at.button}
        # The build button opens the Pipeline run page, which builds and runs there.
        at.button(key="build").click().run()
        built_text = _page_text(at)
        run_page_keys = {b.key for b in at.button}
        main = data / "public" / "synthetic" / "synthetic.sqlite"
        before = hashing.sha256_file(main)
        step_1 = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
        step_1_text = _page_text(step_1)
        step_1_keys = {b.key for b in step_1.button}
        # The results open from the Pipeline run page only, after the run.
        at.button(key="open_results").click().run()
        again = at
        report_path = data / "public" / "synthetic" / "reports" / "stage1_run.json"
        yield SimpleNamespace(
            empty_text=empty_text,
            built_text=built_text,
            run_page_keys=run_page_keys,
            step_1_text=step_1_text,
            empty_keys=empty_keys,
            step_1_keys=step_1_keys,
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
    assert "Step 1 of 3 · Ingest file" in viewer.empty_text
    assert "Build synthetic dataset" in viewer.empty_text
    assert "source: counts." not in viewer.empty_text


def test_ui_3_step_1_has_one_button_with_or_without_a_run(viewer) -> None:
    # UI-3: one button, "Build synthetic dataset"; the results open after a run only. The
    # "Upload a dataset" text link opens the upload page and builds nothing (UI-15).
    assert viewer.empty_keys == {"build", "upload_page"}
    assert viewer.step_1_keys == {"build", "upload_page"}
    assert "of synthetic succeeded" in viewer.built_text


def test_ui_5_the_build_runs_on_the_pipeline_run_page(viewer) -> None:
    assert "Step 2 of 3 · Run pipeline" in viewer.built_text
    assert "Pipeline run" in viewer.built_text
    # After the run each step carries its value from the report and its field (UI-5).
    rows = figures.shown(figures.value_at(viewer.report, "raw_rows"))
    # The value is dark orange, its field in the info mark after it (15 Dec 2026).
    assert (
        f'**Start the run and read the export** · <span class="cid-val">{rows} rows read</span>'
        in viewer.built_text
    )
    assert "source: raw_rows" in viewer.built_text
    assert "source: run.run_id" in viewer.built_text
    assert {"open_results", "back_run"} <= viewer.run_page_keys


def test_ui_5_step_1_never_shows_a_step_as_done(viewer) -> None:
    # Even with a succeeded run in the folder, step 1 lists no steps and ticks nothing.
    for text in (viewer.empty_text, viewer.step_1_text):
        assert "Stage 1 steps" not in text
        assert '<li class="cid-done"' not in text
        assert '<li class="cid-current" aria-current="step"><span class="cid-dot">1' in text
        assert "source: raw_rows" not in text


def test_ui_5_results_report_shows_its_cards_and_no_invented_check(viewer) -> None:
    for title in (
        "Results report",
        "Key figures",
        "Cleaning ledger",
        "Complete months and splits",
        "Later stages",
    ):
        assert title in viewer.text, title
    # The rule legend is the wording of stage1/clean.py, one line per ledger rule.
    for rule in ("R1_unattributed", "R2_status", "R3_duplicate", "R4_non_positive"):
        assert f"<dt>{rule}</dt>" in viewer.text
    # The mock-up's data-quality gate and PDF export have no rule behind them (UI-5, UI-6).
    assert "Data-quality gate" not in viewer.text
    assert "PDF" not in viewer.text


def test_ui_5_results_sidebar_links_the_cards_and_shows_the_run_id(viewer) -> None:
    side = viewer.at.sidebar
    assert {"nav_build", "nav_run"} <= {b.key for b in side.button}
    side_text = "\n".join(str(m.value) for m in side.markdown)
    side_text += "\n".join(str(c.value) for c in side.caption)
    for anchor in ("figures", "ledger", "months", "run", "later"):
        assert f'href="#cid-{anchor}"' in side_text
        assert f'id="cid-{anchor}"' in viewer.text
    # The mock-up's quality gate is the CDNOW gate; "Gate passed" and a clock time are not
    # report fields (UI-5, UI-6).
    assert "CDNOW gate" in side_text
    assert "Quality gate" not in side_text
    assert "Gate passed" not in side_text
    assert str(viewer.report["run"]["run_id"]) in side_text
    assert "source: run.run_id" in side_text


def test_ui_5_the_sidebar_pipeline_run_never_builds(viewer) -> None:
    before = hashing.sha256_file(viewer.main)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT)
    at.session_state["step"] = 2
    at.run()
    at.sidebar.button(key="nav_run").click().run()
    assert not at.exception
    text = _page_text(at)
    assert "Step 2 of 3 · Run pipeline" in text
    assert "source: raw_rows" in text
    assert hashing.sha256_file(viewer.main) == before


def test_ui_6_step_2_shows_model_placeholders(viewer) -> None:
    assert "Step 3 of 3 · Results report" in viewer.text
    assert "No valid gate pass in this data folder: no CDNOW main file. No results." in viewer.text
    assert "Not built yet. No results." in viewer.text


@pytest.mark.parametrize("which", ["empty_text", "text"])
def test_ui_8_banner_on_both_steps(viewer, which) -> None:
    text = getattr(viewer, which)
    assert "Demo only." in text
    assert "not the Stage 4 dashboard (S4.6), not Figure 3.8 and not the real upload" in text
    assert "Synthetic data only" in text
    lead = "**Demo only.** "
    assert any(w.value == lead + app.BANNER for w in viewer.at.warning)


def test_ui_5_every_figure_equals_its_report_field(viewer) -> None:
    shown = {m.label: m.value for m in viewer.at.metric}
    for _block, label, field in figures.FIGURES:
        expected = figures.shown(figures.value_at(viewer.report, field))
        assert expected != figures.MISSING, field
        assert shown[label] == expected, field
        assert f"source: {field}" in viewer.text


def test_ui_5_ledger_and_splits_equal_the_report(viewer) -> None:
    def shown(rows: list[dict[str, str]]) -> list[dict[str, str]]:
        return [{app.heading(k): v for k, v in row.items()} for row in rows]

    ledger = shown(figures.rows(viewer.report["cleaning_ledger"], figures.LEDGER_COLUMNS))
    tables = [t.value for t in viewer.at.table]
    assert any(t.to_dict("records") == ledger for t in tables)
    splits = shown(figures.rows(viewer.report["splits"], figures.SPLIT_COLUMNS))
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


def test_ui_9_page_refuses_without_local_server_options() -> None:
    saved = _set_options((("server.address", "192.0.2.1"), ("browser.gatherUsageStats", False)))
    try:
        at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    finally:
        _set_options(saved)
    assert "listens on 127.0.0.1 only" in _page_text(at)
    assert not at.metric


def test_ui_5_a_refused_build_shows_its_reason_under_the_failed_step(tmp_path) -> None:
    data = tmp_path / "demo-data"
    data.mkdir()

    def refuse(_seed: int, **_kwargs: object) -> None:
        raise source.DemoRefused("made-up refusal for the test")

    saved = _set_options(LOCAL_OPTIONS)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(data))
            patch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
            patch.delenv("CLV_CUSTODIAN", raising=False)
            patch.setattr(source, "build_and_run", refuse)
            at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
            at.button(key="build").click().run()
    finally:
        _set_options(saved)
    assert not at.exception
    text = _page_text(at)
    # The refusal came before the builder wrote anything, so the ingestion itself failed.
    assert "Ingest file · failed" in text
    assert '<div class="cid-row-dot cid-live-failed"><span class="cid-dot">!</span>' in text
    assert '<span class="cid-state cid-state-fail">Failed</span>' in text
    assert "Error: The build did not run" in text
    assert "made-up refusal for the test" in text
    # The title and the refusal are one block, the same size, right under the step name.
    assert '<div class="cid-step-err-text">made-up refusal for the test</div>' in text
    # The reason is text under the failed step, the title in red; no card, no hint.
    title = '<div class="cid-step-err-title">Error: The build did not run</div>'
    assert title in text
    # In the failed step's text column, so after its dot (the badge column comes after it).
    assert text.index('<div class="cid-row-dot cid-live-failed">') < text.index(title)
    assert "cid-err-hint" not in text and "Press the build button again" not in text
    keys = {b.key for b in at.button}
    assert "open_results" not in keys
    assert "back_run" in keys


def test_ui_5_an_unexpected_error_shows_its_type_and_not_its_message(tmp_path) -> None:
    data = tmp_path / "demo-data"
    data.mkdir()

    def crash(_seed: int, **_kwargs: object) -> None:
        raise KeyError("made-up-value-for-the-test")

    saved = _set_options(LOCAL_OPTIONS)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(data))
            patch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
            patch.delenv("CLV_CUSTODIAN", raising=False)
            patch.setattr(source, "build_and_run", crash)
            at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
            at.button(key="build").click().run()
    finally:
        _set_options(saved)
    assert not at.exception
    text = _page_text(at)
    assert (
        "The step stopped with KeyError. Only the type of the error is shown, not its message."
        in text
    )
    assert "made-up-value-for-the-test" not in text
    assert "See the terminal" not in text


def _fake_synthetic_main(data_dirs, newest_status: str) -> None:
    """A synthetic main file whose newest Stage 1 run recorded a report that is still on disk.

    An older run succeeded. The newest run has `newest_status`, and its report file is the one
    its `report_json` artifact recorded, hash and run ID included, so only the run's status can
    keep the report off the page.
    """
    folder = data_dirs.data / "public" / "synthetic"
    (folder / "reports").mkdir(parents=True)
    report = folder / "reports" / "stage1_run.json"
    report.write_text(json.dumps({"run": {"run_id": "new"}}), encoding="utf-8")
    with closing(sqlite3.connect(folder / "synthetic.sqlite")) as conn:
        conn.executescript(
            "CREATE TABLE run (run_id TEXT, stage INTEGER, step TEXT, status TEXT);"
            "CREATE TABLE artifact (run_id TEXT, kind TEXT, rel_path TEXT, sha256 TEXT);"
            "INSERT INTO run VALUES ('old', 1, 'run', 'succeeded');"
        )
        conn.execute("INSERT INTO run VALUES ('new', 1, 'run', ?)", (newest_status,))
        conn.execute(
            "INSERT INTO artifact VALUES ('new', 'report_json', 'reports/stage1_run.json', ?)",
            (hashing.sha256_file(report),),
        )
        conn.commit()


def test_ui_5_a_succeeded_newest_run_shows_its_report(data_dirs) -> None:
    _fake_synthetic_main(data_dirs, "succeeded")
    assert source.newest_report() == {"run": {"run_id": "new"}}


@pytest.mark.parametrize("status", ["failed", "running"])
def test_ui_5_a_newest_run_that_did_not_succeed_hides_its_report(data_dirs, status) -> None:
    # The report file matches its recorded hash and run, and an older run succeeded:
    # the status alone refuses, with no fallback to the older run (SD-113).
    _fake_synthetic_main(data_dirs, status)
    with pytest.raises(source.DemoRefused) as caught:
        source.newest_report()
    assert caught.value.message == (
        f"The newest Stage 1 run of synthetic is {status}. Its report is not shown."
    )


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
