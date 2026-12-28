"""The Pipeline run page ticks a step only when Stage 1 logs that it ended.

The unit tests feed made-up log records to `progress.Progress`. The last test runs a real build
in a temporary demo folder and records every state the page would draw, so a log line whose
wording no longer matches would show up as a step that never ends.

Basis: UI-3; UI-5; 3.3.5; `demo/progress.py`.
"""

from __future__ import annotations

import logging

import pytest

from clvpipe.core import registry
from clvpipe.demo import progress, source

FAKE = registry.GitState(commit="c" * 40, dirty=False)


def _record(name: str, msg: str, *args: object) -> logging.LogRecord:
    return logging.LogRecord(name, logging.INFO, __file__, 1, msg, args, None)


def test_ui_3_a_new_run_shows_the_build_running_and_the_rest_waiting() -> None:
    assert progress.Progress().states() == ["running"] + ["waiting"] * 5


def test_ui_3_only_the_listed_log_lines_end_a_step() -> None:
    p = progress.Progress()
    p.finish(0)
    clean = "clvpipe.stage1.clean"
    template = "%s removed %d of %d rows"
    # R1 to R4 do not end the cleaning step; R5 does.
    assert not p.record(_record(clean, template, "R2_status", 3, 10))
    assert p.record(_record("clvpipe.stage1.canonical", progress.ENDS[0][1], 10, 5))
    assert p.states()[:3] == ["done", "done", "running"]
    assert p.record(_record(clean, template, "R5_outside_months", 1, 7))
    assert p.states()[2:4] == ["done", "running"]
    # Another logger with the same words changes nothing.
    assert not p.record(_record("clvpipe.stage2.fit", template, "R5_outside_months", 1, 7))


def test_ui_3_a_step_never_goes_back_and_a_failure_marks_the_running_step() -> None:
    p = progress.Progress()
    p.finish(3)
    p.finish(1)
    assert p.done == 4
    p.failed = True
    assert p.states() == ["done"] * 4 + ["failed", "waiting"]


def test_ui_3_listening_restores_the_logger_even_when_the_run_raises() -> None:
    logger = logging.getLogger(progress.LISTENED)
    handlers, level = list(logger.handlers), logger.level
    with pytest.raises(RuntimeError), progress.listening(progress.Progress(), lambda: None):
        raise RuntimeError
    assert logger.handlers == handlers
    assert logger.level == level


def test_ui_3_a_real_build_ends_every_step_in_order(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CLV_DATA_DIR", str(tmp_path / "demo-data"))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "demo-secrets"))
    (tmp_path / "demo-data").mkdir()
    monkeypatch.setattr(registry, "git_state", lambda: FAKE)
    p = progress.Progress()
    seen: list[int] = []

    def changed() -> None:
        seen.append(p.done)

    def built() -> None:
        p.finish(0)
        changed()

    with progress.listening(p, changed):
        outcome = source.build_and_run(on_built=built)
    assert outcome.status == "succeeded"
    # Build, read, clean, splits and report each ended once, in order; the page marks the
    # checks done after the call returns. While cleaning runs (done == 2), R1 to R5 each mark
    # their sub-step done before the step itself ends.
    assert seen == [1, 2, 2, 2, 2, 2, 2, 3, 4, 5]
    assert p.rules == len(progress.RULES)
