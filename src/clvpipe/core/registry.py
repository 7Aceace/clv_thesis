"""The run ledger: one `run` row per step, written before the step starts.

A run row records the Git commit and dirty flag, the SHA-256 of the resolved configuration,
the seed, the library versions and the increment, so any output can be traced to the code and
settings that produced it. The row is committed at entry, so a crash still leaves a record.
"""

from __future__ import annotations

import contextlib
import importlib.metadata
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import uuid
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from clvpipe.core import db, hashing, paths
from clvpipe.core.errors import DirtyTreeError, IntegrityFailure

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

PACKAGES = (
    "pymc-marketing",
    "pymc",
    "pymc-extras",
    "pytensor",
    "numpy",
    "scipy",
    "pandas",
    "openpyxl",
    "scikit-learn",
    "kneed",
    "streamlit",
    "pyyaml",
    "pydantic",
    "arviz",
)


@dataclass(frozen=True)
class GitState:
    """The commit a run starts from and whether the working tree differs from it."""

    commit: str
    dirty: bool


@dataclass
class RunHandle:
    """What a step receives inside `run_context`."""

    run_id: str
    cfg: DatasetConfig
    conn: sqlite3.Connection
    seed: int


def _git(git: str, root: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(  # noqa: S603
        [git, "-C", str(root), *args], capture_output=True, text=True, check=False
    )


def _same_folder(first: Path, second: Path) -> bool:
    try:
        return os.path.samefile(first, second)
    except OSError:
        return False


def git_state() -> GitState:
    """Return the repository's HEAD commit and whether the tree is dirty, untracked included.

    A folder that is not the top of a Git checkout (an exported archive, or a copy inside
    another repository) cannot name its commit and is refused.

    Basis: 3.2.11; SD-31.
    """
    git = shutil.which("git")
    root = paths.repo_root()
    if git is None:
        raise DirtyTreeError(not_a_checkout=True)
    top = _git(git, root, "rev-parse", "--show-toplevel")
    if top.returncode != 0 or not _same_folder(Path(top.stdout.strip()), root):
        raise DirtyTreeError(not_a_checkout=True)
    head = _git(git, root, "rev-parse", "--verify", "HEAD")
    commit = head.stdout.strip()
    if head.returncode != 0 or not re.fullmatch(r"[0-9a-f]{40}", commit):
        raise DirtyTreeError(not_a_checkout=True)
    status = _git(git, root, "status", "--porcelain", "--untracked-files=normal")
    if status.returncode != 0:
        raise DirtyTreeError(not_a_checkout=True)
    return GitState(commit=commit, dirty=bool(status.stdout.strip()))


def lib_versions() -> dict[str, str]:
    """Return the versions of Python, SQLite and the pinned packages; `absent` when missing.

    Basis: 3.2.11; stage SPEC Section 11.
    """
    versions = {"python": platform.python_version(), "sqlite": sqlite3.sqlite_version}
    for name in PACKAGES:
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = "absent"
    return versions


def _mark(conn: sqlite3.Connection, run_id: str, status: str, error_class: str | None) -> None:
    with db.transaction(conn):
        conn.execute(
            "UPDATE run SET status = ?, finished_at = ?, error_class = ? WHERE run_id = ?",
            (status, db.utc_now(), error_class, run_id),
        )


def _status(conn: sqlite3.Connection, run_id: str) -> str | None:
    row = conn.execute("SELECT status FROM run WHERE run_id = ?", (run_id,)).fetchone()
    return None if row is None else str(row[0])


def mark_succeeded(conn: sqlite3.Connection, run_id: str) -> None:
    """Mark a running run `succeeded` inside the transaction that writes its last rows.

    A step whose result is written once and can never be repeated, such as the freeze row or
    the short tier's choice, calls this in the same transaction, so the row and the run's
    success commit together. `run_context` then leaves the status as it is. Outside an open
    transaction the update commits on its own.

    Call only as the last write of the step. `run_context` keeps `succeeded` even if the step
    fails afterwards, so a call in the middle of a step would hide a later failure.

    Basis: 3.2.11; Table 3.12 (`run`); SPEC 4.5 and T11 of Stage 2 (rows written once).
    """
    with db.transaction(conn):
        updated = conn.execute(
            "UPDATE run SET status = 'succeeded', finished_at = ?, error_class = NULL"
            " WHERE run_id = ? AND status = 'running'",
            (db.utc_now(), run_id),
        ).rowcount
    if updated != 1:
        raise IntegrityFailure("run", "only a running run can be marked succeeded")


@contextmanager
def run_context(
    cfg: DatasetConfig,
    *,
    stage: int,
    step: str,
    increment: str,
    resolved_config: Mapping,
    seed: int,
    allow_dirty: bool = False,
) -> Iterator[RunHandle]:
    """Write a `running` row at entry and mark it `succeeded` or `failed` at exit.

    A dirty tree refuses unless `allow_dirty` is true, and then `allow_dirty = 1` is stored.
    A transaction the step left open is committed when the step returns; if that COMMIT or
    the final update fails, the run is marked failed instead. A failure records the exception
    class name only and re-raises, so the row never stays `running` after the step ends. A run
    the step already marked `succeeded` with its last rows (`mark_succeeded`) keeps that
    status, even if the step raises afterwards: the rows it describes are committed.

    Basis: 3.2.11; Table 3.12 (Tables of the Project Database); stage SPEC 4.1.
    """
    state = git_state()
    if state.dirty and not allow_dirty:
        raise DirtyTreeError()
    conn = db.open_main(cfg, create=True)
    run_id = uuid.uuid4().hex
    try:
        with db.transaction(conn):
            conn.execute(
                "INSERT INTO run (run_id, dataset_id, stage, step, increment, status,"
                " git_commit, git_dirty, allow_dirty, config_sha256, seed, lib_versions,"
                " started_at) VALUES (?, ?, ?, ?, ?, 'running', ?, ?, ?, ?, ?, ?, ?)",
                (
                    run_id,
                    cfg.dataset_id,
                    stage,
                    step,
                    increment,
                    state.commit,
                    int(state.dirty),
                    int(allow_dirty),
                    hashing.config_sha256(resolved_config),
                    seed,
                    hashing.canonical_json(lib_versions()).decode("utf-8"),
                    db.utc_now(),
                ),
            )
    except BaseException:
        conn.close()
        raise
    try:
        yield RunHandle(run_id=run_id, cfg=cfg, conn=conn, seed=seed)
        if conn.in_transaction:
            conn.execute("COMMIT")
        if _status(conn, run_id) != "succeeded":
            _mark(conn, run_id, "succeeded", None)
    except BaseException as exc:
        # The original exception is the one to report, even if the row cannot be updated.
        with contextlib.suppress(sqlite3.Error):
            if conn.in_transaction:
                conn.execute("ROLLBACK")
            if _status(conn, run_id) != "succeeded":
                _mark(conn, run_id, "failed", type(exc).__name__)
        raise
    finally:
        conn.close()


def record_artifact(
    conn: sqlite3.Connection, run_id: str, path: Path, kind: str, base: Path
) -> None:
    """Record a file a run read or wrote: its path relative to `base`, size and SHA-256.

    The relative path uses forward slashes, so runs on different systems record the same text.

    Basis: 3.2.11; Table 3.12 (Tables of the Project Database).
    """
    target = Path(path).resolve()
    relative = target.relative_to(Path(base).resolve()).as_posix()
    size = target.stat().st_size
    digest = hashing.sha256_file(target)
    with db.transaction(conn):
        conn.execute(
            "INSERT INTO artifact (run_id, kind, rel_path, size_bytes, sha256)"
            " VALUES (?, ?, ?, ?, ?)",
            (run_id, kind, relative, size, digest),
        )
