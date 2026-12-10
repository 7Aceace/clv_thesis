"""T2.18: the sealed reader opens only after the freeze, checks the hash, and cannot write.

The sealed file comes from a real Stage 1 run of the seeded synthetic export in a temporary
data folder (about forty seconds, once per module); each test works on its own copy. The
freeze row is written by `selection.select_and_freeze` (S2.3b) on one converged research fit
on the selection split and its selection score; the gate pass that the fit names stands in for
the current one, as in the S2.3b tests. No test reads a real export, and none sets
CLV_CUSTODIAN.

Basis: manuscript 3.2.5, 3.2.12, Table 3.13; Stage 2 SPEC 2, 4.6, 4.7, 4.8; SD-1; T7; T2.18;
decisions 1 to 4 of S2.4a (DECISIONS.md).
"""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tomllib
from contextlib import closing
from functools import partial
from pathlib import Path
from types import SimpleNamespace

import pytest
from helpers.frames import build_orders, long_orders
from helpers.frames import freeze as stand_in_freeze
from helpers.runs import gate_config, gate_sample, synthetic_export

from clvpipe.core import config, db, hashing, paths, registry
from clvpipe.core.errors import CustodianRefused, IntegrityFailure, SealedReadRefused
from clvpipe.stage1 import pipeline
from clvpipe.stage2 import gate, holdout, selection

REPO = Path(__file__).resolve().parents[2]
CONTRACT = "only the split builder and the holdout reader import the sealed-file module"
GATE_RUN = "a" * 32
FIT_SQL = (
    "INSERT INTO model_fit (split_id, model, method, label, converged, loglik, n_customers,"
    " starts, gate_run_id, run_id) VALUES ('selection', 'pareto_nbd', 'map', 'research', 1,"
    " -100.0, 10, '{}', ?, ?)"
)
METRIC_SQL = (
    "INSERT INTO validation_metric (split_id, predictor, fit_id, mae, rmse, n_scored,"
    " n_new_excluded, run_id) VALUES ('selection', 'pareto_nbd', ?, 0.5, 0.9, 10, 2, ?)"
)
FREEZE_SQL = (
    "INSERT INTO freeze (dataset_id, tier, selected_on, selected_model, selected_fit_id,"
    " flagged_same_data, evidence, rule, git_commit, created_at, run_id)"
    " VALUES (?, ?, ?, ?, ?, ?, ?, 'the lowest MAE at the selection origin', ?, ?, ?)"
)
CUSTOMER_COLUMNS = [
    "customer_key",
    "x",
    "t_x",
    "t_cal",
    "m_x_amt",
    "v1_amt",
    "recency_conv",
    "frequency_conv",
    "monetary_conv",
]
# Every reader opens the sealed file through `open_reporting`, so each refuses as it does.
READERS = (
    partial(holdout.read_holdout_actual, split_id="reporting"),
    holdout.read_reporting_occasions,
    holdout.read_adversarial_calib,
    holdout.read_customer_full,
)


@pytest.fixture(autouse=True)
def current_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the gate pass that the research fit names stand in for the current one (S2.3b)."""
    monkeypatch.setattr(gate, "require_gate", lambda **kwargs: SimpleNamespace(run_id=GATE_RUN))


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Run Stage 1 once on the seeded synthetic export; return the data folder it filled."""
    data = tmp_path_factory.mktemp("t2_18") / "thesis-data"
    data.mkdir()
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(data))
        patch.setenv("CLV_SECRETS_DIR", str(data.parent / "thesis-secrets"))
        patch.delenv("CLV_CUSTODIAN", raising=False)
        commit = registry.GitState(commit="c" * 40, dirty=False)
        patch.setattr(registry, "git_state", lambda: commit)
        synthetic_export(data)
        outcome = pipeline.run(config.load_dataset_config("synthetic"), seed=0)
        assert outcome.status == "succeeded"
    return data


@pytest.fixture
def synthetic(built: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_git) -> str:
    """Give the test its own copy of the built data folder; return the dataset ID."""
    data = tmp_path / "thesis-data"
    shutil.copytree(built, data)
    monkeypatch.setenv("CLV_DATA_DIR", str(data))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(tmp_path / "thesis-secrets"))
    return "synthetic"


def _run(cfg, step: str, increment: str):
    return registry.run_context(
        cfg, stage=2, step=step, increment=increment, resolved_config={}, seed=0
    )


def _rows(path: Path, sql: str, *params: object) -> list[tuple]:
    with closing(db.connect(path, readonly=True)) as conn:
        return conn.execute(sql, params).fetchall()


def _scored(cfg) -> tuple[int, int]:
    """Record a converged research fit and its selection score, as S2.2 and S2.3a do."""
    with _run(cfg, "fit", "S2.2") as run:
        db.migrate(run.conn, [2])
        fit_id = int(run.conn.execute(FIT_SQL, (GATE_RUN, run.run_id)).lastrowid)
    with _run(cfg, "validate", "S2.3a") as run:
        metric_id = int(run.conn.execute(METRIC_SQL, (fit_id, run.run_id)).lastrowid)
    return fit_id, metric_id


def _freeze_row(run, cfg, tier: str, selected_on: str, fit_id: int | None, evidence) -> None:
    (commit,) = run.conn.execute(
        "SELECT git_commit FROM run WHERE run_id = ?", (run.run_id,)
    ).fetchone()
    model = None if fit_id is None else "pareto_nbd"
    run.conn.execute(
        FREEZE_SQL,
        (
            cfg.dataset_id,
            tier,
            selected_on,
            model,
            fit_id,
            int(tier == "short"),
            json.dumps(evidence),
            commit,
            db.utc_now(),
            run.run_id,
        ),
    )


def _freeze(cfg) -> None:
    """Freeze the dataset with `selection.select_and_freeze` on the fit and score of `_scored`."""
    _scored(cfg)
    selection.select_and_freeze(cfg)


def _edit_one_count(path: Path, split_id: str) -> None:
    """Change one holdout count after sealing, as an edited copy of the holdout would."""
    with closing(sqlite3.connect(path)) as edit:
        edit.execute(
            "UPDATE holdout_actual SET y = y + 1 WHERE split_id = ? AND customer_key ="
            " (SELECT min(customer_key) FROM holdout_actual WHERE split_id = ?)",
            (split_id, split_id),
        )
        edit.commit()


def _lint_imports(cwd: Path, src: Path) -> subprocess.CompletedProcess[str]:
    """Run lint-imports in cwd against the clvpipe package found under src."""
    executable = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    executable = executable or shutil.which("lint-imports")
    assert executable, "lint-imports is not installed in this environment"
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(src), env.get("PYTHONPATH")]))
    return subprocess.run(  # noqa: S603
        [executable, "--no-cache"],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _package_copy(root: Path) -> Path:
    """Copy the package and pyproject.toml under root; return the copied package folder."""
    package = root / "src" / "clvpipe"
    shutil.copytree(REPO / "src" / "clvpipe", package, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(REPO / "pyproject.toml", root / "pyproject.toml")
    return package


# T2.18 (catalogue)


def test_t2_18_refuses_without_freeze(synthetic) -> None:
    cfg = config.load_dataset_config(synthetic)
    _scored(cfg)  # the Stage 2 tables, a research fit and its score, and no freeze row

    with pytest.raises(SealedReadRefused) as refusal, holdout.open_reporting(synthetic):
        pass
    assert str(refusal.value) == (
        "Sealed file refused for synthetic: the main file holds no freeze row"
    )
    for read in READERS:
        with pytest.raises(SealedReadRefused, match="holds no freeze row"):
            read(synthetic)


def test_t2_18_refuses_on_hash_mismatch(synthetic) -> None:
    cfg = config.load_dataset_config(synthetic)
    _freeze(cfg)
    path = paths.sealed_path(cfg)
    stored = _rows(
        paths.main_path(cfg),
        "SELECT split_id FROM split WHERE sealed_sha256 = ?",
        hashing.sha256_file(path),
    )
    assert stored == [("reporting",)]  # the hash stored at sealing, on the reporting row
    with holdout.open_reporting(synthetic) as conn:
        assert conn.execute("SELECT file_kind FROM dataset").fetchone() == ("sealed",)

    _edit_one_count(path, "reporting")

    with pytest.raises(SealedReadRefused) as refusal, holdout.open_reporting(synthetic):
        pass
    assert str(refusal.value) == (
        "Sealed file refused for synthetic: the sealed file does not match the hash recorded"
        " in the main file"
    )
    for read in READERS:
        with pytest.raises(SealedReadRefused, match="does not match the hash"):
            read(synthetic)


def test_t2_18_connection_cannot_write(synthetic, tmp_path) -> None:
    cfg = config.load_dataset_config(synthetic)
    _freeze(cfg)
    sealed_before = hashing.sha256_file(paths.sealed_path(cfg))
    main_before = hashing.sha256_file(paths.main_path(cfg))
    other = tmp_path / "other.sqlite"

    with holdout.open_reporting(synthetic) as conn:
        for sql in (
            "UPDATE holdout_actual SET y = y + 1",
            "DELETE FROM holdout_orders",
            "CREATE TABLE extra (x INTEGER)",
            "DROP TABLE customer_full",
        ):
            with pytest.raises(sqlite3.OperationalError, match="readonly"):
                conn.execute(sql)
        # ATTACH would let a statement on this connection write another file, the main file
        # included, so the reader refuses it.
        main_uri = paths.main_path(cfg).resolve().as_uri() + "?mode=rw"
        for target in (main_uri, str(other)):
            with pytest.raises(sqlite3.OperationalError, match="too many attached databases"):
                conn.execute("ATTACH DATABASE ? AS other", (target,))
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        conn.execute("SELECT 1")

    assert not other.exists()
    assert hashing.sha256_file(paths.sealed_path(cfg)) == sealed_before
    assert hashing.sha256_file(paths.main_path(cfg)) == main_before


def test_t2_18_cdnow_checks_gate_row_hash(data_dirs, make_cfg, fake_git) -> None:
    """A gate dataset keeps its sealed hash on the gate row, not on a reporting row.

    Its tier is gate, and the freeze table takes only a long or a short tier (T7), so a real
    gate file never holds a freeze row and the reader always refuses it. With the stand-in
    freeze table of the Stage 1 tests, the reader opens the file when the gate row's hash
    matches and refuses it once the file changes.
    """
    gate_sample(data_dirs.data)
    cfg = gate_config(make_cfg)
    pipeline.run(cfg, seed=0)
    main, path = paths.main_path(cfg), paths.sealed_path(cfg)
    assert _rows(main, "SELECT tier FROM dataset") == [("gate",)]
    stored = _rows(
        main, "SELECT split_id FROM split WHERE sealed_sha256 = ?", hashing.sha256_file(path)
    )
    assert stored == [("gate",)]

    # The rules of stage2.sql refuse a freeze row for the gate dataset, whatever tier it names.
    with _run(cfg, "freeze", "S2.3b") as run:
        db.migrate(run.conn, [2])
        for tier in ("gate", "long"):
            with pytest.raises(sqlite3.IntegrityError, match="tier"):
                _freeze_row(run, cfg, tier, "reporting", None, {"candidates": []})
    with pytest.raises(SealedReadRefused, match="holds no freeze row"), holdout.open_reporting(cfg):
        pass

    # A fresh Stage 1 build with the stand-in freeze table: the gate row's hash decides.
    main.unlink()
    path.unlink()
    pipeline.run(cfg, seed=0)
    stand_in_freeze(cfg)
    with holdout.open_reporting(cfg) as conn:
        assert conn.execute("SELECT role, file_kind FROM dataset").fetchone() == ("gate", "sealed")
        counted = conn.execute("SELECT DISTINCT split_id FROM holdout_actual").fetchall()
        assert counted == [("gate",)]
    # The gate file has no adversarial split, so the readers of S2.5 refuse it.
    for read in (
        holdout.read_adversarial_calib,
        partial(holdout.read_holdout_actual, split_id="adversarial"),
    ):
        with pytest.raises(IntegrityFailure, match="has no adversarial split"):
            read(cfg)

    _edit_one_count(path, "gate")

    with (
        pytest.raises(SealedReadRefused, match="does not match the hash recorded in the main file"),
        holdout.open_reporting(cfg),
    ):
        pass


def test_t2_18_only_splits_and_holdout_import_core_sealed(tmp_path) -> None:
    contracts = tomllib.loads((REPO / "pyproject.toml").read_text(encoding="utf-8"))
    (sealed,) = [c for c in contracts["tool"]["importlinter"]["contracts"] if c["name"] == CONTRACT]
    assert sealed["forbidden_modules"] == ["clvpipe.core.sealed"]
    assert sorted(sealed["ignore_imports"]) == [
        "clvpipe.stage1.splits -> clvpipe.core.sealed",
        "clvpipe.stage2.holdout -> clvpipe.core.sealed",
    ]
    assert sealed["unmatched_ignore_imports_alerting"] == "error"

    result = _lint_imports(REPO, REPO / "src")
    assert result.returncode == 0, result.stdout + result.stderr
    assert f"{CONTRACT} KEPT" in result.stdout

    # A third module that imports core.sealed breaks the contract.
    leak = _package_copy(tmp_path / "leak")
    (leak / "stage2" / "leak.py").write_text(
        '"""Reads the sealed file directly, which the contracts forbid."""\n\n'
        "from clvpipe.core import sealed  # noqa: F401\n",
        encoding="utf-8",
    )
    result = _lint_imports(tmp_path / "leak", tmp_path / "leak" / "src")
    assert result.returncode != 0
    assert "clvpipe.stage2.leak" in result.stdout + result.stderr

    # A reader that stops going through core.sealed leaves its exception unmatched, which is
    # an error, so the list of importers cannot drift from the code.
    gone = _package_copy(tmp_path / "gone")
    (gone / "stage2" / "holdout.py").write_text(
        '"""A reader that does not import core.sealed."""\n', encoding="utf-8"
    )
    result = _lint_imports(tmp_path / "gone", tmp_path / "gone" / "src")
    assert result.returncode != 0
    assert "clvpipe.stage2.holdout -> clvpipe.core.sealed" in result.stdout + result.stderr


# Rules of S2.4a beyond the catalogue


def test_s2_4a_readers_return_the_sealed_rows_after_the_freeze(synthetic) -> None:
    cfg = config.load_dataset_config(synthetic)
    _freeze(cfg)
    main, path = paths.main_path(cfg), paths.sealed_path(cfg)

    # The reporting counts: the frame that S2.3a reads for the selection split, with the
    # calibration customers of the main file, and nothing else.
    actual = holdout.read_holdout_actual(synthetic, "reporting")
    assert list(actual.columns) == ["customer_key", "y"]
    calibration = _rows(
        main,
        "SELECT customer_key FROM customer_calib WHERE split_id = 'reporting'"
        " ORDER BY customer_key",
    )
    assert actual["customer_key"].tolist() == [row[0] for row in calibration]
    assert _rows(main, "SELECT n_customers_calib FROM split WHERE split_id = 'reporting'") == [
        (len(actual),)
    ]
    assert list(actual.itertuples(index=False, name=None)) == _rows(
        path,
        "SELECT customer_key, y FROM holdout_actual WHERE split_id = 'reporting'"
        " ORDER BY customer_key",
    )

    # The occasions after the reporting cutoff.
    occasions = holdout.read_reporting_occasions(synthetic)
    assert "run_id" not in occasions.columns
    assert _rows(path, "SELECT count(*) FROM holdout_orders") == [(len(occasions),)]
    assert len(occasions) > 0
    ((cutoff,),) = _rows(main, "SELECT calib_end FROM split WHERE split_id = 'reporting'")
    assert occasions["occasion_date"].min() > cutoff
    ordered = occasions.sort_values(["customer_key", "occasion_date"], ignore_index=True)
    assert occasions.equals(ordered)

    # The full window, one row per customer.
    full = holdout.read_customer_full(synthetic)
    assert list(full.columns) == CUSTOMER_COLUMNS
    assert _rows(path, "SELECT count(*) FROM customer_full") == [(len(full),)]
    assert len(full) > 0
    assert full["customer_key"].is_unique
    assert full["customer_key"].is_monotonic_increasing

    # The adversarial calibration and its counts, for the same customers.
    adversarial = holdout.read_adversarial_calib(synthetic)
    assert list(adversarial.columns) == CUSTOMER_COLUMNS
    assert _rows(path, "SELECT count(*) FROM customer_calib WHERE split_id = 'adversarial'") == [
        (len(adversarial),)
    ]
    assert len(adversarial) > 0
    counts = holdout.read_holdout_actual(synthetic, "adversarial")
    assert counts["customer_key"].tolist() == adversarial["customer_key"].tolist()

    # The selection counts are in the main file, not the sealed one.
    for split_id in ("selection", "gate"):
        with pytest.raises(ValueError, match="reporting or adversarial"):
            holdout.read_holdout_actual(synthetic, split_id)


def test_s2_4a_adversarial_calibration_of_a_reused_split_is_refused(synthetic_cfg, fake_git):
    """P of (Jan, Feb) opens the reporting holdout, so the adversarial split reuses the
    reporting calibration, which the main file holds; the sealed file has none to give."""
    winter = [
        ("winter", f"{year}-{month}-{day}T08:00:00", 100)
        for year in (2020, 2021, 2022)
        for month in ("01", "02")
        for day in ("03", "13", "23")
    ]
    build_orders(synthetic_cfg, long_orders() + winter, "2020-01", "2022-12")
    _freeze(synthetic_cfg)

    with pytest.raises(IntegrityFailure, match="reuses the reporting calibration"):
        holdout.read_adversarial_calib(synthetic_cfg)
    assert len(holdout.read_holdout_actual(synthetic_cfg, "adversarial")) > 0


def test_s2_4a_refusal_of_another_split_does_not_repeat_it(synthetic) -> None:
    """The refusal of any split but reporting or adversarial has a fixed message, so a wrong
    argument that carries an email or a phone number never reaches a log or a report."""
    _freeze(config.load_dataset_config(synthetic))
    planted = "juan.delacruz@example.com 0917 555 0142"

    with pytest.raises(ValueError) as refusal:
        holdout.read_holdout_actual(synthetic, planted)
    assert planted not in str(refusal.value)
    assert str(refusal.value) == (
        "the sealed file gives the reporting or adversarial holdout counts only;"
        " the selection counts are in the main file"
    )


def test_s2_4a_local_dataset_refused_without_custodian(local_cfg, data_dirs) -> None:
    with pytest.raises(CustodianRefused, match="CLV_CUSTODIAN"), holdout.open_reporting(local_cfg):
        pass
    for read in READERS:
        with pytest.raises(CustodianRefused):
            read(local_cfg)
    assert not (data_dirs.data / "local").exists()
