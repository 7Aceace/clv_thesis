"""UI-21 points (1) and (2) on the Pipeline run page: the hash sub-step and the rule counts.

The unit tests feed made-up log records to `progress.Progress`. The page tests press the build
button through `streamlit.testing.v1.AppTest` in a temporary demo folder and compare the page
with the log lines the pipeline wrote and with the report's `cleaning_ledger`.

Neither seed 7 nor seed 11 makes an order at or below 0 after SD-4, so R4 removes no whole
order there. For that case the test loads the real S1.2 builder and gives one made-up order,
the builder's own `syn_voucher` order of three lines, a seller voucher of PHP 100,000 on each
of its lines; the real pipeline then removes it under R4 (`occasions.apply_r4_orders`). A run
that fails is made by a test patch that raises, never by a change to pipeline code.

Two runs at once, as two browser tabs, are two threads that each open `progress.listening`
(issue 79): the page draws `Progress.states` and `Progress.rule_states`, so those are what the
two-run tests check. The page tests record each row the page draws, while the run goes on and
after it, by wrapping `streamlit.markdown`.

Basis: UI-5; UI-14; UI-17; UI-21 (1) and (2); 3.3.5; `demo/progress.py`; `stage1/canonical.py`;
`stage1/clean.py`; `stage1/occasions.py`.
"""

from __future__ import annotations

import contextlib
import inspect
import json
import logging
import queue
import re
import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest
import streamlit
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.core import registry
from clvpipe.demo import app, progress, source
from clvpipe.stage1 import canonical, clean, occasions, pseudonymize

APP = str(Path(source.__file__).with_name("app.py"))
FAKE = registry.GitState(commit="c" * 40, dirty=False)
TIMEOUT = 300
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
R4 = "R4_non_positive"
VOUCHER_BUYER = "syn_voucher"  # a three-line order the S1.2 builder always writes


def _record(name: str, msg: str, *args: object) -> logging.LogRecord:
    return logging.LogRecord(name, logging.INFO, __file__, 1, msg, args, None)


def _n(value: int) -> str:
    return f"{value:,}"


# ---------------------------------------------------------------------------------------------
# progress.py, with made-up log records


def test_ui_21_the_hash_and_r4_order_lines_are_those_the_pipeline_logs() -> None:
    assert (canonical.log.name, progress.ENDS[0][1]) == progress.HASH_LINE
    assert f'log.info("{progress.HASH_LINE[1]}"' in inspect.getsource(canonical.to_canonical)
    # The hash happens before the line is logged, in the same function (UI-21 (1)).
    body = inspect.getsource(canonical.to_canonical)
    assert body.index("pseudonymize.hash_usernames(") < body.index(progress.HASH_LINE[1])
    assert progress.R4_ORDER_LINE[0] == occasions.log.name
    assert f'"{progress.R4_ORDER_LINE[1]}"' in inspect.getsource(occasions.apply_r4_orders)
    assert (clean.log.name, "%s removed %d of %d rows") == progress.RULE_LINE


def test_ui_21_a_rule_line_gives_its_two_numbers_and_the_r4_order_line_its_two() -> None:
    rule = _record(*progress.RULE_LINE, "R2_status", 117, 1796)
    assert progress.Progress.count_of(rule) == ("R2_status", 117, 1796)
    order = _record(*progress.R4_ORDER_LINE, R4, 2, 5)
    assert progress.Progress.r4_orders_of(order) == (2, 5)
    # Another logger with the same words, or another rule name, gives nothing.
    assert progress.Progress.count_of(_record("clvpipe.stage2.fit", rule.msg, *rule.args)) is None
    assert progress.Progress.count_of(_record(*progress.RULE_LINE, "R9", 1, 2)) is None
    assert (
        progress.Progress.r4_orders_of(_record("clvpipe.stage1.clean", order.msg, R4, 2, 5)) is None
    )

    p = progress.Progress(min_seconds=0.0, min_rule_seconds=0.0)
    p.end(1)
    seen: list[object] = []
    handler = progress._Handler(p, lambda: seen.append(p.r4_orders))
    handler.emit(_record(*progress.RULE_LINE, "R1_unattributed", 1, 1797))
    handler.emit(_record(*progress.RULE_LINE, R4, 1, 1618))
    handler.emit(order)
    assert p.counts == {"R1_unattributed": (1, 1797), R4: (1, 1618)}
    assert p.r4_orders == (2, 5)
    assert seen[-1] == (2, 5)  # the order line redraws the page


def test_ui_21_the_hash_waits_runs_with_the_reading_step_and_ticks_with_it() -> None:
    p = progress.Progress(min_seconds=0.0, min_rule_seconds=0.0)
    assert p.hash_state() == "waiting"
    p.end(0)
    assert p.hash_state() == "running"
    p.failed = True
    assert p.hash_state() == "failed"
    p.failed = False
    assert p.record(_record(*progress.HASH_LINE, 10, 5))
    assert p.hash_state() == "done"
    assert p.rule_states()[0] == "running"


def test_ui_21_report_counts_come_from_cleaning_ledger_and_extras() -> None:
    report = {
        "cleaning_ledger": [
            {"rule": "R1_unattributed", "seq": 1, "rows_in": 10, "rows_removed": 1, "rows_out": 9},
            {"rule": R4, "seq": 4, "rows_in": 9, "rows_removed": 4, "rows_out": 5},
        ],
        "extras": {"r4_orders_removed": 1},
    }
    assert progress.report_counts(report) == ({"R1_unattributed": (1, 10), R4: (4, 9)}, 1)
    assert progress.report_counts({}) == ({}, None)
    assert progress.report_counts({"cleaning_ledger": "x", "extras": None}) == ({}, None)


def test_ui_21_another_runs_lines_change_nothing() -> None:
    """Two runs at once share the `clvpipe.stage1` logger; each page keeps to its own run.

    Run A listens in this thread. Run B, in another thread, logs a hash line, a rule line and
    R4's order line, as a second browser tab would. A's counts, steps and rules stay as they
    were, A holds nothing and its page is not redrawn. A line of A's own still counts.
    (Andre, pull request 78, comment of 24 December 2026.)
    """
    slept: list[float] = []
    redraws: list[int] = []
    p = progress.Progress(min_seconds=5.0, min_rule_seconds=1.0, sleep=slept.append)

    def other_run() -> None:
        logging.getLogger(progress.HASH_LINE[0]).info(progress.HASH_LINE[1], 10, 5)
        rule_logger = logging.getLogger(progress.RULE_LINE[0])
        rule_logger.info(progress.RULE_LINE[1], "R1_unattributed", 243007, 1067371)
        logging.getLogger(progress.R4_ORDER_LINE[0]).info(progress.R4_ORDER_LINE[1], R4, 2, 5)

    with progress.listening(p, lambda: redraws.append(p.done)):
        other = threading.Thread(target=other_run)
        other.start()
        other.join()
        assert p.counts == {}
        assert p.r4_orders is None
        assert (p.done, p.rules) == (0, 0)
        assert slept == []
        assert redraws == []
        logging.getLogger(progress.RULE_LINE[0]).info(
            progress.RULE_LINE[1], "R1_unattributed", 1, 1797
        )
    assert p.counts == {"R1_unattributed": (1, 1797)}
    assert p.rules == 1
    assert redraws == [0]


# ---------------------------------------------------------------------------------------------
# Two runs at once, where one ends while the other still runs (issue 79)

START_LEVEL = logging.WARNING


@pytest.fixture
def start_level() -> Iterator[logging.Logger]:
    """`clvpipe.stage1` at WARNING before the runs, so INFO lines arrive only while it is
    lowered, whatever level another test left it at."""
    logger = logging.getLogger(progress.LISTENED)
    saved = logger.level
    logger.setLevel(START_LEVEL)
    try:
        yield logger
    finally:
        logger.setLevel(saved)


class _OtherRun:
    """Run B, as a second browser tab: it listens in a thread of its own and does each job it is
    handed in that thread, one at a time, so its log lines come from its own thread."""

    def __init__(self, p: progress.Progress) -> None:
        self.p = p
        self._jobs: queue.Queue[Callable[[], None] | None] = queue.Queue()
        self._done: queue.Queue[None] = queue.Queue()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        try:
            with progress.listening(self.p, lambda: None):
                self._done.put(None)
                while (job := self._jobs.get()) is not None:
                    job()
                    self._done.put(None)
        except RuntimeError:
            self.p.failed = True  # as `app._step_run` marks a run that raised
        self._done.put(None)

    def open(self) -> None:
        self._thread.start()
        self._done.get(timeout=10)

    def do(self, job: Callable[[], None]) -> None:
        self._jobs.put(job)
        self._done.get(timeout=10)

    def close(self) -> None:
        self._jobs.put(None)
        self._done.get(timeout=10)
        self._thread.join(timeout=10)

    def fail(self) -> None:
        def refuse() -> None:
            raise RuntimeError("made-up failure at R5")

        self._jobs.put(refuse)
        self._done.get(timeout=10)
        self._thread.join(timeout=10)


def _log_rule(rule: str, removed: int, rows_in: int) -> None:
    logging.getLogger(progress.RULE_LINE[0]).info(progress.RULE_LINE[1], rule, removed, rows_in)


def _log_hash() -> None:
    logging.getLogger(progress.HASH_LINE[0]).info(progress.HASH_LINE[1], 1797, 30)


def _quick() -> progress.Progress:
    return progress.Progress(min_seconds=0.0, min_rule_seconds=0.0)


def test_ui_21_a_run_keeps_its_lines_when_another_run_ends_first(start_level) -> None:
    b = _quick()
    other = _OtherRun(b)
    with progress.listening(_quick(), lambda: None):
        other.open()
    # A has ended; B still runs, and its next rule line counts and ticks R1.
    other.do(lambda: b.end(0))
    other.do(_log_hash)
    other.do(lambda: _log_rule("R1_unattributed", 1, 1797))
    other.close()
    assert b.counts == {"R1_unattributed": (1, 1797)}
    assert b.rules == 1
    assert b.hash_state() == "done"


@pytest.mark.parametrize("first", ["A", "B"])
def test_ui_21_the_level_is_back_to_its_start_after_both_runs(start_level, first) -> None:
    other = _OtherRun(_quick())
    seen: list[int] = []  # the level while both run, then while the one left still runs
    with progress.listening(_quick(), lambda: None):
        other.open()
        seen.append(start_level.getEffectiveLevel())
        if first == "B":
            other.close()
            seen.append(start_level.getEffectiveLevel())
    if first == "A":
        seen.append(start_level.getEffectiveLevel())
        other.close()
    assert seen == [logging.INFO, logging.INFO]
    assert start_level.level == START_LEVEL
    assert not any(isinstance(h, progress._Handler) for h in start_level.handlers)


def test_ui_21_a_run_that_fails_after_another_ended_marks_the_step_that_failed(
    start_level,
) -> None:
    b = _quick()
    other = _OtherRun(b)
    with progress.listening(_quick(), lambda: None):
        other.open()
    other.do(lambda: b.end(0))
    other.do(_log_hash)
    counts = {"R1_unattributed": (1, 1797), "R2_status": (117, 1796)}
    counts |= {"R3_duplicate": (61, 1679), R4: (1, 1618)}
    for rule, (removed, rows_in) in counts.items():
        other.do(
            lambda rule=rule, removed=removed, rows_in=rows_in: _log_rule(rule, removed, rows_in)
        )
    other.fail()
    # Ayes's repro on 9616f0f showed "Hash usernames: Failed" with R1 to R5 waiting.
    assert b.failed
    assert b.states() == ["done", "done", "failed", "waiting", "waiting", "waiting"]
    assert b.hash_state() == "done"
    assert b.rule_states() == ["done"] * 4 + ["failed"]
    assert b.counts == counts


def test_ui_21_a_line_is_not_lost_when_another_run_ends_while_it_is_logged(start_level) -> None:
    """A holds its hash line while B logs a rule line, then A fails: B's line still arrives.

    B's log call waits inside A's handler, which A's hold keeps busy, while it walks the
    logger's list of handlers; A then ends and takes its handler off that list. Taken off in
    place, the list B is walking shrinks under it and B's own handler is skipped (Ayes, pull
    request 81, comment of 25 December 2026).
    """
    holding = threading.Event()

    def hold(_seconds: float) -> None:
        holding.set()
        time.sleep(0.2)  # long enough for B to be waiting inside A's handler

    a = progress.Progress(min_seconds=5.0, min_rule_seconds=0.0, sleep=hold)
    a.done = 1
    opened = threading.Event()
    go = threading.Event()

    def run_a() -> None:
        with contextlib.suppress(RuntimeError), progress.listening(a, lambda: None):
            opened.set()
            go.wait(timeout=10)
            _log_hash()
            raise RuntimeError("made-up failure after a held line")

    thread = threading.Thread(target=run_a, daemon=True)
    thread.start()
    assert opened.wait(timeout=10)
    b = _quick()
    b.done = 2
    with progress.listening(b, lambda: None):
        go.set()
        assert holding.wait(timeout=10)
        _log_rule("R1_unattributed", 1, 1797)
        thread.join(timeout=10)
    assert b.counts == {"R1_unattributed": (1, 1797)}


# ---------------------------------------------------------------------------------------------
# The page, through AppTest


def _voucher_builder() -> ModuleType:
    """The real S1.2 builder, with a seller voucher above the value of one made-up order."""
    module = _REAL_BUILDER()
    rows = module._Builder.rows

    def with_voucher(self, o: dict, status_text: str | None = None) -> list[dict]:
        out = rows(self, o, status_text)
        if o["username"] == VOUCHER_BUYER:
            for row in out:
                row["Seller Voucher(PHP)"] = 100000.0
        return out

    module._Builder.rows = with_voucher
    return module


_REAL_BUILDER = source._builder


class _Lines(logging.Handler):
    """Keeps the rule lines and the R4 order line the pipeline logs during a run."""

    def __init__(self) -> None:
        super().__init__(logging.INFO)
        self.rules: dict[str, tuple[int, int]] = {}
        self.r4_orders: tuple[int, int] | None = None

    def emit(self, record: logging.LogRecord) -> None:
        count = progress.Progress.count_of(record)
        if count is not None:
            self.rules[count[0]] = (count[1], count[2])
        orders = progress.Progress.r4_orders_of(record)
        if orders is not None:
            self.r4_orders = orders


def _run_page(base: Path, seed: int, patches: dict[tuple[object, str], object]) -> SimpleNamespace:
    """Press the build button with `seed` and return the page, its redraws and the log lines.

    `snapshots` holds, for each redraw of the live steps, the hash sub-step's state and the
    five rule states, in the order the page drew them. `live` holds each markdown block the
    page drew during the run, before it read the report (`progress.report_counts`), in order.
    """
    data = base / "demo-data"
    data.mkdir()
    snapshots: list[tuple[str, tuple[str, ...]]] = []
    hash_state = progress.Progress.hash_state

    def spy(self: progress.Progress) -> str:
        state = hash_state(self)
        snapshots.append((state, tuple(self.rule_states())))
        return state

    live: list[str] = []
    reported: list[bool] = []
    markdown, report_counts = streamlit.markdown, progress.report_counts

    def drawn(body: object, *args: object, **kwargs: object) -> object:
        if not reported:
            live.append(str(body))
        return markdown(body, *args, **kwargs)

    def read_report(report: dict) -> object:
        reported.append(True)
        return report_counts(report)

    lines = _Lines()
    logger = logging.getLogger(progress.LISTENED)
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    logger.addHandler(lines)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(data))
            patch.setenv("CLV_SECRETS_DIR", str(base / "demo-secrets"))
            patch.delenv("CLV_CUSTODIAN", raising=False)
            patch.setattr(registry, "git_state", lambda: FAKE)
            patch.setattr(progress.Progress, "hash_state", spy)
            patch.setattr(streamlit, "markdown", drawn)
            patch.setattr(progress, "report_counts", read_report)
            for (target, name), value in patches.items():
                patch.setattr(target, name, value)
            at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
            live.clear()  # the build page, before the button is pressed
            at.number_input(key="seed").set_value(seed)
            at.button(key="build").click().run()
            text = _markdown(at)
            snapshots_of_run = list(snapshots)
            live_of_run = list(live)
            # A rerun of the page: a new session that opens the Pipeline run page with no
            # pending work, so it draws from the report only (UI-21 (2)).
            again = AppTest.from_file(APP, default_timeout=TIMEOUT)
            again.session_state["step"] = 5
            again.run()
    finally:
        logger.removeHandler(lines)
        for name, value in saved:
            st_config.set_option(name, value)
    report_path = data / "public" / "synthetic" / "reports" / "stage1_run.json"
    report = json.loads(report_path.read_text(encoding="utf-8")) if report_path.is_file() else None
    return SimpleNamespace(
        at=at,
        text=text,
        again=again,
        again_text=_markdown(again),
        snapshots=snapshots_of_run,
        live=live_of_run,
        lines=lines,
        report=report,
    )


def _markdown(at: AppTest) -> str:
    return "\n".join(str(e.value) for e in at.markdown)


def _name_span(name: str) -> str:
    return f'<span class="cid-rule-name">{name}</span>'


def _row(at: AppTest, name: str) -> str:
    """The markdown block of one sub-step row of the run page, by its name."""
    found = [str(e.value) for e in at.markdown if _name_span(name) in str(e.value)]
    assert len(found) == 1, name
    return found[0]


def _live_rows(page: SimpleNamespace, name: str) -> list[str]:
    """Each block the page drew for one sub-step row while the run went on, in order."""
    return [body for body in page.live if _name_span(name) in body]


def _state_of(row: str) -> str:
    """The state a drawn sub-step row shows, from its class `cid-rule-<state>`."""
    found = re.search(r'class="cid-rule cid-rule-(\w+)', row)
    assert found is not None, row
    return found.group(1)


def _removed(removed: int, rows_in: int) -> str:
    return app.REMOVED_TEXT.format(removed=_n(removed), rows_in=_n(rows_in))


def _ledger(report: dict) -> dict[str, tuple[int, int]]:
    return {e["rule"]: (e["rows_removed"], e["rows_in"]) for e in report["cleaning_ledger"]}


@pytest.fixture(scope="module", params=[7, 11])
def seeded(request, tmp_path_factory) -> SimpleNamespace:
    return _run_page(tmp_path_factory.mktemp(f"ui_21_seed_{request.param}"), request.param, {})


@pytest.fixture(scope="module")
def whole_order(tmp_path_factory) -> SimpleNamespace:
    patches = {(source, "_builder"): _voucher_builder}
    return _run_page(tmp_path_factory.mktemp("ui_21_r4"), 7, patches)


def test_ui_21_the_hash_ticks_before_r1(seeded) -> None:
    assert not seeded.at.exception
    hash_done = [i for i, (state, _rules) in enumerate(seeded.snapshots) if state == "done"]
    r1_done = [i for i, (_state, rules) in enumerate(seeded.snapshots) if rules[0] == "done"]
    assert hash_done and r1_done
    assert hash_done[0] < r1_done[0]
    # Drawn ticked while R1 still runs, and never unticked after.
    assert seeded.snapshots[hash_done[0]][1][0] == "running"
    assert hash_done == list(range(hash_done[0], len(seeded.snapshots)))
    # The row the page drew, not only the state it was given (Ayes, pull request 78): waiting
    # before the build ends, then running, then done for good, and first drawn done in a
    # redraw where R1 still runs.
    drawn = [_state_of(row) for row in _live_rows(seeded, app.HASH_LABEL)]
    assert drawn[0] == "waiting"
    first = drawn.index("done")
    assert "running" in drawn[:first]
    assert set(drawn[:first]) <= {"waiting", "running"}
    assert drawn[first:] == ["done"] * (len(drawn) - first)
    after = seeded.live[seeded.live.index(_live_rows(seeded, app.HASH_LABEL)[first]) :]
    r1 = next(body for body in after if _name_span("R1_unattributed") in body)
    assert _state_of(r1) == "running"
    row = _row(seeded.at, app.HASH_LABEL)
    assert app.HASH_WORDS in row
    assert "cid-rule-done" in row
    assert app.HASH_LABEL == "Hash usernames"
    assert app.HASH_WORDS == "each username becomes a keyed hash"


def test_ui_21_counts_equal_the_cleaning_ledger(seeded) -> None:
    assert not seeded.at.exception
    ledger = _ledger(seeded.report)
    assert set(ledger) == set(progress.RULES)
    for at in (seeded.at, seeded.again):
        for rule, (removed, rows_in) in ledger.items():
            assert _removed(removed, rows_in) in _row(at, rule), rule
    # Neither seed removes a whole order, so R4 has no second line.
    assert seeded.report["extras"]["r4_orders_removed"] == 0
    assert "whole orders" not in seeded.text
    assert "whole orders" not in seeded.again_text


def test_ui_21_a_succeeded_run_draws_the_counts_while_it_goes_on(seeded) -> None:
    """Every rule row drawn done during the run shows the count its own line logged, before
    the report replaces it (Ayes, pull request 78: no test covered the live counts)."""
    assert not seeded.at.exception
    assert seeded.report is not None
    for rule in progress.RULES:
        done = [row for row in _live_rows(seeded, rule) if _state_of(row) == "done"]
        assert done, rule
        for row in done:
            assert _removed(*seeded.lines.rules[rule]) in row, rule
        for row in _live_rows(seeded, rule):
            if _state_of(row) != "done":
                assert "cid-rule-count" not in row, rule


def test_ui_21_a_run_that_fails_while_reading_never_ticks_the_hash(tmp_path) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("made-up failure while reading")

    page = _run_page(tmp_path, 7, {(pseudonymize, "hash_usernames"): refuse})
    assert not page.at.exception
    assert page.snapshots
    assert all(state != "done" for state, _rules in page.snapshots)
    row = _row(page.at, app.HASH_LABEL)
    assert "cid-rule-done" not in row and "cid-rule-failed" in row
    assert all(rules == ("waiting",) * 5 for _state, rules in page.snapshots)
    assert "removed" not in "".join(_row(page.at, rule) for rule in progress.RULES)
    assert "source: raw_rows" not in page.text


def test_ui_21_a_whole_r4_order_shows_the_ledger_count_and_the_report_line(whole_order) -> None:
    page = whole_order
    assert not page.at.exception
    orders = page.report["extras"]["r4_orders_removed"]
    assert orders == 1
    assert page.lines.r4_orders is not None and page.lines.r4_orders[0] == orders
    ledger = _ledger(page.report)
    # The ledger's R4 count holds the lines of the whole order, the logged line does not.
    assert ledger[R4][0] == page.lines.rules[R4][0] + page.lines.r4_orders[1]
    row = _row(page.at, R4)
    assert _removed(*ledger[R4]) in row
    assert app.R4_REPORT_TEXT.format(orders=_n(orders)) in row
    assert "more lines" not in row
    for rule, (removed, rows_in) in ledger.items():
        assert _removed(removed, rows_in) in _row(page.at, rule), rule


def test_ui_21_a_rerun_of_the_page_shows_the_same_r4_line(whole_order) -> None:
    page = whole_order
    assert not page.again.exception
    assert _row(page.again, R4) == _row(page.at, R4)
    for rule in progress.RULES:
        assert _row(page.again, rule) == _row(page.at, rule), rule


def test_ui_21_a_run_that_fails_after_the_r4_order_line_shows_both_logged_r4_lines(
    tmp_path,
) -> None:
    def refuse(*_args: object, **_kwargs: object) -> None:
        raise RuntimeError("made-up failure after R4")

    patches = {(source, "_builder"): _voucher_builder, (clean, "apply_r5"): refuse}
    page = _run_page(tmp_path, 7, patches)
    assert not page.at.exception
    assert page.lines.r4_orders is not None
    orders, lines = page.lines.r4_orders
    row = _row(page.at, R4)
    assert _removed(*page.lines.rules[R4]) in row
    assert app.R4_MORE_TEXT.format(lines=_n(lines), orders=_n(orders)) in row
    assert app.R4_MORE_TEXT.format(lines="3", orders="1") == (
        "and 3 more lines: 1 whole orders at or below 0 after SD-4"
    )
    # R1 to R3 keep the counts they logged; R5 never logged and has none.
    for rule in progress.RULES[:3]:
        assert _removed(*page.lines.rules[rule]) in _row(page.at, rule), rule
    r5 = _row(page.at, "R5_outside_months")
    assert "removed" not in r5 and "cid-rule-failed" in r5
    # No report figure after a failed run (UI-5).
    assert page.report is None
    assert "source: raw_rows" not in page.text
    assert "includes the lines" not in page.text


def test_ui_21_the_note_of_progress_no_longer_says_no_number_is_read() -> None:
    note = progress.__doc__ or ""
    assert "never a number from it" not in note
    assert "UI-21" in note
