"""Acceptance checks for package discovery and the schema file that ships with the package.

CI installs the project before it runs the checks, and `core/db.py` reads the Stage 1
schema from `core/schema/stage1.sql` next to its own module. One check pins the discovery
settings in pyproject.toml; the other builds a wheel from a copy of the sources, unpacks it
into an empty folder and imports the package from that folder alone.

Basis: S1.0 Section 5.3 and Appendix C.3; S1.1 Section 6 file list and Section 6.4.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tomllib
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PYPROJECT = REPO_ROOT / "pyproject.toml"
SRC_DIR = REPO_ROOT / "src"
STAGE1_SCHEMA = SRC_DIR / "clvpipe" / "core" / "schema" / "stage1.sql"

BUILD_WHEEL = "import sys\nfrom setuptools import build_meta\nbuild_meta.build_wheel(sys.argv[1])\n"
IMPORT_FROM_FOLDER = (
    "import sys\n"
    "sys.path.insert(0, sys.argv[1])\n"
    "import clvpipe\n"
    "from clvpipe.core import db\n"
    "print(clvpipe.__file__)\n"
    "print(db.SCHEMA_DIR / 'stage1.sql')\n"
)


def _python(cwd: Path, code: str, *args: str) -> subprocess.CompletedProcess[str]:
    """Run code in a fresh isolated interpreter that ignores PYTHONPATH and the cwd."""
    return subprocess.run(  # noqa: S603
        [sys.executable, "-I", "-c", code, *args],
        cwd=cwd,
        capture_output=True,
        encoding="utf-8",
        check=False,
        timeout=300,
    )


def _build_wheel(tmp_path: Path) -> Path:
    """Build a wheel from a clean copy of pyproject.toml and src/ and return its path."""
    project = tmp_path / "project"
    project.mkdir()
    shutil.copy2(PYPROJECT, project / "pyproject.toml")
    shutil.copytree(
        SRC_DIR,
        project / "src",
        ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"),
    )
    out_dir = tmp_path / "dist"
    out_dir.mkdir()
    result = _python(project, BUILD_WHEEL, str(out_dir))
    assert result.returncode == 0, f"the wheel build failed:\n{result.stdout}\n{result.stderr}"
    wheels = sorted(out_dir.glob("*.whl"))
    assert len(wheels) == 1, f"expected one wheel, found {[wheel.name for wheel in wheels]}"
    return wheels[0]


def test_s1_0_package_discovery_config_is_exact() -> None:
    pyproject = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    setuptools_config = pyproject.get("tool", {}).get("setuptools", {})
    assert setuptools_config.get("packages") == {"find": {"where": ["src"]}}, (
        '[tool.setuptools.packages.find] must be exactly where = ["src"]'
    )
    assert setuptools_config.get("package-data") == {"clvpipe.core": ["schema/*.sql"]}, (
        '[tool.setuptools.package-data] must be exactly "clvpipe.core" = ["schema/*.sql"]'
    )
    assert (SRC_DIR / "clvpipe" / "__init__.py").is_file(), "src/clvpipe is not a package"
    shipped = set((SRC_DIR / "clvpipe" / "core").glob("schema/*.sql"))
    assert STAGE1_SCHEMA in shipped, "the package-data pattern does not match stage1.sql"


def test_s1_0_built_wheel_imports_clvpipe_and_ships_stage1_schema(tmp_path: Path) -> None:
    wheel = _build_wheel(tmp_path)
    with zipfile.ZipFile(wheel) as archive:
        names = set(archive.namelist())
        stray = sorted(name for name in names if name.startswith("src/"))
        assert not stray, f"the wheel keeps the src/ prefix: {stray[:5]}"
        assert "clvpipe/__init__.py" in names, "the wheel holds no top-level clvpipe package"
        assert "clvpipe/core/schema/stage1.sql" in names, "the wheel leaves out stage1.sql"
        site = tmp_path / "site"
        archive.extractall(site)

    result = _python(tmp_path, IMPORT_FROM_FOLDER, str(site))
    assert result.returncode == 0, f"importing the built package failed:\n{result.stderr}"
    package_file, schema_file = (Path(line) for line in result.stdout.splitlines()[-2:])
    assert package_file.resolve().is_relative_to(site.resolve()), (
        f"clvpipe was imported from {package_file}, not from the unpacked wheel"
    )
    assert schema_file.resolve().is_relative_to(site.resolve()), (
        f"db.SCHEMA_DIR points at {schema_file.parent}, not into the unpacked wheel"
    )
    assert schema_file.is_file(), "the installed package has no core/schema/stage1.sql"
    assert schema_file.read_bytes() == STAGE1_SCHEMA.read_bytes(), (
        "the installed stage1.sql differs from src/clvpipe/core/schema/stage1.sql"
    )
