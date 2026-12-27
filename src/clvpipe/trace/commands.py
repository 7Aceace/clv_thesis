"""The commands of the trace: `python -m clvpipe trace <step> --dataset <id>`.

`STEPS` maps a step to the function that shows it. A Stage 1 step receives the canonical frame of
the recorded run, so a new one is an entry in `_STAGE1`. A Stage 2 step reads the main file itself
and never the raw export, so a new one is an entry in `_STAGE2`.
"""

from __future__ import annotations

import argparse
import shutil
from collections.abc import Callable
from pathlib import Path

from clvpipe.core import config, paths
from clvpipe.core.cli import CommandSpec
from clvpipe.core.config import DatasetConfig
from clvpipe.trace import cleaning, models, source, writers
from clvpipe.trace.model import Trace

MIN_WIDTH = 80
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
}
_STAGE2: dict[str, tuple[str, Callable[[DatasetConfig, Path | None], Trace]]] = {
    "gate": ("show the 30 checks of the CDNOW gate (RD-4)", models.gate),
    "fit": ("show every model fit, its starts and its parameters (RD-4)", models.fit),
    "validate": ("show the forecasts beside the actuals and the scores (RD-4)", models.validate),
    "freeze": ("show the candidates, the rule and the frozen choice (RD-4)", models.freeze),
}
STAGE1_STEPS = tuple(_STAGE1)  # in the order of the pipeline, for the viewer
STEPS: dict[str, tuple[str, Callable[..., Trace]]] = {**_STAGE1, **_STAGE2}


def run_step(
    cfg: DatasetConfig,
    step: str,
    *,
    config_dir: Path | None = None,
    loaded: source.Source | None = None,
) -> tuple[Trace, writers.Files]:
    """Show one step of a recorded run and write its two files.

    The files go to `reports/trace/<run ID>` in the dataset's folder, under the run that the
    trace shows. No run row is written, because a trace changes nothing that a run recorded.
    `loaded`, when given, is the source that `source.load` returned for this dataset, so a
    caller that shows several Stage 1 steps loads it once; the viewer does so after a run
    (UI-21 (3)). A source of another dataset is refused. A Stage 2 step reads its own run.

    Basis: 3.2.11; SD-126; UI-21 (3); docs/redefense/RD-1_PLAN.md.
    """
    show = STEPS[step][1]
    if step in STAGE1_STEPS:
        if loaded is None:
            loaded = source.load(cfg, config_dir)
        elif loaded.cfg.dataset_id != cfg.dataset_id:
            raise ValueError("the loaded source is of another dataset")
        trace = show(loaded)
    else:
        trace = show(cfg, config_dir)
    folder = paths.reports_dir(cfg) / "trace" / trace.source_run_id
    return trace, writers.write_files(trace, folder)


def _short(path: Path) -> str:
    """Return a path that can be pasted into the terminal and does not name the account."""
    try:
        return f"~/{path.relative_to(Path.home()).as_posix()}"
    except ValueError:
        return path.as_posix()


def _command(step: str) -> Callable[[argparse.Namespace], int]:
    def run(args: argparse.Namespace) -> int:
        cfg = config.load_dataset_config(args.dataset, args.config_dir)
        trace, files = run_step(cfg, step, config_dir=args.config_dir)
        width = max(MIN_WIDTH, shutil.get_terminal_size((120, 24)).columns)
        print(writers.terminal_text(trace, width))
        print(f"Excel: {_short(files.xlsx)}")
        print(f"JSON:  {_short(files.json)}")
        return 0

    return run


COMMANDS: dict[tuple[str, str], CommandSpec] = {
    ("trace", step): CommandSpec(help=text, run=_command(step)) for step, (text, _) in STEPS.items()
}
