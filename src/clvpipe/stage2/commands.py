"""Stage 2 steps on the command line.

`stage2 gate` runs the CDNOW gate and prints its comparison. The model libraries load only when
the step runs, so the Stage 1 steps and the help text stay fast.
"""

from __future__ import annotations

import argparse

from clvpipe.core import config
from clvpipe.core.cli import CommandSpec


def _gate(args: argparse.Namespace) -> int:
    """Run the CDNOW gate; `--allow-dirty` does not change its rules.

    Basis: Stage 2 SPEC 4.2; decision 11 of S2.1c.
    """
    from clvpipe.stage2 import gate

    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    gate.run_gate(cfg, seed=args.seed or 0, config_dir=args.config_dir)
    return 0


COMMANDS: dict[tuple[str, str], CommandSpec] = {
    ("stage2", "gate"): CommandSpec(
        help="compare the CDNOW fits with the published values (S2.1c)", run=_gate
    ),
}
