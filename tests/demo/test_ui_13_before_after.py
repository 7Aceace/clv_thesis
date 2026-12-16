"""UI-13: the before-and-after sample under the steps of a succeeded synthetic run.

One module fixture builds the synthetic export and runs Stage 1 in an empty temporary data
folder. The tests read samples through `source.sample_rows` and through the page itself, and
compare them with the export and the main file.

Basis: UI-5; UI-7; UI-11; UI-13; SD-89; SD-113.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.core import config, db, hashing, registry
from clvpipe.demo import source
from clvpipe.stage1 import formats

APP = str(Path(source.__file__).with_name("app.py"))
HEX64 = re.compile(r"[0-9a-f]{64}")
FAKE = registry.GitState(commit="c" * 40, dirty=False)
TIMEOUT = 300
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
# Planted personal values of the builder (`PLANTED_PREFIXES`) that are long enough to search for.
PLANTED = ("SYN Receiver ", "SYN Address ")
PICKS = range(60)


def _main_lines(main: Path) -> dict[str, list[tuple[object, ...]]]:
    with closing(sqlite3.connect(main)) as conn:
        rows = conn.execute(
            f"SELECT {', '.join(source.SAMPLE_CLEAN)} FROM line_item ORDER BY order_id, line_no"  # noqa: S608
        ).fetchall()
    lines: dict[str, list[tuple[object, ...]]] = {}
    for row in rows:
        lines.setdefault(row[0], []).append(row)
    return lines


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Iterator[SimpleNamespace]:
    base = tmp_path_factory.mktemp("ui_13")
    data = base / "demo-data"
    data.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(data))
        patch.setenv("CLV_SECRETS_DIR", str(base / "demo-secrets"))
        patch.delenv("CLV_CUSTODIAN", raising=False)
        patch.setattr(registry, "git_state", lambda: FAKE)
        assert source.sample_rows(1) is None  # no run yet
        source.build_and_run()
        main = data / "public" / "synthetic" / "synthetic.sqlite"
        samples = {pick: source.sample_rows(pick) for pick in PICKS}
        yield SimpleNamespace(data=data, main=main, samples=samples, lines=_main_lines(main))


def test_ui_13_same_pick_same_rows_and_five_rows_in_a_row(built) -> None:
    again = source.sample_rows(3)
    assert again == built.samples[3]
    for sample in built.samples.values():
        assert len(sample.raw) == source.SAMPLE_SIZE
        assert sample.file.startswith("public/synthetic/raw/")
        assert sample.cutoff == "2023-12-31"
    assert len({(s.file, s.first_row) for s in built.samples.values()}) > 1


def test_ui_13_raw_rows_show_only_the_chosen_columns_and_no_planted_value(built) -> None:
    for sample in built.samples.values():
        for row in sample.raw:
            assert tuple(row) == (*source.SAMPLE_RAW, source.AFTER_COLUMN)
            text = " ".join(row.values())
            assert not any(planted in text for planted in PLANTED)


def test_ui_13_after_rows_are_the_main_file_lines_with_a_12_character_key(built) -> None:
    for sample in built.samples.values():
        orders = {row["Order ID"] for row in sample.raw}
        shown = sample.clean
        expected = [line for order in orders for line in built.lines.get(order, [])]
        assert len(shown) == len(expected)
        for line in shown:
            full = {row[2] for row in built.lines[line["order_id"]]}
            assert len(line["customer_key"]) == source.HASH_PREFIX
            assert any(key.startswith(line["customer_key"]) for key in full)
            assert not HEX64.search(" ".join(line.values()))


def test_ui_13_each_raw_row_says_where_its_order_went(built) -> None:
    seen: set[str] = set()
    for sample in built.samples.values():
        for row in sample.raw:
            after = row[source.AFTER_COLUMN]
            seen.add(after)
            in_main = row["Order ID"] in built.lines
            assert (after == source.IN_MAIN) == in_main
            if after == source.SEALED:
                assert row["Order Creation Date"][:10] > sample.cutoff
            if after == source.REMOVED:
                assert row["Order Creation Date"][:10] <= sample.cutoff
    # The 60 picks reach all three outcomes on the seed-7 export.
    assert seen == {source.IN_MAIN, source.REMOVED, source.SEALED}


def test_ui_13_raw_rows_match_the_export_file(built) -> None:
    sample = built.samples[5]
    cfg = source.dataset_config(source.DATASET_ID)
    column_map = config.load_column_map(str(cfg.column_map))
    table = formats.read_export(built.data / sample.file, 0, cfg, column_map)[0]
    start = sample.first_row - table.first_row
    index = [table.columns.index(name) for name in source.SAMPLE_RAW]
    for shown, row in zip(sample.raw, table.rows[start : start + source.SAMPLE_SIZE], strict=True):
        assert shown["Order ID"] == str(row[index[0]])
        assert shown["Username (Buyer)"] == source._shown_cell(row[index[1]])


def test_ui_13_the_sample_never_opens_the_sealed_file_and_changes_nothing(
    built, monkeypatch
) -> None:
    sealed = built.main.with_name("synthetic_holdout.sqlite")
    before = (hashing.sha256_file(built.main), hashing.sha256_file(sealed))
    opened: list[Path] = []
    real = db.connect

    def spy(path, *args, **kwargs):
        opened.append(Path(path))
        assert kwargs.get("readonly") is True
        return real(path, *args, **kwargs)

    monkeypatch.setattr(db, "connect", spy)
    source.sample_rows(11)
    assert opened and all(p.name != sealed.name for p in opened)
    assert (hashing.sha256_file(built.main), hashing.sha256_file(sealed)) == before


def test_ui_13_a_changed_export_refuses(built) -> None:
    path = built.data / built.samples[0].file
    original = path.read_bytes()
    try:
        path.write_bytes(original + b"\0")
        for pick in PICKS:
            if built.samples[pick].file == built.samples[0].file:
                with pytest.raises(source.DemoRefused, match="not the export the newest"):
                    source.sample_rows(pick)
                break
    finally:
        path.write_bytes(original)


def test_ui_13_the_run_page_shows_the_card_and_picks_other_rows(built) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = 5
        at.session_state["sample_pick"] = 3
        at.run()
        assert not at.exception
        markdown = "\n".join(str(e.value) for e in at.markdown)
        assert "Before and after Stage 1" in markdown
        tables = [e.value for e in at.table]
        raw = next(t for t in tables if "Order ID" in t.columns)
        assert list(raw["Order ID"]) == [r["Order ID"] for r in built.samples[3].raw]
        clean = next(t for t in tables if "customer_key (first 12 of 64)" in t.columns)
        assert all(len(k) == source.HASH_PREFIX for k in clean["customer_key (first 12 of 64)"])
        at.button(key="sample_again").click().run()
        assert not at.exception
        assert at.session_state["sample_pick"] != 3
        assert {"sample_again", "open_results"} <= {b.key for b in at.button}
    finally:
        for name, value in saved:
            st_config.set_option(name, value)


def test_ui_13_no_card_after_an_upload(built) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = 5
        at.session_state["mode"] = "upload"
        at.run()
        markdown = "\n".join(str(e.value) for e in at.markdown)
        assert "Before and after Stage 1" not in markdown
        assert "sample_again" not in {b.key for b in at.button}
    finally:
        for name, value in saved:
            st_config.set_option(name, value)
