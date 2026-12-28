"""`run_step` with a source loaded once, as the viewer writes every Stage 1 step after a run.

The viewer loads the frame of the run once and hands it to each step (UI-21 (3)). A step shown
from that source must be the step the command shows, byte for byte.

Basis: UI-21 (3); SD-126 point 7; docs/redefense/PLAN.md Section 3.6.
"""

from __future__ import annotations

from dataclasses import replace

import pytest

from clvpipe.trace import commands, source


def test_rd6a_run_step_with_a_loaded_source_writes_the_same_files(stage1_run) -> None:
    cfg = stage1_run()
    alone, files = commands.run_step(cfg, "r2")
    alone_json, alone_names = (
        files.json.read_bytes(),
        sorted(p.name for p in files.json.parent.iterdir()),
    )
    loaded = source.load(cfg)
    shared, again = commands.run_step(cfg, "r2", loaded=loaded)
    assert shared == alone
    assert again == files
    assert again.json.read_bytes() == alone_json
    assert sorted(p.name for p in again.json.parent.iterdir()) == alone_names


def test_rd6a_run_step_with_a_loaded_source_does_not_load_again(stage1_run, monkeypatch) -> None:
    cfg = stage1_run()
    loaded = source.load(cfg)

    def no_load(*args, **kwargs):
        raise AssertionError("the source was loaded again")

    monkeypatch.setattr(source, "load", no_load)
    for step in ("r1", "r2", "r3"):
        trace, _files = commands.run_step(cfg, step, loaded=loaded)
        assert trace.source_run_id == loaded.run_id


def test_rd6a_run_step_refuses_a_source_of_another_dataset(stage1_run) -> None:
    cfg = stage1_run()
    other = replace(source.load(cfg), cfg=cfg.model_copy(update={"dataset_id": "other"}))
    with pytest.raises(ValueError, match="another dataset"):
        commands.run_step(cfg, "r1", loaded=other)
