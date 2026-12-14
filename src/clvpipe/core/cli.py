"""The command line: `python -m clvpipe <stage> <step> --dataset <id> [options]`.

The parser is built from a registry of `(stage, step) -> CommandSpec` that each stage fills in
its own `commands.py`, so `core` never imports a stage. A named refusal prints its message only
and exits with its code. Any other exception exits 5; on a local dataset, or when the dataset
cannot be identified, it prints the class, module and line but not the message, because a
library message can quote a cell value.
"""

from __future__ import annotations

import argparse
import sys
import traceback
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

from clvpipe.core import config, logs
from clvpipe.core.errors import ClvError

UNEXPECTED_EXIT = 5


@dataclass(frozen=True)
class CommandSpec:
    """One step a stage offers on the command line.

    Basis: Section 4.6; SD-35.
    """

    help: str
    run: Callable[[argparse.Namespace], int]
    needs_dataset: bool = True


def _seed(text: str) -> int:
    value = int(text)
    if value < 0:
        raise argparse.ArgumentTypeError("the seed must be 0 or more")
    return value


def _parser(registry: Mapping[tuple[str, str], CommandSpec]) -> argparse.ArgumentParser:
    by_stage: dict[str, dict[str, CommandSpec]] = {}
    for (stage, step), spec in registry.items():
        by_stage.setdefault(stage, {})[step] = spec
    lines = ["steps:"]
    width = max((len(f"{stage} {step}") for stage, step in registry), default=0)
    for stage, steps in by_stage.items():
        for step, spec in steps.items():
            lines.append(f"  {f'{stage} {step}':<{width}}  {spec.help}")
    parser = argparse.ArgumentParser(
        prog="python -m clvpipe",
        description="Customer lifetime value pipeline.",
        epilog="\n".join(lines),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    stages = parser.add_subparsers(dest="stage", required=True, metavar="<stage>")
    for stage, steps in by_stage.items():
        stage_parser = stages.add_parser(stage, help=f"{stage} steps")
        step_parsers = stage_parser.add_subparsers(dest="step", required=True, metavar="<step>")
        for step, spec in steps.items():
            step_parser = step_parsers.add_parser(step, help=spec.help, description=spec.help)
            if spec.needs_dataset:
                step_parser.add_argument("--dataset", required=True, metavar="<id>")
            step_parser.add_argument("--seed", type=_seed, default=None, metavar="N")
            step_parser.add_argument(
                "--allow-dirty",
                action="store_true",
                help="record a dirty tree in the run row; taken only by stage1 run and by"
                " stage2 fit, validate and deploy (S2.6)",
            )
            step_parser.add_argument("--config-dir", type=Path, default=None, metavar="PATH")
            step_parser.set_defaults(command=spec)
    return parser


def _may_show_message(args: argparse.Namespace) -> bool:
    """True only when the dataset is known and is not local; unknown fails closed.

    Basis: SD-14.
    """
    dataset = getattr(args, "dataset", None)
    if dataset is None:
        return False
    try:
        return config.load_dataset_config(dataset, args.config_dir).role != "local"
    except Exception:
        return False


def _where(exc: BaseException) -> str:
    tb = exc.__traceback__
    if tb is None:
        return "an unknown place"
    while tb.tb_next is not None:
        tb = tb.tb_next
    module = tb.tb_frame.f_globals.get("__name__", "an unknown module")
    return f"{module}, line {tb.tb_lineno}"


def main(argv: Sequence[str], registry: Mapping[tuple[str, str], CommandSpec]) -> int:
    """Parse `argv`, run the chosen step and return its exit code.

    Exit codes: 0 success, 2 usage or configuration, 3 refusal, 4 integrity failure,
    5 unexpected error.

    Basis: Section 4.5; Section 4.6; SD-14; SD-35.
    """
    logs.setup()
    parser = _parser(registry)
    try:
        args = parser.parse_args(list(argv))
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        return int(args.command.run(args))
    except ClvError as exc:
        print(exc.message, file=sys.stderr)
        return exc.exit_code
    except Exception as exc:
        if _may_show_message(args):
            traceback.print_exc(file=sys.stderr)
        else:
            print(f"Unexpected error: {type(exc).__name__} in {_where(exc)}.", file=sys.stderr)
        return UNEXPECTED_EXIT
