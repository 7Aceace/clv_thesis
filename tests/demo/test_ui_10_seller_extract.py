"""UI-10 and SD-117: the hashed seller extract and the Seller results page.

One module fixture builds the synthetic export and runs Stage 1 in a temporary data folder, as
a real data folder would hold a seller dataset; the extract is then written to a
separate demo data folder. A local dataset is played by the synthetic config with role local.

Basis: UI-10; SD-117; SD-14; T1.26; 3.3.3.
"""

from __future__ import annotations

import json
import sqlite3
import stat
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.core import config, db, paths, registry
from clvpipe.core.errors import CustodianRefused
from clvpipe.demo import __main__ as demo_main
from clvpipe.demo import app, local, source

APP = str(Path(source.__file__).with_name("app.py"))
FAKE = registry.GitState(commit="c" * 40, dirty=False)
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
TIMEOUT = 300
CUSTOMER_COLUMN = "Customer (hash prefix)"


def _customer_tables(at: AppTest) -> list:
    """The customer tables on the page; the Stage 1 panel draws its own `st.table`s too."""
    return [t.value for t in at.table if CUSTOMER_COLUMN in t.value.columns]


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Iterator[SimpleNamespace]:
    base = tmp_path_factory.mktemp("ui_10")
    data = base / "data"
    demo = base / "demo"
    data.mkdir()
    demo.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(data))
        patch.setenv("CLV_SECRETS_DIR", str(base / "secrets"))
        patch.delenv("CLV_CUSTODIAN", raising=False)
        patch.setattr(registry, "git_state", lambda: FAKE)
        source.build_and_run(source.DEFAULT_BUILD_SEED)
        written = local.write_extract("synthetic", demo)
        main = data / "public" / "synthetic" / "synthetic.sqlite"
        with closing(sqlite3.connect(f"{main.as_uri()}?mode=ro", uri=True)) as conn:
            rows = conn.execute(
                "SELECT split_id, customer_key, x, t_x, t_cal, m_x_amt FROM customer_calib"
                " ORDER BY split_id, customer_key"
            ).fetchall()
        report = json.loads(
            (data / "public" / "synthetic" / "reports" / "stage1_run.json").read_text("utf-8")
        )
        yield SimpleNamespace(base=base, data=data, demo=demo, path=written, rows=rows,
                              report=report)  # fmt: skip


def test_ui_10_extract_holds_the_report_and_one_prefixed_row_per_customer(built) -> None:
    assert built.path == built.demo / "extracts" / "synthetic.json"
    assert stat.S_IMODE(built.path.stat().st_mode) == 0o600
    extract = json.loads(built.path.read_text(encoding="utf-8"))
    assert set(extract) == local.TOP_KEYS
    assert extract["report"] == built.report
    assert extract["run_id"] == built.report["run"]["run_id"]
    assert len(extract["customers"]) == len(built.rows) > 0
    for row, (split_id, key, x, t_x, t_cal, m_x_amt) in zip(
        extract["customers"], built.rows, strict=True
    ):
        assert row == {"customer": key[:12], "split_id": split_id, "x": x, "t_x": t_x,
                       "t_cal": t_cal, "m_x_amt": m_x_amt}  # fmt: skip


def test_ui_10_extract_holds_no_full_customer_key(built) -> None:
    text = built.path.read_text(encoding="utf-8")
    assert not any(key in text for _split, key, *_ in built.rows)


def test_ui_10_local_dataset_meets_the_guard_before_any_file(built, monkeypatch) -> None:
    cfg = config.load_dataset_config("synthetic").model_copy(update={"role": "local"})
    monkeypatch.setattr(config, "load_dataset_config", lambda *a, **k: cfg)

    def no_open(*args, **kwargs):
        raise AssertionError("a file was opened before the guard")

    monkeypatch.setattr(db, "connect", no_open)
    monkeypatch.setenv("CLV_DATA_DIR", str(built.data))
    monkeypatch.delenv("CLV_CUSTODIAN", raising=False)
    with pytest.raises(CustodianRefused, match="CLV_CUSTODIAN is not set to 1"):
        local.write_extract("ato", built.demo)
    assert demo_main.extract(["--dataset", "ato", "--to", str(built.demo)]) == 3


def test_ui_10_gate_and_public_datasets_are_not_extracted(built, monkeypatch) -> None:
    monkeypatch.setenv("CLV_DATA_DIR", str(built.data))
    with pytest.raises(source.DemoRefused, match="not role gate"):
        local.write_extract("cdnow", built.demo)
    assert demo_main.extract(["--dataset", "cdnow", "--to", str(built.demo)]) == 2


@pytest.mark.parametrize("where", ["data", "local", "secrets", "repository", "missing", "holds"])
def test_ui_10_extract_goes_to_the_demo_folder_only(built, monkeypatch, where) -> None:
    monkeypatch.setenv("CLV_DATA_DIR", str(built.data))
    secrets = built.base / "secrets"
    target = {
        "data": built.data,
        "local": built.data / "local" / "ato",
        "secrets": secrets,
        "repository": paths.repo_root() / "src",
        "missing": built.base / "nowhere",
        "holds": built.base / "holds",
    }[where]
    if where in {"local", "secrets"}:
        target.mkdir(parents=True, exist_ok=True)
    if where == "holds":  # content and no demo marker, as the real data folder has
        (target / "local").mkdir(parents=True, exist_ok=True)
    with pytest.raises(source.DemoRefused):
        local.write_extract("synthetic", target)


@pytest.mark.parametrize("status", ["failed", "running"])
def test_ui_10_newest_run_refuses_when_the_newest_run_did_not_succeed(status) -> None:
    # An older run succeeded; the newest one decides, with no fallback (SD-113).
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.executescript(
            "CREATE TABLE run (run_id TEXT, stage INTEGER, step TEXT, status TEXT);"
            "INSERT INTO run VALUES ('old', 1, 'run', 'succeeded');"
        )
        conn.execute("INSERT INTO run VALUES ('new', 1, 'run', ?)", (status,))
        with pytest.raises(source.DemoRefused) as caught:
            local.newest_run(conn)
        assert caught.value.message == f"The newest Stage 1 run is {status}. Nothing is extracted."
        conn.execute("INSERT INTO run VALUES ('newer', 1, 'run', 'succeeded')")
        assert local.newest_run(conn) == "newer"


def test_ui_10_an_extract_that_would_hold_a_full_key_is_not_written(built, monkeypatch) -> None:
    # Every other check passes; only the full-key check stands between this key and the file.
    real = local.calib_customers

    def leaking(conn):
        customers, keys = real(conn)
        customers[0] = {**customers[0], "customer": built.rows[0][1]}
        return customers, keys

    monkeypatch.setattr(local, "calib_customers", leaking)
    monkeypatch.setenv("CLV_DATA_DIR", str(built.data))
    target = built.base / "full_key_demo"
    target.mkdir()
    with pytest.raises(source.DemoRefused) as caught:
        local.write_extract("synthetic", target)
    assert caught.value.message == "The extract would hold a full customer key. Nothing is written."
    assert not (target / local.EXTRACT_DIR).exists()


def _extract(built) -> dict[str, object]:
    return json.loads(built.path.read_text(encoding="utf-8"))


def _broken(extract: dict[str, object], how: str) -> dict[str, object]:
    first = extract["customers"][0]
    if how == "extra column":
        first["username"] = "made up"
    elif how == "full key":
        first["customer"] = "a" * 64
    elif how == "short key":
        first["customer"] = "abc"
    elif how == "sealed split":
        first["split_id"] = "adversarial"
    elif how == "extra field":
        extract["orders"] = []
    elif how == "format":
        extract["format"] = 2
    elif how == "other dataset":
        extract["dataset_id"] = "joenel"
    return extract


@pytest.mark.parametrize(
    "how",
    ["extra column", "full key", "short key", "sealed split", "extra field", "format",
     "other dataset"],
)  # fmt: skip
def test_ui_10_viewer_refuses_an_extract_of_another_shape(built, monkeypatch, how) -> None:
    demo = built.base / f"broken_{how.replace(' ', '_')}"
    (demo / "extracts").mkdir(parents=True)
    (demo / "extracts" / "synthetic.json").write_text(
        json.dumps(_broken(_extract(built), how)), encoding="utf-8"
    )
    monkeypatch.setenv("CLV_DATA_DIR", str(demo))
    assert local.extract_names() == ["synthetic"]
    with pytest.raises(source.DemoRefused):
        local.read_extract("synthetic")


def _page(built, demo: Path, *, page: int | None = None) -> AppTest:
    """The Seller results page of `demo`; with `page`, after stepping the customer table there.

    Both runs happen inside the patched data folder: a rerun outside it reads another folder.
    """
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(demo))
            patch.setenv("CLV_SECRETS_DIR", str(built.base / "demo-secrets"))
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["step"] = 3
            at.run()
            if page is not None:
                split = _split(at)
                for _ in range(page - 1):
                    at.button(key=f"cust_next_{split}").click().run()
            return at
    finally:
        for name, value in saved:
            st_config.set_option(name, value)


def _split(at: AppTest) -> str:
    """The split shown: the choice when there is one, else the one split of the count tile."""
    for box in at.selectbox:
        if box.key == "seller_split":
            return str(box.value)
    label = next(m.label for m in at.metric if m.label.endswith(" customers"))
    return label.removesuffix(" customers").lower()


def test_ui_10_seller_page_shows_the_extract_with_prefixes_only(built) -> None:
    at = _page(built, built.demo)
    assert not at.exception
    assert any(w.value == "**Demo only.** " + app.SELLER_BANNER for w in at.warning)
    frames = _customer_tables(at)
    assert len(frames) == 1
    assert not at.dataframe  # a static table only, which offers no download (UI-24; SD-127)
    shown = frames[0]
    split = _split(at)
    expected = sorted(key[:12] for s, key, *_ in built.rows if s == split)
    assert list(shown[CUSTOMER_COLUMN]) == expected[: app.CUSTOMER_PAGE_ROWS]
    text = shown.to_string() + "\n".join(str(m.value) for m in at.metric)
    text += "\n".join(str(c.value) for c in at.caption)
    assert not any(key in text for _split, key, *_ in built.rows)


def test_ui_10_seller_page_without_an_extract_says_how_to_make_one(built) -> None:
    empty = built.base / "empty-demo"
    empty.mkdir()
    at = _page(built, empty)
    assert any("No seller extract in this data folder" in i.value for i in at.info)
    assert not _customer_tables(at)


def test_ui_10_seller_page_opens_from_step_1_without_a_synthetic_run(built) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(built.demo))
            patch.setenv("CLV_SECRETS_DIR", str(built.base / "demo-secrets"))
            patch.delenv("CLV_CUSTODIAN", raising=False)  # a custodian start opens on upload
            at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
            assert "open" not in {b.key for b in at.button}
            at.button(key="seller_from_build").click().run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
    assert len(_customer_tables(at)) == 1


MANY = 120  # more than two pages


def _many_customers(built) -> Path:
    """A demo folder whose extract holds `MANY` made-up prefixes in one split."""
    extract = _extract(built)
    template = {**extract["customers"][0], "split_id": "reporting"}
    extract["customers"] = [{**template, "customer": f"{i:012x}"} for i in range(MANY)]
    demo = built.base / "many-demo"
    (demo / "extracts").mkdir(parents=True, exist_ok=True)
    (demo / "extracts" / "synthetic.json").write_text(json.dumps(extract), encoding="utf-8")
    return demo


def test_ui_10_customer_page_gives_ten_rows_at_most_in_order() -> None:
    frame = pd.DataFrame({"customer": [f"{i:012x}" for i in range(MANY)]})
    size = app.CUSTOMER_PAGE_ROWS
    assert size == 10  # ten rows a page since 15 December 2026 (asked by Ecie)
    last = frame["customer"][MANY - size :]
    assert list(app.customer_page(frame, 1)["customer"]) == list(frame["customer"][:size])
    third = frame["customer"][2 * size : 3 * size]
    assert list(app.customer_page(frame, 3)["customer"]) == list(third)
    assert list(app.customer_page(frame, 99)["customer"]) == list(last)
    assert list(app.customer_page(frame, 0)["customer"]) == list(frame["customer"][:size])
    assert len(app.customer_page(frame.iloc[:7], 1)) == 7


def test_ui_10_a_large_split_is_drawn_a_page_at_a_time(built) -> None:
    at = _page(built, _many_customers(built))
    assert not at.exception
    frames = _customer_tables(at)
    assert len(frames) == 1
    assert len(frames[0]) == app.CUSTOMER_PAGE_ROWS
    assert list(frames[0][CUSTOMER_COLUMN]) == [f"{i:012x}" for i in range(10)]
    assert any("Rows 1 to 10 of 120" in c.value for c in at.caption)
    assert any('data-tip="source: customer_calib of run' in m.value for m in at.markdown)
    assert at.button(key="cust_prev_reporting").disabled  # no page before the first
    at = _page(built, _many_customers(built), page=3)  # "Next" pressed twice
    assert not at.exception
    frames = _customer_tables(at)
    assert list(frames[0][CUSTOMER_COLUMN]) == [f"{i:012x}" for i in range(20, 30)]
    assert any("Rows 21 to 30 of 120" in c.value for c in at.caption)
    # One split only, so no choice of split (15 December 2026).
    assert not any(box.key == "seller_split" for box in at.selectbox)
    assert not at.dataframe  # still a static table, which offers no download (UI-24; SD-127)


def test_ui_10_a_small_split_has_no_page_number(built) -> None:
    at = _page(built, built.demo)
    split = _split(at)
    count = sum(1 for s, *_ in built.rows if s == split)
    keys = {b.key for b in at.button}
    assert (f"cust_next_{split}" in keys) == (count > app.CUSTOMER_PAGE_ROWS)
