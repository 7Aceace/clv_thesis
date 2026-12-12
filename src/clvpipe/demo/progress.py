"""Which step a synthetic build is in, read from the log lines Stage 1 already writes.

The Pipeline run page lists six steps and marks each as waiting, running, done or failed. A step
ends only when the pipeline itself logs that it ended: this module listens to the existing log
records of `clvpipe.stage1` and changes no pipeline code (the backend lock of SC-1). It
reads only which line was logged, never a number from it; the numbers on the page come from the
report after the run (UI-5). Nothing is simulated, so the page claims no step before it
happened (3.3.5).

So that the panel can follow, a step that ends is held: before it is marked done, the pipeline
waits until that step has been shown running for at least `MIN_STEP_SECONDS` (UI-14). The wait
happens inside the log handler, in the pipeline's own thread, so the pipeline waits for the
screen and the screen never runs ahead of the pipeline. A run takes longer by the waits; the
work it does and the run row it writes are unchanged.

The cleaning step also shows its five rules as sub-steps, each waiting, running, done or
failed: each rule logs its own line when it ends (`clean._record`), and a rule is held running
for `MIN_RULE_SECONDS` so it can be read. The rules of one run add up to the hold of the step,
so a run is about as long.

Basis: UI-3; UI-5; UI-14; UI-17; 3.3.5; `stage1/pipeline.py` (`run`, `_clean`); `stage1/clean.py`.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager

# (key, label) in the order `stage1.pipeline.run` works.
STEPS: tuple[tuple[str, str], ...] = (
    ("build", "Build the synthetic export"),
    ("read", "Start the run and read the export"),
    ("clean", "Clean with rules R1 to R5 and count the orders"),
    ("splits", "Find the complete months and build the splits"),
    ("report", "Write the report"),
    ("checks", "Run the post-run checks"),
)

# The log line that ends a step: (logger, message template, first argument or None, step).
# The templates are those of the modules named; a line that matches none changes nothing.
ENDS: tuple[tuple[str, str, str | None, int], ...] = (
    ("clvpipe.stage1.canonical", "canonical frame: %d rows, %d fields present", None, 1),
    ("clvpipe.stage1.clean", "%s removed %d of %d rows", "R5_outside_months", 2),
    ("clvpipe.stage1.splits", "%s: tier %s, main rows %s", None, 3),
    ("clvpipe.stage1.report", "%s: Stage 1 report written, %d splits", None, 4),
)

# The rules in the order `clean.apply_rules` and `clean.apply_r5` apply them, and the line
# each logs when it ends (`clean._record`).
RULES: tuple[str, ...] = (
    "R1_unattributed",
    "R2_status",
    "R3_duplicate",
    "R4_non_positive",
    "R5_outside_months",
)
RULE_LINE = ("clvpipe.stage1.clean", "%s removed %d of %d rows")
CLEAN_STEP = 2

LISTENED = "clvpipe.stage1"
# The least time a step is shown running before it is marked done (UI-14). The tests set it
# to 0 (`tests/demo/conftest.py`).
MIN_STEP_SECONDS = 5.0
# The least time a rule is named as running; the tests set it to 0 too.
MIN_RULE_SECONDS = 1.0


class Progress:
    """The state of the six steps: `done` steps have ended, the next one is running."""

    def __init__(
        self,
        min_seconds: float | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        min_rule_seconds: float | None = None,
    ) -> None:
        self.done = 0
        self.failed = False
        self.rules = 0
        self.min_seconds = MIN_STEP_SECONDS if min_seconds is None else min_seconds
        self.min_rule_seconds = MIN_RULE_SECONDS if min_rule_seconds is None else min_rule_seconds
        self._clock = clock
        self._sleep = sleep
        self._since = clock()
        self._rule_since = self._since

    def finish(self, step: int) -> None:
        """Mark every step up to `step` as ended; a step never goes back."""
        before = self.done
        self.done = max(self.done, step + 1)
        if self.done != before:
            self._since = self._clock()
            self._rule_since = self._since

    def hold(self) -> None:
        """Wait until the running step has been shown for `min_seconds` (UI-14)."""
        left = self.min_seconds - (self._clock() - self._since)
        if left > 0:
            self._sleep(left)

    def end(self, step: int) -> bool:
        """Hold, then mark every step up to `step` as ended; return whether the state changed.

        A step already marked done is not held again.
        """
        if step + 1 <= self.done:
            return False
        self.hold()
        self.finish(step)
        return True

    def end_rule(self, rule: str) -> bool:
        """Hold the rule now running for `min_rule_seconds`, then mark it done.

        Returns whether the rule states changed; a rule never goes back.
        """
        n = RULES.index(rule) + 1
        if n <= self.rules:
            return False
        left = self.min_rule_seconds - (self._clock() - self._rule_since)
        if left > 0:
            self._sleep(left)
        self.rules = n
        self._rule_since = self._clock()
        return True

    def rule_states(self) -> list[str]:
        """One of "done", "running", "failed" or "waiting" per rule, as for the steps.

        Before the cleaning step every rule waits and after it every rule is done; while it
        runs, the rules logged are done and the next one runs, or failed if the run failed.
        """
        if self.done > CLEAN_STEP:
            return ["done"] * len(RULES)
        if self.done < CLEAN_STEP:
            return ["waiting"] * len(RULES)
        out: list[str] = []
        for i in range(len(RULES)):
            if i < self.rules:
                out.append("done")
            elif i == self.rules:
                out.append("failed" if self.failed else "running")
            else:
                out.append("waiting")
        return out

    @staticmethod
    def rule_of(record: logging.LogRecord) -> str | None:
        """The rule whose end this log line is, or None."""
        if (record.name, record.msg) != RULE_LINE or not record.args:
            return None
        rule = record.args[0]
        return rule if rule in RULES else None

    @staticmethod
    def step_of(record: logging.LogRecord) -> int | None:
        """The step whose end this log line is, or None."""
        for name, template, first, step in ENDS:
            if record.name != name or record.msg != template:
                continue
            if first is not None and (not record.args or record.args[0] != first):
                continue
            return step
        return None

    def record(self, record: logging.LogRecord) -> bool:
        """End the step whose log line this is, without holding; return whether it changed."""
        step = self.step_of(record)
        if step is None:
            return False
        before = self.done
        self.finish(step)
        return self.done != before

    def states(self) -> list[str]:
        """One of "done", "running", "failed" or "waiting" per step."""
        out: list[str] = []
        for i in range(len(STEPS)):
            if i < self.done:
                out.append("done")
            elif i == self.done:
                out.append("failed" if self.failed else "running")
            else:
                out.append("waiting")
        return out


class _Handler(logging.Handler):
    def __init__(self, progress: Progress, changed: Callable[[], None]) -> None:
        super().__init__(logging.INFO)
        self.progress = progress
        self.changed = changed

    def emit(self, record: logging.LogRecord) -> None:
        rule = self.progress.rule_of(record)
        if rule is not None and self.progress.end_rule(rule):
            self.changed()
        step = self.progress.step_of(record)
        if step is not None and self.progress.end(step):
            self.changed()


@contextmanager
def listening(progress: Progress, changed: Callable[[], None]) -> Iterator[None]:
    """Feed the log records of Stage 1 to `progress` while the block runs, then stop.

    The logger's level is lowered to INFO for the block only and restored after, so nothing
    else changes; the handler is removed even when the run raises.
    """
    logger = logging.getLogger(LISTENED)
    handler = _Handler(progress, changed)
    level = logger.level
    logger.addHandler(handler)
    if logger.getEffectiveLevel() > logging.INFO:
        logger.setLevel(logging.INFO)
    try:
        yield
    finally:
        logger.removeHandler(handler)
        logger.setLevel(level)
