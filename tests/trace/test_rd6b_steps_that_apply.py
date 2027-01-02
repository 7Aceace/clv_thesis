"""RD-6b follow-up, issue 94: which Stage 1 trace steps apply to a dataset, decided in one place.

`policy.step_applies` is the one test. `commands.applicable_stage1_steps` lists the steps from
it, and the refusals of `trace export`, `trace journey` and `trace r5` call it. The configs are
the repository's public ones, or the synthetic one under another role; no seller config is read.
A policy comes from `policy.decide` on a main file wherever a test needs a dataset's own.

Basis: Stage 1 SPEC Section 8; Table 3.1 (R5); SD-126; SD-127; issue 94.
"""

from __future__ import annotations

import sqlite3
from contextlib import closing
from types import SimpleNamespace

import pytest

from clvpipe.core import config, db
from clvpipe.trace import cleaning, commands, features, policy
from clvpipe.trace.model import TraceRefused
from clvpipe.trace.policy import Policy

ROLES = ("synthetic", "benchmark", "comparison", "benchmark_cut", "local")
KINDS = ("all", "until_cutoff", "counts_only")
LIMITED = {"export", "journey", "r5"}  # the steps that some datasets cannot show


def _as(role: str):
    """The synthetic config under another role, as a public or seller dataset would have it."""
    return config.load_dataset_config("synthetic").model_copy(update={"role": role})


def _decided(cfg) -> Policy:
    """The policy of `cfg` on an empty Stage 1 main file: no freeze row and no split."""
    with closing(sqlite3.connect(":memory:", isolation_level=None)) as conn:
        db.migrate(conn, (1,))
        return policy.decide(cfg, conn)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("kind", KINDS)
def test_rd6b_export_applies_to_synthetic_data_only(role, kind) -> None:
    assert policy.step_applies("export", _as(role), Policy(kind)) is (role == "synthetic")


@pytest.mark.parametrize("dataset", ["online_retail_ii", "pakistan", "orii_bench"])
def test_rd6b_no_public_dataset_lists_export(dataset) -> None:
    cfg = config.load_dataset_config(dataset)
    assert "export" not in commands.applicable_stage1_steps(cfg, _decided(cfg))


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("kind", KINDS)
def test_rd6b_journey_applies_to_no_dataset_that_gives_counts_only(role, kind) -> None:
    assert policy.step_applies("journey", _as(role), Policy(kind)) is (kind != "counts_only")


def test_rd6b_a_seller_lists_no_export_and_no_journey() -> None:
    seller = _as("local")
    steps = commands.applicable_stage1_steps(seller, _decided(seller))
    assert "export" not in steps and "journey" not in steps


def test_rd6b_a_public_dataset_with_no_reporting_split_lists_no_journey() -> None:
    cfg = config.load_dataset_config("online_retail_ii")
    found = _decided(cfg)
    assert found.kind == "counts_only"
    assert "journey" not in commands.applicable_stage1_steps(cfg, found)


def test_rd6b_r5_applies_only_to_a_dataset_with_rule_r5() -> None:
    assert policy.step_applies("r5", _as("synthetic"), Policy("all"))
    without = _as("synthetic").model_copy(update={"r5": False})
    assert not policy.step_applies("r5", without, Policy("all"))


def test_rd6b_orii_bench_lists_no_r5() -> None:
    cfg = config.load_dataset_config("orii_bench")
    assert cfg.r5 is False
    steps = commands.applicable_stage1_steps(cfg, _decided(cfg))
    assert "r5" not in steps
    assert steps == tuple(s for s in commands.STAGE1_STEPS if s not in LIMITED)


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("r5", [True, False])
def test_rd6b_every_other_step_applies_to_every_dataset(role, kind, r5) -> None:
    cfg = _as(role).model_copy(update={"r5": r5})
    for step in set(commands.STAGE1_STEPS) - LIMITED:
        assert policy.step_applies(step, cfg, Policy(kind)), step


def test_rd6b_the_steps_keep_the_order_of_stage1_steps() -> None:
    assert commands.STAGE1_STEPS == (
        "export", "read", "canonical", "hash", "r1", "r2", "r3", "r4", "r5", "occasions",
        "splits", "sealed", "peak", "rfmt", "journey",
    )  # fmt: skip
    synthetic = _as("synthetic")
    assert commands.applicable_stage1_steps(synthetic, Policy("all")) == commands.STAGE1_STEPS
    public = _as("benchmark")
    assert (
        commands.applicable_stage1_steps(public, Policy("until_cutoff", "", "2023-12-31"))
        == (commands.STAGE1_STEPS[1:])
    )


@pytest.mark.parametrize(
    ("step", "show", "words"),
    [
        ("export", cleaning.export, "synthetic data"),
        ("journey", features.journey, "gives counts only"),
        ("r5", cleaning.r5, "has no rule R5"),
    ],
)
def test_rd6b_the_refusals_use_the_same_test(monkeypatch, step, show, words) -> None:
    asked: list[tuple[str, str, Policy]] = []

    def refuse(name, cfg, given):
        asked.append((name, cfg.dataset_id, given))
        return False

    monkeypatch.setattr(policy, "step_applies", refuse)
    shown = Policy("all")  # a dataset that the test alone refuses: synthetic, all rows shown
    source = SimpleNamespace(cfg=_as("synthetic"), policy=shown)
    with pytest.raises(TraceRefused, match=words):
        show(source)
    assert asked == [(step, "synthetic", shown)]
