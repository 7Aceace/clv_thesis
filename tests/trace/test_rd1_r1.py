"""RD-1: `trace r1` shows the recorded run, and refuses when it cannot prove that it does."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import openpyxl
import pandas as pd
import pytest
import yaml
from helpers.frames import freeze
from helpers.runs import write_key

from clvpipe.core import cli, db, guard, hashing, paths
from clvpipe.core.errors import CustodianRefused, IntegrityFailure, KeyFileError, MainFileMissing
from clvpipe.stage1 import clean
from clvpipe.trace import checks, cleaning, commands, policy, source, writers
from clvpipe.trace.model import Table, Trace

REPO = Path(__file__).resolve().parents[2]
HEX64 = writers.HEX64


def ledger(cfg, rule="R1_unattributed") -> tuple[int, int, int]:
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        return conn.execute(
            "SELECT rows_in, rows_removed, rows_out FROM cleaning_ledger WHERE rule = ?", (rule,)
        ).fetchone()


def cutoff(cfg) -> str:
    with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
        return conn.execute("SELECT calib_end FROM split WHERE split_id = 'reporting'").fetchone()[
            0
        ]


def edit(cfg, sql: str) -> None:
    with closing(sqlite3.connect(paths.main_path(cfg))) as conn, conn:
        conn.execute(sql)


def snapshot(folder: Path) -> dict[str, str]:
    return {
        p.relative_to(folder).as_posix(): hashing.sha256_file(p)
        for p in sorted(folder.rglob("*"))
        if p.is_file() and "trace" not in p.relative_to(folder).parts
    }


def table(trace: Trace, name: str) -> Table:
    return next(t for t in trace.tables if t.name == name)


def column(found: Table, name: str) -> list[object]:
    return [row[found.columns.index(name)] for row in found.rows]


def trace_folder(cfg) -> Path:
    return paths.reports_dir(cfg) / "trace"


# The recorded run


@pytest.mark.parametrize("seed", [7, 11])
def test_rd1_counts_equal_the_ledger(stage1_run, seed):
    cfg = stage1_run(seed=seed)
    trace, _ = commands.run_step(cfg, "r1")
    (count,) = trace.counts
    assert (count.before, count.removed, count.after) == ledger(cfg)
    assert count.match is True
    assert [t.rows_total for t in trace.tables] == [count.before, count.removed, count.after]


def test_rd1_the_removed_row_is_the_planted_one(stage1_run, data_dirs):
    cfg = stage1_run()
    trace, _ = commands.run_step(cfg, "r1")
    removed = table(trace, "removed")
    assert column(removed, "customer_key") == [None]
    file_no, row_no = column(removed, "_src_file")[0], column(removed, "_src_row")[0]
    book = openpyxl.load_workbook(paths.raw_paths(cfg)[file_no], read_only=True)
    cells = [c.value for c in next(book.worksheets[0].iter_rows(min_row=row_no, max_row=row_no))]
    assert column(removed, "order_id")[0] in cells
    before = table(trace, "before")
    assert column(before, "removed").count("yes") == 1
    assert column(before, "_src_row")[column(before, "removed").index("yes")] == row_no


def test_rd1_after_is_before_without_the_removed_rows(stage1_run):
    trace, _ = commands.run_step(stage1_run(), "r1")
    before, after = table(trace, "before"), table(trace, "after")
    kept = tuple(row[1:] for row in before.rows if row[0] != "yes")
    assert before.columns[1:] == after.columns
    assert kept == after.rows


def test_rd1_the_trace_is_the_same_twice(stage1_run):
    cfg = stage1_run()
    _, first = commands.run_step(cfg, "r1")
    data = first.json.read_bytes()
    _, second = commands.run_step(cfg, "r1")
    assert second.json.read_bytes() == data


# What stops it


@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE cleaning_ledger SET rows_in = rows_in + 1, rows_out = rows_out + 1 WHERE seq = 1",
        "UPDATE cleaning_ledger SET rows_removed = 2, rows_out = rows_out - 1 WHERE seq = 1",
        "UPDATE cleaning_ledger SET rows_removed = rows_removed + 1, rows_out = rows_out - 1"
        " WHERE seq = 3",
        "DELETE FROM cleaning_ledger WHERE seq = 1",
        "UPDATE run SET config_sha256 = '" + "0" * 64 + "'",
        "UPDATE run SET status = 'failed'",
        "UPDATE run SET status = 'running', finished_at = NULL",
    ],
)
def test_rd1_a_record_that_does_not_agree_stops_with_4(stage1_run, sql):
    cfg = stage1_run()
    edit(cfg, sql)
    with pytest.raises(IntegrityFailure) as found:
        commands.run_step(cfg, "r1")
    assert found.value.exit_code == 4
    assert not trace_folder(cfg).exists()


def test_rd1_a_new_or_changed_export_stops_with_4(stage1_run):
    cfg = stage1_run()
    first, second = paths.raw_paths(cfg)
    shutil.copy2(second, second.with_name("shopee_like_c.xlsx"))
    with pytest.raises(IntegrityFailure, match="source_files"):
        commands.run_step(cfg, "r1")
    second.with_name("shopee_like_c.xlsx").unlink()
    first.write_bytes(second.read_bytes())
    with pytest.raises(IntegrityFailure, match="source_files"):
        commands.run_step(cfg, "r1")
    assert not trace_folder(cfg).exists()


def test_rd1_a_missing_key_refuses_and_is_not_made(stage1_run):
    cfg = stage1_run()
    paths.key_path(cfg).unlink()
    with pytest.raises(KeyFileError, match="key of the run is missing"):
        commands.run_step(cfg, "r1")
    assert not paths.key_path(cfg).exists()


def test_rd1_another_key_stops_with_4(stage1_run):
    """The counts would match, but the customer codes would not be those of the run."""
    cfg = stage1_run()
    write_key(cfg, b"k" * 32)
    with pytest.raises(IntegrityFailure, match="trace_key"):
        commands.run_step(cfg, "r1")
    assert not trace_folder(cfg).exists()


def test_rd1_no_main_file_refuses_and_makes_nothing(data_dirs, synthetic_cfg, fake_git):
    with pytest.raises(MainFileMissing):
        commands.run_step(synthetic_cfg, "r1")
    assert list(data_dirs.data.iterdir()) == []


def test_rd1_a_rule_that_differs_from_the_pipeline_stops(stage1_run, monkeypatch):
    """The step-by-step replay must end at the rows that `apply_rules` keeps."""
    cfg = stage1_run()
    real = clean.apply_rules

    def other(frame, entries):
        out = real(frame, entries)
        out.loc[0, "quantity"] = out.loc[0, "quantity"] + 1
        return out

    monkeypatch.setattr(clean, "apply_rules", other)
    with pytest.raises(IntegrityFailure, match="replay"):
        commands.run_step(cfg, "r1")


def test_rd1_only_the_trace_folder_changes(stage1_run, data_dirs):
    cfg = stage1_run()
    before = snapshot(data_dirs.data)
    commands.run_step(cfg, "r1")
    assert snapshot(data_dirs.data) == before
    assert {p.name for p in trace_folder(cfg).rglob("*") if p.is_file()} == {"r1.json", "r1.xlsx"}


# What may be shown


def test_rd1_a_public_dataset_hides_the_holdout_until_the_freeze(stage1_run):
    cfg = stage1_run("public")
    trace, _ = commands.run_step(cfg, "r1")
    limit = cutoff(cfg)
    for found in trace.tables:
        assert all(str(d)[:10] <= limit for d in column(found, "order_timestamp"))
        assert found.rows_total == len(found.rows) + trace.withheld.rows.get(found.name, 0)
    assert trace.withheld.cutoff == limit
    assert trace.withheld.rows["before"] > 0
    assert trace.counts[0].before == table(trace, "before").rows_total == ledger(cfg)[0]

    freeze(cfg)
    shown, _ = commands.run_step(cfg, "r1")
    assert shown.withheld is None
    assert len(table(shown, "before").rows) == trace.counts[0].before


def test_rd1_a_row_with_no_date_is_withheld_before_the_freeze():
    frame = pd.DataFrame({"order_timestamp": ["2024-01-31T23:59:59", "2024-02-01T00:00:00", None]})
    rule = policy.Policy("until_cutoff", "holdout", "2024-01-31")
    found, hidden = policy.make_table(rule, "before", frame, day="order_timestamp")
    assert (found.rows, found.rows_total, hidden) == ((("2024-01-31T23:59:59",),), 3, 2)


def test_rd1_a_table_that_cannot_be_dated_is_not_shown_before_the_freeze():
    rule = policy.Policy("until_cutoff", "holdout", "2024-01-31")
    with pytest.raises(ValueError, match="day"):
        policy.make_table(rule, "before", pd.DataFrame({"x": [1]}), day=None)


def test_rd1_a_local_dataset_gives_counts_only(stage1_run, capsys):
    cfg = stage1_run("local")
    with pytest.raises(CustodianRefused):
        commands.run_step(cfg, "r1")
    guard._confirmed.add(cfg.dataset_id)  # a passed guard, as the custodian's terminal gives
    trace, files = commands.run_step(cfg, "r1")
    assert trace.tables == ()
    assert trace.counts[0].match is True
    assert "xlsx" not in " ".join(trace.notes)
    assert openpyxl.load_workbook(files.xlsx).sheetnames == ["summary"]
    assert "SYN" not in files.json.read_text() + writers.terminal_text(trace)


@pytest.mark.parametrize("role", ["local", "benchmark_cut", "gate", "a_new_role"])
def test_rd1_a_role_off_the_list_gives_counts_only(role):
    class Cfg:
        dataset_id = "x"

    Cfg.role = role
    with closing(sqlite3.connect(":memory:")) as conn:
        assert policy.decide(Cfg, conn).kind == "counts_only"


def test_rd1_a_public_dataset_without_a_known_cutoff_gives_counts_only(stage1_run):
    cfg = stage1_run("public")
    with closing(sqlite3.connect(":memory:")) as conn:
        conn.execute("CREATE TABLE split (split_id TEXT, calib_end TEXT)")
        conn.execute("CREATE TABLE dataset (tier TEXT)")
        conn.execute("INSERT INTO dataset VALUES ('long')")
        assert policy.decide(cfg, conn).kind == "counts_only"


def test_rd1_no_full_key_in_any_output(stage1_run):
    trace, files = commands.run_step(stage1_run(), "r1")
    keys = [k for k in column(table(trace, "after"), "customer_key")]
    assert keys and all(len(k) == 12 for k in keys)
    book = openpyxl.load_workbook(files.xlsx, read_only=True)
    cells = " ".join(
        str(v) for s in book for row in s.iter_rows(values_only=True) for v in row if v is not None
    )
    for text in (files.json.read_text(), writers.terminal_text(trace), cells):
        assert not HEX64.search(text)


def test_rd1_an_output_with_a_full_key_is_not_written(stage1_run, monkeypatch):
    cfg = stage1_run()
    monkeypatch.setattr(policy, "KEY_PREFIX", 64)
    with pytest.raises(IntegrityFailure, match="64"):
        commands.run_step(cfg, "r1")
    assert not trace_folder(cfg).exists()


# The three outputs


def test_rd1_terminal_json_and_excel_show_the_same_counts(stage1_run):
    trace, files = commands.run_step(stage1_run(), "r1")
    count = trace.counts[0]
    text = writers.terminal_text(trace)
    line = next(ln for ln in text.splitlines() if ln.split()[:1] == ["rows"]).split()
    assert line[1:4] == [f"{n:,}" for n in (count.before, count.removed, count.after)]
    assert Trace.from_json(files.json.read_bytes()) == trace
    book = openpyxl.load_workbook(files.xlsx)
    assert book.sheetnames == ["summary", "before", "removed", "after"]
    summary = [[c for c in row if c is not None] for row in book["summary"].values]
    assert ["rows", count.before, count.removed, count.after] in [r[:4] for r in summary]
    for found in trace.tables:
        sheet = book[found.name]
        assert sheet.max_row == len(found.rows) + 1
        assert [c.value for c in sheet[1]] == list(found.columns)
    marked = [r[0].row for r in book["before"].iter_rows(min_row=2) if r[0].fill.fgColor.rgb
              == "FFFFE699"]  # fmt: skip
    assert len(marked) == count.removed


def test_rd1_the_terminal_shows_the_row_and_then_its_absence(stage1_run):
    trace, _ = commands.run_step(stage1_run(), "r1")
    order = str(column(table(trace, "removed"), "order_id")[0])
    parts = dict((part.split(":")[0], part) for part in writers.terminal_text(trace).split("\n\n"))
    assert order in parts["removed"]
    line = next(ln for ln in parts["before"].splitlines() if order in ln)
    assert line.startswith("yes")
    assert order not in parts["after"]


def _write(trace, folder):
    return writers.write_files(trace, folder)


def test_rd1_excel_text_is_never_a_formula(stage1_run, tmp_path):
    from dataclasses import replace

    trace, _ = commands.run_step(stage1_run(), "r1")
    rows = (("=1+1",), ("+1",), ("@x",), ("bad\x07cell",))
    trace = replace(trace, tables=(Table("before", ("sku_id",), 4, rows),))
    files = _write(trace, tmp_path / "out")
    sheet = openpyxl.load_workbook(files.xlsx)["before"]
    assert [(c.value, c.data_type) for (c,) in sheet.iter_rows(min_row=2)] == [
        ("=1+1", "s"), ("+1", "s"), ("@x", "s"), ("bad\ufffdcell", "s"),
    ]  # fmt: skip


def test_rd1_a_long_table_is_cut_and_says_so(stage1_run, monkeypatch):
    cfg = stage1_run()
    monkeypatch.setattr(policy, "ROW_LIMIT", 5)
    trace, _ = commands.run_step(cfg, "r1")
    before = table(trace, "before")
    assert (len(before.rows), before.rows_total) == (5, ledger(cfg)[0])
    assert any("first 5" in note for note in trace.notes)
    assert "5 of" in writers.terminal_text(trace)


def test_rd1_an_open_excel_file_gives_a_clear_refusal(stage1_run, monkeypatch):
    cfg = stage1_run()

    def locked(*_):
        raise PermissionError

    monkeypatch.setattr(writers.os, "replace", locked)
    with pytest.raises(source.TraceRefused, match="[Cc]lose"):
        commands.run_step(cfg, "r1")
    assert [p for p in trace_folder(cfg).rglob("*") if p.is_file()] == []


# One output is the next input


def test_rd1_the_digests_join_one_step_to_the_next(stage1_run):
    cfg = stage1_run()
    loaded = source.load(cfg)
    steps = cleaning.replay(loaded)
    trace = cleaning.r1(loaded)
    assert trace.input_digest == checks.frame_digest(loaded.frame)
    assert trace.output_digest == checks.frame_digest(steps["R2_status"].before)


def test_rd1_the_digest_sees_content_and_order():
    frame = pd.DataFrame({"a": ["x", None], "b": pd.array([1, None], dtype="Int64")})
    same = frame.set_axis([5, 6])
    assert checks.frame_digest(frame) == checks.frame_digest(same)
    for other in (frame.iloc[::-1], frame.fillna({"a": ""}), frame.fillna({"b": 0}),
                  frame.rename(columns={"a": "c"}), frame.iloc[:1]):  # fmt: skip
        assert checks.frame_digest(other) != checks.frame_digest(frame)
        with pytest.raises(IntegrityFailure, match="r1"):
            checks.require_same_rows("r1", frame, "r2", other)


# The command


def test_rd1_the_command_prints_and_exits_0(stage1_run, capsys):
    stage1_run()
    assert cli.main(["trace", "r1", "--dataset", "synthetic"], commands.COMMANDS) == 0
    out = capsys.readouterr().out
    assert "clvpipe.stage1.clean.r1_unattributed" in out
    assert "r1.xlsx" in out
    assert "match" in out


def test_rd1_the_command_exits_4_and_3(stage1_run, capsys, data_dirs, tmp_path, make_cfg):
    cfg = stage1_run()
    edit(cfg, "DELETE FROM cleaning_ledger")
    assert cli.main(["trace", "r1", "--dataset", "synthetic"], commands.COMMANDS) == 4
    assert cli.main(["trace", "r1", "--dataset", "cdnow"], commands.COMMANDS) == 3
    assert "no cleaning rules" in capsys.readouterr().err


def test_rd1_a_changed_map_stops_with_4(stage1_run, tmp_path):
    cfg = stage1_run()
    folder = tmp_path / "config"
    shutil.copytree(REPO / "config", folder)
    path = folder / "status_maps" / "shopee.yaml"
    data = yaml.safe_load(path.read_text())
    data["removed"] = [*data["removed"], "A new label"]
    path.write_text(yaml.safe_dump(data))
    with pytest.raises(IntegrityFailure, match="configuration"):
        commands.run_step(cfg, "r1", config_dir=folder)


def test_rd1_trace_is_joined_in_the_real_command_line():
    env = {**os.environ, "PYTHONPATH": str(REPO / "src")}
    done = subprocess.run(  # noqa: S603
        [sys.executable, "-m", "clvpipe", "--help"], capture_output=True, text=True, env=env
    )
    assert "trace r1" in done.stdout


# The import contracts


@pytest.mark.parametrize(
    ("folder", "line"),
    [
        ("trace", "import clvpipe.core.sealed"),
        ("trace", "import clvpipe.stage2.holdout"),
        ("stage1", "import clvpipe.trace.model"),
        ("stage2", "import clvpipe.trace.model"),
        ("core", "import clvpipe.trace.model"),
    ],
)
def test_rd1_the_import_contracts_bite(tmp_path, folder, line):
    copy = tmp_path / "src" / "clvpipe"
    shutil.copytree(REPO / "src" / "clvpipe", copy, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(REPO / "pyproject.toml", tmp_path / "pyproject.toml")
    (copy / folder / "leak.py").write_text(f"{line}  # noqa: F401\n", encoding="utf-8")
    executable = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    env = {**os.environ, "PYTHONPATH": str(tmp_path / "src")}
    done = subprocess.run(  # noqa: S603
        [executable or "lint-imports", "--no-cache"], cwd=tmp_path, env=env,
        capture_output=True, text=True,
    )  # fmt: skip
    assert done.returncode != 0
    assert f"clvpipe.{folder}.leak" in done.stdout


def test_rd1_json_holds_no_number_that_is_not_json(stage1_run):
    _, files = commands.run_step(stage1_run(), "r1")

    def refuse(name):
        raise AssertionError(name)

    json.loads(files.json.read_text(), parse_constant=refuse)
