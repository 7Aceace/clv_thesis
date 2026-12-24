"""UI-18 (proposed): the recorded Stage 2 report, copied by the custodian, on its own page.

One module fixture builds the synthetic export and runs Stage 1 in a temporary data folder, then
records a made-up Stage 2 reporting run there with a made-up aggregate report of the shape
`stage2/report.py` writes; no model is fitted. The copy goes to a separate demo data folder.

Basis: UI-18; UI-10; UI-5; SD-113; T2.21; H-23; 3.3.3.
"""

from __future__ import annotations

import json
import sqlite3
import stat
from collections.abc import Iterator
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.core import config, db, hashing, paths, registry
from clvpipe.core.errors import CustodianRefused
from clvpipe.demo import __main__ as demo_main
from clvpipe.demo import app, public, source, stage2view

APP = str(Path(source.__file__).with_name("app.py"))
FAKE = registry.GitState(commit="c" * 40, dirty=False)
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
TIMEOUT = 300


def _made_up_report(run_id: str, *, same_data: bool = False) -> dict[str, object]:
    """A made-up report with the keys and lists of `build_report`; every number is invented."""

    def error(predictor: str, mae: float) -> dict[str, object]:
        return {"predictor": predictor, "fit_id": None, "mae": mae, "rmse": mae * 1.5,
                "spearman": 0.41, "n_scored": 120, "n_new_excluded": 7, "converged": True,
                "flagged_same_data": same_data}  # fmt: skip

    def classed(predictor: str, fp: int, fn: int) -> dict[str, object]:
        return {"predictor": predictor, "fit_id": None, "threshold": 0.5, "hiatus_months": 6,
                "tp": 40, "fp": fp, "tn": 60, "fn": fn, "n_scored": 120, "n_new_excluded": 7,
                "converged": True, "accuracy": 0.8, "balanced_accuracy": 0.7891,
                "precision": 0.75, "recall": 0.7, "f1": 0.7241,
                "flagged_same_data": same_data}  # fmt: skip

    return {
        "dataset": {
            "dataset_id": "synthetic",
            "role": "synthetic",
            "tier": "long",
            "currency": "PHP",
        },  # fmt: skip
        "run": {"run_id": run_id, "git_commit": "c" * 40, "seed": 0, "started_at": "made up"},
        "gate": {"passed": True, "run_id_prefix": "0123456789ab"},
        "trigger": {
            "share_x0": 0.61,
            "threshold": 0.5,
            "enabled": True,
            "flagged_same_data": same_data,
        },  # fmt: skip
        "parameters": [
            {
                "model": "bg_nbd",
                "converged": True,
                "parameters": {"r": 0.25, "alpha": 4.4},
                "flagged_same_data": same_data,
            },  # fmt: skip
        ],
        "independence_check": {
            "n_customers": 50,
            "pearson_r": 0.05,
            "ci_low": -0.2,
            "ci_high": 0.3,
            "passed": True,
            "reason": "made up",
            "flagged_same_data": same_data,
        },  # fmt: skip
        "selection_origin_metrics": [],
        "freeze": {
            "dataset_id": "synthetic",
            "tier": "long",
            "selected_on": "selection",
            "selected_model": "bg_nbd",
        },  # fmt: skip
        "headline_model": "bg_nbd",
        "reporting_origin_metrics": [error("bg_nbd", 1.234567), error("persistence", 1.5)],
        "classification_metrics": [classed("bg_nbd", 10, 14), classed("hiatus", 12, 15)],
        "baseline_comparison": {
            "persistence_lower_mae": False,
            "hiatus_fewer_errors": False,
            "headline_classification_errors": 24,
            "hiatus_classification_errors": 27,
            "headline_balanced_accuracy": 0.7891,
            "hiatus_balanced_accuracy": 0.7512,
            "hiatus_vs_headline_balanced_accuracy": "lower",
            "flagged_same_data": same_data,
        },  # fmt: skip
        "new_customers_excluded": 7,
        "skipped_models": [],
        "selected_and_scored_on_same_twelve_months": same_data,
    }


def _record_report_run(cfg) -> str:
    """Record a succeeded Stage 2 `report` run whose report_json artifact is the made-up report."""
    with registry.run_context(
        cfg, stage=2, step="report", increment="S2.4b", resolved_config={}, seed=0
    ) as run:
        folder = paths.reports_dir(cfg)
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"stage2_run_{run.run_id}.json"
        path.write_text(json.dumps(_made_up_report(run.run_id), sort_keys=True), encoding="utf-8")
        registry.record_artifact(run.conn, run.run_id, path, "report_json", paths.dataset_dir(cfg))
        registry.mark_succeeded(run.conn, run.run_id)
        return run.run_id


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Iterator[SimpleNamespace]:
    base = tmp_path_factory.mktemp("ui_18")
    data = base / "data"
    demo = base / "demo"
    data.mkdir()
    demo.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(data))
        patch.setenv("CLV_SECRETS_DIR", str(base / "secrets"))
        patch.delenv("CLV_CUSTODIAN", raising=False)
        patch.setattr(registry, "git_state", lambda: FAKE)
        source.build_and_run(source.DEFAULT_BUILD_SEED)
        cfg = config.load_dataset_config("synthetic")
        run_id = _record_report_run(cfg)
        written = stage2view.write_stage2_extract("synthetic", demo)
        main = data / "public" / "synthetic" / "synthetic.sqlite"
        with closing(sqlite3.connect(f"{main.as_uri()}?mode=ro", uri=True)) as conn:
            keys = [row[0] for row in conn.execute("SELECT customer_key FROM customer_calib")]
        report = paths.reports_dir(cfg) / f"stage2_run_{run_id}.json"
        yield SimpleNamespace(base=base, data=data, demo=demo, path=written, run_id=run_id,
                              keys=keys, report=report)  # fmt: skip


def test_ui_18_copy_holds_the_recorded_report_unchanged_with_its_hash(built) -> None:
    assert built.path == built.demo / "stage2" / "synthetic.json"
    assert stat.S_IMODE(built.path.stat().st_mode) == 0o600
    copy = json.loads(built.path.read_text(encoding="utf-8"))
    assert set(copy) == stage2view.TOP_KEYS
    assert copy["run_id"] == built.run_id
    assert copy["report"] == json.loads(built.report.read_text(encoding="utf-8"))
    assert copy["report_sha256"] == hashing.sha256_file(built.report)
    assert stage2view.check_copy(copy, "synthetic.json") == copy


def test_ui_18_copy_holds_no_full_customer_key(built) -> None:
    assert built.keys
    text = built.path.read_text(encoding="utf-8")
    assert not any(key in text for key in built.keys)


def test_ui_18_a_copy_that_would_hold_a_full_key_is_not_written(
    built, tmp_path, monkeypatch
) -> None:
    # The run ID is in every copy, so a made-up key equal to it must stop the write.
    monkeypatch.setenv("CLV_DATA_DIR", str(built.data))
    monkeypatch.setattr(stage2view, "_customer_keys", lambda conn: {built.run_id})
    demo = tmp_path / "demo"
    demo.mkdir()
    with pytest.raises(source.DemoRefused, match="would hold a full customer key"):
        stage2view.write_stage2_extract("synthetic", demo)
    assert not (demo / "stage2").exists()


def test_ui_18_customer_keys_raises_every_error_but_a_missing_table() -> None:
    # No customer table: no key to leak, so the set is empty.
    assert stage2view._customer_keys(sqlite3.connect(":memory:")) == set()
    # Any other error stops the copy; an empty set would make the full-key check pass unchecked.
    wrong_schema = sqlite3.connect(":memory:")
    wrong_schema.execute("CREATE TABLE customer_calib (split_id TEXT)")
    with pytest.raises(source.DemoRefused, match="customer_calib has no customer_key"):
        stage2view._customer_keys(wrong_schema)
    closed = sqlite3.connect(":memory:")
    closed.close()
    with pytest.raises(sqlite3.ProgrammingError):
        stage2view._customer_keys(closed)


def test_ui_18_customer_keys_reads_every_table_with_a_customer_key() -> None:
    # A customer who first buys in the holdout has no `customer_calib` row, but has rows in other
    # tables of the main file, here `customer_full_features` and `forecast` (Andre, pull request
    # 67, second review, 24 December 2026). Every one of them is checked.
    calib, holdout_only, other = "a" * 64, "b" * 64, "c" * 64
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE customer_calib (split_id TEXT, customer_key TEXT)")
    conn.execute("CREATE TABLE customer_full_features (customer_key TEXT PRIMARY KEY)")
    conn.execute("CREATE TABLE forecast (fit_id TEXT, customer_key TEXT, horizon TEXT)")
    conn.execute('CREATE TABLE "odd name" (customer_key TEXT)')
    conn.execute("CREATE TABLE run (run_id TEXT)")
    conn.execute("INSERT INTO customer_calib VALUES ('reporting', ?)", (calib,))
    conn.execute("INSERT INTO customer_full_features VALUES (?)", (holdout_only,))
    conn.execute("INSERT INTO forecast VALUES ('f', ?, '30d')", (holdout_only,))
    conn.execute('INSERT INTO "odd name" VALUES (?)', (other,))
    conn.execute("INSERT INTO run VALUES (?)", ("d" * 32,))
    assert stage2view._customer_keys(conn) == {calib, holdout_only, other}


def _runs(*rows: tuple[str, int, str, str]) -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE run (run_id TEXT, stage INTEGER, step TEXT, status TEXT)")
    conn.executemany("INSERT INTO run VALUES (?, ?, ?, ?)", rows)
    return conn


def test_ui_18_only_the_newest_report_run_counts_and_it_must_have_succeeded() -> None:
    ok = _runs(("a" * 32, 2, "report", "succeeded"), ("b" * 32, 2, "fit", "failed"))
    assert stage2view.newest_report_run(ok) == "a" * 32
    newer_failed = _runs(("a" * 32, 2, "report", "succeeded"), ("b" * 32, 2, "report", "failed"))
    with pytest.raises(source.DemoRefused, match="is failed. Nothing is copied"):
        stage2view.newest_report_run(newer_failed)  # no fallback to the older run (SD-113)
    with pytest.raises(source.DemoRefused, match="no Stage 2 report run"):
        stage2view.newest_report_run(_runs(("a" * 32, 1, "run", "succeeded")))


def test_ui_18_a_report_changed_on_disk_is_not_copied(built, tmp_path, monkeypatch) -> None:
    changed = tmp_path / "reports" / "stage2_run_x.json"
    changed.parent.mkdir()
    changed.write_text(built.report.read_text(encoding="utf-8") + " ", encoding="utf-8")
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE artifact (run_id TEXT, kind TEXT, rel_path TEXT, sha256 TEXT)")
    conn.execute(
        "INSERT INTO artifact VALUES (?, 'report_json', 'reports/stage2_run_x.json', ?)",
        (built.run_id, hashing.sha256_file(built.report)),
    )
    monkeypatch.setattr(paths, "dataset_dir", lambda cfg: tmp_path)
    with pytest.raises(source.DemoRefused, match="not the one the newest run wrote"):
        stage2view.recorded_report(conn, None, built.run_id)


def test_ui_18_local_dataset_meets_the_guard_before_any_file(built, monkeypatch) -> None:
    cfg = config.load_dataset_config("synthetic").model_copy(update={"role": "local"})
    monkeypatch.setattr(config, "load_dataset_config", lambda *a, **k: cfg)

    def no_open(*args, **kwargs):
        raise AssertionError("a file was opened before the guard")

    monkeypatch.setattr(db, "connect", no_open)
    monkeypatch.setenv("CLV_DATA_DIR", str(built.data))
    monkeypatch.delenv("CLV_CUSTODIAN", raising=False)
    with pytest.raises(CustodianRefused, match="CLV_CUSTODIAN is not set to 1"):
        stage2view.write_stage2_extract("ato", built.demo)
    argv = ["--dataset", "ato", "--to", str(built.demo)]
    assert demo_main.extract(argv, command="stage2-extract") == 3


def test_ui_18_the_public_roles_are_copied_and_the_gate_is_not() -> None:
    # online_retail_ii is a benchmark and pakistan a comparison (UI-15); the gate has no Stage 2.
    for dataset_id in ("online_retail_ii", "pakistan", "synthetic", "ato", "joenel"):
        assert config.load_dataset_config(dataset_id).role in stage2view.STAGE2_ROLES
    for dataset_id in ("cdnow", "orii_bench"):
        assert config.load_dataset_config(dataset_id).role not in stage2view.STAGE2_ROLES


def test_ui_18_the_gate_dataset_is_not_copied(built, monkeypatch) -> None:
    monkeypatch.setenv("CLV_DATA_DIR", str(built.data))
    with pytest.raises(source.DemoRefused, match="not role gate"):
        stage2view.write_stage2_extract("cdnow", built.demo)
    argv = ["--dataset", "cdnow", "--to", str(built.demo)]
    assert demo_main.extract(argv, command="stage2-extract") == 2


@pytest.mark.parametrize("where", ["data", "secrets", "repository", "missing"])
def test_ui_18_copy_goes_to_the_demo_folder_only(built, monkeypatch, where) -> None:
    monkeypatch.setenv("CLV_DATA_DIR", str(built.data))
    secrets = built.base / "secrets"
    target = {
        "data": built.data,
        "secrets": secrets,
        "repository": paths.repo_root() / "src",
        "missing": built.base / "nowhere",
    }[where]
    if where == "secrets":
        target.mkdir(parents=True, exist_ok=True)
    with pytest.raises(source.DemoRefused):
        stage2view.write_stage2_extract("synthetic", target)


def _copy(built) -> dict[str, object]:
    return json.loads(built.path.read_text(encoding="utf-8"))


def _broken(copy: dict[str, object], how: str) -> dict[str, object]:
    if how == "extra field":
        copy["customers"] = []
    elif how == "format":
        copy["format"] = 2
    elif how == "other dataset":
        copy["dataset_id"] = "joenel"
    elif how == "report field":
        copy["report"]["customers"] = []
    elif how == "other run":
        copy["run_id"] = "d" * 32
    elif how == "no hash":
        copy["report_sha256"] = "abc"
    elif how == "gate role":
        copy["role"] = "gate"
    return copy


@pytest.mark.parametrize(
    "how",
    ["extra field", "format", "other dataset", "report field", "other run", "no hash",
     "gate role"],
)  # fmt: skip
def test_ui_18_viewer_refuses_a_copy_of_another_shape(built, monkeypatch, how) -> None:
    demo = built.base / f"broken_{how.replace(' ', '_')}"
    (demo / "stage2").mkdir(parents=True)
    (demo / "stage2" / "synthetic.json").write_text(
        json.dumps(_broken(_copy(built), how)), encoding="utf-8"
    )
    monkeypatch.setenv("CLV_DATA_DIR", str(demo))
    assert stage2view.copy_names() == ["synthetic"]
    with pytest.raises(source.DemoRefused):
        stage2view.read_copy("synthetic")


def _page(built, demo: Path) -> AppTest:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(demo))
            patch.setenv("CLV_SECRETS_DIR", str(built.base / "demo-secrets"))
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["step"] = 6
            return at.run()
    finally:
        for name, value in saved:
            st_config.set_option(name, value)


def test_ui_18_page_shows_each_value_with_its_field(built) -> None:
    at = _page(built, built.demo)
    assert not at.exception
    assert any(w.value == "**Demo only.** " + app.STAGE2_BANNER for w in at.warning)
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["headline model"] == "bg_nbd"
    assert metrics["headline balanced accuracy"] == "0.7891"
    assert metrics["run ID"] == built.run_id
    # Each tile's field is its help text, the info mark beside its label (UI-5 as amended);
    # each table's is in the info mark after its title.
    helps = {m.label: m.help for m in at.metric}
    for _title, _text, fields in app.STAGE2_CARDS:
        for label, field in fields:
            assert helps[label] == f"source: {field}"
    marks = "\n".join(str(m.value) for m in at.markdown)
    for field in ("reporting_origin_metrics[]", "classification_metrics[]", "parameters[]"):
        assert f'data-tip="source: {field}"' in marks
    errors = next(t.value for t in at.table if "MAE" in t.value.columns)
    assert list(errors["Predictor"]) == ["bg_nbd", "persistence"]
    assert list(errors["MAE"]) == ["1.2346", "1.5000"]  # four places, as the report's Markdown
    params = next(t.value for t in at.table if "Param" in t.value.columns)
    assert list(params["Param"]) == ["alpha", "r"]  # the report is written with sorted keys
    assert not at.dataframe  # static tables only
    assert not any(app.STAGE2_SAME_DATA in str(m.help) for m in at.metric)


def test_ui_18_a_short_tier_report_is_flagged(built) -> None:
    copy = _copy(built)
    copy["report"]["selected_and_scored_on_same_twelve_months"] = True
    demo = built.base / "short-demo"
    (demo / "stage2").mkdir(parents=True)
    (demo / "stage2" / "synthetic.json").write_text(json.dumps(copy), encoding="utf-8")
    at = _page(built, demo)
    assert not at.exception
    # The flag is in the info mark of the tier tile, no longer a warning (15 Dec 2026).
    helps = {m.label: m.help for m in at.metric}
    assert helps["tier"] == f"source: freeze.tier. {app.STAGE2_SAME_DATA}"
    assert not any(app.STAGE2_SAME_DATA in w.value for w in at.warning)


def test_ui_18_page_without_a_copy_says_how_to_make_one(built) -> None:
    empty = built.base / "empty-demo"
    empty.mkdir()
    at = _page(built, empty)
    assert any("No Stage 2 copy of synthetic in this data folder" in i.value for i in at.info)
    assert not at.metric


def _keys(at: AppTest) -> set[str]:
    return {b.key for b in at.button}


def test_ui_18_page_opens_from_the_results_sidebar_only_with_a_copy(built) -> None:
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_SECRETS_DIR", str(built.base / "demo-secrets"))
            patch.delenv("CLV_CUSTODIAN", raising=False)
            empty = built.base / "no-copy-demo"
            empty.mkdir(exist_ok=True)
            patch.setenv("CLV_DATA_DIR", str(empty))
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["step"] = 2
            at.run()
            assert "nav_stage2" not in _keys(at)
            patch.setenv("CLV_DATA_DIR", str(built.demo))
            # Step 1 has no Stage 2 link: it is in the sidebar of the report pages only.
            at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
            assert not any("stage2" in str(k) for k in _keys(at))
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            at.session_state["step"] = 2
            at.run()
            assert not any(b.key == "stage2" for b in at.main.button)  # no link at the top right
            # Stage 2 in the sidebar is locked until "Proceed to Stage 2" is pressed.
            assert at.sidebar.button(key="nav_stage2").disabled
            at.button(key="proceed_stage2").click().run()
            assert not at.exception
            assert any(m.label == "headline model" for m in at.metric)
            side = "\n".join(str(m.value) for m in at.sidebar.markdown)
            for anchor, _label in app.STAGE2_SIDE_LINKS:
                assert f'href="#cid-{anchor}"' in side
            # The run ID sits in the footer's info mark with its field.
            assert f'data-tip="Run ID {built.run_id} (source: run.run_id)"' in side
            # Laid out as the Stage 1 report: the step bar, "Results report" and the dataset.
            page = "\n".join(str(m.value) for m in at.main.markdown)
            assert '<nav class="cid-steps"' in page
            assert app.RESULTS_TITLE in page
            assert '<span class="cid-title-tag">Synthetic</span>' in page
            at.sidebar.button(key="nav_stage1").click().run()
            assert not at.exception
            # Once unlocked, Stage 2 stays open in the sidebar for the session.
            assert not at.sidebar.button(key="nav_stage2").disabled
            at.sidebar.button(key="nav_stage2").click().run()
            assert any(m.label == "headline model" for m in at.metric)
    finally:
        for name, value in saved:
            st_config.set_option(name, value)


def test_ui_18_each_stage_has_its_header(built) -> None:
    at = _page(built, built.demo)
    text = "\n".join(str(m.value) for m in at.markdown)
    assert '<span class="cid-stage-name">Stage 2</span>' in text
    assert '<span class="cid-stage-name">Stage 1</span>' not in text
    # The top bar names the recorded Stage 2 report, not the Stage 1 demo runs.
    assert app.STAGE2_RIGHT in text
    assert app.APP_RIGHT not in text


def test_ui_18_sidebar_stepper_line_runs_from_first_to_last_marker() -> None:
    lines = app._side_lines(["done", "done", None, "now", None, "done"])
    assert lines == [
        ("lbot", "cb"),
        ("lfull", "cb"),
        ("lfull", "cb"),
        ("lfull", "cb"),
        ("lfull", "cb"),
        ("ltop", "cb"),
    ]
    # Before the first run the pieces leading to a page not reached are grey.
    assert app._side_lines(["todo", "todo", None, "now"]) == [
        ("lbot", "cg"),
        ("lfull", "cg"),
        ("lfull", "cb"),
        ("ltop", "cb"),
    ]


def test_ui_18_the_best_value_of_a_column_is_picked_from_the_recorded_values() -> None:
    rows = [
        {"predictor": "a", "mae": 2.0, "spearman": 0.5, "balanced_accuracy": None},
        {"predictor": "b", "mae": 1.5, "spearman": 0.7, "balanced_accuracy": None},
        {"predictor": "c", "mae": 1.5, "spearman": True, "balanced_accuracy": None},
        "not a row",
    ]
    assert app.stage2_best(rows, "mae", "low") == {1, 2}  # every row on a tie
    assert app.stage2_best(rows, "spearman", "high") == {1}  # a flag is not a number
    assert app.stage2_best(rows, "balanced_accuracy", "high") == set()  # none recorded
    assert app.stage2_best(None, "mae", "low") == set()


def test_ui_18_a_model_that_did_not_converge_is_never_marked_best() -> None:
    # Selection lets only converged fits compete (`stage2/selection.py`, `_converged`), so the
    # green row is never a fit with `converged` False. A baseline has `converged` None and stays
    # a candidate (Andre, pull request 67, second review, 24 December 2026).
    rows = [
        {"predictor": "pareto_nbd", "mae": 1.5, "converged": True},
        {"predictor": "bg_nbd", "mae": 1.0, "converged": False},
        {"predictor": "persistence", "mae": 1.2, "converged": None},
    ]
    assert app.stage2_best(rows, "mae", "low") == {2}
    rows[2]["mae"] = 1.9
    assert app.stage2_best(rows, "mae", "low") == {0}
    assert app.stage2_best([{"mae": 1.0, "converged": False}], "mae", "low") == set()
    classed = [
        {"predictor": "bg_nbd", "balanced_accuracy": 0.9, "converged": False},
        {"predictor": "hiatus", "balanced_accuracy": 0.6, "converged": None},
    ]
    assert app.stage2_best(classed, "balanced_accuracy", "high") == {1}


def test_ui_18_the_classification_table_shows_converged() -> None:
    # Without the column a reader could not see why a row with the best score is not marked.
    assert "converged" in app.STAGE2_CLASS_COLUMNS
    assert "converged" in app.STAGE2_ERROR_COLUMNS


def test_ui_18_the_page_shows_the_session_dataset_without_a_choice(built) -> None:
    at = _page(built, built.demo)
    assert not at.exception
    assert not at.selectbox
    # The marked tiles are tiles of the page: the headline model and the independence check.
    fields = {field for _title, _text, pairs in app.STAGE2_CARDS for _label, field in pairs}
    assert fields >= app.STAGE2_MARKED


def test_ui_18_column_names_are_shown_with_spaces_and_abbreviations_in_capitals() -> None:
    """Underscores become spaces, the first letter is a capital and abbreviations are capitals."""
    assert app.heading("mae") == "MAE"
    assert app.heading("rows_removed") == "Rows removed"
    assert app.heading("split_id") == "Split ID"
    assert app.heading("balanced_accuracy") == "Balanced accuracy"
    assert app.heading("tp") == "TP"
    assert app.heading("weeks from first to last purchase (t_x)") == (
        "Weeks from first to last purchase (t_x)"
    )


# Fourth review (Ayes, pull request 67, comment of 24 December 2026, points 3 and 5 to 8).


def _app(built, demo: Path, state: dict[str, object], click: str | None = None) -> AppTest:
    """The viewer on the demo folder `demo`, with `state` in its session, run once, then once
    more after a click on the button `click`, in the same folder."""
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setenv("CLV_DATA_DIR", str(demo))
            patch.setenv("CLV_SECRETS_DIR", str(built.base / "demo-secrets"))
            patch.delenv("CLV_CUSTODIAN", raising=False)
            at = AppTest.from_file(APP, default_timeout=TIMEOUT)
            for key, value in state.items():
                at.session_state[key] = value
            at.run()
            if click is not None:
                at.button(key=click).click().run()
            return at
    finally:
        for name, value in saved:
            st_config.set_option(name, value)


def test_ui_18_after_an_upload_the_page_shows_the_uploaded_dataset_not_synthetic(built) -> None:
    # The folder holds the synthetic copy only: after an upload the page asks for the copy of
    # the uploaded dataset and never falls back to synthetic.
    at = _app(built, built.demo, {"step": 6, "mode": "upload", "uploaded": "pakistan"})
    assert not at.exception
    assert any("No Stage 2 copy of pakistan in this data folder" in i.value for i in at.info)
    assert not at.metric


@pytest.mark.parametrize(("mode", "uploaded", "back_to"), [
    ("synthetic", None, 1), ("upload", "pakistan", 4),
])  # fmt: skip
def test_ui_18_back_opens_step_1_of_the_session(built, mode, uploaded, back_to) -> None:
    state = {"step": 6, "mode": mode, "uploaded": uploaded}
    at = _app(built, built.demo, state, click="back_stage2")
    assert not at.exception
    assert at.session_state["step"] == back_to


def _refuse(*_args, **_kwargs):
    raise source.DemoRefused("stopped by the test")


@pytest.mark.parametrize("pending", [
    {"kind": "synthetic", "seed": 7},
    {"kind": "upload", "dataset": "pakistan", "files": [("made_up.csv", b"")]},
])  # fmt: skip
def test_ui_18_a_new_run_locks_stage_2_again(built, monkeypatch, pending) -> None:
    # A build and an upload both start on the Pipeline run page, which locks Stage 2 again
    # before it runs; the run is stopped at once, so nothing is written.
    monkeypatch.setattr(source, "build_and_run", _refuse)
    monkeypatch.setattr(public, "ingest_public", _refuse)
    state = {"step": 5, "mode": pending["kind"], "stage2_open": True, "pending": pending,
             "upload_public": True}  # fmt: skip
    at = _app(built, built.demo, state)
    assert not at.exception
    assert at.session_state["stage2_open"] is False


def test_ui_18_the_customer_page_starts_again_when_the_page_changes(built) -> None:
    at = _app(built, built.demo, {"step": 1, "shown_step": 2, "customer_page_reporting": 3})
    assert "customer_page_reporting" not in at.session_state
    # On the same page the number is kept, so Next and Previous still work.
    at = _app(built, built.demo, {"step": 1, "shown_step": 1, "customer_page_reporting": 3})
    assert at.session_state["customer_page_reporting"] == 3


@pytest.mark.parametrize(("passed", "marked"), [(True, "mark_"), (False, ""), (None, "")])
def test_ui_18_independence_is_marked_only_when_it_passed(passed, marked) -> None:
    report = {"independence_check": {"passed": passed, "pearson_r": 0.05}, "gate": {}}
    assert app.stage2_mark(report, "independence_check.passed") == marked
    assert app.stage2_mark(report, "independence_check.pearson_r") == marked
    assert app.stage2_mark(report, "headline_model") == "mark_"
    assert app.stage2_mark({"gate": {"passed": True}}, "gate.passed") == "pass_"
    assert app.stage2_mark({"gate": {"passed": False}}, "gate.passed") == ""


def test_ui_18_the_page_shows_accuracy_f1_and_the_independence_reason(built) -> None:
    at = _page(built, built.demo)
    assert not at.exception
    metrics = {m.label: m.value for m in at.metric}
    assert metrics["independence reason"] == "made up"
    classed = next(t.value for t in at.table if "TP" in t.value.columns)
    assert list(classed["Accuracy"]) == ["0.8000", "0.8000"]
    assert list(classed["F1"]) == ["0.7241", "0.7241"]


def _recorded(folder: Path, monkeypatch, report: dict[str, object]) -> sqlite3.Connection:
    """An artifact row whose recorded hash is that of `report`, written under `folder`."""
    path = folder / "reports" / "stage2_run_x.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(report), encoding="utf-8")
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE artifact (run_id TEXT, kind TEXT, rel_path TEXT, sha256 TEXT)")
    conn.execute(
        "INSERT INTO artifact VALUES (?, 'report_json', 'reports/stage2_run_x.json', ?)",
        ("a" * 32, hashing.sha256_file(path)),
    )
    monkeypatch.setattr(paths, "dataset_dir", lambda cfg: folder)
    return conn


@pytest.mark.parametrize(("how", "message"), [
    ("extra key", "another shape"), ("missing key", "another shape"),
    ("other run", "names another run"),
])  # fmt: skip
def test_ui_18_extract_refuses_a_report_of_another_shape_or_run(
    tmp_path, monkeypatch, how, message
) -> None:
    # The made-up report as recorded is copied, so each refusal comes from the change below.
    ok = _recorded(tmp_path / "ok", monkeypatch, _made_up_report("a" * 32))
    assert stage2view.recorded_report(ok, None, "a" * 32)[0]["run"]["run_id"] == "a" * 32
    report = _made_up_report("a" * 32)
    if how == "extra key":
        report["customers"] = []
    elif how == "missing key":
        del report["skipped_models"]
    else:
        report["run"]["run_id"] = "b" * 32
    conn = _recorded(tmp_path / "changed", monkeypatch, report)
    with pytest.raises(source.DemoRefused, match=message):
        stage2view.recorded_report(conn, None, "a" * 32)
