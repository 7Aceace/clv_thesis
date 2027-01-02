"""UI-21 points (3) to (6): the traces on the Pipeline run page and the rule on the card.

The page tests press the build button through `streamlit.testing.v1.AppTest` in a temporary demo
folder, twice in one session, so the page shows the second of two runs. Spies count the loads
of the trace's source and look at the handlers of the `clvpipe.stage1` logger while each trace
is written. A trace that fails is made by a test patch of `run_step` that raises, never by a
change to pipeline or trace code. The card tests replace the five sample rows with made-up
rows of order IDs taken from the run's own trace files, and read what the card says of them.

No order of seeds 7 and 11 loses lines to two rules, so the test of an order named by two rules
adds one line of an order R5 removed to the removed table of R3; every `rows` count still
matches the ledger.

Basis: UI-21 (3) to (6); UI-19; UI-13; UI-16; SD-126 point 7; SD-127 point 8.
"""

from __future__ import annotations

import logging
import sqlite3
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers.traces import (
    HEX64,
    copy_run,
    finished_run,
    folders,
    local_server,
    plain,
    read_trace,
    screen_text,
    write_trace,
)
from streamlit.testing.v1 import AppTest

from clvpipe.core import paths
from clvpipe.core.errors import IntegrityFailure
from clvpipe.demo import progress, public, source, tracepage
from clvpipe.trace import commands
from clvpipe.trace import source as trace_source
from clvpipe.trace.model import Table, Withheld

APP = str(Path(source.__file__).with_name("app.py"))
TIMEOUT = 300
ROW_STEPS = ("export", "read", "canonical", "hash", "r1", "r2", "r3", "r4", "r5")


def _run_ids(main: Path) -> list[str]:
    with closing(sqlite3.connect(main)) as conn:
        return [
            r[0]
            for r in conn.execute(
                "SELECT run_id FROM run WHERE stage = 1 AND step = 'run' ORDER BY rowid"
            )
        ]


def _build(base: Path, builds: int, run_step=None) -> SimpleNamespace:
    """Press "Build synthetic dataset" `builds` times in one session and keep what the spies saw."""
    run = SimpleNamespace(data=base / "data", secrets=base / "secrets")
    run.data.mkdir(parents=True)
    loads: list[int] = []
    attached: list[bool] = []
    real_load, real_step = trace_source.load, run_step or commands.run_step

    def counted_load(*args, **kwargs):
        loads[-1] += 1
        return real_load(*args, **kwargs)

    def watched_step(*args, **kwargs):
        handlers = logging.getLogger(progress.LISTENED).handlers
        attached.append(any(isinstance(h, progress._Handler) for h in handlers))
        return real_step(*args, **kwargs)

    with folders(run) as patch, local_server():
        patch.setattr(trace_source, "load", counted_load)
        patch.setattr(commands, "run_step", watched_step)
        at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
        for n in range(builds):
            loads.append(0)
            if n:
                at.session_state["step"] = 1
                at.run()
            at.number_input(key="seed").set_value(7)
            at.button(key="build").click().run()
            run.text = screen_text(at)
        at.run()  # a rerun of the same session: a button inside a trace was pressed
        run.rerun_text = screen_text(at)
        run.cfg = source.dataset_config(source.DATASET_ID)
        run.main = paths.main_path(run.cfg)
    run.at, run.loads, run.attached = at, loads, attached
    run.run_ids = _run_ids(run.main)
    run.run_id = run.run_ids[-1]
    run.folder = run.data / "public" / "synthetic" / "reports" / "trace" / run.run_id
    return run


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> SimpleNamespace:
    return _build(tmp_path_factory.mktemp("ui_21_traces"), builds=2)


@pytest.fixture(scope="module")
def failed(tmp_path_factory) -> SimpleNamespace:
    real = commands.run_step

    def refuse_r2(cfg, step, **kwargs):
        if step == "r2":
            raise IntegrityFailure("trace_counts", "r2 rows: made up by the test")
        return real(cfg, step, **kwargs)

    return _build(tmp_path_factory.mktemp("ui_21_failed"), builds=1, run_step=refuse_r2)


@pytest.fixture(scope="module")
def finished(tmp_path_factory) -> SimpleNamespace:
    return finished_run(tmp_path_factory.mktemp("ui_21_card") / "run", 7)


@pytest.fixture
def own(finished, tmp_path) -> SimpleNamespace:
    return copy_run(finished, tmp_path)


def _open_key(run_id: str, step: str) -> str:
    """The session key that holds whether the expander of `step` is open."""
    return f"trace_open_{run_id}_{step}"


def _rerun(run: SimpleNamespace, patches: dict | None = None, opened: tuple = ()) -> AppTest:
    """A new session that opens the Pipeline run page with no pending work.

    The expanders of the steps in `opened` are open; a closed one holds nothing.
    """
    with folders(run) as patch, local_server():
        for (target, name), value in (patches or {}).items():
            patch.setattr(target, name, value)
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = 5
        for step in opened:
            at.session_state[_open_key(run.run_id, step)] = True
        at.run()
    return at


def _labels(at: AppTest) -> list[str]:
    return [str(e.label) for e in at.expander]


def _opened(steps) -> list[str]:
    return [tracepage.OPEN_LABEL.format(step=s) for s in steps]


# ---------------------------------------------------------------------------------------------
# Writing the traces after a synthetic run


def test_ui_21_a_synthetic_run_writes_every_stage1_trace_of_that_run(built) -> None:
    assert not built.at.exception
    assert tracepage.stage1_steps() == ROW_STEPS
    names = sorted(p.name for p in built.folder.glob("*.json"))
    assert names == sorted(f"{s}.json" for s in ROW_STEPS)
    for step in ROW_STEPS:
        trace = read_trace(built.folder / f"{step}.json")
        assert trace.source_run_id == built.run_id
        assert (built.folder / f"{step}.xlsx").is_file()


def test_ui_21_the_source_is_loaded_once_for_all_steps(built) -> None:
    assert built.loads == [1, 1]


def test_ui_21_traces_are_written_after_listening_has_closed(built) -> None:
    assert len(built.attached) == 2 * len(ROW_STEPS)
    assert not any(built.attached)


def test_ui_21_after_two_runs_the_files_belong_to_the_second(built) -> None:
    first, second = built.run_ids
    assert first != second
    for text in (built.text, built.rerun_text):
        assert second in text
        assert first not in text
    old = built.data / "public" / "synthetic" / "reports" / "trace" / first
    assert read_trace(old / "r1.json").source_run_id == first
    assert all(read_trace(p).source_run_id == second for p in built.folder.glob("*.json"))


def test_ui_21_each_row_opens_its_own_traces(built, own) -> None:
    assert _labels(built.at) == _opened(ROW_STEPS)
    assert not any(e.markdown for e in built.at.expander)  # a closed one is not drawn
    at = _rerun(own, opened=ROW_STEPS)
    assert not at.exception
    for expander, step in zip(at.expander, ROW_STEPS, strict=True):
        title = read_trace(own.folder / f"{step}.json").title
        assert title in "\n".join(plain(m.value) for m in expander.markdown)
    assert tracepage.RUN_STEPS["build"] == ("export",)
    assert tracepage.RUN_STEPS["read"] == ("read", "canonical")
    assert tracepage.RUN_STEPS["hash"] == ("hash",)
    for rule, step in zip(progress.RULES, ("r1", "r2", "r3", "r4", "r5"), strict=True):
        assert tracepage.RUN_STEPS[rule] == (step,)


def test_ui_21_one_click_reads_only_the_open_trace(own) -> None:
    """Issue 101: the trace files of closed steps are not read, apart from those of the card.

    The card names the rules of an order from the R1 to R5 files (UI-21 (5)), so it may read
    each of these once; no row draws one while its expander is closed.
    """
    loads: list[str] = []
    draws: list[str] = []
    load, draw = tracepage.load_trace, tracepage.render_trace

    def loaded(path, *args, **kwargs):
        loads.append(Path(path).stem)
        return load(path, *args, **kwargs)

    def drawn(path, *args, **kwargs):
        draws.append(Path(path).stem)
        return draw(path, *args, **kwargs)

    with folders(own) as patch, local_server():
        patch.setattr(tracepage, "load_trace", loaded)
        patch.setattr(tracepage, "render_trace", drawn)
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = 5
        at.session_state[_open_key(own.run_id, "read")] = True
        at.run()
        loads.clear()
        draws.clear()
        at.button(key="sample_again").click().run()
    assert not at.exception
    assert _labels(at) == _opened(ROW_STEPS)
    assert set(draws) == {"read"}
    assert set(loads) <= {"read", *tracepage.CARD_STEPS}
    assert loads.count("read") == len(draws)


def test_ui_21_no_64_character_key_on_the_run_page(built) -> None:
    assert not HEX64.search(built.text)
    assert not HEX64.search(built.rerun_text)


def test_ui_21_a_step_with_no_trace_command_shows_no_text(own) -> None:
    steps = {k: v for k, v in commands.STEPS.items() if k != "r3"}
    stage1 = tuple(s for s in commands.STAGE1_STEPS if s != "r3")
    at = _rerun(own, {(commands, "STEPS"): steps, (commands, "STAGE1_STEPS"): stage1})
    assert not at.exception
    assert _labels(at) == _opened(s for s in ROW_STEPS if s != "r3")
    text = screen_text(at)
    assert tracepage.NO_FILE not in text
    assert "python -m clvpipe trace r3" not in text
    assert "R3_duplicate" in text  # the row itself is there
    # The rows with no trace command at all: the cleaning step, the splits, the report and the
    # checks.
    assert not set(tracepage.RUN_STEPS) & {"clean", "splits", "report", "checks"}


def test_ui_21_no_row_opens_a_step_the_group_has_not_placed(own) -> None:
    # UI-21 (3) names the rows of the build, reading, hash and rule steps only.
    rules = ("r1", "r2", "r3", "r4", "r5")
    assert {
        "build": ("export",),
        "read": ("read", "canonical"),
        "hash": ("hash",),
        **{rule: (step,) for rule, step in zip(progress.RULES, rules, strict=True)},
    } == tracepage.RUN_STEPS
    # A later Stage 1 step, such as RD-3's, is neither written after a run nor opened on the
    # run page until it has a row; its file still shows on the Data trace page.
    future = replace(read_trace(own.folder / "r5.json"), step="occasions", title="Made-up step")
    write_trace(own.folder / "occasions.json", future)
    steps = {**commands.STEPS, "occasions": ("made up by the test", commands.STEPS["r5"][1])}
    stage1 = (*commands.STAGE1_STEPS, "occasions")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(commands, "STEPS", steps)
        patch.setattr(commands, "STAGE1_STEPS", stage1)
        assert "occasions" not in tracepage.stage1_steps()
        assert tracepage.stage1_steps() == ROW_STEPS
    at = _rerun(own, {(commands, "STEPS"): steps, (commands, "STAGE1_STEPS"): stage1})
    assert not at.exception
    assert _labels(at) == _opened(ROW_STEPS)
    assert "Made-up step" not in screen_text(at)
    with folders(own):
        listed = [p.name for p in tracepage.trace_files(own.cfg, own.run_id)]
    assert "occasions.json" in listed


def test_ui_21_the_run_page_takes_its_steps_from_stage1_steps(own) -> None:
    # The run page writes and opens the steps of `commands.STAGE1_STEPS` that have a row, in
    # that order. A Stage 2 step is in `commands.STEPS` too, but never in a Stage 1 run.
    assert set(commands.STEPS) - set(commands.STAGE1_STEPS)  # the Stage 2 steps of RD-4
    stage2 = next(s for s in commands.STEPS if s not in commands.STAGE1_STEPS)
    placed = {**tracepage.RUN_STEPS, "build": ("export", stage2)}
    backwards = tuple(reversed(commands.STAGE1_STEPS))
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tracepage, "RUN_STEPS", placed)
        assert tracepage.stage1_steps() == ROW_STEPS
        patch.setattr(commands, "STAGE1_STEPS", backwards)
        assert tracepage.stage1_steps() == tuple(reversed(ROW_STEPS))
    at = _rerun(own, {(tracepage, "RUN_STEPS"): placed})
    assert not at.exception
    assert _labels(at) == _opened(ROW_STEPS)
    assert tracepage.NO_FILE not in screen_text(at)


def test_ui_21_a_step_with_a_command_and_no_file_reads_no_trace_file(own) -> None:
    at = _rerun(own)
    assert tracepage.NO_FILE not in screen_text(at)
    (own.folder / "r2.json").unlink()
    at = _rerun(own)
    assert not at.exception
    assert _labels(at) == _opened(s for s in ROW_STEPS if s != "r2")
    assert screen_text(at).count(tracepage.NO_FILE) == 1
    assert tracepage.NO_FILE == "No trace file of this run"


def test_ui_21_a_failed_trace_leaves_the_run_succeeded(failed) -> None:
    assert not failed.at.exception
    with closing(sqlite3.connect(failed.main)) as c:
        status = c.execute("SELECT status FROM run WHERE run_id = ?", (failed.run_id,)).fetchone()
    assert status == ("succeeded",)
    for text in (failed.text, failed.rerun_text):
        assert f"Stage 1 run {failed.run_id} of synthetic succeeded." in failed.text
        assert failed.run_id in text
        assert "r2 rows: made up by the test" in text
    assert "python -m clvpipe trace r2 --dataset synthetic" in [c.value for c in failed.at.code]
    assert not (failed.folder / "r2.json").exists()
    assert _labels(failed.at) == _opened(s for s in ROW_STEPS if s != "r2")
    assert tracepage.NO_FILE not in failed.text


def test_ui_21_a_trace_written_later_replaces_the_failure_note(failed) -> None:
    # Runs after the test above, on the same session: the terminal now writes the r2 trace.
    with folders(failed), local_server():
        commands.run_step(failed.cfg, "r2")
        failed.at.run()
    assert not failed.at.exception
    text = screen_text(failed.at)
    assert "r2 rows: made up by the test" not in text
    assert "was not written" not in text
    assert _labels(failed.at) == _opened(ROW_STEPS)


def test_ui_21_only_a_synthetic_run_gets_its_traces_written(own) -> None:
    comparison = own.cfg.model_copy(update={"role": "comparison"})
    with folders(own), pytest.raises(source.DemoRefused, match="synthetic run only"):
        tracepage.write_run_traces(comparison, tracepage.stage1_steps())


def _report(run: SimpleNamespace) -> dict:
    import json

    with folders(run):
        report = paths.reports_dir(run.cfg) / "stage1_run.json"
    return json.loads(report.read_text(encoding="utf-8"))


def test_ui_21_an_upload_writes_no_trace_and_its_upload_row_opens_nothing(own) -> None:
    """A public upload in the viewer: no trace is written, and the Upload row opens nothing.

    The upload itself is a stand-in that returns the run, so the test needs no published file.
    UI-21 (3) gives `export` to the Build row only; the rows that have a trace command and no
    file of the run read "No trace file of this run".
    """
    report = _report(own)
    touched: list[str] = []

    def upload(dataset, files, on_written=None):
        if on_written is not None:
            on_written()
        return SimpleNamespace(run_id=own.run_id, status="succeeded")

    def never(name):
        def call(*_args, **_kwargs):
            touched.append(name)
            raise AssertionError(f"{name} called after an upload")

        return call

    pending = {"kind": "upload", "dataset": "online_retail_ii", "files": [("made_up.xlsx", b"")]}
    with folders(own) as patch, local_server():
        patch.setattr(public, "ingest_public", upload)
        patch.setattr(public, "public_view", lambda _dataset: {"report": report})
        patch.setattr(public, "sample_rows", lambda *_args, **_kwargs: None)
        patch.setattr(trace_source, "load", never("load"))
        patch.setattr(commands, "run_step", never("run_step"))
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        for key, value in {
            "step": 5, "pending": pending, "mode": "upload", "upload_public": True
        }.items():  # fmt: skip
            at.session_state[key] = value
        at.run()
        live = screen_text(at)
        at.run()  # the same page again, drawn from the report
        again = screen_text(at)
    assert not at.exception
    assert touched == []
    for text in (live, again):
        assert text.count(tracepage.NO_FILE) == len(ROW_STEPS) - 1
        assert "trace export" not in text


def _seller_openings(run_id: str) -> None:
    from clvpipe.core import config
    from clvpipe.demo import tracepage

    cfg = config.load_dataset_config("synthetic").model_copy(update={"role": "local"})
    for row in ("read", "R1_unattributed"):
        tracepage.step_openings(cfg, run_id, row, {})


def test_ui_21_a_seller_run_shows_counts_only(own) -> None:
    seller = own.cfg.model_copy(update={"role": "local"})
    with folders(own):
        target = tracepage.trace_folder(seller, own.run_id)  # a seller's files sit under local/
    target.mkdir(parents=True)
    for step in ("read", "canonical", "r1"):
        trace = read_trace(own.folder / f"{step}.json")
        rows = {t.name: t.rows_total for t in trace.tables}
        withheld = Withheld("Only counts are shown for this dataset", None, rows)
        write_trace(target / f"{step}.json", replace(trace, role="local", withheld=withheld))
        (target / f"{step}.xlsx").write_bytes((own.folder / f"{step}.xlsx").read_bytes())
    with folders(own), local_server():
        at = AppTest.from_function(_seller_openings, args=(own.run_id,), default_timeout=TIMEOUT)
        for step in ("read", "canonical", "r1"):
            at.session_state[_open_key(own.run_id, step)] = True
        at.run()
    assert not at.exception
    assert _labels(at) == _opened(("read", "canonical", "r1"))
    assert len(at.table) == 3  # one counts table each, and no row table
    assert not at.get("download_button")
    assert not at.get("dataframe")
    assert "SYN" not in screen_text(at)


# ---------------------------------------------------------------------------------------------
# The rule on the card


def _first_order(run: SimpleNamespace, step: str) -> str:
    table = next(t for t in read_trace(run.folder / f"{step}.json").tables if t.name == "removed")
    i = table.columns.index("order_id")
    return next(str(row[i]) for row in table.rows if row[i] is not None)


def _sample_of(run_id: str, rows: list[tuple[str, str]]):
    raw = [
        {**{name: "" for name in source.SAMPLE_RAW}, "Order ID": order, source.AFTER_COLUMN: words}
        for order, words in rows
    ]
    sample = source.Sample(
        file="public/synthetic/raw/made_up.xlsx",
        first_row=2,
        raw=raw,
        clean=[],
        cutoff=None,
        run_id=run_id,
    )
    return lambda pick, size=source.SAMPLE_SIZE: sample


def _card(run: SimpleNamespace, rows: list[tuple[str, str]]) -> list[str]:
    """What the card says of each made-up row, in order."""
    at = _rerun(run, {(source, "sample_rows"): _sample_of(run.run_id, rows)})
    assert not at.exception
    table = next(t.value for t in at.table if source.AFTER_COLUMN in t.value.columns)
    return [str(v) for v in table[source.AFTER_COLUMN]]


def test_ui_21_an_order_removed_by_one_rule_is_named(own) -> None:
    orders = [_first_order(own, s) for s in ("r1", "r2", "r5")]
    said = _card(own, [(o, source.REMOVED) for o in orders])
    assert said == [tracepage.removed_words((r,)) for r in ("R1", "R2", "R5")]
    assert said[1] == "order not in the main file: removed by R2"


def test_ui_21_an_order_removed_by_two_rules_is_named_by_both(own) -> None:
    order = _first_order(own, "r5")
    path = own.folder / "r3.json"
    trace = read_trace(path)
    tables = []
    for table in trace.tables:
        if table.name == "removed":
            i = table.columns.index("order_id")
            row = list(table.rows[0])
            row[i] = order
            table = Table(
                table.name, table.columns, table.rows_total + 1, (*table.rows, tuple(row))
            )
        tables.append(table)
    write_trace(path, replace(trace, tables=tuple(tables)))
    with folders(own):
        ledger = _ledger(own)
        assert tracepage.removed_by(own.cfg, own.run_id, ledger, [order]) == {order: ("R3", "R5")}
    assert _card(own, [(order, source.REMOVED)]) == [
        "order not in the main file: removed by R3 and R5"
    ]
    assert tracepage.removed_words(("R1", "R3", "R5")) == (
        "order not in the main file: removed by R1, R3 and R5"
    )


def _ledger(run: SimpleNamespace) -> list[dict]:
    import json

    report = paths.reports_dir(run.cfg) / "stage1_run.json"
    return json.loads(report.read_text(encoding="utf-8"))["cleaning_ledger"]


def _break(run: SimpleNamespace, how: str) -> None:
    """Spoil one of the five R1 to R5 files of the run, one way."""
    if how == "missing":
        (run.folder / "r4.json").unlink()
        return
    step = "r2" if how in ("differs", "ledger") else "r5"
    path = run.folder / f"{step}.json"
    trace = read_trace(path)
    rows = trace.counts[0]
    if how == "differs":  # the run recorded other numbers
        bad = replace(rows, recorded=(rows.before, rows.removed + 1, rows.after - 1))
        trace = replace(trace, counts=(bad, *trace.counts[1:]))
    elif how == "ledger":  # matches its own recorded numbers, not the report's ledger
        more = (rows.before + 1, rows.removed, rows.after + 1)
        bad = replace(rows, before=more[0], after=more[2], recorded=more)
        trace = replace(trace, counts=(bad, *trace.counts[1:]))
    else:
        tables = []
        for table in trace.tables:
            if table.name == "removed":
                table = Table(table.name, table.columns, table.rows_total, table.rows[:-1])
            tables.append(table)
        withheld = None
        if how == "withheld":
            withheld = Withheld("Rows after the cutoff stay hidden", "2023-12-31", {"removed": 1})
        trace = replace(trace, tables=tuple(tables), withheld=withheld)
    write_trace(path, trace)


@pytest.mark.parametrize("how", ["missing", "differs", "ledger", "cut", "withheld", "not_held"])
def test_ui_21_the_card_keeps_removed_by_r1_to_r5(own, how) -> None:
    order = _first_order(own, "r2")
    if how == "not_held":
        order = "SYN-NOT-IN-ANY-REMOVED-TABLE"
    else:
        _break(own, how)
    with folders(own):
        found = tracepage.removed_by(own.cfg, own.run_id, _ledger(own), [order])
    assert found is None if how != "not_held" else found == {}
    assert _card(own, [(order, source.REMOVED)]) == [source.REMOVED]


def test_ui_21_a_kept_order_and_a_post_cutoff_order_keep_their_words(own) -> None:
    removed = _first_order(own, "r2")
    said = _card(own, [(removed, source.IN_MAIN), (removed, source.SEALED)])
    assert said == [source.IN_MAIN, source.SEALED]
