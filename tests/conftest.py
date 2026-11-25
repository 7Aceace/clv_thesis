"""Shared fixtures for the catalogue tests.

Every fixture works in temporary folders with synthetic values. No fixture reads a real
export, a real key or the custodian's folders, and none sets CLV_CUSTODIAN.
"""

from __future__ import annotations

import io
from collections.abc import Callable, Iterator
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest

from clvpipe.core import guard, paths, registry
from clvpipe.core.config import DatasetConfig

BLOCKED_NAMES = ("CLVTEST_EDITOR_SESSION", "CLVTEST_AGENT_RUN")
FAKE_COMMIT = "0123456789abcdef0123456789abcdef01234567"


class FakeTerminal(io.StringIO):
    """A text stream that reports itself as an interactive terminal, or not."""

    def __init__(self, text: str = "", *, interactive: bool = True) -> None:
        super().__init__(text)
        self.interactive = interactive

    def isatty(self) -> bool:
        return self.interactive


@pytest.fixture(autouse=True)
def _isolated_guard(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Start each test with no remembered confirmation and no custodian flag."""
    monkeypatch.delenv("CLV_CUSTODIAN", raising=False)
    guard._confirmed.clear()
    yield
    guard._confirmed.clear()


@pytest.fixture
def data_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Point CLV_DATA_DIR and CLV_SECRETS_DIR at fresh temporary folders.

    The data folder exists; the secrets folder does not, so a test can show it is never made.
    """
    data = tmp_path / "thesis-data"
    secrets = tmp_path / "thesis-secrets"
    data.mkdir()
    monkeypatch.setenv("CLV_DATA_DIR", str(data))
    monkeypatch.setenv("CLV_SECRETS_DIR", str(secrets))
    return SimpleNamespace(data=data, secrets=secrets)


@pytest.fixture
def blocked_env_file(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Write a blocked-variables file with made-up names and point CLV_BLOCKED_ENV_FILE at it."""
    path = tmp_path / "blocked_env"
    path.write_text(
        "# made-up names for tests\n\n" + "\n".join(BLOCKED_NAMES) + "\n", encoding="utf-8"
    )
    for name in BLOCKED_NAMES:
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("CLV_BLOCKED_ENV_FILE", str(path))
    return path


@pytest.fixture
def fake_tty() -> Callable[..., tuple[FakeTerminal, FakeTerminal]]:
    """Return a factory of (stdin, stdout) pairs with a scripted typed line."""

    def make(
        typed: str = "", *, stdin_tty: bool = True, stdout_tty: bool = True
    ) -> tuple[FakeTerminal, FakeTerminal]:
        return FakeTerminal(typed + "\n", interactive=stdin_tty), FakeTerminal(
            interactive=stdout_tty
        )

    return make


@pytest.fixture
def fake_git(monkeypatch: pytest.MonkeyPatch) -> Callable[..., registry.GitState]:
    """Fix the result of registry.git_state(); clean by default."""

    def set_state(*, dirty: bool = False, commit: str = FAKE_COMMIT) -> registry.GitState:
        state = registry.GitState(commit=commit, dirty=dirty)
        monkeypatch.setattr(registry, "git_state", lambda: state)
        return state

    set_state()
    return set_state


@pytest.fixture
def fake_repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Make a temporary folder act as the repository root."""
    root = tmp_path / "repo"
    root.mkdir()
    (root / "pyproject.toml").write_text('[project]\nname = "clvpipe"\n', encoding="utf-8")
    monkeypatch.setattr(paths, "repo_root", lambda: root)
    return root


@pytest.fixture
def make_cfg() -> Callable[..., DatasetConfig]:
    """Return a factory of small valid dataset configs."""

    def make(dataset_id: str, role: str, **overrides: object) -> DatasetConfig:
        folder = "local" if role == "local" else "public"
        fields: dict[str, object] = {
            "dataset_id": dataset_id,
            "role": role,
            "loader": "shopee",
            "source": "synthetic rows built at test time",
            "currency": "PHP",
            "minor_unit_exp": 2,
            "timezone": "Asia/Manila",
            "coverage_basis": "declared",
            "files": [
                {
                    "path": f"{folder}/{dataset_id}/raw/",
                    "declared_start": date(2024, 1, 1),
                    "declared_end": date(2025, 12, 31),
                }
            ],
            "column_map": "shopee_order_report",
            "status_map": "shopee",
        }
        fields.update(overrides)
        return DatasetConfig.model_validate(fields)

    return make


@pytest.fixture
def synthetic_cfg(data_dirs: SimpleNamespace, make_cfg: Callable[..., DatasetConfig]):
    """A synthetic dataset inside the temporary data folder."""
    return make_cfg("synthetic_t1", "synthetic")


@pytest.fixture
def local_cfg(data_dirs: SimpleNamespace, make_cfg: Callable[..., DatasetConfig]):
    """A local dataset inside the temporary data folder; the guard applies to it."""
    return make_cfg("local_t1", "local")
