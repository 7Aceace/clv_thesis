"""UI-15: the published file of a public dataset uploaded in the viewer on any laptop.

The refusals use made-up bytes in temporary demo folders. The pages are read through
`streamlit.testing.v1.AppTest`. The one full upload sends the downloaded Online Retail II
workbook (marker `public_data`, about 45 MB) to a temporary demo folder, and skips with a message
when the file is not downloaded (CONTRIBUTING Section 5). No test opens the real data folder
for writing.

Basis: UI-15; UI-7; UI-8; UI-11; SD-117; SD-106.
"""

from __future__ import annotations

import hashlib
import os
import re
import time
from contextlib import closing
from pathlib import Path

import pytest
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.core import config, db, paths, registry
from clvpipe.demo import local, public, source

APP = str(Path(source.__file__).with_name("app.py"))
FAKE = registry.GitState(commit="c" * 40, dirty=False)
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
TIMEOUT = 300
HEX64 = re.compile(r"[0-9a-f]{64}")
ORII_SOURCE = "public/online_retail_ii/raw/online_retail_II.xlsx"
_DATA_DIR = Path(os.environ.get("CLV_DATA_DIR", str(Path.home() / "thesis-data")))
ORII_REAL = _DATA_DIR / ORII_SOURCE


@pytest.fixture
def demo(tmp_path, monkeypatch) -> Path:
    data = tmp_path / "demo-data"
    data.mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(data))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
    monkeypatch.delenv("CLV_CUSTODIAN", raising=False)
    monkeypatch.setattr(registry, "git_state", lambda: FAKE)
    return data


def _app(step: int, custodian: bool, **state) -> AppTest:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        with pytest.MonkeyPatch.context() as patch:
            if custodian:
                patch.setenv("CLV_CUSTODIAN", "1")
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["step"] = step
            for key, value in state.items():
                at.session_state[key] = value
            return at.run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)


@pytest.mark.parametrize("dataset_id", ["ato", "joenel", "synthetic", "cdnow", "orii_bench"])
def test_ui_15_other_datasets_refused_before_their_config_is_read(dataset_id, monkeypatch) -> None:
    def never(*_args, **_kwargs):
        raise AssertionError("config read")

    monkeypatch.setattr(config, "load_dataset_config", never)
    with pytest.raises(source.DemoRefused, match="Public uploads are for"):
        public.dataset_config(dataset_id)


@pytest.mark.parametrize("dataset_id", public.PUBLIC_DATASETS)
def test_ui_15_each_public_config_pins_one_file_under_its_public_folder(dataset_id) -> None:
    cfg = public.dataset_config(dataset_id)
    spec = public.pinned_file(cfg)
    assert cfg.role in public.PUBLIC_ROLES
    assert spec.path.startswith(f"public/{dataset_id}/raw/")
    assert spec.sha256 is not None and len(spec.sha256) == 64


def test_ui_15_every_public_dataset_is_offered_now_that_sd_86_is_in() -> None:
    assert public.WAITING == {}
    assert public.offered() == ("online_retail_ii", "pakistan")


@pytest.mark.parametrize(
    ("files", "message"),
    [
        ([], "Upload exactly one file"),
        ([("a.xlsx", b"x"), ("b.xlsx", b"y")], "Upload exactly one file"),
        ([("orders.xlsx", b"x")], "The file must be online_retail_II.xlsx"),
        ([("online_retail_II.xlsx", b"not the published bytes")], "not the published"),
    ],
)
def test_ui_15_a_wrong_upload_is_refused_before_anything_is_written(demo, files, message) -> None:
    with pytest.raises(source.DemoRefused, match=message):
        public.ingest_public("online_retail_ii", files)
    assert not (demo / "public").exists()


def test_ui_15_a_refusal_names_both_hash_prefixes_and_no_path(demo) -> None:
    data = b"made-up bytes"
    with pytest.raises(source.DemoRefused) as caught:
        public.ingest_public("online_retail_ii", [("C:/Users/x/online_retail_II.xlsx", data)])
    pinned = public.pinned_file(public.dataset_config("online_retail_ii")).sha256
    message = caught.value.message
    assert hashlib.sha256(data).hexdigest()[:12] in message and pinned[:12] in message
    assert "Users" not in message and not HEX64.search(message)


def test_ui_15_a_public_dataset_needs_no_custodian_start(demo) -> None:
    at = _app(4, custodian=False)
    assert not at.exception
    assert list(at.selectbox(key="upload_dataset").options) == ["online_retail_ii", "pakistan"]
    assert any("Public upload for the 50 percent defense (UI-15)" in w.value for w in at.warning)
    assert not any("not offered yet" in str(c.value) for c in at.caption)


def test_ui_15_a_custodian_start_offers_the_seller_datasets_first(demo) -> None:
    at = _app(4, custodian=True)
    assert not at.exception
    assert list(at.selectbox(key="upload_dataset").options) == [
        "ato",
        "joenel",
        "online_retail_ii",
        "pakistan",
    ]
    # The page opens on ato, so it carries the seller banner (UI-11).
    assert any("Seller upload for the 50 percent defense" in w.value for w in at.warning)


def test_ui_15_a_refused_public_upload_shows_its_reason_without_the_guard_note(demo) -> None:
    pending = {"kind": "upload", "dataset": "online_retail_ii", "files": [("x.xlsx", b"x")]}
    at = _app(5, custodian=False, pending=pending, mode="upload", upload_public=True)
    assert not at.exception
    text = "\n".join(str(m.value) for m in at.markdown)
    assert '<div class="cid-step-err-title">Error: The upload did not run</div>' in text
    assert "The file must be online_retail_II.xlsx" in text
    assert "Check the file against its pinned hash, write the upload" in text
    assert not any("custodian guard" in i.value for i in at.info)
    assert not (demo / "public").exists()


@pytest.mark.public_data
@pytest.mark.slow
def test_ui_15_the_published_workbook_runs_and_shows_hashed_customers(demo) -> None:
    if not ORII_REAL.is_file():
        pytest.skip(
            f"Online Retail II is not downloaded: {ORII_SOURCE} under the data folder"
            " (CLV_DATA_DIR, default ~/thesis-data)"
        )
    data = ORII_REAL.read_bytes()
    started = time.monotonic()
    outcome = public.ingest_public("online_retail_ii", [("online_retail_II.xlsx", data)])
    seconds = time.monotonic() - started
    assert outcome.status == "succeeded"
    assert (demo / ORII_SOURCE).read_bytes() == data
    view = public.public_view("online_retail_ii")
    assert view["role"] == "benchmark" and view["customers"]
    assert all(len(c["customer"]) == local.PREFIX_LENGTH for c in view["customers"])
    assert not HEX64.search(repr(view["customers"]))
    main = paths.main_path(public.dataset_config("online_retail_ii"))
    with closing(db.connect(main, readonly=True)) as conn:
        calib = conn.execute("SELECT count(*) FROM customer_calib").fetchone()[0]
    assert calib == len(view["customers"])
    print(f"Online Retail II upload and Stage 1 run: {seconds:.0f} s")
    # UI-16: the before-and-after rows of the same run, read up to the chosen rows only.
    outcomes = set()
    for pick in range(6):
        started = time.monotonic()
        sample = public.sample_rows("online_retail_ii", pick)
        print(f"Online Retail II sample {pick}: {time.monotonic() - started:.1f} s")
        assert sample is not None and len(sample.raw) == source.SAMPLE_SIZE
        assert sample.sheet in ("Year 2009-2010", "Year 2010-2011")
        shown = {(row["Invoice"], row["StockCode"]) for row in sample.raw}
        for line in sample.clean:
            assert (line["order_id"], line["sku_id"]) in shown
            assert len(line["customer_key"]) == source.HASH_PREFIX
        outcomes |= {row[source.AFTER_COLUMN] for row in sample.raw}
    assert source.IN_MAIN in outcomes
