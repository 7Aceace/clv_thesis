"""RD-6c: the Data trace page draws the trace files of `validate` and `deploy`.

A module fixture per seed runs Stage 1 on the synthetic export, writes its trace files, and
then writes Stage 2 rows into its main file with `tests/helpers/stage2_rows.py` and the freeze
with `selection.select_and_freeze`; no model is fitted. `trace fit`, `validate`, `freeze` and
`deploy` are then written by `clvpipe.trace.commands.run_step`, each into the folder of the
Stage 2 run it shows. A copy made before the Stage 2 rows stands for a dataset whose Stage 2
has not run. A seller dataset (role `local`) is played by made-up files: the synthetic files
with their role set to `local`, as the RD-10 tests make a deploy file. Every value is synthetic
or made up.

Basis: docs/redefense/PLAN.md Sections 2.1 and 3.6 (RD-6c); UI-18; UI-19; UI-24; SD-126;
SD-127 point 8.
"""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
import pytest
from helpers import stage2_rows as rows
from helpers.traces import (
    HEX64,
    copy_run,
    finished_run,
    folders,
    local_server,
    plain,
    read_trace,
    screen_text,
    table_text,
    write_trace,
)
from streamlit.testing.v1 import AppTest

from clvpipe.demo import source, tracepage
from clvpipe.stage2 import gate, selection
from clvpipe.trace import commands, models
from clvpipe.trace.model import Trace, Withheld
from clvpipe.trace.results import FORECAST, LABEL, TOTALS

APP = str(Path(source.__file__).with_name("app.py"))
TIMEOUT = 300
TRACE_STEP = 7  # the page number of the Data trace page in `app._page`
BUILT = ("validate", "deploy")  # the Stage 2 steps the page draws (RD-6c)
NOT_DRAWN = ("fit", "freeze")  # written by the fixture, drawn in a later pull request
SELLER_STEPS = ("rfmt", "validate", "deploy", "peak", "r1")


# ---------------------------------------------------------------------------------------------
# Fixtures and helpers


def _built(base: Path, seed: int) -> SimpleNamespace:
    """A finished Stage 1 run with Stage 2 rows up to `deploy` and the Stage 2 trace files.

    `stage1_only` is a copy made before the Stage 2 rows, and `runs` the Stage 2 run of each
    step.
    """
    run = finished_run(base / "run", seed)
    run.stage1_only = copy_run(run, base / "stage1_only")
    with folders(run) as patch:
        # the gate as passed, as `test_rd5_results.py` has it: no CDNOW fit runs
        patch.setattr(gate, "require_gate", lambda **kw: SimpleNamespace(run_id=rows.GATE_RUN))
        run.ids = rows.write_fits(run.cfg)
        rows.write_validation(run.cfg, run.ids)
        selection.select_and_freeze(run.cfg)
        rows.write_reporting(run.cfg, run.ids, choose=False)  # a long-tier dataset
        rows.write_seasonality(run.cfg, run.ids)
        rows.write_deploy(run.cfg, run.ids)
        run.runs = {}
        for step in (*NOT_DRAWN, *BUILT):
            trace, files = commands.run_step(run.cfg, step)
            run.runs[step] = trace.source_run_id
            assert files.json.parent.name == trace.source_run_id != run.run_id
    return run


@pytest.fixture(scope="module")
def seven(tmp_path_factory) -> SimpleNamespace:
    return _built(tmp_path_factory.mktemp("rd_6c_7"), 7)


@pytest.fixture(scope="module")
def eleven(tmp_path_factory) -> SimpleNamespace:
    return _built(tmp_path_factory.mktemp("rd_6c_11"), 11)


@pytest.fixture
def own(seven, tmp_path) -> SimpleNamespace:
    """A copy of the seed-7 run that the test may change."""
    copied = copy_run(seven, tmp_path)
    copied.runs = dict(seven.runs)
    copied.ids = seven.ids
    return copied


def _file(run: SimpleNamespace, step: str) -> Path:
    """The trace file of a Stage 2 step, in the folder of the run it shows."""
    with folders(run):
        return tracepage.trace_folder(run.cfg, run.runs[step]) / f"{step}.json"


def _page(run: SimpleNamespace, open_step: str | None = None) -> AppTest:
    """The Data trace page of the synthetic mode, with one file opened from the index."""
    with folders(run), local_server():
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.run()
        if open_step is not None:
            at.button(key=f"trace_file_{open_step}").click().run()
    return at


def _path_text(at: AppTest) -> str:
    """The text of the path row, with each run of spaces as one."""
    shown = [plain(m.value) for m in at.markdown if "cid-path" in str(m.value)]
    return "\n".join(" ".join(text.split()) for text in shown)


def _headings(at: AppTest) -> list[str]:
    """The heading line above each table (`tracepage._table`)."""
    start = '<div class="cid-trace-table">'
    return [plain(m.value).strip() for m in at.markdown if str(m.value).startswith(start)]


def _shown(at: AppTest, columns: tuple[str, ...]) -> list[list[str]]:
    """The cells of the one table on the page with these columns, as text."""
    frames = [t.value for t in at.table if list(t.value.columns) == list(columns)]
    assert len(frames) == 1, f"{len(frames)} tables with the columns {columns}"
    return frames[0].astype(str).values.tolist()


def _render(path: str, role: str, run_id: str, seller_tables: bool) -> None:
    """One trace file drawn by the renderer alone, as the Data trace page or the run page."""
    from pathlib import Path

    from clvpipe.core import config
    from clvpipe.demo import tracepage

    cfg = config.load_dataset_config("synthetic").model_copy(update={"role": role})
    tracepage.render_trace(Path(path), cfg, run_id, key="t", seller_tables=seller_tables)


def _rendered(run: SimpleNamespace, path: Path, trace: Trace, *, seller_tables: bool) -> AppTest:
    with folders(run), local_server():
        at = AppTest.from_function(
            _render,
            args=(str(path), trace.role, trace.source_run_id, seller_tables),
            default_timeout=TIMEOUT,
        )
        at.run()
    return at


def _source_file(run: SimpleNamespace, step: str) -> Path:
    """The synthetic trace file of a step: Stage 1 files in the run's folder, Stage 2 in theirs."""
    return _file(run, step) if step in run.runs else run.folder / f"{step}.json"


def _seller_file(run: SimpleNamespace, step: str) -> tuple[Path, Trace]:
    """A made-up seller file of `step`: the synthetic file with its role set to `local`.

    Every table of the synthetic file is kept, so the test sees which ones the page leaves out.
    """
    trace = replace(read_trace(_source_file(run, step)), role="local")
    path = run.folder / "seller" / f"{step}.json"
    path.parent.mkdir(exist_ok=True)
    write_trace(path, trace)
    return path, trace


def _forecast_keys(run: SimpleNamespace) -> set[str]:
    """The customer keys of the validate forecast of the run, as its file writes them."""
    trace = read_trace(_file(run, "validate"))
    forecast = next(t for t in trace.tables if t.name == "forecast")
    place = forecast.columns.index("customer_key")
    return {str(row[place]) for row in forecast.rows}


# ---------------------------------------------------------------------------------------------
# Each built step on the page


@pytest.mark.parametrize("seed", ["seven", "eleven"])
@pytest.mark.parametrize("step", BUILT)
def test_rd6c_each_built_step_renders(request, seed, step) -> None:
    run = request.getfixturevalue(seed)
    trace = read_trace(_file(run, step))
    at = _page(run, step)
    assert not at.exception
    assert not at.error
    text = screen_text(at)
    assert trace.title in text
    assert trace.basis in text
    assert f"Run shown: {run.runs[step]}" in text
    assert tracepage.NO_COUNTS in text
    for table in trace.tables:
        heading = (f"{table.name}:", f"{table.name} (")
        assert any(h.startswith(heading) for h in _headings(at)), table.name
    for note in trace.notes:
        assert note in text


def test_rd6c_a_stage2_file_is_read_from_the_folder_of_the_run_it_shows(seven, monkeypatch) -> None:
    loads: list[Path] = []
    real = tracepage.load_trace

    def counted(path, cfg, run_id):
        loads.append(Path(path).resolve())
        return real(path, cfg, run_id)

    monkeypatch.setattr(tracepage, "load_trace", counted)
    for step in BUILT:
        loads.clear()
        at = _page(seven, step)
        assert not at.exception
        assert _file(seven, step).resolve() in loads
        assert (seven.folder / f"{step}.json").resolve() not in loads


def test_rd6c_a_file_of_another_stage2_run_is_refused(own) -> None:
    path = _file(own, "validate")
    other = "f" * 32
    write_trace(path, replace(read_trace(path), source_run_id=other))
    at = _page(own, "validate")
    assert not at.exception
    errors = " ".join(plain(e.value) for e in at.error)
    assert other in errors
    assert read_trace(path).title not in screen_text(at)


def test_rd6c_a_step_with_no_stage2_run_shows_the_reason_and_the_command(seven) -> None:
    at = _page(seven.stage1_only)
    assert not at.exception
    text = screen_text(at)
    keys = {str(b.key) for b in at.button}
    for step in BUILT:
        assert f"trace_file_{step}" not in keys
        assert f"python -m clvpipe trace {step} --dataset synthetic" in text
    assert "stage2 fit has not run on synthetic" in text
    assert "Run python -m clvpipe stage2 fit --dataset synthetic" in text
    # the commands are text to copy, not code blocks: the page has no Stage 2 code block
    assert not any("trace validate" in c.value or "trace deploy" in c.value for c in at.code)


def test_rd6c_a_stage2_run_with_no_trace_file_says_so_and_gives_the_command(own) -> None:
    _file(own, "deploy").unlink()
    at = _page(own)
    assert not at.exception
    text = screen_text(at)
    assert "trace_file_deploy" not in {str(b.key) for b in at.button}
    assert f"deploy: {tracepage.NO_FILE}" in text
    assert "python -m clvpipe trace deploy --dataset synthetic" in text


def test_rd6c_the_page_offers_no_button_that_runs_a_step(seven) -> None:
    allowed = {*commands.STEPS, "Previous", "Next", tracepage.EXCEL_LABEL}
    for step in BUILT:
        at = _page(seven, step)
        assert not at.exception
        for button in at.button:
            key, label = str(button.key), str(button.label)
            assert not label.lower().startswith("run"), label
            if key.startswith(("trace_file_", "t_page_")):  # the buttons of the trace
                assert label in allowed, label


# ---------------------------------------------------------------------------------------------
# Spend, the label and the tables


def test_rd6c_a_deploy_with_no_spend_shows_not_available_and_why(own) -> None:
    with folders(own):
        newest = rows.write_deploy(own.cfg, own.ids, spend=False)
        trace, _files = commands.run_step(own.cfg, "deploy")
    assert trace.source_run_id == newest
    totals = next(t for t in trace.tables if t.name == TOTALS)
    at = _page(own, "deploy")
    assert not at.exception
    assert f"Run shown: {newest}" in screen_text(at)
    shown = _shown(at, totals.columns)
    year = dict(zip(totals.columns, shown[-1], strict=True))
    assert (year["clv_total"], year["clv_mean"]) == ("not available", "not available")
    assert year["expected_spend_mean"] == "not available"
    (note,) = [n for n in trace.notes if "not available" in n]
    assert rows.NO_SPEND in note
    assert note in screen_text(at)
    forecast = next(t for t in trace.tables if t.name == FORECAST)
    clv = forecast.columns.index("clv_amt")
    cells = [row[clv] for row in _shown(at, forecast.columns)]
    assert "0" not in cells and "0.0" not in cells
    assert set(cells) == {""}


def test_rd6c_the_label_stays_on_screen_while_a_deploy_table_is_open(seven) -> None:
    trace = read_trace(_file(seven, "deploy"))
    key = f"t_page_deploy_{FORECAST}_{seven.runs['deploy']}_view"
    with folders(seven), local_server():
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.run()
        at.button(key="trace_file_deploy").click().run()
        opened = _headings(at)
        at.selectbox(key=f"{key}_sort").set_value("clv_amt").run()
        at.radio(key=f"{key}_direction").set_value("down").run()
        sorted_ = _headings(at)
    assert not at.exception
    for headings in (opened, sorted_):
        assert len(headings) == len(trace.tables)
        for table, heading in zip(trace.tables, headings, strict=True):
            assert heading.startswith(f"{table.name} ({LABEL}): "), heading
    assert trace.title in screen_text(at)


def test_rd6c_validate_headings_carry_no_deploy_label(seven) -> None:
    at = _page(seven, "validate")
    assert not at.exception
    assert _headings(at)
    assert not any(LABEL in h for h in _headings(at))


@pytest.mark.parametrize(
    ("step", "table", "column"),
    [("validate", "forecast", "expected_txn"), ("deploy", FORECAST, "expected_txn")],
)
def test_rd6c_filter_and_sort_work_on_both_forecast_tables(seven, step, table, column) -> None:
    found = next(t for t in read_trace(_file(seven, step)).tables if t.name == table)
    place = found.columns.index(column)
    values = sorted(row[place] for row in found.rows)
    low = values[len(values) // 2]
    frame = pd.DataFrame([list(r) for r in found.rows], columns=list(found.columns))
    kept = frame[frame[column] >= low]
    order = kept.sort_values(column, ascending=False, kind="stable", na_position="last")
    expected = [found.rows[i] for i in order.index][: tracepage.TRACE_PAGE_ROWS]
    key = f"t_page_{step}_{table}_{seven.runs[step]}_view"
    with folders(seven), local_server():
        at = AppTest.from_file(APP, default_timeout=TIMEOUT)
        at.session_state["step"] = TRACE_STEP
        at.run()
        at.button(key=f"trace_file_{step}").click().run()
        at.number_input(key=f"{key}_from_{place}").set_value(low).run()
        at.selectbox(key=f"{key}_sort").set_value(column).run()
        at.radio(key=f"{key}_direction").set_value("down").run()
    assert not at.exception
    assert len(expected) < len(found.rows)  # the filter kept some rows, not all
    assert _shown(at, found.columns) == table_text(expected)
    assert f"Sorted by {column}, down" in screen_text(at)


# ---------------------------------------------------------------------------------------------
# The path row and the index


def test_rd6c_the_path_row_sets_validate_and_deploy_apart(seven) -> None:
    with folders(seven):
        path = tracepage.trace_path(seven.cfg, seven.run_id)
    apart = {p.step: p for p in path.apart}
    assert set(BUILT) <= set(apart)
    assert path.not_run == ()
    assert path.beyond == "fit"
    on_main = {p.step for segment in path.main for p in segment}
    assert not set(BUILT) & on_main
    at = _page(seven)
    assert not at.exception
    text = _path_text(at)
    for step in BUILT:
        trace = read_trace(_file(seven, step))
        named = [f"from {trace.previous_step}"] if trace.previous_step else []
        named += [f"to {trace.next_step}"] if trace.next_step else []
        assert f"{step} no count" in text
        assert f"{step}: {', '.join(named)}" in text


def test_rd6c_before_stage2_the_path_lists_validate_and_deploy_as_not_run(seven) -> None:
    before = seven.stage1_only
    with folders(before):
        path = tracepage.trace_path(before.cfg, before.run_id)
    assert path.not_run == BUILT
    at = _page(before)
    assert not at.exception
    for step in BUILT:
        assert f"{step} {tracepage.NOT_RUN}" in _path_text(at)


def test_rd6c_the_other_stage2_files_are_not_drawn(seven) -> None:
    for step in NOT_DRAWN:
        assert _file(seven, step).is_file()
    with folders(seven):
        path = tracepage.trace_path(seven.cfg, seven.run_id)
    shown = {p.step for segment in path.main for p in segment}
    shown |= {p.step for p in path.apart} | set(path.not_run)
    assert not shown & set(NOT_DRAWN)
    at = _page(seven)
    keys = {str(b.key) for b in at.button}
    for step in NOT_DRAWN:
        assert f"trace_file_{step}" not in keys
        assert f"{step} no count" not in _path_text(at)


def test_rd6c_the_index_lists_the_stage1_files_then_validate_and_deploy(seven) -> None:
    at = _page(seven)
    assert not at.exception
    index = [
        str(b.key)[len("trace_file_") :] for b in at.button if str(b.key).startswith("trace_file_")
    ]
    assert index == [*commands.STAGE1_STEPS, *BUILT]


def test_rd6c_a_stage2_step_has_no_calls_section(seven) -> None:
    for step in BUILT:
        at = _page(seven, step)
        text = screen_text(at)
        assert tracepage.CALLS_TITLE not in text
        assert not any("calls-stage1" in c.value for c in at.code)
    at = _page(seven, "rfmt")
    assert tracepage.CALLS_TITLE in screen_text(at)


# ---------------------------------------------------------------------------------------------
# Before the freeze, and a seller dataset


def test_rd6c_validate_of_a_seller_before_the_freeze_shows_no_customer(seven) -> None:
    trace = read_trace(_file(seven, "validate"))
    forecast = next(t for t in trace.tables if t.name == "forecast")
    before = replace(
        trace,
        role="local",
        tables=tuple(t for t in trace.tables if t.name != "forecast"),
        withheld=Withheld(models.HIDDEN, None, {"forecast": forecast.rows_total}),
        notes=(),
    )
    path = seven.folder / "seller_before" / "validate.json"
    path.parent.mkdir(exist_ok=True)
    write_trace(path, before)
    at = _rendered(seven, path, before, seller_tables=True)
    assert not at.exception
    text = screen_text(at)
    assert models.HIDDEN in text
    assert [h.split(":")[0] for h in _headings(at)] == ["metrics", "classification"]
    for key in _forecast_keys(seven):
        assert key not in text


@pytest.mark.parametrize("step", SELLER_STEPS)
def test_rd6c_a_seller_file_shows_the_listed_tables_and_no_other(seven, step) -> None:
    path, trace = _seller_file(seven, step)
    listed = [t.name for t in trace.tables if t.name in tracepage.LOCAL_TABLES.get(step, ())]
    at = _rendered(seven, path, trace, seller_tables=True)
    assert not at.exception
    assert [h.split(" ")[0].rstrip(":") for h in _headings(at)] == listed
    assert len(at.table) == bool(trace.counts) + len(listed)
    assert not at.get("download_button")
    assert not at.get("dataframe")
    text = screen_text(at)
    assert not HEX64.search(text)
    if step in tracepage.LOCAL_TABLES:
        for note in trace.notes:
            assert note in text
    else:
        for note in trace.notes:
            assert note not in text
    if step == "deploy":
        assert all(f"({LABEL})" in h for h in _headings(at))


@pytest.mark.parametrize("step", ["rfmt", "deploy"])
def test_rd6c_the_run_page_shows_counts_only_for_a_seller(seven, step) -> None:
    path, trace = _seller_file(seven, step)
    at = _rendered(seven, path, trace, seller_tables=False)
    assert not at.exception
    assert not _headings(at)
    assert len(at.table) == bool(trace.counts)
    assert not at.get("download_button")
    text = screen_text(at)
    for note in trace.notes:
        assert note not in text
