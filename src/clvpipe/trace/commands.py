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
    "r1": ("show the rows before and after cleaning rule R1 (RD-1)", cleaning.r1),
}


def run_step(
    cfg: DatasetConfig, step: str, *, config_dir: Path | None = None
) -> tuple[Trace, writers.Files]:
    """Show one step of the newest Stage 1 run and write its two files.

    The files go to `reports/trace/<Stage 1 run ID>` in the dataset's folder. No run row is
    written, because a trace changes nothing that a run recorded.

    Basis: 3.2.11; SD-126; docs/redefense/RD-1_PLAN.md.
    """
    loaded = source.load(cfg, config_dir)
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
