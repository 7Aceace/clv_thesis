"""T2.06: no other dataset is fitted unless a pass exists for the current model code."""

from __future__ import annotations

import pytest
from helpers.gate import GateWorld, exact_fits, make_world

from clvpipe.core.errors import GateFailed, GateRefused, MainFileMissing
from clvpipe.stage2 import gate


@pytest.fixture
def world(tmp_path, monkeypatch, data_dirs) -> GateWorld:
    return make_world(tmp_path, monkeypatch)


def test_t2_06_require_gate_refuses_without_gate_pass(world) -> None:
    with pytest.raises(GateRefused, match="no pass recorded"):
        world.require()

    fits = exact_fits(world.published)
    fits[0].params["r"] = 9.0
    world.use_fits(fits)
    with pytest.raises(GateFailed):
        world.run()
    with pytest.raises(GateRefused, match="newest gate run"):
        world.require()

    world.main_path.unlink()
    with pytest.raises(MainFileMissing):
        world.require()


@pytest.mark.parametrize("name", ["likelihoods.py", "fit.py"])
def test_t2_06_require_gate_refuses_when_code_hash_differs(world, name) -> None:
    world.run()
    before = gate.code_sha256()

    world.edit(f"src/clvpipe/stage2/{name}")

    assert gate.code_sha256() != before
    with pytest.raises(GateRefused, match="model code"):
        world.require()


def test_t2_06_require_gate_passes_with_current_hash(world) -> None:
    result = world.run()

    allowed = world.require()

    assert allowed.run_id == result.run_id
    assert allowed.fingerprint.code_sha256 == gate.code_sha256()
    assert allowed.git_commit == world.git("rev-parse", "HEAD")
    assert allowed.attempt_id == 1


def test_t2_06_research_orchestration_does_not_invalidate_gate(world) -> None:
    world.run()
    before = gate.code_sha256()
    world.edit("src/clvpipe/stage2/research.py")
    world.commit()

    assert gate.code_sha256() == before
    assert world.require().fingerprint.code_sha256 == before
