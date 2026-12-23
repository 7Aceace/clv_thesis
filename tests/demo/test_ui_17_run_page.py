"""The Pipeline run page as changed on 11 December 2026: the rules as sub-steps, the states.

Under the cleaning step each rule has its own state, read from the line each rule logs when it
ends; each rule is held running for `MIN_RULE_SECONDS`. A made-up clock stands
in for time, as in `test_ui_14_step_hold.py`.

Basis: UI-3; UI-14; `demo/progress.py`; `stage1/clean.py`.
"""

from __future__ import annotations

import logging

from clvpipe.demo import __main__ as demo_main
from clvpipe.demo import app, progress
from clvpipe.stage1 import clean


class FakeTime:
    def __init__(self) -> None:
        self.now = 100.0
        self.slept: list[float] = []

    def clock(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


def _rule_line(rule: str) -> logging.LogRecord:
    name, template = progress.RULE_LINE
    return logging.LogRecord(name, logging.INFO, __file__, 1, template, (rule, 3, 10), None)


def _cleaning(t: FakeTime, rule_seconds: float = 1.0) -> progress.Progress:
    p = progress.Progress(
        min_seconds=0.0, clock=t.clock, sleep=t.sleep, min_rule_seconds=rule_seconds
    )
    p.end(1)  # the build and the read have ended: the cleaning step runs
    return p


def test_ui_17_the_rules_are_those_the_pipeline_logs() -> None:
    assert (*(rule for rule, _f in clean.RULES), "R5_outside_months") == progress.RULES
    assert progress.RULE_LINE[1] == "%s removed %d of %d rows"
    assert progress.STEPS[progress.CLEAN_STEP][0] == "clean"


def test_ui_17_the_rules_wait_before_cleaning_and_are_done_after_it() -> None:
    p = progress.Progress(min_seconds=0.0, min_rule_seconds=0.0)
    assert p.rule_states() == ["waiting"] * 5
    p.end(0)
    assert p.rule_states() == ["waiting"] * 5
    p.end(1)
    assert p.rule_states() == ["running"] + ["waiting"] * 4
    p.end(2)
    assert p.rule_states() == ["done"] * 5


def test_ui_17_each_logged_rule_is_done_and_the_next_runs() -> None:
    t = FakeTime()
    p = _cleaning(t)
    for i, rule in enumerate(progress.RULES):
        assert p.end_rule(p.rule_of(_rule_line(rule)))
        assert p.rule_states()[: i + 1] == ["done"] * (i + 1)
        assert p.rule_states()[i + 1 : i + 2] == ["running"][: 5 - i - 1]
    assert p.rule_states() == ["done"] * 5


def test_ui_17_a_failure_marks_the_running_rule() -> None:
    p = _cleaning(FakeTime(), rule_seconds=0.0)
    p.end_rule("R1_unattributed")
    p.failed = True
    assert p.rule_states() == ["done", "failed", "waiting", "waiting", "waiting"]


def test_ui_17_a_fast_rule_is_held_and_never_goes_back() -> None:
    t = FakeTime()
    p = _cleaning(t)
    t.now += 0.25
    p.end_rule("R1_unattributed")
    assert t.slept == [0.75]
    assert not p.end_rule("R1_unattributed")
    assert t.slept == [0.75]


def test_ui_17_the_handler_shows_each_rule_then_ends_the_step() -> None:
    t = FakeTime()
    p = _cleaning(t, rule_seconds=0.0)
    seen: list[int] = []
    handler = progress._Handler(p, lambda: seen.append(p.rule_states().count("done")))
    for rule in progress.RULES:
        handler.emit(_rule_line(rule))
    assert seen == [1, 2, 3, 4, 5, 5]  # each rule, then the end of the step
    assert p.states()[:4] == ["done", "done", "done", "running"]


def test_ui_17_a_line_of_another_logger_names_no_rule() -> None:
    other = logging.LogRecord(
        "clvpipe.stage1.read", logging.INFO, __file__, 1, progress.RULE_LINE[1], ("R1", 1, 2), None
    )
    assert progress.Progress.rule_of(other) is None


def test_ui_17_done_waiting_and_failed_are_plain_text_running_keeps_its_pill() -> None:
    assert app.STEP_BADGES["done"] == ("cid-state cid-state-done", "Done")
    assert app.STEP_BADGES["waiting"] == ("cid-state cid-state-wait", "Waiting")
    # Failed is plain bold text like Done, in red (14 December 2026).
    assert app.STEP_BADGES["failed"] == ("cid-state cid-state-fail", "Failed")
    assert app.RULE_MARKS["failed"] == ("cid-state cid-state-fail", "Failed")
    assert app.STEP_BADGES["running"][0].startswith("cid-badge")


def test_ui_17_the_live_card_says_one_sentence() -> None:
    assert app.RUN_LIVE_TEXT == "Each step is marked done when the pipeline logs that it ended."
    assert set(app.RULE_WORDS) == set(progress.RULES)


def test_ui_17_a_rule_shows_a_mark_not_a_word_and_says_its_state() -> None:
    assert set(app.RULE_MARKS) == set(app.STEP_BADGES) == set(app.RULE_STATE_WORDS)
    assert "<svg" in app.RULE_MARKS["done"][1]
    assert app.RULE_MARKS["waiting"][1] == "..."
    assert app.RULE_MARKS["running"][1].count("<span>.</span>") == 3


def test_ui_17_the_theme_colour_is_the_blue_of_the_step_bar() -> None:
    # A focused or open dropdown is drawn in the theme's primary colour (14 December 2026).
    assert f"--theme.primaryColor={app.BLUE}" in demo_main.FLAGS
