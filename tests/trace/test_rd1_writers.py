"""RD-1: the two files of a trace change together, and hold nothing the terminal masks."""

from __future__ import annotations

import os
from pathlib import Path

import openpyxl
import pytest

from clvpipe.core.errors import IntegrityFailure
from clvpipe.trace import writers
from clvpipe.trace.model import Count, Table, Trace, TraceRefused, Withheld

EMAIL, PHONE = "seller@example.com", "0917 123 4567"


def made_up(**changes) -> Trace:
    fields = {
        "step": "r1",
        "title": "R1",
        "dataset": "synthetic",
        "role": "synthetic",
        "functions": ("clvpipe.stage1.clean.r1_unattributed",),
        "basis": "Table 3.1",
        "command": "python -m clvpipe trace r1 --dataset synthetic",
        "previous_step": "canonical",
        "next_step": "r2",
        "source_run_id": "a" * 32,
        "source_commit": "b" * 40,
        "trace_commit": "c" * 40,
        "trace_dirty": False,
        "input_digest": "0123456789ab",
        "output_digest": "ba9876543210",
        "counts": (Count("rows", 1, 0, 1, recorded=(1, 0, 1)),),
        "tables": (rows("SKU-1"),),
    }
    return Trace(**{**fields, **changes})


def rows(*values: str, column: str = "sku_id", name: str = "before") -> Table:
    return Table(name, (column,), len(values), tuple((v,) for v in values))


def contents(folder: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in folder.iterdir()}


def hold(monkeypatch, *names: str, error: type[OSError] = PermissionError) -> None:
    """Make every move onto one of the named files fail, as an open file does on Windows."""
    move = os.replace

    def replace(source, target):
        if Path(target).name in names:
            raise error("held open")
        move(source, target)

    monkeypatch.setattr(writers.os, "replace", replace)


# Both files change, or neither does


@pytest.mark.parametrize("held", ["r1.json", "r1.xlsx"])
def test_rd1_a_held_file_leaves_both_old_files(tmp_path, monkeypatch, held):
    folder = tmp_path / "run"
    writers.write_files(made_up(), folder)
    old = contents(folder)
    hold(monkeypatch, held)
    with pytest.raises(TraceRefused, match="[Cc]lose"):
        writers.write_files(made_up(title="new"), folder)
    assert contents(folder) == old


def test_rd1_any_failed_move_leaves_both_old_files(tmp_path, monkeypatch):
    folder = tmp_path / "run"
    writers.write_files(made_up(), folder)
    old = contents(folder)
    hold(monkeypatch, "r1.json", error=OSError)
    with pytest.raises(OSError, match="held open"):
        writers.write_files(made_up(title="new"), folder)
    assert contents(folder) == old


def test_rd1_a_second_trace_replaces_both_files(tmp_path):
    folder = tmp_path / "run"
    writers.write_files(made_up(), folder)
    files = writers.write_files(made_up(title="new"), folder)
    assert Trace.from_json(files.json.read_bytes()).title == "new"
    assert openpyxl.load_workbook(files.xlsx)["summary"]["B2"].value == "new"
    assert set(contents(folder)) == {"r1.json", "r1.xlsx"}


def test_rd1_a_copy_that_cannot_be_deleted_is_no_failure(tmp_path, monkeypatch):
    """Both files are in place by then, so the command has not failed."""
    folder = tmp_path / "run"
    writers.write_files(made_up(), folder)
    remove = Path.unlink

    def held(path, missing_ok=False):
        if path.suffix == ".old":
            raise PermissionError("held open")
        remove(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", held)
    files = writers.write_files(made_up(title="new"), folder)
    assert Trace.from_json(files.json.read_bytes()).title == "new"
    assert openpyxl.load_workbook(files.xlsx)["summary"]["B2"].value == "new"


def test_rd1_files_that_cannot_be_put_back_are_named(tmp_path, monkeypatch):
    folder = tmp_path / "run"
    writers.write_files(made_up(), folder)
    move, moved = os.replace, []

    def once(source, target):
        if moved:
            raise PermissionError("held open")
        moved.append(target)
        move(source, target)

    monkeypatch.setattr(writers.os, "replace", once)
    with pytest.raises(TraceRefused, match="different runs"):
        writers.write_files(made_up(title="new"), folder)


@pytest.mark.parametrize("held", ["r1.json", "r1.xlsx"])
def test_rd1_a_failed_first_trace_leaves_no_folder(tmp_path, monkeypatch, held):
    hold(monkeypatch, held)
    with pytest.raises(TraceRefused):
        writers.write_files(made_up(), tmp_path / "trace" / "run")
    assert list(tmp_path.iterdir()) == []


def test_rd1_a_failed_save_leaves_no_folder(tmp_path, monkeypatch):
    def full(_):
        raise OSError("no space left")

    monkeypatch.setattr(writers, "_workbook", full)
    (tmp_path / "trace").mkdir()
    with pytest.raises(OSError, match="no space"):
        writers.write_files(made_up(), tmp_path / "trace" / "run")
    assert [p.name for p in tmp_path.iterdir()] == ["trace"]  # it was there before
    assert list((tmp_path / "trace").iterdir()) == []


# The files hold nothing that the terminal masks


@pytest.mark.parametrize(
    "private",
    [
        f"note to {EMAIL}",
        f"call {PHONE}",
        "+639171234567",
        "/home/someone/export.xlsx",
        "C:\\Users\\Some One\\export.xlsx",
    ],
)
@pytest.mark.parametrize(
    "place",
    [
        lambda text: {"tables": (rows("SKU-1", text),)},
        lambda text: {"tables": (rows("SKU-1"), rows("SKU-1", text, name="removed"))},
        lambda text: {"tables": (rows("SKU-1", column=text),)},
        lambda text: {"notes": (f"_src_file 0 is {text}.",)},
        lambda text: {"command": text},
        lambda text: {"counts": (Count(text, 1, 0, 1),)},
        lambda text: {"withheld": Withheld(text, None, {"before": 1})},
        lambda text: {"withheld": Withheld("holdout", None, {text: 1})},
    ],
    ids=["cell", "removed", "column", "note", "command", "count", "reason", "withheld"],
)
def test_rd1_text_that_the_terminal_masks_is_not_written(tmp_path, private, place):
    trace = made_up(**place(private))
    with pytest.raises(IntegrityFailure, match="mobile number") as refused:
        writers.write_files(trace, tmp_path / "run")
    assert private not in str(refused.value)
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("number", [639171234567, -639171234567, 639171234567.0])
def test_rd1_a_number_that_the_terminal_masks_is_not_written(tmp_path, number):
    trace = made_up(tables=(rows(number, column="line_net_value"),))
    assert "[phone]" in writers.terminal_text(trace)
    with pytest.raises(IntegrityFailure, match=r"before\.line_net_value holds"):
        writers.write_files(trace, tmp_path / "run")
    assert list(tmp_path.iterdir()) == []


def test_rd1_an_amount_of_another_length_is_written(tmp_path):
    """A whole number reads as a mobile number only when it has 12 digits and starts with 639."""
    amounts = (63917123456, 6391712345678, 539171234567, 0.09171234567891234, 0, True, None)
    trace = made_up(tables=(rows(*amounts, column="line_net_value"),))
    files = writers.write_files(trace, tmp_path / "run")
    assert Trace.from_json(files.json.read_bytes()) == trace


def test_rd1_the_refusal_names_the_table_and_the_column(tmp_path):
    with pytest.raises(IntegrityFailure, match=r"r1: before\.sku_id holds"):
        writers.write_files(made_up(tables=(rows(EMAIL),)), tmp_path / "run")


def test_rd1_a_hash_that_looks_like_a_number_is_written(tmp_path):
    """About 1 customer key in 21,700 looks like a mobile number once it is cut to 12."""
    alike = "09171234567a"
    trace = made_up(
        tables=(rows(alike, column="customer_key"),),
        source_run_id=alike + "b" * 20,
        source_commit=alike + "b" * 28,
        trace_commit=alike + "b" * 28,
        input_digest=alike,
        output_digest=alike,
    )
    files = writers.write_files(trace, tmp_path / "run")
    assert Trace.from_json(files.json.read_bytes()) == trace


def test_rd1_values_side_by_side_do_not_make_a_number(tmp_path):
    trace = made_up(tables=(rows("0", "917", "123", "4567", "0917 123", "4567"),))
    assert writers.write_files(trace, tmp_path / "run").json.exists()
