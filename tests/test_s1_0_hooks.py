"""Acceptance checks for the commit hooks and the attribution check in CI.

Each check builds a throwaway repository in a temporary folder, points its hooks path at
this repository's .githooks folder and makes a real commit, so the hooks run exactly as
they do in a member's clone.

Basis: S1.0 Section 5.3 and Acceptance; Appendix C.1 to C.3; WORKFLOW Section 3.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOKS_DIR = REPO_ROOT / ".githooks"
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
ATTRIBUTION_PATTERN = "^co-authored-by:|generated with|^[A-Za-z]+-Session: https?://"
MAX_BYTES = 5 * 1024 * 1024
BLOCKED_EXTENSIONS = (
    "sqlite",
    "sqlite3",
    "db",
    "partial",
    "xlsx",
    "xlsm",
    "xls",
    "csv",
    "tsv",
    "zip",
    "gz",
    "parquet",
    "feather",
    "nc",
    "joblib",
    "pkl",
    "pickle",
    "key",
    "pem",
)


def _git_env(tmp_path: Path) -> dict[str, str]:
    """Return an environment that keeps git away from the member's own configuration."""
    global_config = tmp_path / "gitconfig"
    global_config.touch()
    env = {key: value for key, value in os.environ.items() if not key.startswith("GIT_")}
    env.update(
        {
            "GIT_CONFIG_GLOBAL": str(global_config),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_AUTHOR_NAME": "Hook Check",
            "GIT_AUTHOR_EMAIL": "hook.check@example.invalid",
            "GIT_COMMITTER_NAME": "Hook Check",
            "GIT_COMMITTER_EMAIL": "hook.check@example.invalid",
        }
    )
    return env


def _git(repo: Path, env: dict[str, str], *args: str) -> subprocess.CompletedProcess[str]:
    git = shutil.which("git")
    assert git is not None, "git is not on PATH"
    return subprocess.run(  # noqa: S603
        [git, *args],
        cwd=repo,
        env=env,
        capture_output=True,
        encoding="utf-8",
        check=False,
    )


def _new_repo(tmp_path: Path) -> tuple[Path, dict[str, str]]:
    """Create an empty repository whose hooks path is this repository's .githooks folder."""
    repo = tmp_path / "repo"
    repo.mkdir()
    env = _git_env(tmp_path)
    _git(repo, env, "init", "-q", "-b", "main")
    _git(repo, env, "config", "core.hooksPath", HOOKS_DIR.as_posix())
    return repo, env


def _stage(repo: Path, env: dict[str, str], files: dict[str, bytes]) -> None:
    for name, content in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content)
    result = _git(repo, env, "add", "--", *files)
    assert result.returncode == 0, result.stderr


def _commit(repo: Path, env: dict[str, str], message: str) -> subprocess.CompletedProcess[str]:
    message_file = repo.parent / "message.txt"
    message_file.write_text(message, encoding="utf-8", newline="\n")
    return _git(repo, env, "commit", "-q", "-F", str(message_file))


def _has_commit(repo: Path, env: dict[str, str]) -> bool:
    return _git(repo, env, "rev-parse", "--verify", "-q", "HEAD").returncode == 0


def _last_message(repo: Path, env: dict[str, str]) -> str:
    return _git(repo, env, "log", "-1", "--format=%B").stdout


def test_s1_0_pre_commit_refuses_sqlite(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    _stage(repo, env, {"x.sqlite": b"not a real database"})
    result = _commit(repo, env, "S1.0: stage a database file")
    assert result.returncode != 0, "the commit was accepted"
    assert "data, key or database file refused: x.sqlite" in result.stderr
    assert not _has_commit(repo, env)


def test_s1_0_pre_commit_refuses_data_and_key_extensions(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    names = [f"data/file.{extension}" for extension in BLOCKED_EXTENSIONS]
    names.append("data/UPPER.CSV")
    _stage(repo, env, dict.fromkeys(names, b"x"))
    result = _commit(repo, env, "S1.0: stage data and key files")
    assert result.returncode != 0, "the commit was accepted"
    for name in names:
        assert f"data, key or database file refused: {name}" in result.stderr
    assert not _has_commit(repo, env)


def test_s1_0_pre_commit_refuses_thesis_data_path(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    names = ["thesis-data/notes.txt", "copy/Thesis-Secrets/readme.md"]
    _stage(repo, env, dict.fromkeys(names, b"x"))
    result = _commit(repo, env, "S1.0: stage files under data folders")
    assert result.returncode != 0, "the commit was accepted"
    for name in names:
        assert f"path under a data folder refused: {name}" in result.stderr
    assert not _has_commit(repo, env)


def test_s1_0_pre_commit_refuses_file_over_5mb(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    _stage(repo, env, {"docs/large.pdf": b"0" * (MAX_BYTES + 1)})
    result = _commit(repo, env, "S1.0: stage a large file")
    assert result.returncode != 0, "the commit was accepted"
    assert "file over 5 MB refused: docs/large.pdf" in result.stderr
    assert not _has_commit(repo, env)


def test_s1_0_pre_commit_allows_file_of_exactly_5mb(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    _stage(repo, env, {"docs/limit.pdf": b"0" * MAX_BYTES})
    result = _commit(repo, env, "S1.0: stage a file at the size limit")
    assert result.returncode == 0, result.stderr
    assert _has_commit(repo, env)


def test_s1_0_pre_commit_allows_large_conda_lock(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    _stage(repo, env, {"conda-lock.yml": b"0" * (MAX_BYTES + 1)})
    result = _commit(repo, env, "S1.0: stage the lock file")
    assert result.returncode == 0, result.stderr
    assert _has_commit(repo, env)


def test_s1_0_pre_commit_allows_source_and_documents(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    _stage(repo, env, {"src/pkg/module.py": b"VALUE = 1\n", "docs/notes.md": b"# Notes\n"})
    result = _commit(repo, env, "S1.0: stage source and documents")
    assert result.returncode == 0, result.stderr
    assert _has_commit(repo, env)


def test_s1_0_commit_msg_removes_co_authored_by(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    _stage(repo, env, {"README.md": b"# Readme\n"})
    message = (
        "S1.0: add hooks\n"
        "\n"
        "The hooks keep data files out of the history.\n"
        "\n"
        "Co-authored-by: Someone Else <someone@example.invalid>\n"
        "CO-AUTHORED-BY: Another Person <another@example.invalid>\n"
    )
    result = _commit(repo, env, message)
    assert result.returncode == 0, result.stderr
    saved = _last_message(repo, env)
    assert "co-authored-by" not in saved.lower()
    assert saved.startswith("S1.0: add hooks\n")
    assert "The hooks keep data files out of the history." in saved


def test_s1_0_commit_msg_removes_generated_with_and_session_trailer(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    _stage(repo, env, {"README.md": b"# Readme\n"})
    message = (
        "S1.0: add ci workflow\n"
        "\n"
        "Generated with an assistant\n"
        "Editor-Session: https://example.invalid/session/123\n"
    )
    result = _commit(repo, env, message)
    assert result.returncode == 0, result.stderr
    saved = _last_message(repo, env)
    assert "generated with" not in saved.lower()
    assert "-Session:" not in saved
    assert saved.startswith("S1.0: add ci workflow")


def test_s1_0_commit_msg_refuses_message_empty_after_removal(tmp_path: Path) -> None:
    repo, env = _new_repo(tmp_path)
    _stage(repo, env, {"README.md": b"# Readme\n"})
    result = _commit(repo, env, "Co-authored-by: Someone Else <someone@example.invalid>\n")
    assert result.returncode != 0, "the commit was accepted"
    assert "commit-msg: the message is empty after removing attribution lines" in result.stderr
    assert not _has_commit(repo, env)


def test_s1_0_ci_and_hook_share_attribution_pattern() -> None:
    hook = HOOKS_DIR / "commit-msg"
    assert hook.is_file(), "the commit-msg hook is missing"
    assert CI_WORKFLOW.is_file(), "the CI workflow is missing"
    assert f"'{ATTRIBUTION_PATTERN}'" in hook.read_text(encoding="utf-8")
    assert f"'{ATTRIBUTION_PATTERN}'" in CI_WORKFLOW.read_text(encoding="utf-8")


def test_s1_0_configured_package_directories_exist() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    find_config = pyproject.get("tool", {}).get("setuptools", {}).get("packages", {}).get("find")
    if isinstance(find_config, dict):
        for directory in find_config.get("where", []):
            assert (REPO_ROOT / directory).is_dir(), (
                f"setuptools package search directory does not exist: {directory}"
            )


def test_s1_0_hooks_use_lf_line_endings() -> None:
    for name in ("pre-commit", "commit-msg"):
        hook = HOOKS_DIR / name
        assert hook.is_file(), f"the {name} hook is missing"
        assert b"\r\n" not in hook.read_bytes(), f"{name} has CRLF line endings"
