"""UI-11 and SD-118: a raw export of a local dataset uploaded in the viewer, hashed by Stage 1.

A seller export is played by the synthetic Shopee-like workbooks, uploaded as `ato` under a test
copy of the configs whose declared range covers them. A passed guard is played by adding the
dataset to the confirmed set, as the custodian's terminal gives (see
`tests/stage1/test_s1_9b_runner_rules.py`); no test sets CLV_CUSTODIAN or reads a real export.

Basis: UI-11; SD-118; UI-4; SD-14; SD-89; T1.26; 3.2.12 (keyed hash); 3.3.3.
"""

from __future__ import annotations

import shutil
import sqlite3
import stat
from collections.abc import Iterator
from contextlib import closing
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


def _config_copy(base: Path) -> Path:
    """Copy `config/` and give `ato` a declared range that covers the synthetic export."""
    copy = base / "config"
    shutil.copytree(paths.repo_root() / "config", copy)
    ato = copy / "datasets" / "ato.yaml"
    data = yaml.safe_load(ato.read_text(encoding="utf-8"))
    data["files"][0]["declared_start"] = "2021-06-01"
    data["files"][0]["declared_end"] = "2025-01-31"
    ato.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return copy


def _exports(base: Path) -> list[tuple[str, bytes]]:
    raw = base / "built"
    source._builder().build(source.DEFAULT_BUILD_SEED, raw)
    return [(name, (raw / name).read_bytes()) for name in EXPORTS]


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
    assert sorted(p.name for p in raw.iterdir()) == sorted(EXPORTS)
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
    upload_page = text.split("def _step_upload", 1)[1].split("\ndef ", 1)[0]
    assert "st.file_uploader(" in upload_page


def test_ui_11_upload_page_shows_the_view_after_a_run(uploaded) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(uploaded.demo))
            patch.setenv("CLV_SECRETS_DIR", str(uploaded.base / "demo-secrets"))
            patch.setattr(guard, "_confirmed", {"ato"})
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["step"] = 4
            at.session_state["uploaded"] = "ato"
            at.run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
    assert not at.exception
    assert any("Seller upload for the 50 percent defense (SD-118)" in w.value for w in at.warning)
    assert len(at.dataframe) == 1
    text = at.dataframe[0].value.to_string()
    assert not any(key in text for _split, key in uploaded.rows)
