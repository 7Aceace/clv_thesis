"""T2.05: the CDNOW gate compares 30 numbers with the published ones and saves one pass."""

from __future__ import annotations

import shutil
from dataclasses import replace
from pathlib import Path

import pytest
from helpers.frames import build
from helpers.gate import PARAMS, GateWorld, exact_fits, make_world

from clvpipe.core import paths
from clvpipe.core.config import load_dataset_config
from clvpipe.core.errors import ConfigError, GateFailed, GateRefused
from clvpipe.stage1 import splits
from clvpipe.stage1.loaders import cdnow
from clvpipe.stage2 import gate

METHODS = ("map", "mle", "btydplus")
EVERY_PARAMETER = [
    (model, method, name) for model, names in PARAMS.items() for method in METHODS for name in names
]


@pytest.fixture
def world(tmp_path, monkeypatch, data_dirs) -> GateWorld:
    return make_world(tmp_path, monkeypatch)


@pytest.fixture
def cdnow_file() -> Path:
    """Return the downloaded CDNOW sample, found before the data folder is replaced."""
    try:
        sources = paths.raw_paths(load_dataset_config("cdnow"))
    except ConfigError as exc:
        pytest.skip(f"CDNOW public data folder is unavailable: {exc}")
    if len(sources) != 1 or not sources[0].is_file():
        pytest.skip("CDNOW public data is unavailable")
    return sources[0]


@pytest.mark.public_data
@pytest.mark.slow
def test_t2_05_cdnow_gate_passes_and_writes_gate_pass(
    cdnow_file, tmp_path, monkeypatch, request
) -> None:
    dirs = request.getfixturevalue("data_dirs")
    world = make_world(tmp_path, monkeypatch, made_up=False)
    target = dirs.data / world.cfg.files[0].path
    target.parent.mkdir(parents=True)
    shutil.copy(cdnow_file, target)
    batch = cdnow.load(world.cfg)
    build(world.cfg, batch.months, splits.StageOneFrames(None, None, batch.occasions), [])

    result = world.run()

    assert result.passed
    assert len(result.rows) == 30
    assert all(row.passed for row in result.rows)
    assert world.query("SELECT count(*), sum(passed) FROM gate_check") == [(30, 30)]
    assert world.query("SELECT DISTINCT n_customers FROM model_fit") == [(2357,)]
    assert world.count("gate_pass") == 1
    assert world.require().run_id == result.run_id
    assert sum("pass" in line for line in world.lines) >= 30


@pytest.mark.parametrize(("model", "method", "name"), EVERY_PARAMETER)
def test_t2_05_parameter_off_by_more_than_1pct_fails(world, model, method, name) -> None:
    value = world.published[model][name]
    fits = exact_fits(world.published, METHODS)
    for factor, passes in ((1.0101, False), (0.9899, False), (1.0099, True), (0.9901, True)):
        changed = [
            replace(fit, params={**fit.params, name: value * factor})
            if (fit.model, fit.method) == (model, method)
            else fit
            for fit in fits
        ]
        failed = [
            (row.model, row.method, row.param)
            for row in gate.compare(changed, world.published)
            if not row.passed
        ]
        assert failed == ([] if passes else [(model, method, name)])

    if method == "btydplus":
        world.write_btydplus({("estimate", model, name): repr(value * 1.0101)})
        world.commit()
    else:
        world.use_fits(
            [
                replace(fit, params={**fit.params, name: value * 1.0101})
                if (fit.model, fit.method) == (model, method)
                else fit
                for fit in exact_fits(world.published)
            ]
        )
    with pytest.raises(GateFailed):
        world.run()
    assert world.query("SELECT count(*), sum(passed) FROM gate_check") == [(30, 29)]
    assert world.count("gate_pass") == 0
    assert world.query("SELECT status FROM run WHERE step = 'gate'") == [("failed",)]


@pytest.mark.parametrize("method", METHODS)
@pytest.mark.parametrize("model", list(PARAMS))
def test_t2_05_ll_off_by_more_than_0_5_fails(world, model, method) -> None:
    value = world.published[model]["log_lik"]
    fits = exact_fits(world.published, METHODS)
    for shift, passes in ((0.51, False), (-0.51, False), (0.49, True), (-0.49, True)):
        changed = [
            replace(fit, loglik=value + shift)
            if (fit.model, fit.method) == (model, method)
            else fit
            for fit in fits
        ]
        failed = [
            (row.model, row.method, row.param)
            for row in gate.compare(changed, world.published)
            if not row.passed
        ]
        assert failed == ([] if passes else [(model, method, "log_lik")])

    if method == "btydplus":
        world.write_btydplus({("estimate", model, "log_lik"): repr(value + 0.51)})
        world.commit()
    else:
        world.use_fits(
            [
                replace(fit, loglik=value + 0.51)
                if (fit.model, fit.method) == (model, method)
                else fit
                for fit in exact_fits(world.published)
            ]
        )
    with pytest.raises(GateFailed):
        world.run()
    assert world.count("gate_pass") == 0


def test_t2_05_every_row_written_once_per_parameter(world) -> None:
    result = world.run()

    stored = world.query(
        "SELECT f.model, f.method, c.param, c.published, c.estimate, c.difference, c.tolerance,"
        " c.tolerance_kind, c.passed, c.run_id FROM gate_check c JOIN model_fit f USING (fit_id)"
        " ORDER BY 1, 2, 3"
    )
    expected = sorted(
        (model, method, name)
        for model, names in PARAMS.items()
        for method in METHODS
        for name in (*names, "log_lik")
    )
    assert [row[:3] for row in stored] == expected
    assert len(stored) == 30
    for model, _, name, published, estimate, difference, tolerance, kind, passed, run_id in stored:
        assert published == estimate == world.published[model][name]
        assert difference == 0.0
        assert (tolerance, kind) == ((0.5, "absolute") if name == "log_lik" else (0.01, "relative"))
        assert (passed, run_id) == (1, result.run_id)

    assert len({(row.model, row.method, row.param) for row in result.rows}) == 30
    assert world.query("SELECT count(*) FROM model_fit WHERE label = 'gate'") == [(6,)]
    assert world.query("SELECT count(*) FROM model_param") == [(24,)]
    assert world.query(
        "SELECT method, converged FROM model_fit GROUP BY method, converged ORDER BY method"
    ) == [("btydplus", None), ("map", 1), ("mle", 1)]


def test_t2_05_gate_refuses_without_btydplus_result(world) -> None:
    world.csv_path.unlink()
    world.commit()
    runs = world.count("run")

    with pytest.raises(GateRefused, match="R result"):
        world.run()

    assert world.count("run") == runs
    assert world.count("gate_attempt") == 0
