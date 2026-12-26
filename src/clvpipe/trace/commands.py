"""The commands of the trace: `python -m clvpipe trace <step> --dataset <id>`.

`STEPS` maps a step to the function that shows it. A new step is one entry there.
"""

from __future__ import annotations

import argparse
import shutil
from collections.abc import Callable
from pathlib import Path

from clvpipe.core import config, paths
from clvpipe.core.cli import CommandSpec
from clvpipe.core.config import DatasetConfig
from clvpipe.trace import cleaning, source, writers
from clvpipe.trace.model import Trace

MIN_WIDTH = 80
STEPS: dict[str, tuple[str, Callable[[source.Source], Trace]]] = {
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


def run_step(
    cfg: DatasetConfig,
    step: str,
    *,
    config_dir: Path | None = None,
    loaded: source.Source | None = None,
) -> tuple[Trace, writers.Files]:
    """Show one step of the newest Stage 1 run and write its two files.

    The files go to `reports/trace/<Stage 1 run ID>` in the dataset's folder. No run row is
    written, because a trace changes nothing that a run recorded. `loaded`, when given, is the
    source that `source.load` returned for this dataset, so a caller that shows several steps
    loads it once; the viewer does so after a run (UI-21 (3)). A source of another dataset is
    refused.

    Basis: 3.2.11; SD-126; UI-21 (3); docs/redefense/RD-1_PLAN.md.
    """
    if loaded is None:
        loaded = source.load(cfg, config_dir)
    elif loaded.cfg.dataset_id != cfg.dataset_id:
        raise ValueError("the loaded source is of another dataset")
    trace = STEPS[step][1](loaded)
    folder = paths.reports_dir(cfg) / "trace" / loaded.run_id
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
