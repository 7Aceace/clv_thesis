"""The Stage 1 runner: one call takes a dataset from its export to a checked main file.

The order is that of SD-71: load, coverage from the loaded dates, R1 to R4, the order header,
R4 on orders, the months, R5, the occasions, then the split builder, which writes both files.
The runner then records the source and sealed files, writes the report and runs the Table 3.13
checks; a failed check fails the run. The gate dataset arrives as occasions, so it has no
cleaning rules (SD-102). A benchmark cut stops at R4 (D1.16, SD-107).
"""

from __future__ import annotations

import logging
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import pandas as pd

from clvpipe.core import config, db, paths, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import IntegrityFailure
from clvpipe.core.registry import RunHandle
from clvpipe.stage1 import clean, integrity, loaders, months, occasions, report, splits
from clvpipe.stage1.canonical import FieldReport
from clvpipe.stage1.loaders.cdnow import CdnowBatch
from clvpipe.stage1.loaders.online_retail_ii import OnlineRetailBatch, is_non_product

INCREMENT = "S1.9b"
log = logging.getLogger(__name__)


@dataclass(frozen=True)
class RunOutcome:
    """What a finished Stage 1 run returns.

    A failed check raises `IntegrityFailure` (exit 4) and marks the run row `failed`, so a
    returned outcome always says `succeeded`; the field keeps the pack's contract.

    Basis: pack S1.9b Section 9.1; 3.2.11.
    """

    run_id: str
    status: Literal["succeeded", "failed"]
    report_json: Path | None
    report_md: Path | None


@dataclass(frozen=True)
class _StageOne:
    frames: splits.StageOneFrames
    months_info: months.MonthsInfo
    field_report: FieldReport | None
    ledger: list[clean.LedgerEntry]
    extras: dict[str, object]


def _clean(cfg: DatasetConfig, config_dir: Path | None) -> _StageOne:
    """Load the dataset and apply the cleaning rules in the order of SD-71.

    Coverage comes from the dates intake parsed, before any rule removes a row (D1.4). R5 runs
    only when the config keeps it on, and the orders keep only the lines R5 kept, which are
    all of an order's lines or none, since an order has one local day (SD-73).

    Basis: 3.2.1.2; 3.2.3; 3.2.5; D1.4; D1.16; SD-71; SD-73; SD-80; SD-90; SD-93; SD-109.
    """
    batch = loaders.get_loader(cfg)(cfg, config_dir=config_dir)
    ledger: list[clean.LedgerEntry] = []
    if isinstance(batch, CdnowBatch):
        frames = splits.StageOneFrames(None, None, batch.occasions)
        return _StageOne(frames, batch.months, None, ledger, {})
    field = batch.report
    coverage = months.coverage(cfg, months.observed_dates(batch.frame))
    lines = clean.apply_rules(batch.frame, ledger)
    before_r4 = occasions.build_order_header(lines, batch.frame.attrs["money_levels"])
    lines, header = occasions.apply_r4_orders(lines, before_r4, ledger)
    extras: dict[str, object] = {
        "case_fold_collisions": int(field.case_fold_collisions),
        "money_cells_rounded": int(field.money_cells_rounded),
        "r4_orders_removed": len(before_r4) - len(header),
        "status_counts": {label: int(n) for label, n in field.status_counts.items()},
        "status_map": cfg.status_map,
    }
    if isinstance(batch, OnlineRetailBatch):
        extras["non_product_lines"] = int(batch.non_product_lines)
        extras["rows_outside_cut"] = int(batch.rows_outside_cut)
        extras["non_product_lines_kept"] = int(lines["sku_id"].map(is_non_product).sum())
    del batch, before_r4
    info = months.months_info(coverage, cfg.timezone, role=cfg.role)
    if cfg.r5:
        lines = clean.apply_r5(lines, ledger, months.complete_months(coverage, cfg.timezone))
        kept = header["order_id"].isin(pd.unique(lines["order_id"]))
        header = header[kept].reset_index(drop=True)
    frames = splits.StageOneFrames(lines, header, occasions.build_occasions(header))
    return _StageOne(frames, info, field, ledger, extras)


def _record_files(run: RunHandle, cfg: DatasetConfig, result: splits.SplitResult) -> None:
    """Record every source file and the sealed file with their paths from the data folder.

    The data folder is the one base that holds both: `orii_bench` reads a file in the folder
    of `online_retail_ii`.

    Basis: 3.2.11; 3.2.12; Table 3.12 (`artifact`); SD-110.
    """
    base = paths.data_dir()
    for source in paths.raw_paths(cfg):
        registry.record_artifact(run.conn, run.run_id, source, "source_file", base)
    if result.sealed_sha256 is not None:
        registry.record_artifact(run.conn, run.run_id, paths.sealed_path(cfg), "sealed_file", base)


def run(
    cfg: DatasetConfig,
    *,
    seed: int,
    allow_dirty: bool = False,
    config_dir: Path | None = None,
) -> RunOutcome:
    """Run Stage 1 end to end for one dataset, check the result and write the report.

    In order: `integrity.preflight`; `db.clear_unusable_main`; the run row (`running`); load
    and clean; `splits.build_splits`; the source and sealed files recorded; the report; the
    post-run checks on a read-only connection. A failed check raises `IntegrityFailure`, the
    run row says `failed` and the files stay on disk for inspection.

    Basis: 3.2.1; 3.2.11; 3.2.12 (Table 3.13); 3.3.5; pack S1.9b Section 9.2; SD-71;
    SD-109 to SD-112.
    """
    integrity.preflight(cfg, allow_dirty=allow_dirty)
    db.clear_unusable_main(cfg)
    column_map = (
        None if cfg.column_map is None else config.load_column_map(cfg.column_map, config_dir)
    )
    status_map = (
        None if cfg.status_map is None else config.load_status_map(cfg.status_map, config_dir)
    )
    resolved = config.resolved_config(cfg, column_map, status_map, {"seed": seed})
    with registry.run_context(
        cfg,
        stage=1,
        step="run",
        increment=INCREMENT,
        resolved_config=resolved,
        seed=seed,
        allow_dirty=allow_dirty,
    ) as handle:
        stage_one = _clean(cfg, config_dir)
        result = splits.build_splits(
            handle,
            stage_one.frames,
            stage_one.months_info,
            stage_one.field_report,
            stage_one.ledger,
        )
        _record_files(handle, cfg, result)
        report_json, report_md = report.write_report(
            handle.conn, cfg, run_id=handle.run_id, extras=stage_one.extras, config_dir=config_dir
        )
        with closing(db.connect(paths.main_path(cfg), readonly=True)) as checks_conn:
            results = integrity.check_main(
                cfg, checks_conn, handle.run_id, result.sealed, result.sealed_sha256
            )
        failed = [r for r in results if not r.passed]
        if failed:
            raise IntegrityFailure(failed[0].check, failed[0].detail)
    log.info("Stage 1 run of %s succeeded", cfg.dataset_id)
    return RunOutcome(handle.run_id, "succeeded", report_json, report_md)
