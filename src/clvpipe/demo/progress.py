"""Which step a synthetic build is in, read from the log lines Stage 1 already writes.

The Pipeline run page lists six steps and marks each as waiting, running, done or failed. A step
ends only when the pipeline itself logs that it ended: this module listens to the existing log
records of `clvpipe.stage1` and changes no pipeline code (backend lock, 9 December 2026). It
reads only which line was logged, never a number from it; the numbers on the page come from the
report after the run (UI-5). Nothing is timed or simulated, so the page claims no step before it
happened (3.3.5).

Basis: UI-3; UI-5; 3.3.5; `stage1/pipeline.py` (`run`, `_clean`).
"""

from __future__ import annotations

import logging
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

LISTENED = "clvpipe.stage1"


class Progress:
    """The state of the six steps: `done` steps have ended, the next one is running."""

    def __init__(self) -> None:
        self.done = 0
        self.failed = False

    def finish(self, step: int) -> None:
        """Mark every step up to `step` as ended; a step never goes back."""
        self.done = max(self.done, step + 1)

    def record(self, record: logging.LogRecord) -> bool:
        """End the step whose log line this is; return whether the state changed."""
        for name, template, first, step in ENDS:
            if record.name != name or record.msg != template:
                continue
            if first is not None and (not record.args or record.args[0] != first):
                continue
            before = self.done
            self.finish(step)
            return self.done != before
        return False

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
        if self.progress.record(record):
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
