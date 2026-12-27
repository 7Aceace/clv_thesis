"""Loads the frame a recorded Stage 1 run started from, after proving that it is the same one.

The export files, the configuration and the seed must all be those of the newest Stage 1 run.
A command loads the frame once and hands it to every step it shows.
"""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Mapping
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from clvpipe.core import config, db, hashing, paths, registry
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import IntegrityFailure, KeyFileError
from clvpipe.stage1 import integrity, loaders
from clvpipe.trace import policy
from clvpipe.trace.model import TraceRefused

__all__ = ["Source", "TraceRefused", "load"]

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Source:
    """The canonical frame of a recorded run and what the run recorded about it.

    `ledger` maps a rule to its rows in, removed and out. `files` maps each export file, in
    `_src_file` order, to the SHA-256 of the bytes that the loader read. `config_dir` is the
    folder of the configuration, for a step that reads the export again. `seed` is the one the
    command was given, for a step that picks rows. `memo` keeps work that several steps share.

    Basis: 3.2.11; Table 3.12.
    """

    cfg: DatasetConfig
    frame: pd.DataFrame
    run_id: str
    run_commit: str
    trace_git: registry.GitState
    ledger: dict[str, tuple[int, int, int]]
    policy: policy.Policy
    files: Mapping[str, str]
    config_dir: Path | None = None
    seed: int | None = None
    memo: dict[str, object] = field(default_factory=dict, compare=False)


def load(cfg: DatasetConfig, config_dir: Path | None = None) -> Source:
    """Check that the recorded run can be shown, then load its canonical frame.

    The main file opens read-only, behind the custodian guard. A missing key is refused here,
    because the loader could create a new one, and so is a key that is not the one of the run.

    Basis: 3.2.11; 3.2.12; 3.3.3; D1.9; SD-28.
    """
    if cfg.loader == "cdnow":
        raise TraceRefused(f"{cfg.dataset_id} has no cleaning rules, so there is nothing to show.")
    with closing(db.open_main(cfg, readonly=True)) as conn:
        run_id, commit, seed, recorded_config = _newest_run(conn)
        if _config_sha256(cfg, seed, config_dir) != recorded_config:
            raise IntegrityFailure(
                "configuration",
                "the dataset config, column map or status map is not the one the run used;"
                " run stage1 run again",
            )
        recorded = _recorded_files(conn, run_id)
        _check_files(cfg, recorded)
        ledger = {
            row[0]: (row[1], row[2], row[3])
            for row in conn.execute(
                "SELECT rule, rows_in, rows_removed, rows_out FROM cleaning_ledger"
                " WHERE run_id = ? ORDER BY seq",
                (run_id,),
            )
        }
        rule = policy.decide(cfg, conn)
        customers = {row[0] for row in conn.execute("SELECT DISTINCT customer_key FROM orders")}
    if not paths.key_path(cfg).exists():
        raise KeyFileError(cfg.dataset_id, "the key of the run is missing; restore it from backup")
    trace_git = registry.git_state()
    batch = loaders.get_loader(cfg)(cfg, config_dir=config_dir)
    _check_files(cfg, recorded)  # again: a file replaced since the first check was just loaded
    unknown = len(customers - set(batch.frame["customer_key"].dropna()))
    if unknown:  # the counts would still match, but every customer shown would be another one
        raise IntegrityFailure(
            "trace_key", f"the key now gives other codes: {unknown} customers of the run are gone"
        )
    files = {str(f["rel_path"]): str(f["file_sha256"]) for f in batch.report.files}
    log.info("%s: %d canonical rows loaded for the trace", cfg.dataset_id, len(batch.frame))
    return Source(cfg, batch.frame, run_id, commit, trace_git, ledger, rule, files, config_dir)


def _newest_run(conn: sqlite3.Connection) -> tuple[str, str, int, str]:
    """Return the newest Stage 1 run when it succeeded and built the tables of the file.

    Basis: 3.2.11; SD-95.
    """
    row = conn.execute(
        "SELECT run_id, status, git_commit, seed, config_sha256 FROM run"
        " WHERE stage = 1 AND step = 'run' ORDER BY rowid DESC LIMIT 1"
    ).fetchone()
    if row is None or row[1] != "succeeded":
        found = "there is none" if row is None else f"it is {row[1]}"
        raise IntegrityFailure("trace_run", f"the newest Stage 1 run must be succeeded, {found}")
    if integrity.build_run_id(conn) != row[0]:
        raise IntegrityFailure("trace_run", "the newest Stage 1 run did not build this file")
    return row[0], row[2], row[3], row[4]


def _config_sha256(cfg: DatasetConfig, seed: int, config_dir: Path | None) -> str:
    """Return the hash `stage1.pipeline.run` records for this configuration.

    Basis: 3.2.11; SD-23.
    """
    column_map = config.load_column_map(str(cfg.column_map), config_dir)
    status_map = config.load_status_map(str(cfg.status_map), config_dir)
    resolved = config.resolved_config(cfg, column_map, status_map, {"seed": seed})
    return hashing.config_sha256(resolved)


def _recorded_files(conn: sqlite3.Connection, run_id: str) -> dict[str, str]:
    """Return the path and SHA-256 of each export file the run read.

    Basis: Table 3.12 (`artifact`).
    """
    return dict(
        conn.execute(
            "SELECT rel_path, sha256 FROM artifact WHERE run_id = ? AND kind = 'source_file'",
            (run_id,),
        ).fetchall()
    )


def _check_files(cfg: DatasetConfig, recorded: Mapping[str, str]) -> None:
    """Refuse when the export files are not, byte for byte, the ones the run read.

    Basis: 3.2.11; Table 3.12 (`artifact`); SD-110.
    """
    base = paths.data_dir().resolve()
    found = {
        p.resolve().relative_to(base).as_posix(): hashing.sha256_file(p)
        for p in paths.raw_paths(cfg)
        if p.is_file()
    }
    if found != recorded:
        changed = sum(found.get(k) != recorded.get(k) for k in found.keys() | recorded.keys())
        raise IntegrityFailure(
            "source_files",
            f"{changed} export files are new, missing or changed since the run;"
            " run stage1 run again",
        )
