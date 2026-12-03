"""Paths of data, secrets, keys and reports, which can never point into the repository.

Every function that returns a data or secrets path passes it through `assert_outside_repo`.
Paths resolve with `Path.resolve(strict=False)`, so a symbolic link into the repository is
caught, and every existing ancestor is compared with the repository by file identity, so a
different spelling of the same folder is caught too.
"""

from __future__ import annotations

import functools
import os
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING

from clvpipe.core import guard
from clvpipe.core.errors import ConfigError, PathRefused

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

PROJECT_NAME = "clvpipe"
EXPORT_SUFFIXES = frozenset({".xlsx", ".csv", ".zip"})
SKIPPED_PREFIXES = (".", "~$")


def _names_this_project(pyproject: Path) -> bool:
    try:
        data = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return False
    return data.get("project", {}).get("name") == PROJECT_NAME


def repo_root() -> Path:
    """Return the repository folder that holds this package's `pyproject.toml`.

    The search walks up from the installed package and accepts the first `pyproject.toml`
    that names the project `clvpipe`. With none, it fails closed, because without the root
    the check that data stays outside the repository cannot run.

    Basis: 3.2.12; 3.3.3; SD-36.
    """
    return _find_repo_root()


@functools.cache
def _find_repo_root() -> Path:
    package = Path(__file__).resolve().parents[1]
    for folder in package.parents:
        candidate = folder / "pyproject.toml"
        if candidate.is_file() and _names_this_project(candidate):
            return folder
    raise ConfigError(
        package.as_posix(),
        "repo_root",
        "no pyproject.toml of clvpipe above the package; install with pip install -e .",
    )


def assert_outside_repo(path: Path) -> Path:
    """Return `path` resolved, or raise PathRefused when it lies inside the repository.

    Basis: 3.2.12 (one file per dataset, outside the repository); 3.3.3.
    """
    resolved = Path(path).expanduser().resolve(strict=False)
    root = repo_root().resolve(strict=False)
    for candidate in (resolved, *resolved.parents):
        if candidate == root:
            raise PathRefused(resolved)
        try:
            if candidate.exists() and os.path.samefile(candidate, root):
                raise PathRefused(resolved)
        except OSError:
            continue
    return resolved


def _from_environment(name: str, default: str) -> Path:
    raw = os.environ.get(name)
    return Path(raw).expanduser() if raw else Path.home() / default


def data_dir() -> Path:
    """Return `CLV_DATA_DIR`, or `~/thesis-data`; the folder must exist.

    The environment is read on every call.

    Basis: 3.2.12; 3.3.3; SD-24.
    """
    folder = assert_outside_repo(_from_environment("CLV_DATA_DIR", "thesis-data"))
    if not folder.is_dir():
        raise ConfigError("environment", "CLV_DATA_DIR", f"folder does not exist: {folder}")
    return folder


def secrets_dir() -> Path:
    """Return `CLV_SECRETS_DIR`, or `~/thesis-secrets`; the folder need not exist yet.

    Basis: 3.3.3; D1.9; SD-24.
    """
    return assert_outside_repo(_from_environment("CLV_SECRETS_DIR", "thesis-secrets"))


def dataset_dir(cfg: DatasetConfig) -> Path:
    """Return `data_dir()/local/<id>` for a local dataset, otherwise `data_dir()/public/<id>`.

    Basis: 3.2.12 (one file per dataset); D1.15.
    """
    group = "local" if cfg.role == "local" else "public"
    return assert_outside_repo(data_dir() / group / cfg.dataset_id)


def main_path(cfg: DatasetConfig) -> Path:
    """Return the dataset's main file, `<dataset folder>/<id>.sqlite`.

    Basis: 3.2.12; D1.15.
    """
    return assert_outside_repo(dataset_dir(cfg) / f"{cfg.dataset_id}.sqlite")


def sealed_path(cfg: DatasetConfig) -> Path:
    """Return the dataset's sealed holdout file, `<dataset folder>/<id>_holdout.sqlite`.

    Basis: 3.2.5; 3.2.12; D1.15.
    """
    return assert_outside_repo(dataset_dir(cfg) / f"{cfg.dataset_id}_holdout.sqlite")


def key_path(cfg: DatasetConfig) -> Path:
    """Return the dataset's key file: its folder resolved, its file name as written.

    A local dataset's key lives in the secrets folder; any other dataset's key lives in its
    dataset folder, so development sessions never open the secrets folder. The full path,
    a link at the key name included, is checked against the repository. The name itself is
    returned unresolved, so a symbolic link at the key path stays visible to `core.keys`,
    which refuses it.

    Basis: 3.2.12 (keyed hash); 3.3.3; D1.9; SD-27; SD-43.
    """
    folder = secrets_dir() if cfg.role == "local" else dataset_dir(cfg)
    path = folder / f"{cfg.dataset_id}.key"
    assert_outside_repo(path)
    return path


def _below(path: Path, folder: Path) -> tuple[str, ...] | None:
    """Return the parts of `path` below `folder`, or None when `path` is not inside it."""
    if path == folder:
        return ()
    if folder in path.parents:
        return path.parts[len(folder.parts) :]
    return None


def guarded_dataset(path: Path) -> str | None:
    """Return the dataset whose custodian guard covers `path`, or None when no guard applies.

    A path under `<data folder>/local/<id>/` belongs to `<id>`. A path in the secrets folder
    belongs to the dataset named by its first part without the suffix, so `<id>.key` belongs
    to `<id>`. Either folder itself, or a file directly inside `local`, gives the empty
    string, which no confirmed dataset matches. Both folders are resolved, so a link to or
    from them is followed, but neither needs to exist and neither is listed.

    Basis: 3.3.3; SD-14; SD-41.
    """
    target = Path(path).expanduser().resolve(strict=False)
    local = (_from_environment("CLV_DATA_DIR", "thesis-data") / "local").resolve(strict=False)
    below = _below(target, local)
    if below is not None:
        return below[0] if len(below) > 1 else ""
    secrets = _from_environment("CLV_SECRETS_DIR", "thesis-secrets").resolve(strict=False)
    below = _below(target, secrets)
    if below is not None:
        return Path(below[0]).stem if below else ""
    return None


def _is_export(path: Path) -> bool:
    return (
        path.is_file()
        and not path.name.startswith(SKIPPED_PREFIXES)
        and path.suffix.lower() in EXPORT_SUFFIXES
    )


def raw_paths(cfg: DatasetConfig) -> list[Path]:
    """Return the export files of a dataset in a fixed order.

    Each FileSpec path is relative to `data_dir()`. A folder expands to its own `.xlsx`,
    `.csv` and `.zip` files, not recursively, in name order, skipping names that start with
    `.` or `~$` (operating-system files and the lock file Excel keeps beside an open file).

    Basis: Section 4.1; 3.3.3; SD-14; SD-25.
    """
    guard.ensure_custodian(cfg)
    base = data_dir()
    found: list[Path] = []
    for spec in cfg.files:
        joined = Path(os.path.normpath(base / spec.path))
        if not joined.is_relative_to(base):
            raise ConfigError(cfg.dataset_id, "files.path", "must stay under CLV_DATA_DIR")
        target = assert_outside_repo(joined)
        if target.is_dir():
            members = sorted((p for p in target.iterdir() if _is_export(p)), key=lambda p: p.name)
            found.extend(assert_outside_repo(p) for p in members)
        else:
            found.append(target)
    return found


def reports_dir(cfg: DatasetConfig) -> Path:
    """Return `<dataset folder>/reports`.

    Basis: 3.2.11; D1.15.
    """
    return assert_outside_repo(dataset_dir(cfg) / "reports")


def artifacts_dir(cfg: DatasetConfig) -> Path:
    """Return `<dataset folder>/artifacts`, the folder of the saved models.

    Basis: 3.2.12; D1.15; SD-103.
    """
    return assert_outside_repo(dataset_dir(cfg) / "artifacts")
