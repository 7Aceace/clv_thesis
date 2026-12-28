"""RD-3: the steps from the cleaned lines to the customer features show the recorded run."""

from __future__ import annotations

import argparse
import io
import re
import shutil
import sqlite3
from contextlib import closing
from dataclasses import replace
from datetime import date, datetime
from types import SimpleNamespace

import openpyxl
import pandas as pd
import pytest
from helpers.files import write_xlsx
from helpers.frames import freeze
from helpers.runs import write_key
from matplotlib import image
from matplotlib.backends.backend_agg import FigureCanvasAgg

from clvpipe.core import guard, hashing, paths, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import pipeline
from clvpipe.trace import commands, features, policy, raw, source, writers
from clvpipe.trace.model import Trace, TraceRefused

COMMIT = "0123456789abcdef0123456789abcdef01234567"
STEPS = ("occasions", "splits", "sealed", "peak", "rfmt", "journey")
FOR_SELLERS = STEPS[:-1]
MONTHS = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip
PICKS = ["r1", "r2", "r3", "r4", "r5", "kept"]
DAY = re.compile(r"\b[0-9]{4}-[0-9]{2}-[0-9]{2}")


def edit(cfg, sql: str) -> None:
    with closing(sqlite3.connect(paths.main_path(cfg))) as conn, conn:
        conn.execute(sql)


def query(cfg, sql: str) -> list[tuple]:
    with closing(sqlite3.connect(paths.main_path(cfg))) as conn:
        return conn.execute(sql).fetchall()


def records(trace: Trace, name: str) -> list[dict]:
    found = next(t for t in trace.tables if t.name == name)
    return [dict(zip(found.columns, row, strict=True)) for row in found.rows]


def names(trace: Trace) -> list[str]:
    return [t.name for t in trace.tables]


def counts(trace: Trace) -> dict[str, tuple[int, int, int]]:
    return {c.name: (c.before, c.removed, c.after) for c in trace.counts}


@pytest.fixture(scope="session")
def shown(_built, tmp_path_factory):
    """Return the six steps of a finished run, with their files, loading each run once."""
    done = {}

    def make(kind: str = "synthetic", seed: int = 11) -> SimpleNamespace:
        if (kind, seed) in done:
            return done[kind, seed]
        built, cfg = _built(kind, seed)
        root = tmp_path_factory.mktemp(f"rd3_{kind}_{seed}")
        shutil.copytree(built, root, dirs_exist_ok=True)
        steps = FOR_SELLERS if kind == "local" else STEPS
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(root / "data"))
            patch.setenv("CLV_SECRETS_DIR", str(root / "secrets"))
            patch.setattr(registry, "git_state", lambda: registry.GitState(COMMIT, False))
            if kind == "local":
                guard._confirmed.add(cfg.dataset_id)
            loaded = source.load(cfg)
            traces = {s: commands.STEPS[s][1](loaded) for s in (*steps, "r5")}
            files = {
                s: writers.write_files(
                    traces[s], root / "out", chart=features.peak_chart(traces[s])
                )
                for s in steps
            }
            split = {
                row[0]: row
                for row in query(
                    cfg,
                    "SELECT split_id, calib_start, calib_end, holdout_start, holdout_end,"
                    " calib_months, holdout_months FROM split",
                )
            }
            people = {n for n in raw.joined(loaded)[raw.NAME] if n}
        guard._confirmed.discard(cfg.dataset_id)
        done[kind, seed] = SimpleNamespace(
            cfg=cfg, traces=traces, files=files, split=split, people=people,
            cutoff=split["reporting"][2], texts={},
        )  # fmt: skip
        return done[kind, seed]

    return make


def everything(run, step: str) -> str:
    """Return the text of all three outputs of a step, reading each Excel file once."""
    if step not in run.texts:
        book = openpyxl.load_workbook(run.files[step].xlsx, read_only=True)
        cells = [str(v) for s in book for row in s.iter_rows(values_only=True) for v in row if v]
        run.texts[step] = "\n".join(
            [writers.terminal_text(run.traces[step]), run.files[step].json.read_text(), *cells]
        )
    return run.texts[step]


# The recorded run


@pytest.mark.parametrize(
    ("seed", "after_r5", "main", "customers", "selection"),
    [
        (11, (1598, 1023, 1004), (1101, 715, 699), (258, 63, 195), 118),
        (7, (1620, 1010, 987), (1174, 736, 713), (264, 72, 192), 117),
    ],
)
def test_rd3_counts_match_the_recorded_run(shown, seed, after_r5, main, customers, selection):
    traces = shown(seed=seed).traces
    lines, orders, occasions = after_r5
    assert counts(traces["occasions"]) == {
        "rows": (lines, lines - occasions, occasions),
        "lines into orders": (lines, lines - orders, orders),
        "orders into occasions": (orders, orders - occasions, occasions),
    }
    divided = {
        "occasions": (occasions, occasions - main[2], main[2]),
        "orders": (orders, orders - main[1], main[1]),
        "lines": (lines, lines - main[0], main[0]),
    }
    assert counts(traces["sealed"]) == divided
    assert counts(traces["splits"]) == {
        **divided,
        "customers": customers,
        "selection customers": (customers[2], customers[2] - selection, selection),
    }
    assert counts(traces["peak"]) == {"orders": (main[1], 0, main[1])}
    found = counts(traces["rfmt"])
    assert found["rows"] == (main[2], main[2] - customers[2], customers[2])
    assert found["selection rows"][2] == selection
    checked = {
        (step, c.name) for step in STEPS for c in traces[step].counts if c.recorded is not None
    }
    assert checked == {
        ("splits", "lines"), ("splits", "customers"), ("splits", "selection customers"),
        ("sealed", "lines"), ("rfmt", "rows"), ("rfmt", "selection rows"),
    }  # fmt: skip
    assert all(c.match is not False for step in STEPS for c in traces[step].counts)


@pytest.mark.parametrize("seed", [7, 11])
def test_rd3_each_step_starts_where_the_last_one_ended(shown, seed):
    traces = shown(seed=seed).traces
    chain = ("r5", "occasions", "splits", "rfmt")
    for earlier, later in zip(chain, chain[1:], strict=False):
        first, second = traces[earlier], traces[later]
        assert (first.next_step, second.previous_step) == (later, earlier)
        assert first.output_digest == second.input_digest
        assert first.counts[0].after == second.counts[0].before
    assert traces["rfmt"].next_step == "fit"
    assert traces["sealed"].input_digest == traces["splits"].input_digest
    assert traces["sealed"].output_digest == traces["splits"].output_digest
    assert [traces[s].next_step for s in ("sealed", "peak", "journey")] == [None] * 3


@pytest.mark.parametrize(
    ("step", "sql"),
    [
        ("occasions", "DELETE FROM line_item WHERE rowid = 5"),
        ("occasions", "UPDATE order_header SET value_minor = value_minor + 1 WHERE rowid = 5"),
        ("occasions", "UPDATE orders SET value_minor = value_minor + 1 WHERE occasion_id = 5"),
        ("occasions", "UPDATE cleaning_ledger SET rows_removed = rows_removed + 1,"
                      " rows_out = rows_out - 1 WHERE seq = 5"),
        ("splits", "DELETE FROM line_item WHERE rowid = 5"),
        ("splits", "UPDATE split SET holdout_end = '2024-12-30' WHERE split_id = 'reporting'"),
        ("splits", "UPDATE split SET calib_months = 19 WHERE split_id = 'selection'"),
        ("splits", "DELETE FROM split WHERE split_id = 'adversarial'"),
        ("splits", "UPDATE split SET n_new_in_holdout = n_new_in_holdout + 1"
                   " WHERE split_id = 'reporting'"),
        ("splits", "UPDATE split SET n_new_in_holdout = n_new_in_holdout + 1"
                   " WHERE split_id = 'selection'"),
        ("splits", "UPDATE split SET n_new_in_holdout = 9 WHERE split_id = 'adversarial'"),
        ("peak", "UPDATE split SET peak_window = '10-11' WHERE split_id = 'reporting'"),
        ("peak", "UPDATE split SET peak_window_basis = replace(peak_window_basis, '/2', '/3')"
                 " WHERE split_id = 'reporting'"),
        ("peak", "UPDATE order_header SET order_date = '2022-01-05',"
                 " order_ts = '2022-01-05T10:00:00' WHERE rowid = 300"),
        ("rfmt", "UPDATE customer_calib SET m_x_amt = m_x_amt + 0.01 WHERE x > 3"),
        ("rfmt", "DELETE FROM customer_calib WHERE split_id = 'selection' AND x = 0"),
        ("rfmt", "UPDATE split SET n_customers_calib = n_customers_calib + 1"
                 " WHERE split_id = 'selection'"),
        ("journey", "UPDATE orders SET value_minor = value_minor + 1 WHERE occasion_id = 5"),
        ("journey", "UPDATE customer_calib SET t_x = t_x / 2 WHERE x > 3"),
        ("sealed", "UPDATE split SET sealed_sha256 = NULL"),
    ],
)  # fmt: skip
def test_rd3_a_changed_main_file_stops_with_4(stage1_run, step, sql):
    cfg = stage1_run()
    edit(cfg, sql)
    with pytest.raises(IntegrityFailure) as found:
        commands.run_step(cfg, step)
    assert found.value.exit_code == 4
    assert not (paths.reports_dir(cfg) / "trace").exists()


def test_rd3_a_run_made_after_the_load_stops_with_4(stage1_run):
    cfg = stage1_run()
    loaded = source.load(cfg)
    pipeline.run(cfg, seed=cfg.seed)
    with pytest.raises(IntegrityFailure, match="another run"):
        commands.STEPS["occasions"][1](loaded)


# occasions and splits


def test_rd3_merged_orders_become_one_occasion(shown):
    trace = shown().traces["occasions"]
    days = {r["occasion_id"]: r for r in records(trace, "occasions")}
    assert len(days) == 1004
    assert len({(r["customer_key"], r["occasion_date"]) for r in days.values()}) == 1004
    merged = pd.DataFrame(records(trace, "merged"))
    assert merged["occasion_id"].nunique() == 18
    assert len(merged) - 18 == 1023 - 1004
    for number, orders in merged.groupby("occasion_id"):
        day = days[number]
        assert day["n_orders"] == len(orders) >= 2
        assert day["value_minor"] == orders["value_minor"].sum()
        assert set(orders["order_date"]) == {day["occasion_date"]}
        assert set(orders["customer_key"]) == {day["customer_key"]}


def test_rd3_splits_shows_the_windows_of_the_plan(shown):
    run = shown()
    rows = {r["split_id"]: r for r in records(run.traces["splits"], "windows")}
    assert list(rows) == ["selection", "reporting", "adversarial"]
    assert rows["selection"]["calib_end"] == "2022-12-31"
    assert (rows["reporting"]["calib_start"], rows["reporting"]["calib_end"]) == (
        "2021-07-01", "2023-12-31",
    )  # fmt: skip
    peak = rows["adversarial"]
    assert (peak["calib_end"], peak["holdout_start"], peak["holdout_end"]) == (
        "2024-10-31", "2024-11-01", "2024-12-31",
    )  # fmt: skip
    assert peak["n_customers_calib"] is None  # sealed, and so is the number of new customers
    for name, stored in run.split.items():
        assert tuple(rows[name].values())[: len(stored)] == stored
    assert records(run.traces["splits"], "pairs") == records(run.traces["peak"], "pairs")


# sealed


def test_rd3_sealed_shows_the_match_and_the_freeze(stage1_run):
    cfg = stage1_run()
    digest = hashing.sha256_file(paths.sealed_path(cfg))
    trace, _ = commands.run_step(cfg, "sealed")
    text = "\n".join(trace.notes)
    assert trace.tables == ()
    assert text.count(f"sha256:{digest[:12]}") == 2  # the recorded hash, and the file now
    assert "nothing after the reporting cutoff" in text
    assert "not frozen" in text
    edit(cfg, "CREATE TABLE freeze (created_at TEXT)")
    edit(cfg, "INSERT INTO freeze VALUES ('2026-12-13T04:05:06Z')")
    text = "\n".join(commands.run_step(cfg, "sealed")[0].notes)
    assert "2026-12-13T04:05:06Z" in text
    assert "not frozen" not in text


def test_rd3_one_byte_added_to_the_sealed_file_stops_with_4(stage1_run):
    cfg = stage1_run()
    path = paths.sealed_path(cfg)
    path.chmod(0o600)
    with path.open("ab") as file:
        file.write(b"x")
    with pytest.raises(IntegrityFailure, match="sealed_hash") as found:
        commands.run_step(cfg, "sealed")
    assert found.value.exit_code == 4
    assert not (paths.reports_dir(cfg) / "trace").exists()


def test_rd3_a_holdout_count_in_the_main_file_stops_sealed(stage1_run):
    cfg = stage1_run()
    edit(
        cfg,
        "INSERT INTO holdout_actual SELECT 'reporting', customer_key, 1, run_id"
        " FROM orders WHERE occasion_id = 5",
    )
    with pytest.raises(IntegrityFailure, match="rule_s"):
        commands.run_step(cfg, "sealed")


def test_rd3_only_the_check_of_stage_1_reads_the_sealed_file(stage1_run):
    """Five steps work without the file, and `sealed` works on bytes that are no database."""
    cfg = stage1_run()
    path = paths.sealed_path(cfg)
    path.unlink()
    loaded = source.load(cfg)
    for step in STEPS:
        if step != "sealed":
            commands.STEPS[step][1](loaded)
    with pytest.raises(IntegrityFailure, match="missing"):
        commands.STEPS["sealed"][1](loaded)
    path.write_bytes(b"not a database")
    with closing(sqlite3.connect(paths.main_path(cfg))) as conn, conn:
        conn.execute(
            "UPDATE split SET sealed_sha256 = ? WHERE split_id = 'reporting'",
            (hashing.sha256_file(path),),
        )
    commands.STEPS["sealed"][1](loaded)


# peak


def test_rd3_peak_gives_the_table_of_the_panel_comments(shown):
    """PANEL_COMMENTS.md Section 3, seed 11."""
    trace = shown().traces["peak"]
    expected = {
        "January": (None, 14, 16), "February": (None, 11, 15), "March": (None, 14, 18),
        "April": (None, 19, 18), "May": (None, 12, 16), "June": (None, 38, 26),
        "July": (11, 18, 16), "August": (7, 10, 19), "September": (8, 20, 25),
        "October": (15, 15, 18), "November": (48, 53, 52), "December": (49, 55, 59),
    }  # fmt: skip
    rows = records(trace, "months")
    assert [r["month"] for r in rows] == list(MONTHS)
    assert {r["month"]: (r["y2021"], r["y2022"], r["y2023"]) for r in rows} == expected
    pairs = {r["pair"]: r for r in records(trace, "pairs")}
    assert len(pairs) == 12
    assert (pairs["11-12"]["average"], pairs["11-12"]["average_decimal"]) == ("219/2", 109.5)
    assert (pairs["10-11"]["average"], pairs["12-01"]["average"]) == ("69", "67")
    assert [p for p, r in pairs.items() if r["chosen"]] == ["11-12"]


def test_rd3_the_terminal_shows_all_twelve_months_and_pairs(shown):
    text = writers.terminal_text(shown().traces["peak"])
    assert "months: 12 of 12 rows" in text
    assert "pairs: 12 of 12 rows" in text
    assert all(re.search(rf"^{month} ", text, re.M) for month in MONTHS)


def short_export(data, make_cfg, people=5):
    """24 months from March 2022, so the calibration ends in February 2023: no full year."""
    header = ["Order ID", "Username (Buyer)", "Order Creation Date", "Order Status", "Quantity",
              "Deal Price", "SKU Reference No."]  # fmt: skip
    rows = []
    for i, month in enumerate(pd.period_range("2022-03", "2024-02", freq="M")):
        if i == 4:
            continue  # a calibration month without an order
        for day in {1, month.days_in_month}:
            stamp = f"{month}-{day:02d} 10:00"
            rows.append([f"{i}-{day}", f"syn_{i % people}", stamp, "Completed", 1, 10, "A"])
    write_xlsx(data / "public" / "short_t" / "raw" / "a.xlsx", [header, *rows])
    return make_cfg(
        "short_t", "synthetic", coverage_basis="observed",
        files=[{"path": "public/short_t/raw/"}],
    )  # fmt: skip


def test_rd3_peak_with_no_complete_year_has_no_pair(data_dirs, make_cfg, fake_git):
    cfg = short_export(data_dirs.data, make_cfg)
    pipeline.run(cfg, seed=1)
    trace, files = commands.run_step(cfg, "peak")
    rows = {r["month"]: r for r in records(trace, "months")}
    assert (rows["March"]["y2022"], rows["March"]["y2023"]) == (2, None)
    assert (rows["January"]["y2022"], rows["January"]["y2023"]) == (None, 2)
    assert rows["July"]["y2022"] == 0
    assert records(trace, "pairs") == []
    assert any("no complete calendar year" in note for note in trace.notes)
    assert files.png.read_bytes().startswith(b"\x89PNG")
    windows = records(commands.run_step(cfg, "splits")[0], "windows")
    assert [r["split_id"] for r in windows] == ["reporting"]


def test_rd3_the_chart_is_the_same_bytes_twice(shown):
    trace = shown().traces["peak"]
    first = features.peak_chart(trace)
    assert first is not None
    assert first == features.peak_chart(trace) == shown().files["peak"].png.read_bytes()


def test_rd3_the_chart_draws_the_numbers_of_the_table(shown):
    """Another number, or another chosen pair, gives another picture."""
    trace = shown().traces["peak"]
    months, pairs = trace.tables
    other = replace(months, rows=(("January", None, 40, 16), *months.rows[1:]))
    none = replace(pairs, rows=tuple((*row[:-1], None) for row in pairs.rows))
    pictures = {
        features.peak_chart(replace(trace, tables=found))
        for found in ((months, pairs), (other, pairs), (months, none))
    }
    assert len(pictures) == 3


@pytest.mark.parametrize(
    ("pair", "average", "bars"),
    [("12-01", "67", 4), ("11-12", "219/2", 4), ("11-12", "316/3", None), ("12-01", "66", None)],
)
def test_rd3_the_chart_marks_the_months_that_are_averaged(shown, pair, average, bars):
    """The marked bars give the average of the table, so 48 and 49 of 2021 are not marked."""
    trace = shown().traces["peak"]
    months, pairs = trace.tables
    chosen = replace(pairs, rows=((pair, average, 1.0, "yes"),), rows_total=1)
    trace = replace(trace, tables=(months, chosen))
    if bars is None:
        with pytest.raises(IntegrityFailure, match="average"):
            features.peak_chart(trace)
    else:
        picture = image.imread(io.BytesIO(features.peak_chart(trace)))[:, :, :3]
        orange = (abs(picture - [0xF4 / 255, 0x72 / 255, 0x30 / 255]) < 0.01).all(axis=2)
        row = orange[int(len(orange) * 0.85)]  # a line of the picture just above the axis
        assert (row[1:] & ~row[:-1]).sum() == bars


def test_rd3_the_labels_stay_apart_over_64_months(shown, monkeypatch):
    """July 2020 to October 2025, with close counts in the two months of the peak window."""
    drawn = []

    class Kept(features.Figure):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            drawn.append(self)

    monkeypatch.setattr(features, "Figure", Kept)
    trace = shown().traces["peak"]
    months, pairs = trace.tables
    calibration = {divmod(2020 * 12 + 6 + i, 12) for i in range(64)}  # (year, month - 1)
    counts = {10: 1499, 11: 1521}
    rows = tuple(
        (name, *(counts.get(n, 700) if (y, n) in calibration else None for y in range(2020, 2026)))
        for n, name in enumerate(policy.MONTH_NAMES)
    )
    months = replace(months, columns=("month", *(f"y{y}" for y in range(2020, 2026))), rows=rows)
    pairs = replace(pairs, rows=(("11-12", "3020", 3020.0, "yes"),), rows_total=1)
    assert features.peak_chart(replace(trace, tables=(months, pairs))) is not None
    canvas = FigureCanvasAgg(drawn[0])
    canvas.draw()
    renderer = canvas.get_renderer()
    axes = drawn[0].axes[0]
    boxes = [text.get_window_extent(renderer) for text in axes.texts]
    legend = axes.get_legend().get_window_extent(renderer)
    assert len(boxes) == 8
    assert not any(a.overlaps(b) for i, a in enumerate(boxes) for b in boxes[i + 1 :])
    assert not any(box.overlaps(legend) for box in boxes)
    assert all(box.y1 <= axes.get_window_extent(renderer).y1 for box in boxes)


def test_rd3_only_peak_has_a_chart(shown):
    files = shown().files
    assert [s for s in STEPS if files[s].png is not None] == ["peak"]


# The chart and the two files belong to one run


@pytest.mark.parametrize("held", ["peak.json", "peak.xlsx", "peak.png"])
def test_rd3_the_chart_and_both_files_are_replaced_together(shown, tmp_path, monkeypatch, held):
    trace = shown().traces["peak"]
    old = writers.write_files(trace, tmp_path, chart=b"old")
    before = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert set(before) == {"peak.json", "peak.xlsx", "peak.png"}
    move = writers.os.replace

    def replace_file(part, target):
        if target.name == held and part.name.endswith(".part"):
            raise PermissionError("held open")
        move(part, target)

    monkeypatch.setattr(writers.os, "replace", replace_file)
    with pytest.raises(TraceRefused, match="peak.png"):
        writers.write_files(replace(trace, title="new"), tmp_path, chart=b"new")
    assert {p.name: p.read_bytes() for p in tmp_path.iterdir()} == before
    monkeypatch.undo()
    writers.write_files(replace(trace, title="new"), tmp_path, chart=b"new")
    assert old.png.read_bytes() == b"new"
    assert Trace.from_json(old.json.read_bytes()).title == "new"


def test_rd3_the_command_names_the_chart(stage1_run, capsys):
    stage1_run()
    args = argparse.Namespace(dataset="synthetic", config_dir=None, seed=None)
    assert commands.COMMANDS["trace", "peak"].run(args) == 0
    assert "peak.png" in capsys.readouterr().out
    assert commands.COMMANDS["trace", "splits"].run(args) == 0
    assert ".png" not in capsys.readouterr().out


# rfmt


@pytest.mark.parametrize("seed", [7, 11])
def test_rd3_features_equal_customer_calib(shown, stage1_run, seed):
    cfg = stage1_run(seed=seed)
    stored = query(
        cfg,
        "SELECT substr(customer_key, 1, 12), split_id, x, t_x, t_cal, m_x_amt"
        " FROM customer_calib ORDER BY split_id, customer_key",
    )
    rows = records(shown(seed=seed).traces["rfmt"], "customers")
    assert [tuple(r.values()) for r in rows] == stored


def test_rd3_the_five_customers_stand_beside_their_occasions(shown):
    run = shown()
    trace = run.traces["rfmt"]
    five = records(trace, "five")
    assert len({r["customer_key"] for r in five}) == 5
    assert [r["x"] for r in five[:3]] == [0, 1, 2]
    assert five[4]["x"] == max(r["x"] for r in records(trace, "customers"))
    days = pd.DataFrame(records(trace, "occasions"))
    assert days.loc[days["customer_key"] == five[3]["customer_key"], "n_orders"].max() >= 2
    end = date.fromisoformat(run.cutoff)
    for row in five:  # Equations 24 to 27, worked out by hand from the occasions shown
        own = days[days["customer_key"] == row["customer_key"]]
        when = [date.fromisoformat(d) for d in own["occasion_date"]]
        repeats = own.loc[own["counted"] == "repeat", "value_minor"]
        assert list(own["counted"]) == ["first"] + ["repeat"] * (len(own) - 1)
        assert row["x"] == len(repeats)
        assert row["t_x"] == pytest.approx((when[-1] - when[0]).days / 7)
        assert row["t_cal"] == pytest.approx((end - when[0]).days / 7)
        assert row["m_x_amt"] == pytest.approx(repeats.mean() / 100 if len(repeats) else 0)


def test_rd3_the_picks_do_not_depend_on_the_key(stage1_run):
    """Keys differ on each laptop, and the customers shown must not."""
    cfg = stage1_run()

    def picks() -> list:
        trace, _ = commands.run_step(cfg, "rfmt")
        journey, _ = commands.run_step(cfg, "journey")
        figures = [[v for k, v in r.items() if k != "customer_key"] for r in records(trace, "five")]
        return [figures, records(journey, "picked")]

    first, old = picks(), query(cfg, "SELECT DISTINCT customer_key FROM orders")
    write_key(cfg, b"k" * 32)
    pipeline.run(cfg, seed=cfg.seed)
    assert not set(old) & set(query(cfg, "SELECT DISTINCT customer_key FROM orders"))
    assert picks() == first


def test_rd3_fewer_than_five_customers_are_all_shown(data_dirs, make_cfg, fake_git):
    cfg = short_export(data_dirs.data, make_cfg, people=3)
    pipeline.run(cfg, seed=1)
    trace, _ = commands.run_step(cfg, "rfmt")
    assert len({r["customer_key"] for r in records(trace, "five")}) == 3
    assert len(records(trace, "five")) == len(records(trace, "customers")) == 3


# journey


@pytest.mark.parametrize("seed", [7, 11])
def test_rd3_the_journey_follows_a_row_to_the_features(shown, seed):
    trace = shown(seed=seed).traces["journey"]
    picked = {r["journey"]: r for r in records(trace, "picked")}
    assert list(picked) == PICKS
    raw_rows = {r["journey"]: r for r in records(trace, "excel")}
    lines = pd.DataFrame(records(trace, "lines"))
    where = ["_src_file", "_src_sheet", "_src_row"]
    for name, row in picked.items():
        assert [raw_rows[name][c] for c in where] == [row[c] for c in where]
        assert raw_rows[name]["raw Order ID"] == row["order_id"]
        own = lines[lines["journey"] == name].set_index(where)
        fate = own.loc[tuple(row[c] for c in where), "what_happens"]
        assert fate == row["what_happens"] == ("kept" if name == "kept" else f"removed by {name}")
    twice = lines[lines["journey"] == "r3"]
    assert set(twice["what_happens"]) == {"kept", "removed by r3"}
    assert "r1" not in {
        r["journey"] for t in ("order", "occasion", "customer") for r in records(trace, t)
    }
    (order,) = [r for r in records(trace, "order") if r["journey"] == "kept"]
    (day,) = [r for r in records(trace, "occasion") if r["journey"] == "kept"]
    (customer,) = [r for r in records(trace, "customer") if r["journey"] == "kept"]
    assert order["order_id"] == picked["kept"]["order_id"]
    assert (order["customer_key"], order["order_date"]) == (
        day["customer_key"], day["occasion_date"],
    )  # fmt: skip
    assert day["n_orders"] >= 2
    assert customer["customer_key"] == day["customer_key"]
    assert customer["x"] >= 2


def test_rd3_the_journey_repeats_for_a_seed(stage1_run):
    cfg = stage1_run()
    loaded = source.load(cfg)

    def picked(seed):
        trace = commands.STEPS["journey"][1](replace(loaded, seed=seed))
        return trace.command, records(trace, "picked")

    trace, _ = commands.run_step(cfg, "journey", seed=3)
    command, first = trace.command, records(trace, "picked")
    assert command.endswith("--seed 3")
    assert picked(3) == (command, first)
    assert any(picked(seed)[1] != first for seed in (4, 5))
    command, usual = picked(None)
    assert "--seed" not in command
    assert usual == picked(cfg.seed)[1]


def test_rd3_a_rule_that_removes_nothing_has_no_journey(data_dirs, make_cfg, fake_git):
    cfg = short_export(data_dirs.data, make_cfg)
    pipeline.run(cfg, seed=1)
    trace, _ = commands.run_step(cfg, "journey")
    assert [r["journey"] for r in records(trace, "picked")] == ["kept"]
    assert sum("removes no row" in note for note in trace.notes) == 5


# What may be shown


@pytest.mark.parametrize("step", STEPS)
def test_rd3_no_step_shows_a_username(shown, step):
    run = shown()
    text = everything(run, step)
    assert len(run.people) > 200
    assert not [name for name in run.people if name in text]
    assert "Username" not in text


@pytest.mark.parametrize("step", STEPS)
def test_rd3_no_full_key_and_every_file_reads_back(shown, step):
    run = shown()
    assert not writers.HEX64.search(everything(run, step))
    assert Trace.from_json(run.files[step].json.read_bytes()) == run.traces[step]


def test_rd3_a_seller_gets_the_months_the_pairs_and_the_chart(shown):
    run, same = shown("local", 7), shown(seed=7)
    trace = run.traces["peak"]
    assert records(trace, "months") == records(same.traces["peak"], "months")
    assert records(trace, "pairs") == records(same.traces["peak"], "pairs")
    assert list(records(trace, "months")[0]) == ["month", "y2021", "y2022", "y2023"]
    chart = run.files["peak"].png.read_bytes()
    assert chart == features.peak_chart(replace(trace, dataset="another"))  # it is not named
    synthetic = same.traces["peak"]
    assert features.peak_chart(synthetic) != features.peak_chart(replace(synthetic, dataset="x"))


def test_rd3_a_seller_gets_one_row_per_customer_and_no_occasion(shown):
    trace = shown("local", 7).traces["rfmt"]
    assert names(trace) == ["customers"]
    assert trace.tables[0].columns == ("customer_key", "split_id", "x", "t_x", "t_cal", "m_x_amt")
    assert len(trace.tables[0].rows) == 192 + 117
    assert trace.withheld.rows["occasions"] > 5


@pytest.mark.parametrize("step", FOR_SELLERS)
def test_rd3_a_seller_gets_no_raw_row_and_no_date_outside_peak(shown, step):
    run = shown("local", 7)
    text = everything(run, step)
    assert not [p for p in ("syn_", "SYN", ".xlsx", "_src_") if p in text]
    assert counts(run.traces[step]) == counts(shown(seed=7).traces[step])
    if step in ("occasions", "splits", "sealed"):
        assert run.traces[step].tables == ()
    if step != "peak":
        assert not re.search(r"\b[0-9]{4}-[0-9]{2}\b", text)


def test_rd3_a_seller_has_no_journey(stage1_run):
    cfg = stage1_run("local")
    guard._confirmed.add(cfg.dataset_id)
    with pytest.raises(TraceRefused, match="journey"):
        commands.run_step(cfg, "journey")


@pytest.mark.parametrize("step", STEPS)
def test_rd3_a_public_dataset_shows_no_row_after_the_cutoff(shown, step):
    run, same = shown("public", 7), shown(seed=7)
    trace = run.traces[step]
    for found in trace.tables:
        if found.name == "windows":
            continue  # the dates of the windows, not of a row
        days = [m for row in found.rows for v in row for m in DAY.findall(str(v))]
        assert all(day <= run.cutoff for day in days), found.name
    if step == "occasions":
        for name, day in (("orders", "order_date"), ("occasions", "occasion_date")):
            rows = [r[day] for r in records(same.traces[step], name)]
            assert max(rows) > run.cutoff
            assert [r[day] for r in records(trace, name)] == [d for d in rows if d <= run.cutoff]
            total = next(t.rows_total for t in trace.tables if t.name == name)
            assert total == len(rows)
            assert trace.withheld.rows[name] == sum(d > run.cutoff for d in rows)


def test_rd3_a_frozen_public_dataset_is_shown_in_full(stage1_run):
    cfg = stage1_run("public")
    freeze(cfg)
    trace, _ = commands.run_step(cfg, "occasions")
    assert trace.withheld is None
    assert len(records(trace, "occasions")) == 987


def test_rd3_a_benchmark_cut_gives_occasions_only(data_dirs, make_cfg, fake_git):
    header = ["Invoice", "StockCode", "Quantity", "InvoiceDate", "Price", "Customer ID"]
    path = write_xlsx(
        data_dirs.data / "public" / "cut_t" / "raw" / "a.xlsx",
        [
            header,
            ["1", "A", 1, datetime(2024, 3, 1, 10, 0), 2.5, 1],
            ["2", "A", 1, datetime(2024, 3, 1, 11, 0), 2.5, 1],
            ["3", "A", 1, datetime(2024, 3, 9, 10, 0), 2.5, 2],
            ["4", "A", 1, datetime(2024, 5, 1, 10, 0), 2.5, 2],
        ],
    )
    cfg = make_cfg(
        "cut_t", "benchmark_cut", loader="online_retail_ii",
        column_map="online_retail_ii", status_map="online_retail_ii", r5=False, split=False,
        benchmark_cut={"start": "2024-03-01", "end": "2024-03-31"}, coverage_basis="observed",
        files=[{"path": "public/cut_t/raw/a.xlsx", "sha256": hashing.sha256_file(path)}],
    )  # fmt: skip
    pipeline.run(cfg, seed=1)
    before, _ = commands.run_step(cfg, "r4")
    trace, _ = commands.run_step(cfg, "occasions")
    assert (before.next_step, trace.previous_step, trace.next_step) == ("occasions", "r4", None)
    assert before.output_digest == trace.input_digest
    assert counts(trace)["orders into occasions"] == (3, 1, 2)
    assert trace.tables == ()
    for step in STEPS[1:]:
        with pytest.raises(TraceRefused):
            commands.run_step(cfg, step)


# An average that looks like a mobile number


def test_rd3_the_decimals_of_an_average_are_no_mobile_number(shown, tmp_path):
    """22 repeats, 21 of 31,054.09 and one of 31,054.14, average 31,054.09227272727."""
    average = (21 * 31054.09 + 31054.14) / 22
    assert "09227272727" in str(average)
    trace = shown().traces["rfmt"]
    five = trace.tables[0]
    trace = replace(trace, tables=(replace(five, rows=((*five.rows[0][:-1], average),)),))
    assert str(average) in writers.terminal_text(trace, 200)
    files = writers.write_files(trace, tmp_path)
    assert Trace.from_json(files.json.read_bytes()) == trace


def test_rd3_a_cut_hash_that_looks_like_a_number_is_written(shown, tmp_path):
    trace = shown().traces["sealed"]
    made = replace(trace, notes=("Recorded by the run: sha256:09171234567a.",))
    assert writers.write_files(made, tmp_path / "a").json.exists()
    typed = replace(trace, notes=("call 09171234567",))
    with pytest.raises(IntegrityFailure, match="mobile number"):
        writers.write_files(typed, tmp_path / "b")


# The two tables that name no customer


def test_rd3_the_peak_table_takes_the_months_and_the_pairs():
    months = pd.DataFrame({"month": ["January"], "y2022": [14], "y2023": [None]}, dtype=object)
    assert policy.make_peak_table("months", months).rows == (("January", 14, None),)
    pairs = pd.DataFrame(
        [["11-12", "219/2", 109.5, "yes"], ["12-01", "67", 67.0, None]],
        columns=["pair", "average", "average_decimal", "chosen"],
    )
    assert policy.make_peak_table("pairs", pairs).rows == (
        ("11-12", "219/2", 109.5, "yes"), ("12-01", "67", 67.0, None),
    )  # fmt: skip


@pytest.mark.parametrize(
    ("name", "column", "value"),
    [
        ("months", "month", "juan_private"),
        ("months", "month", "2022-01"),
        ("months", "y2022", "juan_private"),
        ("months", "y2022", 1.5),
        ("months", "y2022", -1),
        ("months", "y2022", True),
        ("months", "juan_private", 1),
        ("months", "customer_key", "a" * 64),
        ("months", "y20222", 1),
        ("pairs", "pair", "13-01"),
        ("pairs", "pair", "juan_private"),
        ("pairs", "average", "219/2 juan_private"),
        ("pairs", "average_decimal", "juan_private"),
        ("pairs", "chosen", "juan_private"),
        ("pairs", "y2022", 1),
        ("juan_private", "month", "January"),
    ],
)
def test_rd3_the_peak_table_refuses_anything_else(name, column, value):
    with pytest.raises(ValueError, match="peak table") as found:
        policy.make_peak_table(name, pd.DataFrame({column: [value]}, dtype=object))
    assert "private" not in str(found.value)
    assert "a" * 64 not in str(found.value)
