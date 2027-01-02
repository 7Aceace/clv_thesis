"""RD-9: `trace calls-stage1` lists the calls of a replay that equals the recorded run.

One real replay is recorded for the whole file, on a dirty tree. The tests of a refusal put the
finished run in the place of the replay, or make the pipeline fail, so they do not record again.
"""

from __future__ import annotations

import os
import re
import shutil
import sqlite3
import sys
import tempfile
from contextlib import closing
from dataclasses import replace
from importlib import import_module
from pathlib import Path
from types import SimpleNamespace

import openpyxl
import pandas as pd
import pytest

from clvpipe.core import cli, db, guard, paths, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.demo import tracepage
from clvpipe.stage1 import pipeline
from clvpipe.stage1.loaders import get_loader
from clvpipe.trace import calls, cleaning, commands, source
from clvpipe.trace.model import Trace

COMMIT = "0123456789abcdef0123456789abcdef01234567"
COLUMNS = ("depth", "function", "input", "from", "output", "time")
FILTERED = "filtered in the pipeline"
CLEAN = "clvpipe.stage1.clean."
RULES = [
    f"{CLEAN}{name}" for name in ("r1_unattributed", "r2_status", "r3_duplicate", "r4_non_positive")
]
INPUT = r"(?:[a-z][a-z0-9_]* )?\d+ rows"
OUTPUT = r"\d+ rows|\d+ marked|[A-Za-z]+(?: of \d+)?"
# One change for each part of the comparison.
CHANGES = {
    "cleaning_ledger": "UPDATE cleaning_ledger SET rows_in = rows_in + 1, rows_out = rows_out + 1",
    "dataset": "UPDATE dataset SET source = 'another source'",
    "order_header": "UPDATE order_header SET n_lines = n_lines + 1",
    "line_item": "UPDATE line_item SET quantity = quantity + 1",
    "orders": "UPDATE orders SET n_orders = n_orders + 1",
    "split": "UPDATE split SET n_customers_calib = n_customers_calib + 1",
    "customer_calib": "UPDATE customer_calib SET v1_amt = v1_amt + 1",
    "customer_full": "INSERT INTO customer_full"  # empty for this dataset
    " SELECT customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv, frequency_conv,"
    " monetary_conv, run_id FROM customer_calib LIMIT 1",
    "holdout_actual": "UPDATE holdout_actual SET y = y + 1",
}


def ledger(main_file: Path) -> list[tuple]:
    with closing(db.connect(main_file, readonly=True)) as conn:
        return [
            tuple(row)
            for row in conn.execute(
                "SELECT rule, seq, rows_in, rows_removed, rows_out FROM cleaning_ledger"
                " ORDER BY run_id, seq"
            )
        ]


def edit(cfg, sql: str) -> None:
    with closing(sqlite3.connect(paths.main_path(cfg))) as conn, conn:
        conn.execute(sql)


def rows(trace: Trace) -> list[dict[str, object]]:
    (table,) = trace.tables
    return [dict(zip(table.columns, row, strict=True)) for row in table.rows]


def number(cell: object) -> int:
    return int(re.search(r"\d+", str(cell)).group())


def trace_folder(cfg) -> Path:
    return paths.reports_dir(cfg) / "trace"


@pytest.fixture(scope="module")
def recorded(_built, tmp_path_factory) -> SimpleNamespace:
    """One real replay of the finished run, and what the replay left before it was deleted."""
    root, cfg = _built("synthetic", 7)
    base = tmp_path_factory.mktemp("rd9")
    shutil.copytree(root / "data", base / "data")
    seen: dict[str, object] = {}
    real = cli.main

    def watched(argv, registry_):
        code = real(argv, registry_)
        seen["argv"] = list(argv)
        seen["folder"] = Path(os.environ["CLV_DATA_DIR"])
        seen["ledger"] = ledger(paths.main_path(cfg))
        return code

    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(base / "data"))
        patch.setenv("CLV_SECRETS_DIR", str(base / "secrets"))
        patch.setattr(registry, "git_state", lambda: registry.GitState(COMMIT, True))
        patch.setattr(calls.cli, "main", watched)
        trace, files = calls.run_calls(cfg)
        return SimpleNamespace(
            cfg=cfg, trace=trace, files=files, rows=rows(trace), seen=seen, data=base / "data",
            ledger=ledger(paths.main_path(cfg)), main=paths.main_path(cfg),
            folder=trace_folder(cfg),
        )  # fmt: skip


@pytest.fixture
def run(stage1_run, monkeypatch, tmp_path) -> SimpleNamespace:
    """A finished run, with the finished run itself as its replay, so nothing is recorded."""
    cfg = stage1_run()
    finished = tmp_path / "finished.sqlite"
    shutil.copy2(paths.main_path(cfg), finished)
    temporary = tmp_path / "temporary"
    temporary.mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(temporary))
    real_main = cli.main

    def replay(argv, registry_):
        shutil.copy2(finished, paths.main_path(cfg))
        return 0

    monkeypatch.setattr(calls.cli, "main", replay)
    return SimpleNamespace(cfg=cfg, temporary=temporary, real_main=real_main)


# The replay is the recorded run


def test_rd9_the_replay_ledger_equals_a_normal_run(recorded):
    assert recorded.seen["ledger"] == recorded.ledger
    assert [row[0][:2] for row in recorded.ledger] == ["R1", "R2", "R3", "R4", "R5"]
    assert recorded.seen["folder"] != recorded.data
    assert not recorded.seen["folder"].exists()
    trace = recorded.trace
    assert recorded.files.json.parent == recorded.folder / trace.source_run_id
    assert recorded.files.json.name == "calls_stage1.json"
    assert Trace.from_json(recorded.files.json.read_bytes()) == trace
    assert [(t.name, t.columns) for t in trace.tables] == [("calls", COLUMNS)]


@pytest.mark.parametrize("part", ["line_item", "cleaning_ledger"])
def test_rd9_a_changed_table_exits_4_and_writes_no_file(run, part, capsys):
    edit(run.cfg, CHANGES[part])
    with pytest.raises(IntegrityFailure, match=part) as found:
        calls.run_calls(run.cfg)
    assert found.value.exit_code == 4
    # The command itself; `calls.cli.main` is the replay here, so the real one is kept apart.
    argv = ["trace", "calls-stage1", "--dataset", "synthetic"]
    assert run.real_main(argv, commands.COMMANDS) == 4
    assert part in capsys.readouterr().err
    assert not trace_folder(run.cfg).exists()


def test_rd9_the_comparison_finds_a_change_in_each_table(stage1_run):
    cfg = stage1_run()
    before = calls._content(cfg)
    assert set(before) == set(CHANGES)
    for part, sql in CHANGES.items():
        edit(cfg, sql)
        after = calls._content(cfg)
        assert [name for name in before if before[name] != after[name]] == [part]
        before = after
    edit(cfg, "UPDATE dataset SET created_at = '2000-01-01T00:00:00'")
    edit(
        cfg,
        "UPDATE split SET sealed_sha256 = lower(hex(zeroblob(32))) WHERE split_id = 'reporting'",
    )
    assert calls._content(cfg) == before


def test_rd9_an_earlier_run_in_the_ledger_is_ignored(run):
    edit(
        run.cfg,
        "INSERT INTO cleaning_ledger SELECT 'an earlier run', rule, seq, rows_in + 5,"
        " rows_removed, rows_out + 5 FROM cleaning_ledger",
    )
    _, files = calls.run_calls(run.cfg)
    assert files.json.is_file()


# What the list shows


def test_rd9_r1_to_r4_are_in_order_inside_apply_rules(recorded):
    names = [row["function"] for row in recorded.rows]
    start = names.index(f"{CLEAN}apply_rules")
    assert names[start + 1 : start + 5] == RULES
    depth = recorded.rows[start]["depth"]
    assert [row["depth"] for row in recorded.rows[start + 1 : start + 5]] == [depth + 1] * 4
    assert recorded.rows[start + 5]["depth"] <= depth
    assert depth == 0  # the depth counts listed calls only
    canonical = names.index("clvpipe.stage1.canonical.to_canonical")
    assert recorded.rows[canonical]["depth"] == 2  # inside the two loader calls


def test_rd9_each_rule_reads_the_rows_the_one_before_left(recorded):
    outer = next(row for row in recorded.rows if row["function"] == f"{CLEAN}apply_rules")
    left = number(outer["input"])
    recorded_counts = {row[0][:2]: row[2:] for row in recorded.ledger}
    for row in (row for row in recorded.rows if row["function"] in RULES):
        assert number(row["input"]) == left
        assert re.fullmatch(r"\d+ marked", row["output"])
        left -= number(row["output"])
        rule = row["function"].removeprefix(CLEAN)[:2].upper()
        if rule != "R4":  # the ledger's R4 also holds the orders that apply_r4_orders removes
            assert recorded_counts[rule] == (number(row["input"]), number(row["output"]), left)
    assert number(outer["output"]) == left


def test_rd9_apply_rules_is_linked_to_to_canonical(recorded):
    outer = next(row for row in recorded.rows if row["function"] == f"{CLEAN}apply_rules")
    assert outer["from"] == "clvpipe.stage1.canonical.to_canonical"


def test_rd9_every_input_is_linked_or_marked(recorded):
    returned: set[str] = set()
    names = {row["function"] for row in recorded.rows}
    for row in recorded.rows:
        if row["input"] is None:
            assert row["from"] is None
            continue
        for origin in str(row["from"]).split("; "):
            assert origin == FILTERED or origin in names
            assert origin != row["function"]
            returned.add(origin)
    assert returned > {FILTERED, f"{CLEAN}apply_rules", f"{CLEAN}apply_r5"}


def test_rd9_several_inputs_keep_one_order_in_input_and_from(recorded):
    row = next(r for r in recorded.rows if r["function"] == "clvpipe.stage1.splits.build_splits")
    inputs, origins = row["input"].split("; "), row["from"].split("; ")
    assert [text.split(" ")[0] for text in inputs] == ["line_items", "order_header", "occasions"]
    assert origins == [f"{CLEAN}apply_r5", FILTERED, "clvpipe.stage1.occasions.build_occasions"]
    for other in recorded.rows:
        if other["input"] is not None:
            assert other["input"].count("; ") == other["from"].count("; ")


def test_rd9_an_input_is_read_at_the_call_and_an_id_is_not_reused():
    """The function rebinds its argument, and each table is dropped before the next is made."""
    space = {"__name__": "clvpipe.stage1.made_up", "pd": pd}
    code = (
        "def make(n):\n    return pd.DataFrame({'a': range(n)})\n"
        "def same(frame):\n    return frame\n"
        "def cut(frame):\n    frame = frame.iloc[:1].copy()\n    return frame\n"
        "def _hidden(frame):\n    return cut(frame)\n"
    )
    exec(code, space)  # noqa: S102  made-up functions under a Stage 1 module name
    recorder = calls.Recorder()
    previous = sys.getprofile()
    sys.setprofile(recorder.profile)
    try:
        space["_hidden"](space["same"](space["make"](5)))
        for _ in range(50):
            space["cut"](pd.DataFrame({"a": [1, 2, 3]}))
    finally:
        sys.setprofile(previous)
    table = recorder.table()
    module = "clvpipe.stage1.made_up."
    assert [row[:5] for row in table.rows[:3]] == [
        (0, f"{module}make", None, None, "5 rows"),
        (0, f"{module}same", "5 rows", f"{module}make", "5 rows"),
        (0, f"{module}cut", "5 rows", f"{module}make", "1 rows"),
    ]
    assert {row[2:5] for row in table.rows[3:]} == {("3 rows", FILTERED, "1 rows")}


def test_rd9_no_cell_value_in_the_file_or_the_terminal(recorded):
    known = {row["function"] for row in recorded.rows}
    for row in recorded.rows:
        assert re.fullmatch(r"clvpipe\.stage1\.[a-z0-9_.]+", row["function"])
        for part in str(row["input"] or "1 rows").split("; "):
            assert re.fullmatch(INPUT, part)
        for part in row["output"].split("; "):
            assert re.fullmatch(OUTPUT, part)
        assert set(str(row["from"] or FILTERED).split("; ")) <= known | {FILTERED}
        assert isinstance(row["time"], float) and row["time"] >= 0
    with closing(db.connect(recorded.main, readonly=True)) as conn:
        cells = {
            str(value)
            for sql in (
                "SELECT order_id, substr(customer_key, 1, 12), order_ts, order_date"
                " FROM order_header",
                "SELECT sku_id, product_category, delivery_province FROM line_item",
            )
            for found in conn.execute(sql)
            for value in found
            if value is not None
        }
    assert len(cells) > 1000
    book = openpyxl.load_workbook(recorded.files.xlsx, read_only=True)
    excel = " ".join(str(v) for sheet in book for row in sheet.iter_rows(values_only=True)
                     for v in row if v is not None)  # fmt: skip
    book.close()
    for text in (
        recorded.files.json.read_text(encoding="utf-8"),
        excel,
        calls.terminal_text(recorded.trace),
    ):
        text = text.replace(recorded.trace.source_run_id, "")
        assert [value for value in cells if value in text] == []


def test_rd9_the_terminal_shows_every_call_and_the_notes(recorded):
    text = calls.terminal_text(recorded.trace)
    assert max(map(len, text.split("\n\n")[-2].splitlines())) <= 120
    assert "more columns are in the Excel file" not in text  # all six fit in 120
    for row in recorded.rows:
        assert row["function"].removeprefix("clvpipe.stage1.") in text
    notes = " ".join(recorded.trace.notes)
    for part in ("replay", "include the recording", FILTERED, "input of R1"):
        assert part in notes
    assert f"{len(recorded.rows)} calls in this file" in notes
    total = int(re.search(r"made ([\d,]+) calls", notes).group(1).replace(",", ""))
    assert total > 1000 * len(recorded.rows)  # the number itself varies, so it is not pinned
    for note in recorded.trace.notes:
        assert note in text


def test_rd9_a_narrow_terminal_leaves_out_the_last_columns(recorded):
    header = ["depth", "function", "input", "from", "output", "seconds"]
    for width in range(80, 111):  # all six columns need 111
        block = calls.terminal_text(recorded.trace, width=width).split("\n\n")[-2].splitlines()
        shown = next(line for line in block if line.startswith("depth")).split()
        assert 0 < len(shown) < len(COLUMNS)
        assert shown == header[: len(shown)]
        assert f"({len(COLUMNS) - len(shown)} more columns are in the Excel file)" in block
        assert max(map(len, block)) <= width


# Every call has a step (issue 92)


def test_rd9_every_call_stands_under_a_step(recorded, monkeypatch):
    monkeypatch.setenv("CLV_DATA_DIR", str(recorded.data))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(recorded.data.parent / "secrets"))
    table = recorded.trace.tables[0]
    loaded = source.load(recorded.cfg)
    shown = {}
    for step in commands.STAGE1_STEPS:
        trace, _ = commands.run_step(recorded.cfg, step, loaded=loaded)
        shown[step] = tracepage.step_calls(table, trace.functions).rows
    under = {row for rows_ in shown.values() for row in rows_}
    assert [row[1] for row in table.rows if row not in under] == []
    names = {
        step: [row[1].removeprefix("clvpipe.stage1.") for row in shown[step]] for step in shown
    }
    assert names["read"] == ["loaders.shopee.load", "loaders.intake", "canonical.to_canonical"]
    assert names["r5"] == ["months.observed_dates", "clean.apply_r5"]
    assert names["splits"] == ["splits.build_splits", "splits.peak_window", *["features.rfm_t"] * 4]


@pytest.mark.parametrize("loader", ["shopee", "online_retail_ii", "pakistan"])
def test_rd9_read_names_the_loader_of_the_dataset(stage1_run, loader):
    loaded = source.load(stage1_run())
    other = loaded.cfg.model_copy(update={"loader": loader})
    trace = cleaning.read(replace(loaded, cfg=other))
    assert trace.functions == (
        f"clvpipe.stage1.loaders.{loader}.load",
        "clvpipe.stage1.loaders.intake",
        "clvpipe.stage1.formats.read_export",
    )
    module, _, name = trace.functions[0].rpartition(".")
    assert get_loader(other) is getattr(import_module(module), name)


# What is refused, and what is put back


def test_rd9_another_dataset_is_refused(make_cfg, data_dirs, monkeypatch, capsys):
    def opened(*_, **__):
        raise AssertionError("opened")

    for module, name in ((source, "load"), (guard, "ensure_custodian"), (db, "open_main")):
        monkeypatch.setattr(module, name, opened)
    others = [make_cfg("local_t1", "local"), make_cfg("synthetic_t1", "synthetic")]
    others.append(others[1].model_copy(update={"dataset_id": "synthetic", "role": "comparison"}))
    for cfg in others:
        with pytest.raises(source.TraceRefused, match="synthetic") as found:
            calls.run_calls(cfg)
        assert found.value.exit_code == 3
    argv = ["trace", "calls-stage1", "--dataset", "cdnow"]
    assert cli.main(argv, commands.COMMANDS) == 3
    assert "synthetic" in capsys.readouterr().err
    assert list(data_dirs.data.iterdir()) == []


def test_rd9_a_dirty_tree_works_and_is_recorded(recorded, run):
    assert recorded.trace.trace_dirty is True
    assert "--allow-dirty" in recorded.seen["argv"]
    trace, _ = calls.run_calls(run.cfg)  # the tree of this run is clean
    assert trace.trace_dirty is False


@pytest.mark.parametrize("error", [RuntimeError("made up"), KeyboardInterrupt()])
def test_rd9_an_error_leaves_no_profiler_environment_or_folder(run, monkeypatch, error):
    monkeypatch.setattr(calls.cli, "main", run.real_main)
    seen = {}

    def broken(cfg, **_):
        seen.update(profiler=sys.getprofile(), data=os.environ["CLV_DATA_DIR"])
        seen.update(key=paths.key_path(cfg).is_file(), made=list(run.temporary.iterdir()))
        raise error

    monkeypatch.setattr(pipeline, "run", broken)
    before, environment = sys.getprofile(), dict(os.environ)
    expected = IntegrityFailure if isinstance(error, Exception) else KeyboardInterrupt
    with pytest.raises(expected):
        calls.run_calls(run.cfg)
    assert seen["profiler"] is not None and seen["profiler"] is not before
    assert seen["data"] != environment["CLV_DATA_DIR"]
    assert seen["key"] and seen["made"]
    assert sys.getprofile() is before
    assert dict(os.environ) == environment
    assert list(run.temporary.iterdir()) == []
    assert not trace_folder(run.cfg).exists()


def test_rd9_a_failed_replay_exits_4_and_writes_no_file(run, monkeypatch):
    monkeypatch.setattr(calls.cli, "main", lambda *_: 3)
    with pytest.raises(IntegrityFailure, match="exit code 3") as found:
        calls.run_calls(run.cfg)
    assert found.value.exit_code == 4
    assert not trace_folder(run.cfg).exists()


# The command and the page


def test_rd9_the_command_is_registered_and_is_no_step(run, capsys):
    assert ("trace", "calls-stage1") in commands.COMMANDS
    for name in ("calls-stage1", "calls_stage1"):
        assert name not in commands.STEPS
        assert name not in commands.STAGE1_STEPS
    argv = ["trace", "calls-stage1", "--dataset", "synthetic"]
    assert run.real_main(argv, commands.COMMANDS) == 0
    out = capsys.readouterr().out
    assert "python -m clvpipe trace calls-stage1 --dataset synthetic" in out
    assert "calls_stage1.xlsx" in out and "calls_stage1.json" in out


@pytest.mark.skipif(
    not hasattr(tracepage, "load_calls"), reason="the path view of RD-6b is not on this branch"
)
def test_rd9_the_page_accepts_the_file(recorded, monkeypatch):
    monkeypatch.setenv("CLV_DATA_DIR", str(recorded.data))
    loaded = tracepage.load_calls(recorded.cfg, recorded.trace.source_run_id)
    assert loaded == recorded.trace
