"""S2.1c rules beyond the catalogue tests: decisions 4 to 22 of Ayes and Andre.

Every test uses made-up numbers in a temporary Git repository and a temporary data folder.

Basis: decisions 4, 7, 9, 11, 13, 14, 15, 18, 19, 21 and 22 of S2.1c.
"""

from __future__ import annotations

import ast
import hashlib
import importlib.metadata
import math
import sqlite3
from collections.abc import Callable
from dataclasses import replace
from pathlib import Path

import pytest
import yaml
from helpers.gate import OTHER_PURCHASES, PARAMS, REPO, GateWorld, exact_fits, make_world

from clvpipe.core import cli, db, registry
from clvpipe.core.errors import GateFailed, GateRefused, IntegrityFailure, MainFileMissing
from clvpipe.stage1 import splits
from clvpipe.stage2 import gate
from clvpipe.stage2.commands import COMMANDS

GATE_TABLES = ("gate_check", "gate_attempt", "gate_pass")


@pytest.fixture
def world(tmp_path, monkeypatch, data_dirs) -> GateWorld:
    return make_world(tmp_path, monkeypatch)


def _failing_fits(world: GateWorld) -> list[gate.GateFit]:
    fits = exact_fits(world.published)
    return [replace(fits[0], params={**fits[0].params, "r": 9.0}), *fits[1:]]


def _fail(world: GateWorld) -> None:
    world.use_fits(_failing_fits(world))
    with pytest.raises(GateFailed):
        world.run()
    world.use_fits()


# The R result


@pytest.mark.parametrize(
    "change",
    [
        {("meta", "", "raw_sha256"): "0" * 64},
        {("meta", "", "customers"): "2356"},
        {("meta", "", "zero_repeat"): "1410"},
        {("estimate", "bg_nbd", "a"): "nan"},
        {("estimate", "bg_nbd", "a"): "many"},
    ],
)
def test_s2_1c_btydplus_result_from_another_input_is_refused(world, change) -> None:
    runs = world.count("run")
    world.write_btydplus(change)
    world.commit()

    with pytest.raises(GateRefused, match="R result"):
        world.run()

    assert world.count("run") == runs
    assert world.count("gate_attempt") == 0

    world.write_btydplus()
    world.csv_path.write_text(
        "\n".join(world.csv_path.read_text(encoding="utf-8").splitlines()[:-1]) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(GateRefused, match="R result"):
        gate.read_btydplus(world.cfg, config_dir=world.config_dir)


# The code hash


def test_s2_1c_code_hash_ignores_line_endings(world) -> None:
    names = (
        "src/clvpipe/stage2/fit.py",
        "src/clvpipe/stage2/likelihoods.py",
        "src/clvpipe/stage2/research.py",
    )
    lines = [
        f"{name}\0{hashlib.sha256((world.root / name).read_bytes()).hexdigest()}\n"
        for name in names
    ]
    expected = hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()
    before = gate.relevant_files()
    assert gate.code_sha256() == expected
    world.run()

    for path in before:
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))

    assert gate.code_sha256() == expected
    assert world.require().fingerprint.code_sha256 == expected


# The fits


@pytest.mark.parametrize("index", range(4))
def test_s2_1c_a_fit_that_did_not_converge_fails_the_gate(world, index) -> None:
    fits = exact_fits(world.published)
    fits[index] = replace(fits[index], converged=False)
    world.use_fits(fits)

    with pytest.raises(GateFailed, match="converge"):
        world.run()

    assert world.query("SELECT count(*), sum(passed) FROM gate_check") == [(30, 30)]
    assert world.count("gate_pass") == 0


# The limits


@pytest.mark.parametrize("side", [1, -1])
def test_s2_1c_a_difference_equal_to_the_limit_passes(world, side) -> None:
    # Made-up values that a computer stores exactly, so no rounding decides the answer: a
    # published 4.0 with a limit of 25%, and a log-likelihood of -8.0 with a limit of 0.5.
    path = world.config_dir / "constants" / "published.yaml"
    content = yaml.safe_load(path.read_text(encoding="utf-8"))
    content["cdnow"].update(parameter_tolerance_relative=0.25, log_lik_tolerance=0.5)
    for model, names in PARAMS.items():
        content["cdnow"][model].update(dict.fromkeys(names, 4.0), log_lik=-8.0)
    path.write_text(yaml.safe_dump(content), encoding="utf-8", newline="\n")

    def run(value: float, loglik: float) -> None:
        estimates = {
            ("estimate", model, name): repr(loglik if name == "log_lik" else value)
            for model, names in PARAMS.items()
            for name in (*names, "log_lik")
        }
        world.write_btydplus(estimates)
        world.commit()
        world.use_fits(
            [
                replace(fit, params=dict.fromkeys(fit.params, value), loglik=loglik)
                for fit in exact_fits(world.published)
            ]
        )
        world.run()

    value, loglik = 4.0 + side * 1.0, -8.0 + side * 0.5
    run(value, loglik)
    assert world.query(
        "SELECT tolerance_kind, difference, count(*), sum(passed) FROM gate_check"
        " GROUP BY tolerance_kind, difference ORDER BY tolerance_kind"
    ) == [("absolute", side * 0.5, 6, 6), ("relative", side * 1.0, 24, 24)]
    assert world.count("gate_pass") == 1

    beyond = side * math.inf
    with pytest.raises(GateFailed):
        run(math.nextafter(value, beyond), math.nextafter(loglik, beyond))
    assert world.query("SELECT count(*), sum(passed) FROM gate_check") == [(60, 30)]
    assert world.count("gate_pass") == 1


# The tables


def test_s2_1c_gate_tables_do_not_link_to_split(world) -> None:
    world.run()
    tables = [
        row[0]
        for row in world.query("SELECT name FROM sqlite_master WHERE type = 'table'")
        if row[0] in ("model_fit", "model_param", *GATE_TABLES)
    ]
    assert len(tables) == 5
    for table in tables:
        linked = {row[2] for row in world.query(f"PRAGMA foreign_key_list({table})")}
        assert "split" not in linked, table


def test_s2_1c_schema_copy_is_identical() -> None:
    core = REPO / "src" / "clvpipe" / "core" / "schema" / "stage2.sql"
    docs = REPO / "docs" / "stages" / "stage2" / "schema.sql"
    assert core.read_bytes() == docs.read_bytes()


def _open_attempt(world: GateWorld, run: registry.RunHandle) -> int:
    db.migrate(run.conn, [2])
    return gate._save_attempt(run, gate.fingerprint(run.conn, config_dir=world.config_dir))


def _all_fits(world: GateWorld) -> list[gate.GateFit]:
    return [
        *exact_fits(world.published),
        *gate.read_btydplus(world.cfg, config_dir=world.config_dir),
    ]


def _gate_run(world: GateWorld, **changes: object):
    settings = {"stage": 2, "step": "gate", "increment": "S2.1c", "seed": 0, "resolved_config": {}}
    return registry.run_context(world.cfg, **{**settings, **changes})


ACCEPT_SQL = "INSERT INTO gate_pass (attempt_id, created_at) VALUES (?, '2026-12-03T00:00:00Z')"


def _drop_one_row(rows: list[gate.GateRow]) -> list[gate.GateRow]:
    return rows[:-1]


def _fail_one_row(rows: list[gate.GateRow]) -> list[gate.GateRow]:
    off = rows[0].published * 1.5
    changed = replace(rows[0], estimate=off, difference=off - rows[0].published, passed=False)
    return [changed, *rows[1:]]


def _rename_one_row(rows: list[gate.GateRow]) -> list[gate.GateRow]:
    return [replace(rows[0], param="other"), *rows[1:]]


def _add_one_row(rows: list[gate.GateRow]) -> list[gate.GateRow]:
    return [*rows, replace(rows[0], param="other")]


@pytest.mark.parametrize("spoil", [_drop_one_row, _fail_one_row, _rename_one_row, _add_one_row])
def test_s2_1c_a_pass_needs_all_30_rows(world, spoil: Callable) -> None:
    fits = _all_fits(world)
    rows = gate.compare(fits, world.published)
    with _gate_run(world) as run:
        attempt = _open_attempt(world, run)
        gate._save_rows(run, fits, spoil(rows), n_customers=2)
        with pytest.raises(sqlite3.IntegrityError, match="30"):
            run.conn.execute(ACCEPT_SQL, (attempt,))
    assert world.count("gate_pass") == 0

    # The same steps with every row are accepted, so the refusal above is about the rows.
    with _gate_run(world) as run:
        attempt = _open_attempt(world, run)
        gate._save_rows(run, fits, rows, n_customers=2)
        run.conn.execute(ACCEPT_SQL, (attempt,))
    assert world.count("gate_pass") == 1

    # Rows of another run do not count for this one.
    with _gate_run(world) as run:
        attempt = _open_attempt(world, run)
        with pytest.raises(sqlite3.IntegrityError, match="30"):
            run.conn.execute(ACCEPT_SQL, (attempt,))

    # A row cannot claim a pass that its own numbers do not support.
    lie = replace(rows[0], estimate=rows[0].published * 2, difference=rows[0].published)
    with _gate_run(world) as run:
        _open_attempt(world, run)
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            gate._save_rows(run, fits, [lie, *rows[1:]], n_customers=2)

    # A fit that did not converge blocks the pass in the database too.
    loose = [replace(fits[0], converged=False), *fits[1:]]
    with _gate_run(world) as run:
        attempt = _open_attempt(world, run)
        gate._save_rows(run, loose, rows, n_customers=2)
        with pytest.raises(sqlite3.IntegrityError, match="converge"):
            run.conn.execute(ACCEPT_SQL, (attempt,))
    assert world.count("gate_pass") == 1


def test_s2_1c_gate_rows_cannot_be_edited_deleted_or_replaced(world) -> None:
    world.run()
    changes = {
        "gate_check": "estimate = estimate + 1",
        "gate_attempt": "code_sha256 = '" + "0" * 64 + "'",
        "gate_pass": "created_at = 'later'",
        "model_fit": "converged = 0",
        "model_param": "estimate = 0.0",
    }
    for table, change in changes.items():
        before = world.query(f"SELECT * FROM {table}")  # noqa: S608
        assert before
        for sql in (
            f"UPDATE {table} SET {change}",  # noqa: S608
            f"DELETE FROM {table}",  # noqa: S608
            f"INSERT OR REPLACE INTO {table} SELECT * FROM {table}",  # noqa: S608
        ):
            with pytest.raises(sqlite3.IntegrityError, match="append-only"):
                world.execute(sql)
        assert world.query(f"SELECT * FROM {table}") == before  # noqa: S608


RESEARCH_SQL = (
    "INSERT INTO model_fit (split_id, model, method, label, converged, loglik, n_customers,"
    " starts, gate_run_id, run_id) VALUES ('reporting', 'bg_nbd', 'map', ?, 1, -1.0, 2, '[]', ?, ?)"
)


def test_s2_1c_gate_rows_are_allowed_only_in_the_cdnow_file(world, synthetic_cfg) -> None:
    result = world.run()
    fits = _all_fits(world)
    settings = {"stage": 2, "step": "gate", "increment": "S2.1c", "seed": 0, "resolved_config": {}}
    zeros = "0" * 64
    found = gate.GateFingerprint(zeros, zeros, zeros, zeros, "0" * 32, zeros, "{}")
    with registry.run_context(synthetic_cfg, **settings) as run:
        db.migrate(run.conn, [2])
        with pytest.raises(sqlite3.IntegrityError, match="gate_attempt: rows are allowed only"):
            gate._save_attempt(run, found)
        with pytest.raises(sqlite3.IntegrityError, match="label gate is allowed only"):
            gate._save_rows(run, fits, gate.compare(fits, world.published), n_customers=2)
        fit_id = run.conn.execute(RESEARCH_SQL, ("research", result.run_id, run.run_id)).lastrowid
        with pytest.raises(sqlite3.IntegrityError, match="gate_check: rows are allowed only"):
            run.conn.execute(
                "INSERT INTO gate_check VALUES (?, 'r', 1.0, 1.0, 0.0, 0.01, 'relative', 1, ?)",
                (fit_id, run.run_id),
            )


def test_s2_1c_a_research_fit_names_its_pass(world) -> None:
    result = world.run()
    with _gate_run(world) as run:
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            run.conn.execute(RESEARCH_SQL, ("research", None, run.run_id))
        run.conn.execute(RESEARCH_SQL, ("research", result.run_id, run.run_id))
        with pytest.raises(sqlite3.IntegrityError, match="CHECK constraint failed"):
            run.conn.execute(RESEARCH_SQL, ("gate", result.run_id, run.run_id))
        # A deployment fit waits for the freeze row (T2.24), which the CDNOW file never has.
        with pytest.raises(sqlite3.IntegrityError, match="freeze row"):
            run.conn.execute(RESEARCH_SQL, ("deployment_unvalidated", result.run_id, run.run_id))


# Uncommitted code, missing files


def test_s2_1c_uncommitted_code_is_refused_and_writes_nothing(world) -> None:
    runs = world.count("run")
    world.edit("notes.txt", "a new file\n")

    with pytest.raises(GateRefused, match="uncommitted"):
        world.run()
    assert (
        cli.main(
            ["stage2", "gate", "--dataset", "cdnow", "--allow-dirty", "--config-dir",
             str(world.config_dir)],
            COMMANDS,
        )
        == 3
    )  # fmt: skip

    assert world.count("run") == runs
    assert world.count("gate_attempt") == 0

    # Even by hand, a run that allowed uncommitted code can save no attempt.
    with _gate_run(world, allow_dirty=True) as run:
        db.migrate(run.conn, [2])
        found = gate.fingerprint(run.conn, config_dir=world.config_dir)
        with pytest.raises(sqlite3.IntegrityError, match="committed"):
            gate._save_attempt(run, found)


def test_s2_1c_missing_file_or_rows_creates_nothing(world) -> None:
    world.main_path.unlink()
    world.main_path.with_name("cdnow_holdout.sqlite").unlink()
    folder = world.main_path.parent
    with pytest.raises(MainFileMissing):
        world.run()
    assert list(folder.iterdir()) == []

    db.open_main(world.cfg, create=True).close()
    with pytest.raises(IntegrityFailure, match="gate"):
        world.run()
    assert world.count("run") == 0
    assert world.count("gate_attempt") == 0


def test_s2_1c_file_without_stage2_tables_is_refused(world) -> None:
    tables = world.query("SELECT name FROM sqlite_master WHERE name = 'gate_pass'")
    assert tables == []
    with pytest.raises(GateRefused, match="no pass recorded"):
        world.require()


# Which pass counts


@pytest.mark.parametrize("purchases", [None, OTHER_PURCHASES], ids=["same data", "other data"])
def test_s2_1c_a_stage1_rerun_cancels_the_old_pass(world, purchases) -> None:
    world.run()
    old = world.count("gate_pass")

    world.stage1() if purchases is None else world.stage1(purchases)

    assert world.count("gate_pass") == old
    with pytest.raises(GateRefused, match="Stage 1 run"):
        world.require()
    result = world.run()
    assert world.require().run_id == result.run_id


def test_s2_1c_a_stage1_rerun_that_rolls_back_keeps_the_pass(world, monkeypatch) -> None:
    result = world.run()

    def broken(conn: sqlite3.Connection) -> None:
        raise IntegrityFailure("test", "stopped on purpose")

    with monkeypatch.context() as patch:
        patch.setattr(splits, "assert_rule_s", broken)
        with pytest.raises(IntegrityFailure):
            world.stage1(OTHER_PURCHASES)

    assert world.require().run_id == result.run_id


def test_s2_1c_the_newest_gate_run_decides(world) -> None:
    first = world.run()
    second = world.run()
    assert second.run_id != first.run_id
    assert world.require().run_id == second.run_id

    # A later run that fails. There is no fallback to the older pass.
    _fail(world)
    _fail(world)
    with pytest.raises(GateRefused, match="newest gate run"):
        world.require()
    third = world.run()
    assert world.require().run_id == third.run_id

    # A later run that crashes.
    def crash() -> None:
        raise RuntimeError("the fit stopped")

    world.use_fits(before=crash)
    with pytest.raises(RuntimeError):
        world.run()
    with pytest.raises(GateRefused, match="newest gate run"):
        world.require()

    # A later run that is still running.
    world.use_fits()
    world.run()
    seen: list[str] = []

    def ask() -> None:
        with pytest.raises(GateRefused, match="newest gate run") as refused:
            world.require()
        seen.append(refused.value.message)

    world.use_fits(before=ask)
    world.run()
    assert len(seen) == 1

    # Code that changes, fails and is put back. The old pass does not come back.
    path = world.root / "src/clvpipe/stage2/fit.py"
    original = path.read_bytes()
    world.edit("src/clvpipe/stage2/fit.py")
    world.commit()
    _fail(world)
    path.write_bytes(original)
    world.commit()
    with pytest.raises(GateRefused, match="newest gate run"):
        world.require()


def _other_library(world: GateWorld) -> None:
    real = importlib.metadata.version
    world.monkeypatch.setattr(
        importlib.metadata, "version", lambda n: "0.0.1" if n == "pymc-marketing" else real(n)
    )


CHANGES: dict[str, Callable[[GateWorld], object]] = {
    "model code": lambda w: w.edit("src/clvpipe/stage2/likelihoods.py"),
    "relevant code": lambda w: w.edit("src/clvpipe/core/hashing.py"),
    "published values": lambda w: w.replace(
        "config/constants/published.yaml", "log_lik_tolerance: 0.5", "log_lik_tolerance: 5.0"
    ),
    "R result": lambda w: w.write_btydplus({("estimate", "pareto_nbd", "r"): "0.5534"}),
    "Stage 1 run": lambda w: w.stage1(),
    "CDNOW numbers": lambda w: w.execute("UPDATE customer_calib SET t_x = t_x + 0.1 WHERE x > 0"),
    "library versions": _other_library,
}


@pytest.mark.parametrize("name", list(CHANGES))
def test_s2_1c_any_changed_input_cancels_the_pass(world, name) -> None:
    world.run()
    world.require()

    CHANGES[name](world)

    with pytest.raises(GateRefused, match=name) as refused:
        world.require()
    others = set(CHANGES) - {name}
    if name == "model code":  # the two model files are relevant code too
        others -= {"relevant code"}
    assert [other for other in others if other in refused.value.message] == []


@pytest.mark.parametrize(
    "name", ["model code", "relevant code", "published values", "R result", "CDNOW numbers"]
)
def test_s2_1c_a_change_during_the_gate_saves_no_pass(world, name) -> None:
    world.use_fits(before=lambda: CHANGES[name](world))

    with pytest.raises(GateRefused, match="while the gate was running"):
        world.run()

    assert world.count("gate_attempt") == 1
    assert world.count("gate_pass") == 0
    assert world.query("SELECT status FROM run WHERE step = 'gate'") == [("failed",)]
    with pytest.raises(GateRefused):
        world.require()


def test_s2_1c_an_uncommitted_file_during_the_gate_saves_no_pass(world) -> None:
    world.use_fits(before=lambda: world.edit("notes.txt", "a new file\n"))

    with pytest.raises(GateRefused, match="while the gate was running: other files"):
        world.run()

    assert world.count("gate_attempt") == 1
    assert world.count("gate_pass") == 0


def test_s2_1c_a_pass_of_a_run_that_then_failed_does_not_count(world) -> None:
    fits = _all_fits(world)
    with pytest.raises(IntegrityFailure), _gate_run(world) as run:
        attempt = _open_attempt(world, run)
        gate._save_rows(run, fits, gate.compare(fits, world.published), n_customers=2)
        run.conn.execute(ACCEPT_SQL, (attempt,))
        raise IntegrityFailure("test", "stopped on purpose")

    assert world.count("gate_pass") == 1
    with pytest.raises(GateRefused, match="its status is failed"):
        world.require()


def test_s2_1c_a_pass_with_a_lost_row_does_not_count(world) -> None:
    world.run()
    world.require()
    world.execute("DROP TRIGGER gate_check_no_delete")
    world.execute("DELETE FROM gate_check WHERE fit_id = 1 AND param = 'r'")

    with pytest.raises(GateRefused, match="29 passed rows of 30"):
        world.require()


def test_s2_1c_an_old_run_cannot_receive_a_pass(world) -> None:
    _fail(world)
    _fail(world)
    for attempt in (1, 2):
        with pytest.raises(sqlite3.IntegrityError, match="newest|running"):
            world.execute(ACCEPT_SQL, attempt)
    with pytest.raises(sqlite3.IntegrityError):
        world.execute(ACCEPT_SQL, 99)

    # An attempt cannot be slipped in under an older number.
    with _gate_run(world) as run, pytest.raises(sqlite3.IntegrityError, match="newest"):
        run.conn.execute(
            "INSERT INTO gate_attempt SELECT -5, ?, git_commit, code_sha256, relevant_sha256,"
            " published_sha256, btydplus_sha256, stage1_run_id, input_sha256, libs"
            " FROM gate_attempt WHERE attempt_id = 1",
            (run.run_id,),
        )


def test_s2_1c_an_older_run_that_still_runs_cannot_receive_a_pass(world) -> None:
    fits = _all_fits(world)
    rows = gate.compare(fits, world.published)
    with _gate_run(world) as older:
        attempt = _open_attempt(world, older)
        gate._save_rows(older, fits, rows, n_customers=2)
        with _gate_run(world) as newer:
            _open_attempt(world, newer)
            with pytest.raises(sqlite3.IntegrityError, match="only the newest attempt"):
                older.conn.execute(ACCEPT_SQL, (attempt,))
    assert world.count("gate_pass") == 0


def test_s2_1c_a_rebuilt_file_has_no_pass(world) -> None:
    world.run()
    world.require()

    world.main_path.unlink()
    world.main_path.with_name("cdnow_holdout.sqlite").unlink()
    world.stage1()

    with pytest.raises(GateRefused, match="no pass recorded"):
        world.require()


# Is the pass from the current code?


def _add(world: GateWorld) -> None:
    world.edit("src/clvpipe/core/extra.py", "X = 1\n")


def _rename(world: GateWorld) -> None:
    world.git("mv", "src/clvpipe/stage1/derive.py", "src/clvpipe/stage1/derived.py")


def _delete(world: GateWorld) -> None:
    (world.root / "src/clvpipe/stage1/loaders/cdnow.py").unlink()


RELEVANT: dict[str, Callable[[GateWorld], object]] = {
    "core": lambda w: w.edit("src/clvpipe/core/db.py"),
    "core schema": lambda w: w.edit("src/clvpipe/core/schema/stage2.sql", "\n-- changed\n"),
    "stage 1": lambda w: w.edit("src/clvpipe/stage1/features.py"),
    "gate": lambda w: w.edit("src/clvpipe/stage2/gate.py"),
    "stage 2 package": lambda w: w.edit("src/clvpipe/stage2/__init__.py"),
    "package": lambda w: w.edit("src/clvpipe/__init__.py"),
    "cdnow config": lambda w: w.edit("config/datasets/cdnow.yaml", "# changed\n"),
    "new file": _add,
    "renamed file": _rename,
    "deleted file": _delete,
}


@pytest.mark.parametrize("committed", [False, True], ids=["uncommitted", "committed"])
@pytest.mark.parametrize("name", list(RELEVANT))
def test_s2_1c_a_change_in_relevant_code_cancels_the_pass(world, name, committed) -> None:
    world.run()
    world.require()

    RELEVANT[name](world)
    if committed:
        world.commit()

    with pytest.raises(GateRefused, match="relevant code"):
        world.require()


@pytest.mark.parametrize(
    "relative",
    [
        "docs/stages/stage2/DECISIONS.md",
        "README.md",
        "tests/stage2/test_new.py",
        "src/clvpipe/stage2/commands.py",
        "src/clvpipe/stage2/forecast.py",
        "src/clvpipe/stage3/cluster.py",
        "src/clvpipe/__main__.py",
        "config/datasets/online_retail_ii.yaml",
        "src/clvpipe/core/__pycache__/db.cpython-312.pyc",
    ],
)
def test_s2_1c_an_unrelated_change_keeps_the_pass(world, relative) -> None:
    result = world.run()

    world.edit(relative, "# changed\n")
    assert world.require().run_id == result.run_id
    commit = world.commit()

    allowed = world.require()
    assert allowed.run_id == result.run_id
    assert allowed.git_commit != commit


def _imported_files(start: Path, package: Path) -> set[Path]:
    """Return every file of the package that `start` imports, directly or not."""

    def files_of(name: str) -> list[Path]:
        parts = name.split(".")[1:]
        found = [package.joinpath(*parts[:n], "__init__.py") for n in range(len(parts) + 1)]
        found.append(package.joinpath(*parts).with_suffix(".py") if parts else package)
        return [path for path in found if path.is_file()]

    seen: set[Path] = set()
    todo = [start]
    while todo:
        path = todo.pop()
        if path in seen:
            continue
        seen.add(path)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names: list[str] = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0, f"relative import in {path.name}"
                base = node.module or ""
                names = [base, *(f"{base}.{alias.name}" for alias in node.names)]
            for name in names:
                if name.split(".")[0] == "clvpipe":
                    todo += files_of(name)
    return seen


def test_s2_1c_every_imported_module_is_relevant_code() -> None:
    package = REPO / "src" / "clvpipe"
    relevant = set(gate.relevant_files())
    starts = (
        package / "stage2" / "gate.py",
        package / "stage1" / "splits.py",
        package / "stage1" / "loaders" / "cdnow.py",
    )
    for start in starts:
        imported = _imported_files(start, package)
        assert len(imported) > 5, "the search found too little to prove anything"
        missing = sorted(p.relative_to(REPO).as_posix() for p in imported - relevant)
        assert missing == [], start.name
    assert package / "core" / "schema" / "stage1.sql" in relevant
    assert package / "core" / "schema" / "stage2.sql" in relevant
    assert REPO / "config" / "datasets" / "cdnow.yaml" in relevant


@pytest.mark.parametrize(
    "relative",
    ["src/clvpipe/core/db.py", "src/clvpipe/stage1/features.py", "config/datasets/cdnow.yaml"],
)
def test_s2_1c_data_from_older_stage1_code_is_refused(world, relative) -> None:
    world.edit("README.md", "unrelated\n")
    world.commit()
    world.run()

    world.edit(relative, "# changed\n")
    world.commit()
    attempts, runs = world.count("gate_attempt"), world.count("run")
    with pytest.raises(GateRefused, match="Stage 1"):
        world.run()
    assert (world.count("gate_attempt"), world.count("run")) == (attempts, runs)

    world.stage1()
    result = world.run()
    assert world.require().run_id == result.run_id

    # A commit that this repository does not know is refused.
    world.execute(
        "UPDATE run SET git_commit = ? WHERE run_id = (SELECT run_id FROM split)", "f" * 40
    )
    with pytest.raises(GateRefused, match="Stage 1"):
        world.run()

    # So is data that Stage 1 built from uncommitted code.
    world.stage1()
    world.execute(
        "UPDATE run SET allow_dirty = 1, git_dirty = 1 WHERE run_id = (SELECT run_id FROM split)"
    )
    with pytest.raises(GateRefused, match="Stage 1"):
        world.run()


def test_s2_1c_data_from_a_failed_stage1_run_is_refused(world) -> None:
    # A Stage 1 run whose checks fail keeps its files for inspection; the split stays in place.
    world.execute(
        "UPDATE run SET status = 'failed', error_class = 'IntegrityFailure'"
        " WHERE run_id = (SELECT run_id FROM split)"
    )
    attempts, runs = world.count("gate_attempt"), world.count("run")
    with pytest.raises(GateRefused, match="did not succeed"):
        world.run()
    assert (world.count("gate_attempt"), world.count("run")) == (attempts, runs)

    world.stage1()
    result = world.run()
    assert world.require().run_id == result.run_id


@pytest.mark.parametrize("status", ["failed", "running"])
def test_s2_1c_newest_stage1_run_must_have_succeeded(world, status) -> None:
    # A newer Stage 1 run stopped before the split builder, so the split is the older run's.
    with (
        pytest.raises(RuntimeError),
        registry.run_context(
            world.cfg,
            stage=1,
            step="run",
            increment="S1.9b",
            resolved_config={"test": "s2.1c"},
            seed=0,
        ),
    ):
        raise RuntimeError("the load stopped")
    if status == "running":
        world.execute(
            "UPDATE run SET status = 'running', finished_at = NULL, error_class = NULL"
            " WHERE rowid = (SELECT max(rowid) FROM run)"
        )
    assert world.query("SELECT status FROM run ORDER BY rowid")[-1] == (status,)
    attempts, runs = world.count("gate_attempt"), world.count("run")
    with pytest.raises(GateRefused, match="did not succeed"):
        world.run()
    assert (world.count("gate_attempt"), world.count("run")) == (attempts, runs)

    world.stage1()
    result = world.run()
    assert world.require().run_id == result.run_id


# The command


def test_s2_1c_gate_command_refuses_another_dataset(world, capsys) -> None:
    arguments = ["stage2", "gate", "--config-dir", str(world.config_dir), "--dataset"]

    assert cli.main([*arguments, "online_retail_ii"], COMMANDS) == 3
    assert "cdnow" in capsys.readouterr().err
    assert not (world.main_path.parents[1] / "online_retail_ii").exists()

    assert cli.main([*arguments, "cdnow"], COMMANDS) == 0
    printed = capsys.readouterr().out
    assert printed.count("pass") >= 30
    for word in ("pareto_nbd", "bg_nbd", "map", "mle", "btydplus", "log_lik"):
        assert word in printed
