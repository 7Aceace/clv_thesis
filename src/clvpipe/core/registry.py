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
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING

from clvpipe.core import db, hashing, paths
from clvpipe.core.errors import DirtyTreeError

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


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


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
            (status, _utc_now(), error_class, run_id),
        )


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
    class name only and re-raises, so the row never stays `running` after the step ends.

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
                    _utc_now(),
                ),
            )
    except BaseException:
        conn.close()
        raise
    try:
        yield RunHandle(run_id=run_id, cfg=cfg, conn=conn, seed=seed)
        if conn.in_transaction:
            conn.execute("COMMIT")
        _mark(conn, run_id, "succeeded", None)
    except BaseException as exc:
        # The original exception is the one to report, even if the row cannot be updated.
        with contextlib.suppress(sqlite3.Error):
            if conn.in_transaction:
                conn.execute("ROLLBACK")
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
