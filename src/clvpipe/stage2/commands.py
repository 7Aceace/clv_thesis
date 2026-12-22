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


def _freeze(args: argparse.Namespace) -> int:
    """Choose the model by the rule of Section 3.2.6 and write the freeze row once (S2.3b).

    The freeze row needs committed code, so `--allow-dirty` does not change its rules; the
    rule draws no random number, so `--seed` changes nothing. The research fits must name
    the current gate pass, which `--config-dir` locates as for `stage2 fit`.

    Basis: Stage 2 SPEC 4.2, 4.5; T7; H-23; decision 22 of S2.1c; decision 1 of S2.3b.
    """
    from clvpipe.stage2 import selection

    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    record = selection.select_and_freeze(cfg, config_dir=args.config_dir)
    if record.selected is not None:
        converged = sum(candidate.converged for candidate in record.candidates)
        print(
            f"Freeze run {record.run_id}: {record.selected.model} (fit {record.selected.fit_id})"
            f" has the lowest MAE at the selection origin among {converged} converged models."
        )
    else:
        print(
            f"Freeze run {record.run_id}: {len(record.candidates)} candidates and the rule are"
            " frozen. The rule picks the model at the reporting origin once the sealed holdout"
            " opens (H-23); the model is selected and scored on the same data."
        )
    for candidate in record.candidates:
        if not candidate.converged:
            print(f"Excluded: {candidate.model} did not converge (D2.12).")
    return 0


def _report(args: argparse.Namespace) -> int:
    """Score the sealed reporting holdout after the freeze and write the Stage 2 report.

    Basis: Stage 2 SPEC 4.6; D2.11; H-23; T2.19 to T2.21.
    """
    from clvpipe.stage2 import reporting

    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    result = reporting.run_reporting_validation(
        cfg, seed=args.seed or 0, config_dir=args.config_dir
    )
    print(f"Reporting run {result.run_id} completed.")
    return 0


def _seasonality(args: argparse.Namespace) -> int:
    """Measure the seasonality gap of the adversarial split after the freeze (S2.5).

    Prints the aggregate rows only: each month of P and the whole reporting holdout. The run
    needs a clean tree at the commit recorded in the freeze row, so `--allow-dirty` does not
    change its rules, as for the S2.4b reporting run.

    Basis: Stage 2 SPEC 4.7; T8; decisions 4 and 8 of S2.5; S2.4b reporting commit decision.
    """
    from clvpipe.stage2 import seasonality

    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    result = seasonality.run_seasonality_gap(cfg, seed=args.seed or 0, config_dir=args.config_dir)
    fit = "the reporting fit, reused" if result.reused_reporting_fit else "a refit"
    print(f"Seasonality run {result.run_id}: adversarial expectations from {fit}.")
    print(f"{'split':<12} {'month':<8} {'actual':>8} {'expected':>12} {'ratio':>8} {'gap':>8}")
    for row in result.rows:
        gap = "" if row.gap is None else f"{row.gap:.3f}"
        print(
            f"{row.split_id:<12} {row.month:<8} {row.actual:>8d} {row.expected:>12.2f}"
            f" {row.ratio:>8.3f} {gap:>8}"
        )
    return 0


def _deploy(args: argparse.Namespace) -> int:
    """Run deployment with the D2.8 rate.

    Basis: Stage 2 SPEC 4.8; D2.8; T2.24 to T2.26.
    """
    from clvpipe.stage2 import deploy

    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    print("Using the D2.8 annual discount rate. Existing reporting CLV can prevent a rate change.")
    result = deploy.deploy(
        cfg,
        annual_rate=deploy.D28_ANNUAL_RATE,
        seed=args.seed or 0,
        config_dir=args.config_dir,
        allow_dirty=args.allow_dirty,
    )
    print(f"Deployment run {result.run_id} completed (unvalidated deployment forecast).")
    return 0


def _deploy_report(args: argparse.Namespace) -> int:
    """Write the aggregate report of the newest deploy run; it fits nothing.

    Prints the run ID and the report file name only, never a figure. The run needs a clean
    tree, so `--allow-dirty` does not change its rules, as for `stage2 report` (SD-122).

    Basis: Stage 2 SPEC 4.8; SD-122; rule 7 of the deploy-report decision of S2.6.
    """
    from clvpipe.stage2 import deploy_report

    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    result = deploy_report.write_deploy_report(cfg, seed=args.seed or 0)
    print(
        f"Deploy report run {result.run_id} for deploy run {result.deploy_run_id}:"
        f" {result.report_markdown.name} (unvalidated deployment forecast)."
    )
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
    ("stage2", "freeze"): CommandSpec(
        help="choose the model by the frozen rule and write the freeze row once (S2.3b)",
        run=_freeze,
    ),
    ("stage2", "report"): CommandSpec(
        help="score reporting-origin forecasts after the freeze and write the Stage 2 report",
        run=_report,
    ),
    ("stage2", "seasonality"): CommandSpec(
        help="measure the seasonality gap of the adversarial split after the freeze (S2.5)",
        run=_seasonality,
    ),
    ("stage2", "deploy"): CommandSpec(
        help="refit for deployment with the D2.8 rate (S2.6)", run=_deploy
    ),
    ("stage2", "deploy-report"): CommandSpec(
        help="write the aggregate report of the newest deploy run (S2.6)", run=_deploy_report
    ),
}
