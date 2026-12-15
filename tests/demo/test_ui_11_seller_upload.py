"""UI-11 and SD-118: a raw export of a local dataset uploaded in the viewer, hashed by Stage 1.

A seller export is played by the synthetic Shopee-like workbooks, uploaded as `ato` under the
file names Seller Centre gives (UI-12) and a test copy of the configs whose declared range is the
one those names cover. A passed guard is played by adding the
dataset to the confirmed set, as a custodian's terminal gives (see
`tests/stage1/test_s1_9b_runner_rules.py`). Tests that set CLV_CUSTODIAN either press nothing,
replace `ingest_upload` with a refusal, or confirm `ato` first, so the guard never asks; the one
upload through the page sends the synthetic workbooks under Seller Centre names to its own demo
folder. No test reads a real export.

Basis: UI-11; UI-12; SD-118; SD-117; UI-4; SD-14; D1.4; T1.26; 3.2.12 (keyed hash); 3.3.3.
"""

from __future__ import annotations

import shutil
import sqlite3
import stat
from collections.abc import Iterator
from contextlib import closing
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.core import guard, paths, registry
from clvpipe.core.errors import CustodianRefused
from clvpipe.demo import local, source

APP = str(Path(source.__file__).with_name("app.py"))
FAKE = registry.GitState(commit="c" * 40, dirty=False)
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
TIMEOUT = 300
EXPORTS = ("shopee_like_a.xlsx", "shopee_like_b.xlsx")
# The builder's two windows (15 Jun 2021 to 30 Jun 2023; 1 May 2023 to 9 Jan 2025), named as
# Seller Centre names an export (UI-12). The windows overlap, as R3 allows.
UPLOAD_NAMES = {
    "shopee_like_a.xlsx": "Order.completed.20210615_20230630.xlsx",
    "shopee_like_b.xlsx": "Order.completed.20230501_20250109.xlsx",
}
DECLARED = (date(2021, 6, 15), date(2025, 1, 9))
CUSTOMER_COLUMN = "Customer (hash prefix)"


def _config_copy(base: Path) -> Path:
    """Copy `config/` and give `ato` a declared range that covers the synthetic export."""
    copy = base / "config"
    shutil.copytree(paths.repo_root() / "config", copy)
    ato = copy / "datasets" / "ato.yaml"
    data = yaml.safe_load(ato.read_text(encoding="utf-8"))
    data["files"][0]["declared_start"] = DECLARED[0].isoformat()
    data["files"][0]["declared_end"] = DECLARED[1].isoformat()
    ato.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return copy


def _exports(base: Path) -> list[tuple[str, bytes]]:
    raw = base / "built"
    source._builder().build(source.DEFAULT_BUILD_SEED, raw)
    return [(UPLOAD_NAMES[name], (raw / name).read_bytes()) for name in EXPORTS]


@pytest.fixture(scope="module")
def uploaded(tmp_path_factory) -> Iterator[SimpleNamespace]:
    base = tmp_path_factory.mktemp("ui_11")
    demo = base / "demo"
    demo.mkdir()
    cfg_dir = _config_copy(base)
    files = _exports(base)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(demo))
        patch.setenv("CLV_SECRETS_DIR", str(base / "demo-secrets"))
        patch.delenv("CLV_CUSTODIAN", raising=False)
        patch.setattr(registry, "git_state", lambda: FAKE)
        guard._confirmed.add("ato")
        try:
            outcome = local.ingest_upload("ato", files, config_dir=cfg_dir)
            view = local.seller_view("ato", config_dir=cfg_dir)
        finally:
            guard._confirmed.discard("ato")
    main = demo / "local" / "ato" / "ato.sqlite"
    with closing(sqlite3.connect(f"{main.as_uri()}?mode=ro", uri=True)) as conn:
        rows = conn.execute(
            "SELECT split_id, customer_key FROM customer_calib ORDER BY split_id, customer_key"
        ).fetchall()
    yield SimpleNamespace(base=base, demo=demo, cfg_dir=cfg_dir, files=files, outcome=outcome,
                          view=view, rows=rows, main=main)  # fmt: skip


def test_ui_11_upload_is_written_owner_only_into_the_demo_raw_folder(uploaded) -> None:
    raw = uploaded.demo / "local" / "ato" / "raw"
    assert sorted(p.name for p in raw.iterdir()) == sorted(UPLOAD_NAMES.values())
    for name, data in uploaded.files:
        assert (raw / name).read_bytes() == data
        assert stat.S_IMODE((raw / name).stat().st_mode) == 0o600


def test_ui_11_stage1_hashes_every_buyer_with_the_demo_key(uploaded) -> None:
    assert uploaded.outcome.status == "succeeded"
    assert (uploaded.base / "demo-secrets" / "ato.key").is_file()
    assert uploaded.rows
    assert all(len(key) == 64 for _split, key in uploaded.rows)


def test_ui_11_view_shows_prefixes_and_report_only(uploaded) -> None:
    view = uploaded.view
    assert view["run_id"] == uploaded.outcome.run_id
    assert [c["customer"] for c in view["customers"]] == [k[:12] for _s, k in uploaded.rows]
    assert set(view["customers"][0]) == set(local.CUSTOMER_COLUMNS)
    text = repr(view)
    assert not any(key in text for _split, key in uploaded.rows)


def test_ui_11_guard_refuses_before_anything_is_written(tmp_path, monkeypatch) -> None:
    demo = tmp_path / "demo"
    demo.mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(demo))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
    monkeypatch.delenv("CLV_CUSTODIAN", raising=False)
    with pytest.raises(CustodianRefused, match="CLV_CUSTODIAN is not set to 1"):
        local.ingest_upload("ato", [("orders.xlsx", b"made up")])
    assert not (demo / "local").exists()
    assert not (tmp_path / "demo-secrets").exists()


@pytest.mark.parametrize("dataset_id", ["synthetic", "cdnow", "online_retail_ii", "x"])
def test_ui_11_only_local_datasets_are_uploaded(tmp_path, monkeypatch, dataset_id) -> None:
    demo = tmp_path / "demo"
    demo.mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(demo))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
    with pytest.raises(source.DemoRefused, match="local datasets ato, joenel only"):
        local.ingest_upload(dataset_id, [("orders.xlsx", b"made up")])


@pytest.mark.parametrize(
    "name", ["notes.txt", "orders", ".hidden.xlsx", "~$orders.xlsx", "../../escape.txt"]
)
def test_ui_11_only_export_files_are_accepted(uploaded, tmp_path, monkeypatch, name) -> None:
    demo = tmp_path / "demo"
    demo.mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(demo))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
    monkeypatch.setattr(guard, "_confirmed", {"ato"})
    with pytest.raises(source.DemoRefused, match="Seller Centre export"):
        local.ingest_upload("ato", [(name, b"made up")], config_dir=uploaded.cfg_dir)
    assert not (demo / "local").exists()


def test_ui_11_a_path_in_the_name_keeps_the_file_in_the_raw_folder() -> None:
    assert local._upload_name("../../orders.xlsx") == "orders.xlsx"
    assert local._upload_name("C:\\exports\\orders.csv") == "orders.csv"


def test_ui_11_real_data_folder_is_never_a_demo_folder(tmp_path, monkeypatch) -> None:
    real = tmp_path / "custodian-data"
    (real / "local" / "ato").mkdir(parents=True)
    monkeypatch.setenv("CLV_DATA_DIR", str(real))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
    with pytest.raises(source.DemoRefused, match="holds local/ and has no .clvpipe-demo marker"):
        local.ingest_upload("ato", [("orders.xlsx", b"made up")])


def test_ui_11_the_uploader_is_on_the_seller_upload_page_only() -> None:
    text = Path(APP).read_text(encoding="utf-8")
    assert text.count("st.file_uploader(") == 1
    upload_box = text.split("def _upload_box", 1)[1].split("\ndef ", 1)[0]
    assert "st.file_uploader(" in upload_box
    upload_page = text.split("def _step_upload", 1)[1].split("\ndef ", 1)[0]
    assert "_upload_box()" in upload_page


@pytest.mark.parametrize(("custodian", "expected"), [("1", "Upload a dataset"), (None, "Step 1")])
def test_ui_11_a_custodian_start_opens_on_the_upload_page(tmp_path, custodian, expected) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    demo = tmp_path / "demo-data"
    demo.mkdir()
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(demo))
            patch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
            if custodian is None:
                patch.delenv("CLV_CUSTODIAN", raising=False)
            else:
                patch.setenv("CLV_CUSTODIAN", custodian)
            at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
    assert not at.exception
    page = "\n".join(str(m.value) for m in at.markdown)
    assert expected in page
    upload_banner = "Seller upload for the 50 percent defense (SD-118)"
    assert any(upload_banner in w.value for w in at.warning) is (custodian == "1")
    # The top bar labels the app a demo viewer on every start (UI-1); "Demo only." leads the
    # synthetic banner only, since the upload page runs real seller data (UI-8, UI-11).
    assert "Demo viewer" in page
    assert '<nav class="cid-steps"' in page
    assert any(w.value.startswith("**Demo only.**") for w in at.warning) is (custodian is None)
    assert not (demo / "local").exists()  # opening the page writes nothing


@pytest.mark.parametrize("custodian", ["1", None])
def test_ui_11_step_1_shows_only_the_buttons_that_can_work(tmp_path, custodian) -> None:
    # The upload link on every start, since a public dataset needs no custodian (UI-15; the
    # seller datasets are offered there on a custodian start only, UI-11); Seller results only
    # with an extract in the folder, and this folder holds none (UI-10).
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    demo = tmp_path / "demo-data"
    demo.mkdir()
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(demo))
            patch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
            if custodian is None:
                patch.delenv("CLV_CUSTODIAN", raising=False)
            else:
                patch.setenv("CLV_CUSTODIAN", custodian)
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["step"] = 1
            at.run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
    assert not at.exception
    keys = {b.key for b in at.button}
    assert "upload_page" in keys
    assert "seller_from_build" not in keys
    assert not any("→" in b.label or "←" in b.label for b in at.button)


def test_ui_11_a_refused_upload_shows_its_reason_under_the_failed_step(tmp_path) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    demo = tmp_path / "demo-data"
    demo.mkdir()
    refusal = "The upload starts on 2022-12-01, after the declared start 2022-11-01."

    def refuse(_dataset_id: str, _files: object, **_kwargs: object) -> None:
        raise source.DemoRefused(refusal)

    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(demo))
            patch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
            patch.setenv("CLV_CUSTODIAN", "1")
            patch.setattr(local, "ingest_upload", refuse)
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            # What "Start" on the upload card hands to the Pipeline run page.
            at.session_state["pending"] = {"kind": "upload", "dataset": "ato", "files": []}
            at.session_state["mode"] = "upload"
            at.session_state["step"] = 5
            at.run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
    assert not at.exception
    page = "\n".join(str(m.value) for m in at.markdown)
    # Refused before anything was written, so the ingestion itself failed, as in the mock-up.
    assert "Ingest file · failed" in page
    assert "Error: The upload did not run" in page
    assert '<div class="cid-step-err-title">Error: The upload did not run</div>' in page
    assert "cid-err-hint" not in page and "show the recorded report instead" not in page
    # The refusal is shown word for word, HTML-escaped, under the title; no invented error code.
    assert f'<div class="cid-step-err-text">{refusal}</div>' in page
    assert "INGEST-" not in page
    keys = {b.key for b in at.button}
    assert "back_run" in keys
    assert "open_results" not in keys
    assert not any(w.value.startswith("**Demo only.**") for w in at.warning)
    assert not (demo / "local").exists()
    # "Back to step 1" is a live link again once the run has stopped.
    assert at.button(key="back_run").disabled is False


def test_ui_11_start_without_a_file_stays_on_the_upload_page(tmp_path) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    demo = tmp_path / "demo-data"
    demo.mkdir()
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(demo))
            patch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
            patch.setenv("CLV_CUSTODIAN", "1")
            at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
            at.button(key="upload_run").click().run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
    assert not at.exception
    assert at.session_state["step"] == 4
    assert "pending" not in at.session_state
    page = "\n".join(str(m.value) for m in at.markdown)
    assert "Choose at least one Seller Centre export file, then press Start." in page
    assert "Pipeline run" not in page
    assert not (demo / "local").exists()


def test_ui_11_start_runs_the_upload_on_the_pipeline_run_page(uploaded, tmp_path) -> None:
    # A real upload through the page, in its own demo folder: the steps end from the pipeline's
    # log, then "Open results report" shows the seller results with the hashed customers.
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    demo = tmp_path / "demo"
    demo.mkdir()
    real_ingest = local.ingest_upload
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(demo))
            patch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
            patch.setenv("CLV_CUSTODIAN", "1")
            patch.setattr(registry, "git_state", lambda: FAKE)
            patch.setattr(guard, "_confirmed", {"ato"})
            patch.setattr(
                local,
                "ingest_upload",
                lambda d, f, **kw: real_ingest(d, f, config_dir=uploaded.cfg_dir, **kw),
            )
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["pending"] = {
                "kind": "upload",
                "dataset": "ato",
                "files": uploaded.files,
            }
            at.session_state["mode"] = "upload"
            at.session_state["step"] = 5
            at.run()
            run_text = "\n".join(str(m.value) for m in at.markdown)
            run_text += "\n".join(str(c.value) for c in at.caption)
            at.button(key="open_results").click().run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
    assert not at.exception
    assert "**Check the guard and the file names, write the upload** · the export files" in run_text
    assert "source: raw_rows" in run_text
    tables = [t.value for t in at.table if CUSTOMER_COLUMN in t.value.columns]
    assert len(tables) == 1
    side = "\n".join(str(m.value) for m in at.sidebar.markdown)
    assert 'href="#cid-customers"' in side
    assert 'href="#cid-later"' not in side


def test_ui_11_results_after_an_upload_show_the_hashed_customers(uploaded) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(uploaded.demo))
            patch.setenv("CLV_SECRETS_DIR", str(uploaded.base / "demo-secrets"))
            patch.setattr(guard, "_confirmed", {"ato"})
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["step"] = 2
            at.session_state["mode"] = "upload"
            at.session_state["uploaded"] = "ato"
            at.run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
    assert not at.exception
    assert any("Seller upload for the 50 percent defense (SD-118)" in w.value for w in at.warning)
    assert "No valid gate pass" not in "\n".join(str(i.value) for i in at.info)
    tables = [t.value for t in at.table if CUSTOMER_COLUMN in t.value.columns]
    assert len(tables) == 1
    assert not at.dataframe  # a static table only, so nobody can re-sort it by spend
    shown = list(tables[0][CUSTOMER_COLUMN])
    assert shown == sorted(shown)
    text = tables[0].to_string()
    assert not any(key in text for _split, key in uploaded.rows)


def _cfg(start: date | None, end: date | None) -> SimpleNamespace:
    spec = SimpleNamespace(declared_start=start, declared_end=end)
    return SimpleNamespace(dataset_id="ato", files=[spec])


MONTHS = [
    "Order.completed.20221101_20221130.xlsx",
    "Order.completed.20221201_20221231.xlsx",
    "Order.completed.20230101_20230131.xlsx",
    "Order.completed.20230201_20230220.xlsx",
]
RANGE = (date(2022, 11, 1), date(2023, 2, 20))


@pytest.mark.parametrize(
    "names",
    [MONTHS, list(reversed(MONTHS)), [*MONTHS, "Order.completed.20221115_20221215.xlsx"]],
)
def test_ui_12_monthly_exports_that_cover_the_declared_range_pass(names) -> None:
    local.check_upload_coverage(_cfg(*RANGE), names)


@pytest.mark.parametrize(
    ("names", "message"),
    [
        ([MONTHS[0], *MONTHS[2:]], "No uploaded file covers 2022-12-01 to 2022-12-31"),
        (MONTHS[1:], "starts on 2022-12-01, not on the declared start 2022-11-01"),
        (MONTHS[:3], "ends on 2023-01-31, not on the declared end 2023-02-20"),
        ([*MONTHS, "Order.completed.20230221_20230228.xlsx"], "outside the declared range"),
        ([*MONTHS, "Order.completed.20230101_20230115.xlsx"], "start on the same day"),
        ([*MONTHS[:3], "Order.completed.20230201_20230220 (1).xlsx"], "must read Order.completed"),
        ([*MONTHS[:3], "orders_feb.xlsx"], "must read Order.completed"),
        (["Order.completed.20221131_20221130.xlsx"], "date that does not exist"),
        (["Order.completed.20221130_20221101.xlsx"], "ends on 2022-11-01 before it starts"),
    ],
)
def test_ui_12_an_upload_with_a_gap_or_a_foreign_name_is_refused(names, message) -> None:
    with pytest.raises(source.DemoRefused, match=message) as refused:
        local.check_upload_coverage(_cfg(*RANGE), names)
    assert "Order.completed.2022" not in str(refused.value)  # dates only, never a file name


def test_ui_12_a_dataset_without_a_declared_range_is_refused() -> None:
    with pytest.raises(source.DemoRefused, match="declares no export range yet"):
        local.check_upload_coverage(_cfg(None, None), MONTHS)


def test_ui_12_a_gap_refuses_before_anything_is_written(uploaded, tmp_path, monkeypatch) -> None:
    demo = tmp_path / "demo"
    demo.mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(demo))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
    monkeypatch.setattr(guard, "_confirmed", {"ato"})
    first_window_only = uploaded.files[:1]
    with pytest.raises(source.DemoRefused, match="not on the declared end 2025-01-09"):
        local.ingest_upload("ato", first_window_only, config_dir=uploaded.cfg_dir)
    assert not (demo / "local").exists()
    assert not (tmp_path / "demo-secrets").exists()
