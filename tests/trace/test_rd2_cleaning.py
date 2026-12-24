"""RD-2: the steps from the export to R5 show the recorded run, one joined to the next."""

from __future__ import annotations

import json
import shutil
import sqlite3
from collections import Counter
from contextlib import closing
from datetime import datetime
from types import SimpleNamespace

import openpyxl
import pytest
from helpers.files import write_csv, write_xlsx

from clvpipe.core import db, guard, hashing, paths, registry
from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import loaders, pipeline
from clvpipe.trace import commands, policy, source, writers
from clvpipe.trace.model import Trace, TraceRefused

COMMIT = "0123456789abcdef0123456789abcdef01234567"
CHAIN = ("read", "canonical", "r1", "r2", "r3", "r4", "r5")
ALL = ("export", "read", "canonical", "hash", "r1", "r2", "r3", "r4", "r5")
RULES = {
    "r2": "R2_status",
    "r3": "R3_duplicate",
    "r4": "R4_non_positive",
    "r5": "R5_outside_months",
}
NAMED = {"read", "canonical", "hash"}  # the only steps that may show a username


@pytest.fixture(scope="session")
def shown(_built, tmp_path_factory):
    """Return every step of a finished run, with its files, loading each run once."""
    done = {}

    def make(kind: str = "synthetic", seed: int = 11) -> SimpleNamespace:
        if (kind, seed) in done:
            return done[kind, seed]
        built, cfg = _built(kind, seed)
        root = tmp_path_factory.mktemp(f"shown_{kind}_{seed}")
        shutil.copytree(built, root, dirs_exist_ok=True)
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(root / "data"))
            patch.setenv("CLV_SECRETS_DIR", str(root / "secrets"))
            patch.setattr(registry, "git_state", lambda: registry.GitState(COMMIT, False))
            if kind == "local":
                guard._confirmed.add(cfg.dataset_id)
            loaded = source.load(cfg)
            steps = [s for s in ALL if s != "export" or kind == "synthetic"]
            traces = {step: commands.STEPS[step][1](loaded) for step in steps}
            files = {s: writers.write_files(t, root / "out") for s, t in traces.items()}
            with closing(db.connect(paths.main_path(cfg), readonly=True)) as conn:
                ledger = {
                    r[0]: tuple(r[1:])
                    for r in conn.execute(
                        "SELECT rule, rows_in, rows_removed, rows_out FROM cleaning_ledger"
                    )
                }
                cutoff = conn.execute(
                    "SELECT calib_end FROM split WHERE split_id = 'reporting'"
                ).fetchone()[0]
            manifest = next((root / "data").rglob("manifest.json"))
        guard._confirmed.discard(cfg.dataset_id)
        done[kind, seed] = SimpleNamespace(
            cfg=cfg, loaded=loaded, traces=traces, files=files, ledger=ledger,
            cutoff=cutoff[:10], cases=json.loads(manifest.read_text())["edge_cases"], texts={},
        )  # fmt: skip
        return done[kind, seed]

    return make


def table(trace: Trace, name: str) -> list[dict]:
    found = next(t for t in trace.tables if t.name == name)
    return [dict(zip(found.columns, row, strict=True)) for row in found.rows]


def counts(trace: Trace) -> dict[str, tuple[int, int, int]]:
    return {c.name: (c.before, c.removed, c.after) for c in trace.counts}


def everything(run, step: str) -> str:
    """Return the text of all three outputs of a step, reading each Excel file once."""
    if step in run.texts:
        return run.texts[step]
    book = openpyxl.load_workbook(run.files[step].xlsx, read_only=True)
    cells = [str(v) for s in book for row in s.iter_rows(values_only=True) for v in row if v]
    run.texts[step] = "\n".join(
        [writers.terminal_text(run.traces[step]), run.files[step].json.read_text(), *cells]
    )
    return run.texts[step]


def one_file(path) -> list[dict]:
    """Return the `files` of a public config, which names each file with its hash."""
    name = path.relative_to(paths.data_dir()).as_posix()
    return [{"path": name, "sha256": hashing.sha256_file(path)}]


def hand_made(cfg) -> source.Source:
    """Return a small dataset as `source.load` would, with the pipeline's own ledger."""
    entries = pipeline._clean(cfg, None).ledger
    frame = loaders.get_loader(cfg)(cfg).frame
    return source.Source(
        cfg, frame, "run", COMMIT, registry.GitState(COMMIT, False),
        {e.rule: (e.rows_in, e.rows_removed, e.rows_out) for e in entries},
        policy.Policy("all"), ("made_up",),
    )  # fmt: skip


# The recorded run


@pytest.mark.parametrize("seed", [7, 11])
@pytest.mark.parametrize("step", RULES)
def test_rd2_counts_equal_the_ledger(shown, step, seed):
    run = shown(seed=seed)
    trace = run.traces[step]
    assert counts(trace)["rows"] == run.ledger[RULES[step]]
    assert trace.counts[0].match is True
    totals = {t.name: t.rows_total for t in trace.tables}
    assert (totals["before"], totals["removed"], totals["after"]) == run.ledger[RULES[step]]
    assert sum(r["removed"] == "yes" for r in table(trace, "before")) == totals["removed"]


@pytest.mark.parametrize("seed", [7, 11])
def test_rd2_each_step_starts_where_the_last_one_ended(shown, seed):
    run = shown(seed=seed)
    for earlier, later in zip(CHAIN, CHAIN[1:], strict=False):
        first, second = run.traces[earlier], run.traces[later]
        assert (first.next_step, second.previous_step) == (later, earlier)
        assert first.output_digest == second.input_digest
        assert first.counts[0].after == second.counts[0].before
    assert run.traces["export"].output_digest == run.traces["read"].input_digest
    assert run.traces["hash"].input_digest == run.traces["canonical"].output_digest


@pytest.mark.parametrize("seed", [7, 11])
def test_rd2_the_rows_after_are_the_rows_before_the_next_step(shown, seed):
    run = shown(seed=seed)
    where = ("_src_file", "_src_sheet", "_src_row")
    for earlier, later in zip(CHAIN[2:], CHAIN[3:], strict=False):
        after = [tuple(r[c] for c in where) for r in table(run.traces[earlier], "after")]
        before = [tuple(r[c] for c in where) for r in table(run.traces[later], "before")]
        assert after == before


@pytest.mark.parametrize(
    ("step", "sql"),
    [
        ("read", "UPDATE cleaning_ledger SET rows_in = rows_in + 1, rows_out = rows_out + 1"),
        ("hash", "UPDATE cleaning_ledger SET rows_in = rows_in + 1, rows_out = rows_out + 1"),
        (
            "r4",
            "UPDATE cleaning_ledger SET rows_removed = rows_removed + 1, rows_out = rows_out - 1"
            " WHERE seq = 4",
        ),
        (
            "r5",
            "UPDATE cleaning_ledger SET rows_removed = rows_removed + 1, rows_out = rows_out - 1"
            " WHERE seq = 5",
        ),
        ("r5", "DELETE FROM cleaning_ledger WHERE seq = 5"),
    ],
)
def test_rd2_a_changed_ledger_stops_with_4(stage1_run, step, sql):
    cfg = stage1_run()
    with closing(sqlite3.connect(paths.main_path(cfg))) as conn, conn:
        conn.execute(sql)
    with pytest.raises(IntegrityFailure) as found:
        commands.run_step(cfg, step)
    assert found.value.exit_code == 4
    assert not (paths.reports_dir(cfg) / "trace").exists()


# read and canonical


def test_rd2_read_counts_the_rows_of_each_file(shown):
    found = counts(shown().traces["read"])
    assert found == {"rows": (1797, 0, 1797), "file 0": (887, 0, 887), "file 1": (910, 0, 910)}


def test_rd2_read_shows_the_cells_of_the_export(shown):
    run = shown()
    row = table(run.traces["read"], "after")[500]
    folder = run.files["read"].json.parents[1] / "data"
    book = openpyxl.load_workbook(folder / run.loaded.files[row["_src_file"]])
    sheet = book[row["_src_sheet"]]
    header = [c.value for c in sheet[3]]  # below two title rows
    cells = dict(zip(header, [c.value for c in sheet[row["_src_row"]]], strict=True))
    for name in ("Order ID", "Username (Buyer)", "Deal Price", "Quantity", "Order Status"):
        assert row[name] == cells[name]


def test_rd2_canonical_sets_each_raw_cell_beside_its_field(shown):
    trace = shown().traces["canonical"]
    rows = table(trace, "fields")
    assert len(rows) == 1797
    for row in rows[:200]:
        assert row["order_id"] == row["raw Order ID"]
        assert row["line_net_value"] == round(row["raw Deal Price"] * 100) * row["quantity"]
        assert row["order_timestamp"][:16] == row["raw Order Creation Date"].replace(" ", "T")
    assert any("minor units" in note for note in trace.notes)
    assert any("line_net_value" in n and "Deal Price" in n for n in trace.notes)


# hash


def test_rd2_hash_counts_the_names(shown):
    trace = shown().traces["hash"]
    assert counts(trace) == {
        "rows": (1797, 0, 1797),
        "names hashed": (1797, 1, 1796),
        "different names": (270, 1, 269),
        "names in several files": (269, 160, 109),
    }


def test_rd2_hash_gives_one_key_to_each_name(shown):
    rows = table(shown().traces["hash"], "names")
    pairs = {(r["normalized"], r["customer_key"]) for r in rows}
    assert len(pairs) == len({name for name, _ in pairs}) == len({key for _, key in pairs}) == 270
    assert [r["customer_key"] for r in rows if r["normalized"] is None] == [None]
    assert all(len(key) == 12 for _, key in pairs if key)
    keys = {r["raw_name"]: r["customer_key"] for r in rows}
    assert keys["syn_spacebuyer "] == keys["syn_spacebuyer"]
    assert keys["syn_CaseBuyer"] != keys["syn_casebuyer"]


def test_rd2_hash_reads_a_numeric_id_as_the_loader_does(data_dirs, make_cfg, fake_git):
    header = ["Invoice", "StockCode", "Quantity", "InvoiceDate", "Price", "Customer ID"]
    day = datetime(2024, 3, 1, 10, 0)
    path = write_xlsx(
        data_dirs.data / "public" / "retail_t" / "raw" / "a.xlsx",
        [
            header,
            ["1", "A", 1, day, 2.5, 13085.0],
            ["2", "A", 1, day, 2.5, "13085"],
            ["3", "A", 1, day, 2.5, None],
            ["C4", "A", 1, day, 2.5, 13086],
        ],
    )
    cfg = make_cfg(
        "retail_t", "benchmark", loader="online_retail_ii",
        column_map="online_retail_ii", status_map="online_retail_ii",
        coverage_basis="observed", files=one_file(path),
    )  # fmt: skip
    loaded = hand_made(cfg)
    rows = table(commands.STEPS["hash"][1](loaded), "names")
    assert [r["normalized"] for r in rows] == ["13085", "13085", None, "13086"]
    assert rows[0]["customer_key"] == rows[1]["customer_key"] != rows[3]["customer_key"]
    assert rows[2]["customer_key"] is None
    labels = counts(commands.STEPS["r2"][1](loaded))
    assert labels["completed"] == (2, 0, 2)
    assert labels["cancelled"] == (1, 1, 0)


def test_rd2_hash_reads_the_empty_marker_as_no_name(data_dirs, make_cfg, fake_git):
    header = ["increment_id", "Customer ID", "created_at", "status", "qty_ordered", "price",
              "sku", "category_name_1"]  # fmt: skip
    path = write_csv(
        data_dirs.data / "public" / "pak_t" / "raw" / "a.csv",
        [
            header,
            ["1", "7", "7/1/2016", "complete", "1", "10", "A", "X"],
            ["2", "#N/A", "7/1/2016", "complete", "1", "10", "A", "X"],
            ["", "", "", "", "", "", "", ""],
            ["3", "7", "7/2/2016", "", "1", "10", "A", "X"],
        ],
    )
    cfg = make_cfg(
        "pak_t", "comparison", loader="pakistan", column_map="pakistan", status_map="pakistan",
        coverage_basis="observed", files=one_file(path),
    )  # fmt: skip
    loaded = hand_made(cfg)
    trace = commands.STEPS["hash"][1](loaded)
    assert [(r["raw_name"], r["read_as"]) for r in table(trace, "names")] == [
        ("7", "7"), ("#N/A", None), ("7", "7"),
    ]  # fmt: skip
    assert counts(trace)["names hashed"] == (3, 1, 2)
    assert counts(commands.STEPS["read"][1](loaded))["rows"] == (4, 1, 3)
    assert counts(commands.STEPS["r2"][1](loaded))['""'] == (1, 1, 0)


# export


@pytest.mark.parametrize("seed", [7, 11])
def test_rd2_export_reads_what_was_planted(shown, seed):
    run = shown(seed=seed)
    items = {r["item"]: r for r in table(run.traces["export"], "planted")}
    expected = {7: (1096, 935, 899), 11: (1116, 887, 910)}[seed]
    names = ("orders", "rows shopee_like_a.xlsx", "rows shopee_like_b.xlsx")
    for name, number in zip(names, expected, strict=True):
        assert items[name]["planted"] == items[name]["read"] == number
    assert any(f"seed {seed}." in note for note in run.traces["export"].notes)
    cases = table(run.traces["export"], "cases")
    assert {r["case"] for r in cases} == set(run.cases)
    planted = run.cases["duplicate_row"][0]
    assert [r["rows_read"] for r in cases if r["planted"] == planted] == [2]


@pytest.mark.parametrize(
    "change",
    [
        lambda m: m["n_rows"].update(a=m["n_rows"]["a"] + 1),
        lambda m: m.update(n_orders=1),
        lambda m: m["edge_cases"].update(duplicate_row=["SYN_NOT_THERE"]),
        lambda m: m.update(coverage=["2021-06-15 00:00", "2022-01-01 00:00"]),
        lambda m: m.pop("n_rows"),
    ],
)
def test_rd2_export_stops_when_the_manifest_differs(stage1_run, change):
    cfg = stage1_run()
    path = paths.data_dir() / cfg.files[0].path / "fixtures" / "manifest.json"
    data = json.loads(path.read_text())
    change(data)
    path.write_text(json.dumps(data))
    with pytest.raises(IntegrityFailure, match="trace_export"):
        commands.run_step(cfg, "export")


def test_rd2_export_without_a_manifest_is_refused(stage1_run):
    cfg = stage1_run()
    (paths.data_dir() / cfg.files[0].path / "fixtures" / "manifest.json").unlink()
    with pytest.raises(TraceRefused, match="manifest"):
        commands.run_step(cfg, "export")


@pytest.mark.parametrize("kind", ["public", "local"])
def test_rd2_export_is_for_synthetic_data_only(shown, kind):
    with pytest.raises(TraceRefused, match="synthetic"):
        commands.STEPS["export"][1](shown(kind, 7).loaded)


# r2 to r5


@pytest.mark.parametrize("seed", [7, 11])
def test_rd2_r2_counts_the_removed_rows_by_raw_label(shown, seed):
    run = shown(seed=seed)
    trace = run.traces["r2"]
    removed = table(trace, "removed")
    labels = {n: c for n, c in counts(trace).items() if n != "rows"}
    assert labels["Completed"][1] == 0
    assert {n: c[1] for n, c in labels.items() if c[1]} == Counter(r["raw_status"] for r in removed)
    assert sum(c[0] for c in labels.values()) == counts(trace)["rows"][0]
    by_order = {r["order_id"]: r["raw_status"] for r in removed}
    for case, label in (("cancelled", "Cancelled"), ("returned", "Returned"),
                        ("refunded", "Refunded"), ("unpaid", "Unpaid")):  # fmt: skip
        assert by_order[run.cases[f"status_{case}"][0]] == label


@pytest.mark.parametrize("seed", [7, 11])
def test_rd2_r3_shows_the_copy_that_is_kept(shown, seed):
    run = shown(seed=seed)
    trace = run.traces["r3"]
    where = ("_src_file", "_src_sheet", "_src_row")
    after = {tuple(r[c] for c in where): r for r in table(trace, "after")}
    removed = table(trace, "removed")
    for row in removed:
        kept = after[row["kept_src_file"], row["kept_src_sheet"], row["kept_src_row"]]
        assert all(kept[c] == row[c] for c in kept if c not in where)
        same = row["kept_src_file"] == row["_src_file"]
        assert row["copy"] == ("within one file" if same else "across files")
    found = counts(trace)
    split = Counter(r["copy"] for r in removed)
    assert found["within one file"][1] == split["within one file"] == 1
    assert found["across files"][1] == split["across files"] == len(removed) - 1
    assert found["across files"][2] == found["rows"][2]
    (inside,) = [r for r in removed if r["copy"] == "within one file"]
    assert [inside["order_id"]] == run.cases["duplicate_row"]
    assert {r["order_id"] for r in removed} - {inside["order_id"]} <= set(
        run.cases["overlap_window"]
    )


def test_rd2_r4_shows_the_planted_line(shown):
    run = shown()
    trace = run.traces["r4"]
    (row,) = table(trace, "removed")
    assert [row["order_id"]] == run.cases["zero_value_line"]
    assert (row["why"], row["line_net_value"]) == ("line at 0 or less", 0)
    assert counts(trace)["orders"][1] == 0


def test_rd2_r4_shows_lines_and_orders_separately(data_dirs, make_cfg, fake_git):
    """Order 2 has two good lines, and a seller voucher that takes its value to 0."""
    header = ["Order ID", "Username (Buyer)", "Order Creation Date", "Order Status", "Quantity",
              "Deal Price", "SKU Reference No.", "Seller Voucher(PHP)"]  # fmt: skip
    day = "2024-03-01 10:00"
    write_xlsx(
        data_dirs.data / "public" / "voucher_t" / "raw" / "a.xlsx",
        [
            header,
            ["1", "syn_a", day, "Completed", 1, 10, "A", 0],
            ["1", "syn_a", day, "Completed", 1, 0, "B", 0],
            ["2", "syn_b", day, "Completed", 1, 10, "A", 30],
            ["2", "syn_b", day, "Completed", 2, 10, "B", 30],
            ["3", "syn_c", day, "Completed", 1, 0, "A", 0],
        ],
    )
    cfg = make_cfg("voucher_t", "synthetic")
    trace = commands.STEPS["r4"][1](hand_made(cfg))
    assert counts(trace) == {
        "rows": (5, 4, 1),
        "lines at 0 or less": (5, 2, 3),
        "lines of orders at 0 or less": (3, 2, 1),
        "orders": (3, 2, 1),
    }
    assert [(r["order_id"], r["why"]) for r in table(trace, "removed")] == [
        ("1", "line at 0 or less"), ("2", "order at 0 or less"),
        ("2", "order at 0 or less"), ("3", "line at 0 or less"),
    ]  # fmt: skip
    assert [(r["order_id"], r["removed"], r["value_minor"]) for r in table(trace, "orders")] == [
        ("1", None, 1000), ("2", "yes", 0),
    ]  # fmt: skip


@pytest.mark.parametrize("seed", [7, 11])
def test_rd2_r5_counts_the_removed_rows_by_month(shown, seed):
    run = shown(seed=seed)
    trace = run.traces["r5"]
    months = {n: c for n, c in counts(trace).items() if n != "rows"}
    assert set(months) == {"2021-06", "2025-01"}
    found = Counter(r["order_timestamp"][:7] for r in table(trace, "removed"))
    assert {n: c[1] for n, c in months.items()} == found
    assert all(c[2] == 0 for c in months.values())


def test_rd2_a_benchmark_cut_has_no_r5(data_dirs, make_cfg, fake_git):
    header = ["Invoice", "StockCode", "Quantity", "InvoiceDate", "Price", "Customer ID"]
    path = write_xlsx(
        data_dirs.data / "public" / "cut_t" / "raw" / "a.xlsx",
        [
            header,
            ["1", "A", 1, datetime(2024, 3, 1, 10, 0), 2.5, 1],
            ["2", "A", 1, datetime(2024, 5, 1, 10, 0), 2.5, 2],
        ],
    )
    cfg = make_cfg(
        "cut_t", "benchmark_cut", loader="online_retail_ii",
        column_map="online_retail_ii", status_map="online_retail_ii", r5=False, split=False,
        benchmark_cut={"start": "2024-03-01", "end": "2024-03-31"},
        coverage_basis="observed", files=one_file(path),
    )  # fmt: skip
    loaded = hand_made(cfg)
    assert counts(commands.STEPS["canonical"][1](loaded))["rows"] == (2, 1, 1)
    assert counts(commands.STEPS["hash"][1](loaded))["rows"] == (1, 0, 1)
    assert commands.STEPS["r4"][1](loaded).next_step is None
    with pytest.raises(TraceRefused, match="R5"):
        commands.STEPS["r5"][1](loaded)


# What may be shown


def test_rd2_a_name_is_shown_only_where_it_is_read_and_hashed(shown):
    run = shown()
    for step in ALL:
        assert ("syn_sameday" in everything(run, step)) == (step in NAMED), step


def test_rd2_no_full_key_in_any_output(shown):
    run = shown()
    for step in ALL:
        assert not writers.HEX64.search(everything(run, step)), step


@pytest.mark.parametrize("step", [s for s in ALL if s != "export"])
def test_rd2_a_local_dataset_gives_counts_only(shown, step):
    run = shown("local", 7)
    trace = run.traces[step]
    assert trace.tables == ()
    assert trace.withheld is not None
    text = everything(run, step)
    assert not any(private in text for private in ("syn_", "SYN", ".xlsx"))
    assert trace.counts[0].before == shown(seed=7).traces[step].counts[0].before


@pytest.mark.parametrize("step", [s for s in ALL if s != "export"])
def test_rd2_a_public_dataset_shows_no_row_after_the_cutoff(shown, step):
    run = shown("public", 7)
    trace = run.traces[step]
    assert trace.withheld.cutoff == run.cutoff
    late = {
        (r["_src_file"], r["_src_row"])
        for r in table(shown(seed=7).traces["canonical"], "after")
        if r["order_timestamp"] is None or r["order_timestamp"][:10] > run.cutoff
    }
    assert late
    for found in trace.tables:
        rows = table(trace, found.name)
        assert found.rows_total == len(rows) + trace.withheld.rows[found.name]
        if found.name == "orders":
            assert max(r["order_date"] for r in rows) <= run.cutoff
        else:
            assert not late & {(r["_src_file"], r["_src_row"]) for r in rows}


def test_rd2_every_step_reads_back_from_its_file(shown):
    run = shown()
    for step in ALL:
        assert Trace.from_json(run.files[step].json.read_bytes()) == run.traces[step]


def test_rd2_the_terminal_lines_up_long_names(shown):
    """A status label can be longer than the column the numbers start in."""
    lines = writers.terminal_text(shown().traces["r4"]).splitlines()
    rows = [ln for ln in lines if ln.endswith(("match", "not recorded"))]
    assert len({len(ln.removesuffix("match").removesuffix("not recorded")) for ln in rows}) == 1


def test_rd2_every_step_is_a_command():
    assert {step for _, step in commands.COMMANDS} >= set(ALL)
