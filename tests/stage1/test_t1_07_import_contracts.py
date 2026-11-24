"""T1.07: the import contracts hold, and a forbidden import of the sealed module breaks them."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]


def _lint_imports(cwd: Path, src: Path) -> subprocess.CompletedProcess[str]:
    """Run lint-imports in cwd against the clvpipe package found under src."""
    executable = shutil.which("lint-imports", path=str(Path(sys.executable).parent))
    executable = executable or shutil.which("lint-imports")
    assert executable, "lint-imports is not installed in this environment"
    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(filter(None, [str(src), env.get("PYTHONPATH")]))
    return subprocess.run(  # noqa: S603
        [executable, "--no-cache"],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_t1_07_lint_imports_passes():
    result = _lint_imports(REPO, REPO / "src")
    assert result.returncode == 0, result.stdout + result.stderr


def test_t1_07_forbidden_sealed_import_fails(tmp_path):
    copy = tmp_path / "src" / "clvpipe"
    shutil.copytree(REPO / "src" / "clvpipe", copy, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copy2(REPO / "pyproject.toml", tmp_path / "pyproject.toml")
    (copy / "stage1" / "leak.py").write_text(
        '"""Reads the sealed file directly, which the contracts forbid."""\n\n'
        "import clvpipe.core.sealed  # noqa: F401\n",
        encoding="utf-8",
    )
    result = _lint_imports(tmp_path, tmp_path / "src")
    assert result.returncode != 0
    assert "clvpipe.stage1.leak" in result.stdout + result.stderr
