"""Stage 1 steps on the command line.

`stage1 intake` reads, maps and hashes a dataset in memory and prints its field report.
`stage1 run` runs Stage 1 end to end. `stage1 check` runs the post-run checks read-only on the
files a run left, `stage1 report` prints the newest succeeded run's Markdown report, and
`stage1 crosscheck` checks every public main file for one dataset per file.
"""

from __future__ import annotations

import argparse
from contextlib import closing

from clvpipe.core import config, db, hashing, paths
from clvpipe.core.cli import CommandSpec
from clvpipe.core.errors import IntegrityFailure
from clvpipe.core.logs import redact
from clvpipe.stage1 import integrity, loaders, pipeline
from clvpipe.stage1.canonical import FieldReport, status_label
from clvpipe.stage1.integrity import CheckResult

HASH_PREFIX = 12
NOT_SUCCEEDED = {"failed": "failed", "running": "did not finish"}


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
    lines.extend(
        f"  {status_label(label)}: {count}" for label, count in report.status_counts.items()
    )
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


def _show(results: list[CheckResult]) -> None:
    """Print one line per check; raise on the first failure, after every line is shown.

    Basis: Table 3.13; Section 4.5 (exit 4 on an integrity failure).
    """
    for result in results:
        mark = "ok    " if result.passed else "FAILED"
        print(redact(f"{mark}  {result.check}: {result.detail}"))
    failed = [r for r in results if not r.passed]
    if failed:
        raise IntegrityFailure(failed[0].check, failed[0].detail)


def _run(args: argparse.Namespace) -> int:
    """Run Stage 1 for one dataset; the seed is the config's unless `--seed` gives one.

    Basis: Section 4.6; pack S1.9b Section 9.5; SD-109.
    """
    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    seed = cfg.seed if args.seed is None else args.seed
    outcome = pipeline.run(cfg, seed=seed, allow_dirty=args.allow_dirty, config_dir=args.config_dir)
    print(f"Stage 1 run {outcome.run_id} of {cfg.dataset_id} succeeded.")
    print(f"Report: reports/{outcome.report_md.name}")
    return 0


def _check(args: argparse.Namespace) -> int:
    """Run the post-run checks read-only on the main file of the newest build.

    Without the split builder's summary, the ledger's last count is compared with the main
    file only when the dataset has no sealed file.

    Basis: pack S1.9b Section 9.5; Table 3.13; SD-113.
    """
    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    with closing(db.open_main(cfg, readonly=True)) as conn:
        results = integrity.check_main(cfg, conn, integrity.build_run_id(conn), None, None)
    _show(results)
    return 0


def _report(args: argparse.Namespace) -> int:
    """Print `reports/stage1_run.md` when it is the report of the newest succeeded run.

    The newest Stage 1 run must have succeeded, and the file on disk must be the one that run
    recorded; otherwise the step refuses, so a failed run's numbers never show as a result.
    Nothing is written (SD-88).

    Basis: 3.3.5 (accurate reporting); pack S1.9b Section 9.5; SD-88; SD-113.
    """
    cfg = config.load_dataset_config(args.dataset, args.config_dir)
    with closing(db.open_main(cfg, readonly=True)) as conn:
        newest = conn.execute(
            "SELECT run_id, status FROM run WHERE stage = 1 AND step = 'run'"
            " ORDER BY rowid DESC LIMIT 1"
        ).fetchone()
        if newest is None:
            raise IntegrityFailure("report_run", "no Stage 1 run is recorded; run stage1 run")
        run_id, status = newest
        if status != "succeeded":
            raise IntegrityFailure(
                "report_run",
                f"the newest Stage 1 run {NOT_SUCCEEDED.get(status, status)}; its report is"
                " not shown. Run stage1 run again",
            )
        recorded = conn.execute(
            "SELECT rel_path, sha256 FROM artifact WHERE run_id = ? AND kind = 'report_md'",
            (run_id,),
        ).fetchone()
    path = None if recorded is None else paths.dataset_dir(cfg) / recorded[0]
    if path is None or not path.is_file() or hashing.sha256_file(path) != recorded[1]:
        raise IntegrityFailure(
            "report_run", "reports/stage1_run.md is not the report the newest run wrote"
        )
    print(path.read_text(encoding="utf-8"), end="")
    return 0


def _crosscheck(args: argparse.Namespace) -> int:
    """Check every public main file read-only for one dataset per file.

    Basis: Table 3.13 (datasets never mix); T1.28; SD-94; SD-113.
    """
    results = integrity.cross_dataset_report(paths.data_dir(), args.config_dir)
    if not results:
        print("No public main file found.")
        return 0
    _show(results)
    return 0


COMMANDS: dict[tuple[str, str], CommandSpec] = {
    ("stage1", "run"): CommandSpec(help="full Stage 1 (S1.9b)", run=_run),
    ("stage1", "intake"): CommandSpec(
        help="read, map and hash in memory; print the field report (S1.3)",
        run=_intake,
    ),
    ("stage1", "report"): CommandSpec(help="print reports/stage1_run.md (S1.9b)", run=_report),
    ("stage1", "check"): CommandSpec(
        help="run the post-run integrity checks read-only (S1.9b)", run=_check
    ),
    ("stage1", "crosscheck"): CommandSpec(
        help="open every public main file read-only; one dataset_id per file (T1.28)",
        run=_crosscheck,
        needs_dataset=False,
    ),
}
