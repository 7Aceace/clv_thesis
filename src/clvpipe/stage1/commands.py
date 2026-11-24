"""Stage 1 steps on the command line.

In S1.1 every step is a placeholder that prints `not yet implemented` and exits 2; S1.3 and
S1.9b replace them with the intake and the full Stage 1 run.
"""

from __future__ import annotations

import argparse

from clvpipe.core.cli import CommandSpec


def _not_yet_implemented(args: argparse.Namespace) -> int:
    print("not yet implemented")
    return 2


COMMANDS: dict[tuple[str, str], CommandSpec] = {
    ("stage1", "run"): CommandSpec(help="full Stage 1 (S1.9b)", run=_not_yet_implemented),
    ("stage1", "intake"): CommandSpec(
        help="read, map and hash in memory; print the field report (S1.3)",
        run=_not_yet_implemented,
    ),
    ("stage1", "report"): CommandSpec(
        help="print reports/stage1_run.md (S1.9b)", run=_not_yet_implemented
    ),
    ("stage1", "check"): CommandSpec(
        help="run the post-run integrity checks read-only (S1.9b)", run=_not_yet_implemented
    ),
    ("stage1", "crosscheck"): CommandSpec(
        help="open every public main file read-only; one dataset_id per file (T1.28)",
        run=_not_yet_implemented,
        needs_dataset=False,
    ),
}
