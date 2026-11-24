"""Per-dataset pseudonymization keys: 32 random bytes, owner-only, never replaced.

A local dataset's key lives in the secrets folder; any other dataset's key lives in its
dataset folder, so development sessions never open the secrets folder. Losing a key is a
recovery from backup, never a silent new key, because a new key re-keys every customer.
"""

from __future__ import annotations

import os
import secrets
import stat
from pathlib import Path
from typing import TYPE_CHECKING

from clvpipe.core import db, guard, paths
from clvpipe.core.errors import KeyFileError, PathRefused

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

KEY_BYTES = 32
OWNER_ONLY = 0o600


def _key_path(cfg: DatasetConfig) -> Path:
    """Return the key's path with its folder resolved and its file name as written.

    `paths.key_path` checks the fully resolved path against the repository. The file name is
    kept unresolved, so a symbolic link at the key path is seen as a link and refused.

    Basis: 3.3.3; D1.9; SD-27.
    """
    try:
        paths.key_path(cfg)
        folder = paths.secrets_dir() if cfg.role == "local" else paths.dataset_dir(cfg)
    except PathRefused as exc:
        raise KeyFileError(cfg.dataset_id, "the key path is inside the repository") from exc
    return folder / f"{cfg.dataset_id}.key"


def _mode_is_checked() -> bool:
    return os.name == "posix"


def create_key(cfg: DatasetConfig) -> Path:
    """Write a new 32-byte key with owner-only permissions; never overwrite an existing file.

    A symbolic link at the key path refuses, and the file is opened with
    `O_CREAT | O_EXCL | O_NOFOLLOW`, so an existing file or link is never written through. On
    POSIX systems a file system that cannot keep mode 0o600 (such as a Windows drive mounted
    in WSL without metadata) refuses too, and the new file is removed.

    Basis: 3.2.12 (keyed hash); 3.3.3; D1.9; SD-27; SD-29.
    """
    guard.ensure_custodian(cfg)
    path = _key_path(cfg)
    if path.is_symlink():
        raise KeyFileError(cfg.dataset_id, "the key path is a symbolic link")
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    flags |= getattr(os, "O_BINARY", 0) | getattr(os, "O_NOFOLLOW", 0)
    try:
        descriptor = os.open(path, flags, OWNER_ONLY)
    except FileExistsError as exc:
        raise KeyFileError(
            cfg.dataset_id, "a key file already exists and is never overwritten"
        ) from exc
    try:
        with os.fdopen(descriptor, "wb") as handle:
            handle.write(secrets.token_bytes(KEY_BYTES))
            handle.flush()
            os.fsync(handle.fileno())
        if _mode_is_checked():
            os.chmod(path, OWNER_ONLY)
            mode = stat.S_IMODE(path.stat().st_mode)
            if mode != OWNER_ONLY:
                raise KeyFileError(
                    cfg.dataset_id,
                    f"this file system keeps permissions {mode:o}, not owner-only (600);"
                    " see CONTRIBUTING Section 2",
                )
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return path


def load_key(cfg: DatasetConfig) -> bytes:
    """Read a dataset's key, refusing a missing, linked, malformed or too widely readable file.

    Basis: 3.2.12 (keyed hash); 3.3.3; D1.9; SD-29.
    """
    guard.ensure_custodian(cfg)
    path = _key_path(cfg)
    try:
        info = path.lstat()
    except FileNotFoundError as exc:
        raise KeyFileError(cfg.dataset_id, "the key file is missing") from exc
    if stat.S_ISLNK(info.st_mode):
        raise KeyFileError(cfg.dataset_id, "the key path is a symbolic link")
    if not stat.S_ISREG(info.st_mode):
        raise KeyFileError(cfg.dataset_id, "the key path is not a regular file")
    if _mode_is_checked() and info.st_mode & 0o077:
        mode = stat.S_IMODE(info.st_mode)
        raise KeyFileError(
            cfg.dataset_id,
            f"permissions {mode:o} are wider than owner-only (600); run chmod 600 on the key file",
        )
    data = path.read_bytes()
    if len(data) != KEY_BYTES:
        raise KeyFileError(cfg.dataset_id, f"the key file holds {len(data)} bytes, not 32")
    return data


def _main_holds_customer_keys(cfg: DatasetConfig) -> bool:
    main = paths.main_path(cfg)
    if not main.exists():
        return False
    conn = db.connect(main, readonly=True)
    try:
        table = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'order_header'"
        ).fetchone()
        if table is None:
            return False
        return conn.execute("SELECT EXISTS (SELECT 1 FROM order_header)").fetchone()[0] == 1
    finally:
        conn.close()


def ensure_key(cfg: DatasetConfig) -> bytes:
    """Load the dataset's key, or create it while no customer key has been written yet.

    A missing key for a main file that already holds customer keys refuses, so a lost key
    is restored from backup instead of being replaced.

    Basis: 3.2.12 (keyed hash); 3.3.3; D1.9; SD-28.
    """
    guard.ensure_custodian(cfg)
    path = _key_path(cfg)
    if path.exists() or path.is_symlink():
        return load_key(cfg)
    if _main_holds_customer_keys(cfg):
        raise KeyFileError(
            cfg.dataset_id,
            "the key is missing but the main file already holds customer keys;"
            " restore the key from backup",
        )
    create_key(cfg)
    return load_key(cfg)
