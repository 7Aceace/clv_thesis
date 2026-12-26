"""RD-4: the viewer reads the Stage 1 steps of the trace from one tuple."""

from __future__ import annotations

from clvpipe.trace import commands

ON_MAIN = ("export", "read", "canonical", "hash", "r1", "r2", "r3", "r4", "r5")


def test_rd4_stage1_steps_start_with_the_steps_from_the_export_to_r5():
    assert isinstance(commands.STAGE1_STEPS, tuple)
    assert commands.STAGE1_STEPS[: len(ON_MAIN)] == ON_MAIN


def test_rd4_every_stage1_step_is_a_command_in_the_order_of_steps():
    in_order = [step for step in commands.STEPS if step in commands.STAGE1_STEPS]
    assert list(commands.STAGE1_STEPS) == in_order
    assert all(("trace", step) in commands.COMMANDS for step in commands.STAGE1_STEPS)
