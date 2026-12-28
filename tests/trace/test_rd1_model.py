"""RD-1: the trace file format refuses what does not add up."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest

from clvpipe.trace.model import Count, Table, Trace, TraceFormatError, Withheld


def sample(**changes) -> Trace:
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
        "counts": (Count("rows", 3, 1, 2, recorded=(3, 1, 2)),),
        "tables": (Table("before", ("id", "n"), 3, (("x", 1), (None, 2))),),
        "withheld": Withheld("holdout", "2024-01-31", {"before": 1}),
        "notes": ("made up",),
    }
    return Trace(**{**fields, **changes})


def test_rd1_json_round_trip():
    trace = sample()
    assert Trace.from_json(trace.to_json()) == trace


def test_rd1_json_states_the_match_and_the_rows_shown():
    data = json.loads(sample().to_json())
    assert data["trace_version"] == 1
    assert data["counts"][0]["match"] is True
    assert (data["tables"][0]["rows_total"], data["tables"][0]["rows_shown"]) == (3, 2)


def test_rd1_a_step_with_no_recorded_count_says_so():
    count = Count("rows", 3, 1, 2)
    assert count.match is None


@pytest.mark.parametrize(
    "build",
    [
        lambda: Count("rows", 3, 1, 1),
        lambda: Count("rows", 3, -1, 4),
        lambda: Table("before", ("id",), 1, (("x",), ("y",))),
        lambda: Table("before", ("id",), 1, (("x", 1),)),
        lambda: Table("before", ("id",), 1, ((float("nan"),),)),
        lambda: Table("before", ("id",), 1, (([1],),)),
        lambda: Table("summary", ("id",), 1, (("x",),)),
        lambda: Table("a/b", ("id",), 1, (("x",),)),
        lambda: sample(tables=(Table("a", ("i",), 0, ()), Table("a", ("i",), 0, ()))),
        lambda: sample(step="../r1"),
    ],
)
def test_rd1_values_that_do_not_add_up_are_refused(build):
    with pytest.raises(TraceFormatError):
        build()


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.update(trace_version=2),
        lambda d: d.pop("trace_version"),
        lambda d: d.update(extra=1),
        lambda d: d.pop("counts"),
        lambda d: d["counts"][0].update(match=False),
        lambda d: d["tables"][0].update(rows_shown=9),
        lambda d: d.update(counts="none"),
    ],
)
def test_rd1_a_changed_file_is_refused(change):
    data = json.loads(sample().to_json())
    change(data)
    with pytest.raises(TraceFormatError):
        Trace.from_json(json.dumps(data).encode())


@pytest.mark.parametrize("raw", [b"", b"[]", b"\xff", b"{"])
def test_rd1_a_file_that_is_no_trace_is_refused(raw):
    with pytest.raises(TraceFormatError):
        Trace.from_json(raw)


def test_rd1_a_mismatch_is_kept_in_the_file():
    trace = replace(sample(), counts=(Count("rows", 3, 1, 2, recorded=(4, 1, 3)),))
    assert Trace.from_json(trace.to_json()).counts[0].match is False
