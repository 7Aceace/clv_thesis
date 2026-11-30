"""Stage 1 steps on the command line.

`stage1 intake` reads, maps and hashes a dataset in memory and prints its field report. The
other steps are placeholders that print `not yet implemented` and exit 2 until S1.9b
replaces them with the full Stage 1 run.
"""

from __future__ import annotations

import argparse

from clvpipe.core import config
from clvpipe.core.cli import CommandSpec
from clvpipe.core.logs import redact
from clvpipe.stage1 import loaders
from clvpipe.stage1.canonical import FieldReport

HASH_PREFIX = 12


def _not_yet_implemented(args: argparse.Namespace) -> int:
    print("not yet implemented")
    return 2


def report_text(dataset_id: str, report: FieldReport) -> str:
    """Return the field report as plain text; hashes appear as 12-character prefixes.

    File names, sheet names and status labels come from the export, so the text passes through
    the log redactor before it is returned.

    Basis: Table 3.4; Section 4.3; SD-15; SD-57; SD-63.
    """
    lines = [f"Field report for {dataset_id}", f"Files read: {len(report.files)}"]
    for entry in report.files:
        sheet = "" if entry["sheet"] is None else f" (sheet {entry['sheet']})"
        lines.append(
            f"  {entry['rel_path']}{sheet}: {entry['rows_read']} rows,"
            f" sha256 {entry['file_sha256'][:HASH_PREFIX]}"
        )
    lines.append(f"Fields present: {', '.join(report.present)}")
    lines.append(f"Features disabled: {', '.join(report.features_disabled) or 'none'}")
    lines.append("Warnings:" if report.warnings else "Warnings: none")
    lines.extend(f"  {warning}" for warning in report.warnings)
    lines.append(f"Money cells rounded: {report.money_cells_rounded}")
    lines.append(f"Case-fold collisions: {report.case_fold_collisions}")
    lines.append("Order status counts:")
    lines.extend(f"  {label}: {count}" for label, count in report.status_counts.items())
    lines.append("Parse failures: 0")
    return redact("\n".join(lines))


def _intake(args: argparse.Namespace) -> int:
    """Run the dataset's loader and print the field report; nothing is written.

    A refusal stops the step before the report, so a printed report always has zero parse
    failures.

    Basis: Section 7.5; SD-57.
    """
    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    batch = loaders.get_loader(cfg)(cfg, config_dir=args.config_dir)
    print(report_text(cfg.dataset_id, batch.report))
    return 0


COMMANDS: dict[tuple[str, str], CommandSpec] = {
    ("stage1", "run"): CommandSpec(help="full Stage 1 (S1.9b)", run=_not_yet_implemented),
    ("stage1", "intake"): CommandSpec(
        help="read, map and hash in memory; print the field report (S1.3)",
        run=_intake,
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
