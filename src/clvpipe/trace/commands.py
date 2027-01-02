"""The commands of the trace: `python -m clvpipe trace <step> --dataset <id>`.

`STEPS` maps a step to the function that shows it. A Stage 1 step receives the canonical frame of
the recorded run, so a new one is an entry in `_STAGE1`. A Stage 2 step reads the main file itself
and never the raw export, so a new one is an entry in `_STAGE2`.
`CHARTS` maps a step to the function that draws its chart.
`calls-stage1` runs Stage 1 again and is no step, so it stands in `COMMANDS` only.
"""

from __future__ import annotations

import argparse
import logging
import shutil
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from clvpipe.core import config, paths
from clvpipe.core.cli import CommandSpec
from clvpipe.core.config import DatasetConfig
from clvpipe.trace import calls, cleaning, features, models, results, source, writers
from clvpipe.trace.model import Trace
from clvpipe.trace.policy import Policy, step_applies

MIN_WIDTH = 80
# The loggers whose INFO lines would stand above a trace: the Stage 1 code that a trace
# replays, the loader of the trace, and the two libraries that log when a model is imported.
QUIET_LOGGERS = ("clvpipe.stage1", "clvpipe.trace", "pytensor", "arviz")
_STAGE1: dict[str, tuple[str, Callable[[source.Source], Trace]]] = {
    "export": ("show what the synthetic export plants and what is read (RD-2)", cleaning.export),
    "read": ("show the rows of the export as its files hold them (RD-2)", cleaning.read),
    "canonical": ("show each cell beside the field made from it (RD-2)", cleaning.canonical),
    "hash": ("show each username beside its customer key (RD-2)", cleaning.hashed),
    "r1": ("show the rows before and after cleaning rule R1 (RD-1)", cleaning.r1),
    "r2": ("show the rows before and after cleaning rule R2 (RD-2)", cleaning.r2),
    "r3": ("show the rows before and after cleaning rule R3 (RD-2)", cleaning.r3),
    "r4": ("show the rows before and after cleaning rule R4 (RD-2)", cleaning.r4),
    "r5": ("show the rows before and after cleaning rule R5 (RD-2)", cleaning.r5),
    "occasions": ("show the lines grouped into orders and occasions (RD-3)", features.grouped),
    "splits": ("show the windows, and the rows kept and sealed (RD-3)", features.split),
    "sealed": ("show the check of the sealed file (RD-3)", features.sealed),
    "peak": ("show the orders per month and the peak window (RD-3)", features.peak),
    "rfmt": ("show five customers beside their occasions (RD-3)", features.rfmt),
    "journey": ("follow six rows from the export to the features (RD-3)", features.journey),
}
_STAGE2: dict[str, tuple[str, Callable[[DatasetConfig, Path | None], Trace]]] = {
    "gate": ("show the 30 checks of the CDNOW gate (RD-4)", models.gate),
    "fit": ("show every model fit, its starts and its parameters (RD-4)", models.fit),
    "validate": ("show the forecasts beside the actuals and the scores (RD-4)", models.validate),
    "freeze": ("show the candidates, the rule and the frozen choice (RD-4)", models.freeze),
    "report": ("show the scores on the sealed holdout (RD-5)", results.report),
    "seasonality": ("show the actual and expected peak months (RD-5)", results.seasonality),
    "deploy": ("show the unvalidated deployment forecast (RD-5)", results.deploy),
}
STAGE1_STEPS = tuple(_STAGE1)  # in the order of the pipeline, for the viewer
STAGE2_STEPS = tuple(_STAGE2)  # in the order of the pipeline, for the viewer
STEPS: dict[str, tuple[str, Callable[..., Trace]]] = {**_STAGE1, **_STAGE2}
CHARTS: dict[str, Callable[[Trace], bytes | None]] = {"peak": features.peak_chart}


def applicable_stage1_steps(cfg: DatasetConfig, policy: Policy) -> tuple[str, ...]:
    """The steps of `STAGE1_STEPS` that the trace can show for this dataset, in their order.

    `policy` is what `decide` of `trace/policy.py` gives for the dataset's main file. A step
    that the trace refuses for the dataset whatever its run, such as `export` on data that is
    not synthetic, is left out. The test is `step_applies`, which those refusals use too. The
    path row of the viewer takes its steps from here.

    Basis: SD-126; SD-127; issue 94.
    """
    return tuple(step for step in STAGE1_STEPS if step_applies(step, cfg, policy))


def applicable_stage2_steps(cfg: DatasetConfig, policy: Policy) -> tuple[str, ...]:
    """The steps of `STAGE2_STEPS` that `step_applies` allows for this dataset, in their order.

    `step_applies` allows every Stage 2 step today. The tier refusal stays in
    `models.require_tier` (SD-82), which reads the tier from the main file, so a dataset of a
    tier that Stage 2 does not fit, such as `cdnow` or `orii_bench`, still lists the model steps
    and the trace refuses each with its own message. The viewer's path row takes its Stage 2
    steps from here.

    Basis: SD-82; SD-126; SD-127; issue 94; UI-19.
    """
    return tuple(step for step in STAGE2_STEPS if step_applies(step, cfg, policy))


def run_step(
    cfg: DatasetConfig,
    step: str,
    *,
    config_dir: Path | None = None,
    loaded: source.Source | None = None,
    seed: int | None = None,
) -> tuple[Trace, writers.Files]:
    """Show one step of a recorded run and write its files.

    The files go to `reports/trace/<run ID>` in the dataset's folder, under the run that the
    trace shows. No run row is written, because a trace changes nothing that a run recorded.
    `loaded`, when given, is the source that `source.load` returned for this dataset, so a
    caller that shows several Stage 1 steps loads it once; the viewer does so after a run
    (UI-21 (3)). A source of another dataset is refused. A Stage 2 step reads its own run.
    `seed` changes the rows that `journey` picks.

    Basis: 3.2.11; SD-126; UI-21 (3); docs/redefense/RD-1_PLAN.md.
    """
    show = STEPS[step][1]
    if step in STAGE1_STEPS:
        if loaded is None:
            loaded = source.load(cfg, config_dir)
        elif loaded.cfg.dataset_id != cfg.dataset_id:
            raise ValueError("the loaded source is of another dataset")
        trace = show(replace(loaded, seed=seed))
    else:
        trace = show(cfg, config_dir)
    chart = CHARTS[step](trace) if step in CHARTS else None
    folder = paths.reports_dir(cfg) / "trace" / trace.source_run_id
    return trace, writers.write_files(trace, folder, chart=chart)


def _short(path: Path) -> str:
    """Return a path that can be pasted into the terminal and does not name the account."""
    try:
        return f"~/{path.relative_to(Path.home()).as_posix()}"
    except ValueError:
        return path.as_posix()


def _print_files(files: writers.Files) -> None:
    print(f"Excel: {_short(files.xlsx)}")
    print(f"JSON:  {_short(files.json)}")
    if files.png is not None:
        print(f"Chart: {_short(files.png)}")


def _width() -> int:
    return max(MIN_WIDTH, shutil.get_terminal_size((120, 24)).columns)


@contextmanager
def _quiet() -> Iterator[None]:
    """Hold back the INFO lines of `QUIET_LOGGERS`; warnings and errors still show.

    A trace command prints a trace for a reader, and these lines stood above it. The levels
    are put back afterwards, so nothing else in the process loses a line.

    Basis: SD-126.
    """
    loggers = [logging.getLogger(name) for name in QUIET_LOGGERS]
    before = [logger.level for logger in loggers]
    for logger in loggers:
        logger.setLevel(logging.WARNING)
    try:
        yield
    finally:
        for logger, level in zip(loggers, before, strict=True):
            logger.setLevel(level)


def _command(step: str) -> Callable[[argparse.Namespace], int]:
    def run(args: argparse.Namespace) -> int:
        cfg = config.load_dataset_config(args.dataset, args.config_dir)
        with _quiet():
            trace, files = run_step(cfg, step, config_dir=args.config_dir, seed=args.seed)
        print(writers.terminal_text(trace, _width()))
        _print_files(files)
        return 0

    return run


def _calls_stage1(args: argparse.Namespace) -> int:
    """Record the calls of Stage 1; the replay takes the seed of the run and never `--seed`.

    Basis: 3.2.11; SD-126.
    """
    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    with _quiet():
        trace, files = calls.run_calls(cfg, config_dir=args.config_dir)
    print(calls.terminal_text(trace, _width()))
    _print_files(files)
    return 0


COMMANDS: dict[tuple[str, str], CommandSpec] = {
    ("trace", step): CommandSpec(help=text, run=_command(step)) for step, (text, _) in STEPS.items()
}
COMMANDS["trace", "calls-stage1"] = CommandSpec(
    help="list the function calls of a replayed Stage 1 run, synthetic only (RD-9)",
    run=_calls_stage1,
)
