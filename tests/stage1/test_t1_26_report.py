"""T1.26: the Stage 1 report is aggregate-only, holds no 64-hex string and no customer-level row.

Most tests fill a main file by hand through the schema, so each one controls every row. The
last two read main files that the split builder (S1.7, `build_splits`) writes from hand-made
orders, through `tests/helpers/frames.py`. The end-to-end synthetic run of T1.26 joins this file
with the Stage 1 runner (S1.9b). Every value is synthetic; customer keys are SHA-256 values of
made-up names, so a test can look for them in the output.
"""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3

import pytest
from helpers.frames import build, build_orders, gate_batch, gate_cfg, long_orders

from clvpipe.core import db, guard, hashing, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import CustodianRefused, IntegrityFailure
from clvpipe.stage1 import report
from clvpipe.stage1.splits import StageOneFrames

RUN_ID = "0123456789abcdef0123456789abcdef"
OTHER_RUN = "fedcba9876543210fedcba9876543210"
COMMIT = "0123456789abcdef0123456789abcdef01234567"
CONFIG_SHA = "c" * 64
SEALED_SHA = "5e" * 32
HEX64 = re.compile(r"[0-9A-Fa-f]{64}")


def _key(i: int) -> str:
    return hashlib.sha256(f"syn_buyer_{i}".encode()).hexdigest()


def _insert_run(conn: sqlite3.Connection, cfg: DatasetConfig, run_id: str) -> None:
    with db.transaction(conn):
        conn.execute(
            "INSERT INTO run (run_id, dataset_id, stage, step, increment, status, git_commit,"
            " git_dirty, allow_dirty, config_sha256, seed, lib_versions, started_at)"
            " VALUES (?, ?, 1, 'run', 'S1.9', 'running', ?, 0, 0, ?, 7, '{}',"
            " '2026-12-02T00:00:00Z')",
            (run_id, cfg.dataset_id, COMMIT, CONFIG_SHA),
        )


def _fill(conn: sqlite3.Connection, cfg: DatasetConfig, n_customers: int) -> None:
    """One Stage 1 build: a run, its ledger, one two-line order per customer, the splits."""
    _insert_run(conn, cfg, RUN_ID)
    n_lines = 2 * n_customers
    ledger = [
        ("R1_unattributed", 1, n_lines + 9, 3),
        ("R2_status", 2, n_lines + 6, 4),
        ("R3_duplicate", 3, n_lines + 2, 1),
        ("R4_non_positive", 4, n_lines + 1, 1),
    ]
    with db.transaction(conn):
        conn.execute(
            "UPDATE dataset SET coverage_start = '2024-01-01', coverage_end = '2025-12-31',"
            " first_complete_month = '2024-01', last_complete_month = '2025-12',"
            " n_complete_months = 24, tier = 'short',"
            " features_disabled = '[\"category_breadth_feature\"]'"
        )
        conn.executemany(
            "INSERT INTO cleaning_ledger (run_id, rule, seq, rows_in, rows_removed, rows_out)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [(RUN_ID, rule, seq, rin, rem, rin - rem) for rule, seq, rin, rem in ledger],
        )
        for i in range(n_customers):
            key, order = _key(i), f"ord{i:05d}"
            conn.execute(
                "INSERT INTO order_header (order_id, customer_key, order_ts, order_date, n_lines,"
                " value_minor, is_discounted, run_id)"
                " VALUES (?, ?, '2024-03-05T10:00:00', '2024-03-05', 2, 3000, 0, ?)",
                (order, key, RUN_ID),
            )
            conn.executemany(
                "INSERT INTO line_item (order_id, line_no, customer_key, order_timestamp,"
                " order_status, quantity, line_net_value, run_id)"
                " VALUES (?, ?, ?, '2024-03-05T10:00:00', 'completed', 1, 1500, ?)",
                [(order, 1, key, RUN_ID), (order, 2, key, RUN_ID)],
            )
            conn.execute(
                "INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor,"
                " n_orders, n_orders_discounted, run_id)"
                " VALUES (?, ?, '2024-03-05', 3000, 1, 0, ?)",
                (i + 1, key, RUN_ID),
            )
        # The first customer buys again on another day, so occasions and customers differ.
        conn.execute(
            "INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor,"
            " n_orders, n_orders_discounted, run_id) VALUES (?, ?, '2024-04-01', 1200, 1, 0, ?)",
            (n_customers + 1, _key(0), RUN_ID),
        )
        conn.execute(
            "INSERT INTO split (split_id, tier, calib_start, calib_end, holdout_start,"
            " holdout_end, calib_months, holdout_months, n_customers_calib, n_new_in_holdout,"
            " share_x0, sealed_sha256, run_id) VALUES ('reporting', 'short', '2024-01-01',"
            " '2024-12-31', '2025-01-01', '2025-12-31', 12, 12, ?, 2, 0.4, ?, ?)",
            (n_customers, SEALED_SHA, RUN_ID),
        )
        conn.execute(
            "INSERT INTO split (split_id, tier, calib_start, calib_end, skipped, skipped_reason,"
            " run_id) VALUES ('adversarial', 'short', '2024-01-01', '2024-10-31', 1,"
            " 'short tier: no adversarial split', ?)",
            (RUN_ID,),
        )


@pytest.fixture
def built(synthetic_cfg):
    """The synthetic dataset's main file with one Stage 1 build of five customers."""
    conn = db.open_main(synthetic_cfg, create=True)
    _fill(conn, synthetic_cfg, 5)
    yield conn, synthetic_cfg
    conn.close()


def _texts(cfg: DatasetConfig) -> tuple[str, str]:
    folder = paths.reports_dir(cfg)
    return (
        (folder / report.REPORT_JSON).read_text(encoding="utf-8"),
        (folder / report.REPORT_MD).read_text(encoding="utf-8"),
    )


# -- what the report holds -------------------------------------------------------------------


def test_t1_26_the_report_holds_every_card_item(built) -> None:
    conn, cfg = built
    report.write_report(conn, cfg, run_id=RUN_ID)
    data = json.loads(_texts(cfg)[0])
    assert data["run"]["run_id"] == RUN_ID
    assert data["raw_rows"] == 19  # rows_in of R1: 2 x 5 line items + 9 removed later
    assert [row["rule"] for row in data["cleaning_ledger"]] == [
        "R1_unattributed",
        "R2_status",
        "R3_duplicate",
        "R4_non_positive",
    ]
    assert data["cleaning_ledger"][0] == {
        "rule": "R1_unattributed",
        "seq": 1,
        "rows_in": 19,
        "rows_removed": 3,
        "rows_out": 16,
    }
    assert data["counts"] == {
        "line_items": 10,
        "orders": 5,
        "occasions": 6,
        "customers": 5,
        "first_occasion": "2024-03-05",
        "last_occasion": "2024-04-01",
    }
    # The counts cover the main file, up to the reporting cutoff (Rule S).
    assert data["counts_through"] == "2024-12-31"
    months = data["dataset"]
    assert (months["L"], months["tier"]) == (24, "short")
    assert (months["first_complete_month"], months["last_complete_month"]) == ("2024-01", "2025-12")
    assert months["features_disabled"] == ["category_breadth_feature"]
    reporting = data["splits"][0]
    assert reporting["split_id"] == "reporting"
    assert (reporting["calib_start"], reporting["calib_end"]) == ("2024-01-01", "2024-12-31")
    assert (reporting["holdout_start"], reporting["holdout_end"]) == ("2025-01-01", "2025-12-31")
    assert reporting["n_new_in_holdout"] == 2
    assert reporting["share_x0"] == "0.4000"
    assert reporting["sealed_sha256_prefix"] == SEALED_SHA[:12]
    assert reporting["calib_ref"] is None
    adversarial = data["splits"][1]
    assert (adversarial["skipped"], adversarial["skipped_reason"]) == (
        True,
        "short tier: no adversarial split",
    )


def test_t1_26_the_markdown_shows_the_ledger_counts_and_splits(built) -> None:
    conn, cfg = built
    report.write_report(conn, cfg, run_id=RUN_ID)
    text = _texts(cfg)[1]
    assert text.startswith(f"# Stage 1 report: {cfg.dataset_id}\n")
    assert "| R1_unattributed | 1 | 19 | 3 | 16 |" in text
    assert "| Line items | 10 |" in text
    assert "| Customers | 5 |" in text
    assert "| L (complete months) | 24 |" in text
    assert "| Tier | short |" in text
    assert (
        "| reporting | short | 2024-01-01 to 2024-12-31 | 2025-01-01 to 2025-12-31 | 12 + 12 |"
        f" n/a | 5 | n/a | 2 | 0.4000 | {SEALED_SHA[:12]} |"
    ) in text
    assert (
        "The counts cover the main file: rows dated on or before 2024-12-31, the reporting"
        " cutoff. Rows after it are in the sealed file and are not counted here."
    ) in text
    assert "| adversarial | short | skipped: short tier: no adversarial split |" in text


# -- no 64-hex string and no customer-level row ----------------------------------------------


def test_t1_26_no_report_holds_a_64_hex_string_or_a_customer_key(built) -> None:
    conn, cfg = built
    report.write_report(conn, cfg, run_id=RUN_ID)
    for text in _texts(cfg):
        assert HEX64.search(text) is None
        # A clean report needs no masking; a masked value would mean a hash reached the text.
        assert "[hex64]" not in text
        for i in range(5):
            assert _key(i)[:12] not in text
        assert CONFIG_SHA[:13] not in text  # the config hash shows as a 12-character prefix


def test_t1_26_the_report_does_not_grow_with_the_number_of_customers(data_dirs, make_cfg) -> None:
    shapes = []
    for dataset_id, n in (("small_t26", 3), ("large_t26", 40)):
        cfg = make_cfg(dataset_id, "synthetic")
        conn = db.open_main(cfg, create=True)
        _fill(conn, cfg, n)
        report.write_report(conn, cfg, run_id=RUN_ID)
        conn.close()
        as_json, as_md = _texts(cfg)
        shapes.append((_shape(json.loads(as_json)), len(as_md.splitlines())))
    # A customer-level row would add a line or a list item per customer.
    assert shapes[0] == shapes[1]


def _shape(value: object) -> object:
    if isinstance(value, dict):
        return {key: _shape(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_shape(item) for item in value]
    return type(value).__name__


# -- files, artifacts, determinism -----------------------------------------------------------


def test_t1_26_both_files_are_recorded_as_artifacts(built) -> None:
    conn, cfg = built
    json_path, md_path = report.write_report(conn, cfg, run_id=RUN_ID)
    assert (json_path.name, md_path.name) == ("stage1_run.json", "stage1_run.md")
    assert json_path.parent == paths.reports_dir(cfg)
    rows = conn.execute(
        "SELECT kind, rel_path, sha256 FROM artifact WHERE run_id = ? ORDER BY kind", (RUN_ID,)
    ).fetchall()
    assert rows == [
        ("report_json", "reports/stage1_run.json", hashing.sha256_file(json_path)),
        ("report_md", "reports/stage1_run.md", hashing.sha256_file(md_path)),
    ]


def test_t1_26_the_same_tables_give_the_same_bytes(built) -> None:
    conn, cfg = built
    json_path, md_path = report.write_report(conn, cfg, run_id=RUN_ID)
    data = report.build_report(conn, cfg, run_id=RUN_ID)
    assert report.to_json(data) == json_path.read_bytes()
    assert report.to_markdown(data).encode("utf-8") == md_path.read_bytes()
    assert report.to_json(report.build_report(conn, cfg, run_id=RUN_ID)) == report.to_json(data)


# -- extras from the loader, privacy, refusals -----------------------------------------------


def test_t1_26_extras_appear_as_counts_and_labels(built) -> None:
    conn, cfg = built
    extras = {
        "non_product_lines": 5932,
        "non_product_lines_kept": 2828,
        "rows_outside_cut": 0,
        "case_fold_collisions": 0,
        "money_cells_rounded": 3,
        "r4_orders_removed": 1,
        "status_counts": {"Completed": 7, "Cancelled": 2},
        "status_map": "shopee",
    }
    report.write_report(conn, cfg, run_id=RUN_ID, extras=extras)
    as_json, as_md = _texts(cfg)
    assert json.loads(as_json)["extras"] == extras
    assert "| non_product_lines | 5932 |" in as_md
    assert "| status_counts: Cancelled | 2 |" in as_md
    assert "| status_map | shopee |" in as_md


def test_t1_26_the_empty_status_is_shown_as_the_status_map_writes_it(built) -> None:
    """SD-86 with SD-90: a map that lists `""` lets the report count the empty status, and the
    Markdown shows it as `""`, never as a blank cell. The `pakistan` map lists it."""
    conn, cfg = built
    cfg = cfg.model_copy(update={"status_map": "pakistan"})
    extras = {"status_counts": {"": 15, "\\N": 4, "complete": 9}, "status_map": "pakistan"}
    report.write_report(conn, cfg, run_id=RUN_ID, extras=extras)
    as_json, as_md = _texts(cfg)
    assert json.loads(as_json)["extras"]["status_counts"] == {"": 15, "\\N": 4, "complete": 9}
    assert '| status_counts: "" | 15 |' in as_md
    assert "| status_counts: \\N | 4 |" in as_md
    assert "| status_counts:  |" not in as_md


def test_t1_26_the_empty_status_is_refused_under_a_map_that_does_not_list_it(built) -> None:
    """SD-90: the Shopee map does not list `""`, so a count under it is refused."""
    conn, cfg = built
    with pytest.raises(ValueError, match="extras.status_counts"):
        report.write_report(conn, cfg, run_id=RUN_ID, extras={"status_counts": {"": 1}})


@pytest.mark.parametrize(
    "extras",
    [
        {"non_product_lines": 0.5},
        {"rows_outside_cut": True},
        {"r4_orders_removed": [1, 2]},
        {"money_cells_rounded": -1},
        {"non_product_lines": "5932"},
        {"Bad Key": 1},
        {"note": "a short label"},
        {"line_item": 120},  # a count of SplitResult.sealed.rows (SD-7)
        {"status_counts": {"Completed": 1.5}},
        {"status_counts": {"Completed": True}},
        {"status_counts": {"Completed": {"nested": 1}}},
        {"status_counts": ["Completed"]},
        {"status_counts": {"juan_delacruz88": 12}},  # Ayes's example in the review
        {"status_map": "pakistan"},
        {"status_map": 1},
    ],
)
def test_t1_26_extras_refuse_anything_but_the_listed_names(built, extras) -> None:
    conn, cfg = built
    with pytest.raises(ValueError, match="extras"):
        report.write_report(conn, cfg, run_id=RUN_ID, extras=extras)
    assert not paths.reports_dir(cfg).exists()


def test_t1_26_status_counts_use_the_status_map_of_the_run_config(built, tmp_path) -> None:
    """The report reads the status map from the run's own configuration folder."""
    conn, cfg = built
    maps = tmp_path / "custom_config" / "status_maps"
    maps.mkdir(parents=True)
    (maps / "shopee.yaml").write_text(
        'completed: ["Completed"]\nremoved: ["Cancelled", "Held by courier"]\n',
        encoding="utf-8",
    )
    extras = {"status_counts": {"Held by courier": 4}, "status_map": "shopee"}
    with pytest.raises(ValueError, match="status map"):
        report.write_report(conn, cfg, run_id=RUN_ID, extras=extras)
    report.write_report(conn, cfg, run_id=RUN_ID, extras=extras, config_dir=maps.parent)
    assert json.loads(_texts(cfg)[0])["extras"]["status_counts"] == {"Held by courier": 4}


def test_t1_26_every_text_passes_the_redactor(data_dirs, make_cfg) -> None:
    cfg = make_cfg("redact_t26", "synthetic", source=f"see a.buyer@example.com {'ab' * 32}")
    conn = db.open_main(cfg, create=True)
    _fill(conn, cfg, 2)
    report.write_report(conn, cfg, run_id=RUN_ID)
    conn.close()
    for text in _texts(cfg):
        assert "a.buyer@example.com" not in text
        assert "[email]" in text
        assert "[hex64]" in text


def test_t1_26_a_local_dataset_report_never_names_its_source(data_dirs, make_cfg) -> None:
    cfg = make_cfg("local_t26", "local", source="Juan's Tackle Shop export")
    guard._confirmed.add(cfg.dataset_id)  # a passed guard, as the custodian's terminal gives
    conn = db.open_main(cfg, create=True)
    _fill(conn, cfg, 2)
    report.write_report(conn, cfg, run_id=RUN_ID)
    conn.close()
    for text in _texts(cfg):
        assert "Tackle" not in text
    assert json.loads(_texts(cfg)[0])["dataset"]["source"] is None


def test_t1_26_a_public_dataset_report_names_its_source(built) -> None:
    conn, cfg = built
    report.write_report(conn, cfg, run_id=RUN_ID)
    assert json.loads(_texts(cfg)[0])["dataset"]["source"] == cfg.source


def _older_ledger(conn: sqlite3.Connection, cfg: DatasetConfig) -> None:
    """Ledger rows of an earlier run, which a rerun keeps (SD-8, SD-95)."""
    _insert_run(conn, cfg, OTHER_RUN)
    with db.transaction(conn):
        conn.executemany(
            "INSERT INTO cleaning_ledger (run_id, rule, seq, rows_in, rows_removed, rows_out)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (OTHER_RUN, "R1_unattributed", 1, 500, 50, 450),
                (OTHER_RUN, "R2_status", 2, 450, 40, 410),
            ],
        )


# One row of a second run in one data table at a time; each table must be read (SD-95).
_SECOND_BUILD = {
    "order_header": (
        "INSERT INTO order_header (order_id, customer_key, order_ts, order_date, n_lines,"
        " value_minor, is_discounted, run_id)"
        " VALUES ('ordZ', ?, '2024-03-06T10:00:00', '2024-03-06', 1, 500, 0, ?)",
        (_key(90),),
    ),
    "line_item": (
        "INSERT INTO line_item (order_id, line_no, customer_key, order_timestamp, order_status,"
        " quantity, line_net_value, run_id)"
        " VALUES ('ord00000', 3, ?, '2024-03-05T10:00:00', 'completed', 1, 100, ?)",
        (_key(0),),
    ),
    "orders": (
        "INSERT INTO orders (occasion_id, customer_key, occasion_date, value_minor,"
        " n_orders, n_orders_discounted, run_id) VALUES (99, ?, '2024-05-01', 800, 1, 0, ?)",
        (_key(99),),
    ),
    "split": (
        "INSERT INTO split (split_id, tier, calib_start, calib_end, skipped, skipped_reason,"
        " run_id) VALUES ('selection', 'short', '2024-01-01', '2024-06-30', 1, 'test', ?)",
        (),
    ),
    "customer_calib": (
        "INSERT INTO customer_calib (split_id, customer_key, x, t_x, t_cal, m_x_amt, v1_amt,"
        " recency_conv, frequency_conv, monetary_conv, run_id)"
        " VALUES ('reporting', ?, 0, 0.0, 10.0, 0.0, 5.0, 1.0, 1, 5.0, ?)",
        (_key(0),),
    ),
    "customer_full": (
        "INSERT INTO customer_full (customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv,"
        " frequency_conv, monetary_conv, run_id)"
        " VALUES (?, 0, 0.0, 10.0, 0.0, 5.0, 1.0, 1, 5.0, ?)",
        (_key(0),),
    ),
    "holdout_actual": (
        "INSERT INTO holdout_actual (split_id, customer_key, y, run_id)"
        " VALUES ('reporting', ?, 1, ?)",
        (_key(0),),
    ),
}


def test_t1_26_every_data_table_is_a_build_table() -> None:
    assert set(_SECOND_BUILD) == set(report.BUILD_TABLES)


@pytest.mark.parametrize("table", sorted(_SECOND_BUILD))
def test_t1_26_a_file_with_two_stage1_builds_is_refused(built, table) -> None:
    conn, cfg = built
    _insert_run(conn, cfg, OTHER_RUN)
    sql, args = _SECOND_BUILD[table]
    with db.transaction(conn):
        conn.execute(sql, (*args, OTHER_RUN))
    with pytest.raises(IntegrityFailure, match="report_one_build"):
        report.write_report(conn, cfg, run_id=RUN_ID)


def test_t1_26_a_report_under_another_run_than_the_build_is_refused(built) -> None:
    """Fix 1 of the review: the run section and the counts must describe one run (SD-95)."""
    conn, cfg = built
    _insert_run(conn, cfg, OTHER_RUN)
    with pytest.raises(IntegrityFailure, match="report_run"):
        report.write_report(conn, cfg, run_id=OTHER_RUN)
    assert not paths.reports_dir(cfg).exists()


def test_t1_26_a_rerun_reports_only_its_own_ledger(built) -> None:
    conn, cfg = built
    _older_ledger(conn, cfg)
    report.write_report(conn, cfg, run_id=RUN_ID)
    data = json.loads(_texts(cfg)[0])
    assert [row["rule"] for row in data["cleaning_ledger"]] == [
        "R1_unattributed",
        "R2_status",
        "R3_duplicate",
        "R4_non_positive",
    ]
    assert data["raw_rows"] == 19
    assert 500 not in [row["rows_in"] for row in data["cleaning_ledger"]]


def test_t1_26_a_build_with_no_rows_left_still_shows_its_ledger(synthetic_cfg) -> None:
    conn = db.open_main(synthetic_cfg, create=True)
    _older_ledger(conn, synthetic_cfg)
    _insert_run(conn, synthetic_cfg, RUN_ID)
    with db.transaction(conn):
        conn.executemany(
            "INSERT INTO cleaning_ledger (run_id, rule, seq, rows_in, rows_removed, rows_out)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [(RUN_ID, "R1_unattributed", 1, 3, 2, 1), (RUN_ID, "R2_status", 2, 1, 1, 0)],
        )
    data = report.build_report(conn, synthetic_cfg, run_id=RUN_ID)
    conn.close()
    assert [(row["rule"], row["rows_out"]) for row in data["cleaning_ledger"]] == [
        ("R1_unattributed", 1),
        ("R2_status", 0),
    ]
    assert data["raw_rows"] == 3
    assert data["counts"]["line_items"] == 0


def test_t1_26_an_unknown_run_is_refused(built) -> None:
    conn, cfg = built
    with pytest.raises(IntegrityFailure, match="report_run"):
        report.write_report(conn, cfg, run_id=OTHER_RUN)


def test_t1_26_a_config_for_another_dataset_is_refused(built, make_cfg) -> None:
    conn, _ = built
    other = make_cfg("other_t26", "synthetic")
    with pytest.raises(IntegrityFailure, match="dataset_identity"):
        report.build_report(conn, other, run_id=RUN_ID)


def test_t1_26_a_file_before_any_build_gives_empty_sections(synthetic_cfg) -> None:
    conn = db.open_main(synthetic_cfg, create=True)
    _insert_run(conn, synthetic_cfg, RUN_ID)
    data = report.build_report(conn, synthetic_cfg, run_id=RUN_ID)
    conn.close()
    assert data["raw_rows"] is None
    assert data["cleaning_ledger"] == []
    assert data["splits"] == []
    assert data["counts"]["line_items"] == 0
    assert data["counts"]["first_occasion"] is None


# -- main files that the split builder writes (S1.7) -----------------------------------------


def _report_of(cfg: DatasetConfig, run_id: str) -> tuple[dict, str]:
    conn = db.open_main(cfg)
    try:
        report.write_report(conn, cfg, run_id=run_id)
    finally:
        conn.close()
    json_text, md_text = _texts(cfg)
    return json.loads(json_text), md_text


def test_t1_26_a_report_on_a_build_of_the_split_builder(synthetic_cfg, fake_git) -> None:
    result, run_id = build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    data, md = _report_of(synthetic_cfg, run_id)
    conn = db.open_main(synthetic_cfg, readonly=True)
    try:
        main_lines = conn.execute("SELECT count(*) FROM line_item").fetchone()[0]
        sealed_sha = conn.execute(
            "SELECT sealed_sha256 FROM split WHERE split_id = 'reporting'"
        ).fetchone()[0]
        x0 = conn.execute(
            "SELECT COUNT(*) FROM customer_calib WHERE split_id = 'reporting' AND x = 0"
        ).fetchone()[0]
    finally:
        conn.close()
    # The ledger runs R1 to R5, and the raw rows are the rows R1 received.
    assert [row["seq"] for row in data["cleaning_ledger"]] == [1, 2, 3, 4, 5]
    assert data["raw_rows"] == data["cleaning_ledger"][0]["rows_in"]
    # The counts are those of the main file: the line items after the cutoff are sealed.
    assert data["counts"]["line_items"] == main_lines
    assert main_lines < data["cleaning_ledger"][-1]["rows_out"]
    assert result.sealed is not None
    # The long tier gives three splits; the reporting row names the sealed file by a prefix.
    by_id = {split["split_id"]: split for split in data["splits"]}
    assert list(by_id) == ["selection", "reporting", "adversarial"]
    assert by_id["reporting"]["sealed_sha256_prefix"] == sealed_sha[:12]
    # P and the customers with x = 0 show in the reporting row of both texts (SD-103).
    assert (by_id["reporting"]["peak_window"], by_id["reporting"]["n_x0_calib"]) == ("06-07", x0)
    assert x0 > 0
    row = next(line for line in md.splitlines() if line.startswith("| reporting |"))
    cells = [cell.strip() for cell in row.strip("|").split("|")]
    assert (cells[5], cells[7]) == ("06-07", str(x0))
    # The adversarial row holds no counts in the main file (SD-100); the Markdown says n/a.
    adversarial = by_id["adversarial"]
    assert (adversarial["n_customers_calib"], adversarial["n_new_in_holdout"]) == (None, None)
    assert any(line.startswith("| adversarial |") and "n/a" in line for line in md.splitlines())
    assert not HEX64.search(json.dumps(data)) and not HEX64.search(md)


def test_t1_26_a_rerun_of_the_split_builder_reports_its_own_run(synthetic_cfg, fake_git) -> None:
    _, first = build_orders(synthetic_cfg, long_orders(), "2020-01", "2022-12")
    _, second = build_orders(synthetic_cfg, long_orders()[:-1], "2020-01", "2022-12")
    data, _ = _report_of(synthetic_cfg, second)
    # The file keeps the ledger of both runs (SD-8); the report shows the second one alone.
    conn = db.open_main(synthetic_cfg, readonly=True)
    try:
        runs = dict(
            conn.execute("SELECT run_id, count(*) FROM cleaning_ledger GROUP BY run_id").fetchall()
        )
        raw = dict(conn.execute("SELECT run_id, rows_in FROM cleaning_ledger WHERE seq = 1"))
    finally:
        conn.close()
    assert runs == {first: 5, second: 5}
    # The second run has one order fewer, so its raw rows tell the two ledgers apart.
    assert raw[second] == raw[first] - 1
    assert data["run"]["run_id"] == second
    assert len(data["cleaning_ledger"]) == 5
    assert data["raw_rows"] == raw[second]


# -- the review of pull request 22 ----------------------------------------------------------

_UNSAFE = [
    "Juan Dela Cruz",
    "123 Rizal Street, Quezon City",
    "+1 415 555 0100",
    "C:\\Users\\Maria Cruz\\raw\\a.xlsx",
    "juan_delacruz88",
]


@pytest.mark.parametrize("unsafe", _UNSAFE)
@pytest.mark.parametrize("place", ["status_label", "status_map", "key"])
def test_t1_26_unsafe_text_cannot_reach_a_report(built, unsafe, place) -> None:
    """Andre's review: a name, an address, a phone number, a path or a username in `extras`
    is refused before a file is written, and the refusal does not repeat it (SD-90)."""
    conn, cfg = built
    extras = {
        "status_label": {"status_counts": {"Completed": 3, unsafe: 1}},
        "status_map": {"status_map": unsafe},
        "key": {unsafe: 1},
    }[place]
    with pytest.raises(ValueError, match="extras") as refused:
        report.write_report(conn, cfg, run_id=RUN_ID, extras=extras)
    assert unsafe not in str(refused.value)
    assert not paths.reports_dir(cfg).exists()


def test_t1_26_a_windows_path_is_masked_in_both_files(data_dirs, make_cfg) -> None:
    """Fix 3 of the review: JSON doubles each backslash, so redaction runs before it (H-15)."""
    cfg = make_cfg("winpath_t26", "synthetic", source="C:\\Users\\Maria Cruz\\raw\\a.xlsx")
    conn = db.open_main(cfg, create=True)
    _fill(conn, cfg, 2)
    report.write_report(conn, cfg, run_id=RUN_ID)
    conn.close()
    as_json, as_md = _texts(cfg)
    for text in (as_json, as_md):
        assert "Maria" not in text
        assert "[user]" in text


def test_t1_26_a_failed_markdown_leaves_no_file(built, monkeypatch) -> None:
    """SD-88: both texts are built before the first write."""
    conn, cfg = built

    def broken(data):
        raise RuntimeError("markdown failed")

    monkeypatch.setattr(report, "to_markdown", broken)
    with pytest.raises(RuntimeError, match="markdown failed"):
        report.write_report(conn, cfg, run_id=RUN_ID)
    assert not (paths.reports_dir(cfg) / report.REPORT_JSON).exists()


def test_t1_26_a_dirty_run_is_shown_as_dirty(built) -> None:
    conn, cfg = built
    with db.transaction(conn):
        conn.execute("UPDATE run SET git_dirty = 1, allow_dirty = 1 WHERE run_id = ?", (RUN_ID,))
    report.write_report(conn, cfg, run_id=RUN_ID)
    as_json, as_md = _texts(cfg)
    assert json.loads(as_json)["run"]["git_dirty"] is True
    assert f"commit {COMMIT} (dirty)," in as_md


def test_t1_26_a_local_dataset_needs_the_custodian(data_dirs, make_cfg, monkeypatch) -> None:
    """`write_report` runs the guard before it reads a local dataset's file (3.3.3, SD-14)."""
    cfg = make_cfg("guarded_t26", "local")
    guard._confirmed.discard(cfg.dataset_id)
    monkeypatch.delenv("CLV_CUSTODIAN", raising=False)
    with pytest.raises(CustodianRefused):
        report.write_report(None, cfg, run_id=RUN_ID)  # type: ignore[arg-type]
    assert not paths.reports_dir(cfg).exists()


def test_t1_26_a_reused_calibration_is_named(synthetic_cfg, fake_git) -> None:
    """P of (Jan, Feb) opens the 2022 holdout, so the adversarial split reuses the reporting
    calibration, and the report says so (`calib_ref`)."""
    extra = [
        ("winter", f"{year}-{month}-{day}T08:00:00", 100)
        for year in (2020, 2021, 2022)
        for month in ("01", "02")
        for day in ("03", "13", "23")
    ]
    _, run_id = build_orders(synthetic_cfg, long_orders() + extra, "2020-01", "2022-12")
    data, md = _report_of(synthetic_cfg, run_id)
    by_id = {split["split_id"]: split for split in data["splits"]}
    assert by_id["adversarial"]["calib_ref"] == "reporting"
    assert "2020-01-01 to 2021-12-31, reused from reporting" in md


def test_t1_26_a_gate_report_says_it_has_occasions_only(data_dirs, make_cfg, fake_git) -> None:
    """CDNOW has no line items or orders (H-13); the report says so and counts x = 0."""
    cfg = gate_cfg(make_cfg)
    batch = gate_batch(
        [
            ("a", "1997-01-05", 100),
            ("a", "1997-03-01", 200),
            ("b", "1997-02-01", 100),
            ("c", "1997-05-01", 0),
            ("c", "1997-11-01", 100),
        ]
    )
    _, run_id = build(cfg, batch.months, StageOneFrames(None, None, batch.occasions), [])
    data, md = _report_of(cfg, run_id)
    assert (data["counts"]["line_items"], data["counts"]["orders"]) == (None, None)
    assert data["counts"]["customers"] == 3
    gate = data["splits"][0]
    assert (gate["split_id"], gate["n_customers_calib"], gate["n_x0_calib"]) == ("gate", 3, 2)
    assert gate["share_x0"] == "0.6667"
    assert "The gate dataset has occasions only, so it has no line items or orders." in md
    assert data["counts_through"] == "1997-09-30"
