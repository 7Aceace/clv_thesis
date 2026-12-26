"""Which step a synthetic build is in, read from the log lines Stage 1 already writes.

The Pipeline run page lists six steps and marks each as waiting, running, done or failed. A step
ends only when the pipeline itself logs that it ended: this module listens to the existing log
records of `clvpipe.stage1` and changes no pipeline code (the backend lock of SC-1). Nothing is
simulated, so the page claims no step before it happened (3.3.5).

Numbers are read from two lines only (UI-21 (2)): the two numbers of the line each rule logs
when it ends, `%s removed %d of %d rows` (`clean._record`), and the two of the line R4 logs when
it removes whole orders at or below 0 after SD-4 (`occasions.apply_r4_orders`), which it logs
only when it removes one. They are counts, never a row, key or username, and the page shows them
as they are and adds none. After a succeeded run the page takes each rule's count from the
report's `cleaning_ledger` in their place, and the number of whole orders from
`extras.r4_orders_removed` (`report_counts`), because the R4 rule line counts single lines only
and the ledger adds the lines of those orders. A failed run keeps the counts it logged.

The reading step also shows one sub-step, "Hash usernames". The pipeline hashes every username
inside the reading step and logs `canonical frame: %d rows, %d fields present` after it
(`canonical.to_canonical`), the line that ends the reading step, so that line ticks it
(`Progress.hash_state`). It has no hold of its own (UI-21 (1)).

So that the panel can follow, a step that ends is held: before it is marked done, the pipeline
waits until that step has been shown running for at least `MIN_STEP_SECONDS` (UI-14). The wait
happens inside the log handler, in the pipeline's own thread, so the pipeline waits for the
screen and the screen never runs ahead of the pipeline. A run takes longer by the waits; the
work it does and the run row it writes are unchanged. Only the records of the thread that
opened `listening` count: two browser sessions share the logger, and a run in one never ticks,
holds or counts on the other's page. They share its level too, so the level is lowered while
any run listens and put back only when the last one ends: a run that ends first never stops
the lines of the other, whose page would then tick no further step and could mark "Failed"
under an earlier step than the one that failed (issue 79).

The cleaning step also shows its five rules as sub-steps, each waiting, running, done or
failed: each rule logs its own line when it ends (`clean._record`), and a rule is held running
for `MIN_RULE_SECONDS` so it can be read. The rules of one run add up to the hold of the step,
so a run is about as long.

Basis: UI-3; UI-5; UI-14; UI-17 (2); UI-21 (1) and (2); 3.3.5; `stage1/pipeline.py` (`run`,
`_clean`); `stage1/clean.py`; `stage1/canonical.py`; `stage1/occasions.py`.
"""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable, Iterator, Mapping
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
# The line that ends the reading step, logged after every username is hashed; it ticks the
# "Hash usernames" sub-step (UI-21 (1)).
HASH_LINE = ("clvpipe.stage1.canonical", "canonical frame: %d rows, %d fields present")
READ_STEP = 1
# The line R4 logs when it removes whole orders at or below 0 after SD-4: rule, orders, lines.
R4_ORDER_LINE = (
    "clvpipe.stage1.occasions",
    "%s removed %d orders at or below 0 after SD-4 (%d lines)",
)
R4_RULE = "R4_non_positive"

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
        # Each rule's (removed, rows in) from its own log line, and R4's (orders, lines) from
        # the line that logs its whole orders (UI-21 (2)).
        self.counts: dict[str, tuple[int, int]] = {}
        self.r4_orders: tuple[int, int] | None = None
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

    def hash_state(self) -> str:
        """The state of the "Hash usernames" sub-step: that of the reading step it sits in.

        The line that ends the reading step ticks it (`HASH_LINE`); before that it runs, or has
        failed, with the reading step, since the pipeline hashes inside that step (UI-21 (1)).
        """
        if self.done > READ_STEP:
            return "done"
        if self.done < READ_STEP:
            return "waiting"
        return "failed" if self.failed else "running"

    @staticmethod
    def count_of(record: logging.LogRecord) -> tuple[str, int, int] | None:
        """(rule, removed, rows in) of a rule's own line, as the rule logged them, or None."""
        rule = Progress.rule_of(record)
        if rule is None or not isinstance(record.args, tuple) or len(record.args) != 3:
            return None
        return rule, int(record.args[1]), int(record.args[2])

    @staticmethod
    def r4_orders_of(record: logging.LogRecord) -> tuple[int, int] | None:
        """(orders, lines) of the line that logs the whole orders R4 removes, or None."""
        if (record.name, record.msg) != R4_ORDER_LINE or not isinstance(record.args, tuple):
            return None
        if len(record.args) != 3 or record.args[0] != R4_RULE:
            return None
        return int(record.args[1]), int(record.args[2])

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
    """Feeds one run's log records to its `Progress`, and no other run's.

    The `clvpipe.stage1` logger is one for the whole process, so while two browser sessions run
    Stage 1 at once, each handler also receives the other run's records. Each session runs its
    page, and with it the pipeline, in its own thread, and the pipeline starts no thread of its
    own, so a record from another thread is another run's: it is ignored before it can change a
    count, tick a step, hold the pipeline or redraw the page. `thread` is the identifier of the
    thread that runs this page, by default the one that makes the handler.
    """

    def __init__(
        self, progress: Progress, changed: Callable[[], None], thread: int | None = None
    ) -> None:
        super().__init__(logging.INFO)
        self.progress = progress
        self.changed = changed
        self.thread = threading.get_ident() if thread is None else thread

    def emit(self, record: logging.LogRecord) -> None:
        if record.thread != self.thread:
            return
        count = self.progress.count_of(record)
        if count is not None:
            self.progress.counts[count[0]] = (count[1], count[2])
        orders = self.progress.r4_orders_of(record)
        if orders is not None:
            self.progress.r4_orders = orders
            self.changed()
        rule = self.progress.rule_of(record)
        if rule is not None and self.progress.end_rule(rule):
            self.changed()
        step = self.progress.step_of(record)
        if step is not None and self.progress.end(step):
            self.changed()


def report_counts(
    report: Mapping[str, object],
) -> tuple[dict[str, tuple[int, int]], int | None]:
    """Each rule's (rows_removed, rows_in) from the report's `cleaning_ledger`, and the number
    of whole orders R4 removed, from `extras.r4_orders_removed`, or None where a field is absent.

    They replace the logged counts after a succeeded run. The report holds the number of those
    orders but not their lines. Nothing is computed: each value is a field as it stands.

    Basis: UI-5; UI-21 (2); `stage1/report.py` (`cleaning_ledger`, `extras`).
    """
    counts: dict[str, tuple[int, int]] = {}
    ledger = report.get("cleaning_ledger")
    for entry in ledger if isinstance(ledger, list) else []:
        if not isinstance(entry, Mapping):
            continue
        rule, removed, rows_in = (entry.get(k) for k in ("rule", "rows_removed", "rows_in"))
        if rule in RULES and _is_count(removed) and _is_count(rows_in):
            counts[str(rule)] = (int(removed), int(rows_in))
    extras = report.get("extras")
    orders = extras.get("r4_orders_removed") if isinstance(extras, Mapping) else None
    return counts, int(orders) if _is_count(orders) else None


def _is_count(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


class _Open:
    """The runs listening now, for the whole process, and the level found before the first.

    Two browser sessions running at once share the `clvpipe.stage1` logger and its level. The
    first `listening` block to open saves the level and lowers it, and only the last to close
    puts it back, so a run that ends never cuts off the lines of a run still going on.
    """

    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.handlers: list[_Handler] = []
        self.level = logging.NOTSET


_OPEN = _Open()


@contextmanager
def listening(progress: Progress, changed: Callable[[], None]) -> Iterator[None]:
    """Feed the log records of Stage 1 to `progress` while the block runs, then stop.

    Only the records logged in the thread that opens the block count, so a run in another
    browser session at the same time changes nothing here (`_Handler`). The logger's level is
    lowered to INFO while any run listens and put back when the last one ends (`_Open`), so
    nothing else changes and a run that ends first never stops the lines of another (issue
    79); the handler is removed even when the run raises, by a new list of handlers, so a
    line another run is logging at that moment still reaches that run's handler.

    Basis: UI-14; UI-17 (2); UI-21 (2).
    """
    logger = logging.getLogger(LISTENED)
    handler = _Handler(progress, changed, threading.get_ident())
    with _OPEN.lock:
        if not _OPEN.handlers:
            _OPEN.level = logger.level
            if logger.getEffectiveLevel() > logging.INFO:
                logger.setLevel(logging.INFO)
        _OPEN.handlers.append(handler)
        logger.addHandler(handler)
    try:
        yield
    finally:
        with _OPEN.lock:
            # A new list, not `removeHandler`: another run's log call may be walking the old
            # list, waiting inside this run's handler, and a list that shrinks in place under
            # it skips that run's own handler for the line (Ayes, pull request 81).
            logger.handlers = [h for h in logger.handlers if h is not handler]
            _OPEN.handlers.remove(handler)
            if not _OPEN.handlers:
                logger.setLevel(_OPEN.level)
