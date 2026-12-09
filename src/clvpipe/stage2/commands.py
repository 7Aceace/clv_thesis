"""Stage 2 steps on the command line.

Stage 2 commands load their model libraries only when run, so Stage 1 and help stay fast.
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


def _fit(args: argparse.Namespace) -> int:
    """Run the S2.2 research fits after checking the CDNOW gate.

    Basis: Stage 2 SPEC 4.3; D2.3; D2.4; D2.12.
    """
    from clvpipe.stage2 import research

    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    result = research.run_research_fits(
        cfg,
        seed=args.seed or 0,
        config_dir=args.config_dir,
        allow_dirty=args.allow_dirty,
    )
    print(f"Research run {result.run_id}: recorded {len(result.fit_ids)} fits.")
    if result.fallbacks:
        for fallback in result.fallbacks:
            print(f"Fallback: {fallback}")
    else:
        print("Optimizer status recorded for every fit; no fallback was needed.")
    return 0


def _validate(args: argparse.Namespace) -> int:
    """Score selection-origin forecasts and baselines.

    Basis: Stage 2 SPEC 4.4; D2.10.
    """
    from clvpipe.stage2 import validation

    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    run_id = validation.run_selection_validation(
        cfg, seed=args.seed or 0, config_dir=args.config_dir, allow_dirty=args.allow_dirty
    )
    print(f"Selection validation run {run_id} completed.")
    return 0


COMMANDS: dict[tuple[str, str], CommandSpec] = {
    ("stage2", "gate"): CommandSpec(
        help="compare the CDNOW fits with the published values (S2.1c)", run=_gate
    ),
    ("stage2", "fit"): CommandSpec(
        help="fit Stage 2 models on every calibration window (S2.2)", run=_fit
    ),
    ("stage2", "validate"): CommandSpec(
        help="score selection-origin forecasts and baselines (S2.3a)", run=_validate
    ),
}
