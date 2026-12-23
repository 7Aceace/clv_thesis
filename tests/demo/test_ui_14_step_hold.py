"""UI-14: each step of the Pipeline run page is shown running for at least a set time.

A made-up clock and sleep stand in for time, so the tests take no time. The handler test shows
the order that matters: the pipeline waits inside the log call, and the step is marked done
only after the wait.

Basis: UI-14; 3.3.5; `demo/progress.py`.
"""

from __future__ import annotations

import logging

from clvpipe.demo import progress


class FakeTime:
    def __init__(self) -> None:
        self.now = 100.0
        self.slept: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def _canonical_line() -> logging.LogRecord:
    name, template, _first, _step = progress.ENDS[0]
    return logging.LogRecord(name, logging.INFO, __file__, 1, template, (10, 5), None)


def test_ui_14_the_default_hold_is_5_seconds() -> None:
    assert progress.Progress(min_seconds=None).min_seconds == progress.MIN_STEP_SECONDS
    assert progress.Progress(min_seconds=5.0).min_seconds == 5.0


def test_ui_14_a_fast_step_waits_for_the_rest_of_its_time() -> None:
    t = FakeTime()
    p = progress.Progress(min_seconds=5.0, clock=t.clock, sleep=t.sleep)
    t.now += 1.5
    assert p.end(0)
    assert t.slept == [3.5]
    assert p.states()[:2] == ["done", "running"]


def test_ui_14_a_slow_step_does_not_wait() -> None:
    t = FakeTime()
    p = progress.Progress(min_seconds=5.0, clock=t.clock, sleep=t.sleep)
    t.now += 7.0
    assert p.end(0)
    assert t.slept == []


def test_ui_14_each_step_is_timed_from_when_the_one_before_ended() -> None:
    t = FakeTime()
    p = progress.Progress(min_seconds=5.0, clock=t.clock, sleep=t.sleep)
    p.end(0)  # waits 5.0
    t.now += 2.0
    p.end(1)  # 2 seconds shown, waits 3.0
    assert t.slept == [5.0, 3.0]


def test_ui_14_a_step_already_done_is_not_held_again() -> None:
    t = FakeTime()
    p = progress.Progress(min_seconds=5.0, clock=t.clock, sleep=t.sleep)
    p.end(2)
    assert not p.end(1)
    assert t.slept == [5.0]


def test_ui_14_the_handler_waits_before_the_step_is_marked_done() -> None:
    t = FakeTime()
    p = progress.Progress(min_seconds=5.0, clock=t.clock, sleep=t.sleep)
    p.finish(0)
    seen: list[tuple[int, list[float]]] = []
    with progress.listening(p, lambda: seen.append((p.done, list(t.slept)))):
        logging.getLogger(progress.ENDS[0][0]).handle(_canonical_line())
    # When the page is told, the wait is over and step 2 is done.
    assert seen == [(2, [5.0])]
