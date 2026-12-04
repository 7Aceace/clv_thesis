"""A CDNOW gate in a temporary folder, for tests of the gate and of code that needs a pass.

`GateWorld` holds a small Git repository with a copy of the code and the configuration, a
CDNOW main file built by the real split builder from a few made-up purchases, and made-up fits
in place of the slow ones. Nothing outside the test's own folder is read or written.
"""

from __future__ import annotations

import csv
import io
import os
import shutil
import sqlite3
import subprocess
from collections.abc import Callable, Iterable, Mapping
from contextlib import closing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pytest
import yaml

from clvpipe.core import config, db, paths
from clvpipe.core.config import DatasetConfig
from clvpipe.stage1 import splits
from clvpipe.stage2 import gate
from helpers.frames import build, gate_batch

REPO = Path(__file__).resolve().parents[2]
CSV_NAME = "btydplus_cdnow.txt"
PARAMS = {"pareto_nbd": ("r", "alpha", "s", "beta"), "bg_nbd": ("r", "alpha", "a", "b")}
PURCHASES = [
    ("a", "1997-01-01", 100),
    ("b", "1997-02-01", 200),
    ("b", "1997-05-01", 300),
    ("b", "1997-12-01", 5),
]
OTHER_PURCHASES = [*PURCHASES, ("a", "1997-06-15", 70)]


def exact_fits(
    published: Mapping[str, Any], methods: Iterable[str] = ("map", "mle")
) -> list[gate.GateFit]:
    """Return fits that hit every published value exactly and are marked converged."""
    return [
        gate.GateFit(
            model=model,
            method=method,
            params={name: published[model][name] for name in names},
            loglik=published[model]["log_lik"],
            converged=None if method == "btydplus" else True,
        )
        for method in methods
        for model, names in PARAMS.items()
    ]


def btydplus_rows(cfg: DatasetConfig, published: Mapping[str, Any]) -> list[list[str]]:
    """Return the rows of a made-up R result that equals the published values."""
    rows = [
        ["meta", "", "raw_sha256", str(cfg.files[0].sha256)],
        ["meta", "", "customers", str(published["sample"]["customers"])],
        ["meta", "", "zero_repeat", str(published["sample"]["zero_repeat_calibration"])],
        ["meta", "", "R", "0.0.0"],
        ["meta", "", "BTYD", "0.0.0"],
        ["meta", "", "BTYDplus", "0.0.0"],
    ]
    for model, names in PARAMS.items():
        for name in (*names, "log_lik"):
            rows.append(["estimate", model, name, repr(float(published[model][name]))])
    return rows


@dataclass
class GateWorld:
    """One temporary repository, its CDNOW files and the made-up fits."""

    root: Path
    monkeypatch: pytest.MonkeyPatch
    cfg: DatasetConfig
    lines: list[str] = field(default_factory=list)

    @property
    def config_dir(self) -> Path:
        """Return the configuration folder of the temporary repository."""
        return self.root / "config"

    @property
    def published(self) -> dict[str, Any]:
        """Return the `cdnow` part of the temporary `published.yaml`."""
        path = self.config_dir / "constants" / "published.yaml"
        return yaml.safe_load(path.read_text(encoding="utf-8"))["cdnow"]

    @property
    def csv_path(self) -> Path:
        """Return the path of the saved R result."""
        return self.config_dir / "constants" / CSV_NAME

    @property
    def main_path(self) -> Path:
        """Return the path of the CDNOW main file."""
        return paths.main_path(self.cfg)

    def git(self, *args: str) -> str:
        """Run Git in the temporary repository and return what it prints."""
        git = shutil.which("git")
        assert git is not None, "these tests need Git"
        done = subprocess.run(  # noqa: S603
            [git, "-C", str(self.root), *args], capture_output=True, text=True, check=True
        )
        return done.stdout.strip()

    def commit(self) -> str:
        """Commit every change in the temporary repository and return the commit."""
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", "change")
        return self.git("rev-parse", "HEAD")

    def edit(self, relative: str, text: str = "\n# changed\n") -> None:
        """Add text to the end of a file, or create it."""
        path = self.root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8", newline="\n") as handle:
            handle.write(text)

    def replace(self, relative: str, old: str, new: str) -> None:
        """Replace text that occurs in a file exactly once."""
        path = self.root / relative
        text = path.read_text(encoding="utf-8")
        assert text.count(old) == 1, (relative, old)
        path.write_text(text.replace(old, new), encoding="utf-8", newline="\n")

    def write_btydplus(self, changes: Mapping[tuple[str, str, str], str] | None = None) -> None:
        """Write a made-up R result; `changes` maps (section, model, name) to a new value."""
        changes = dict(changes or {})
        rows = []
        for section, model, name, value in btydplus_rows(self.cfg, self.published):
            rows.append([section, model, name, changes.pop((section, model, name), value)])
        assert not changes, f"no such row: {changes}"
        text = io.StringIO()
        writer = csv.writer(text, lineterminator="\n")
        writer.writerows([["section", "model", "name", "value"], *rows])
        self.csv_path.write_text(text.getvalue(), encoding="utf-8", newline="\n")

    def stage1(self, purchases: Iterable[tuple[str, str, int]] = PURCHASES) -> str:
        """Run the real split builder on made-up purchases and return the run ID."""
        batch = gate_batch(purchases)
        frames = splits.StageOneFrames(None, None, batch.occasions)
        return build(self.cfg, batch.months, frames, [])[1]

    def use_fits(
        self, fits: list[gate.GateFit] | None = None, *, before: Callable[[], object] | None = None
    ) -> None:
        """Put made-up fits in place of the slow ones; `before` runs first."""
        made_up = exact_fits(self.published) if fits is None else fits

        def stand_in(data: object) -> list[gate.GateFit]:
            if before is not None:
                before()
            return made_up

        self.monkeypatch.setattr(gate, "_python_fits", stand_in)

    def run(self) -> gate.GateResult:
        """Run the gate and keep what it prints in `lines`."""
        self.lines.clear()
        return gate.run_gate(self.cfg, config_dir=self.config_dir, show=self.lines.append)

    def require(self) -> gate.GatePass:
        """Ask for the pass, as a research fit does."""
        return gate.require_gate(config_dir=self.config_dir)

    def query(self, sql: str, *values: object) -> list[tuple]:
        """Return the rows of a query on the main file, read-only."""
        with closing(db.connect(self.main_path, readonly=True)) as conn:
            return conn.execute(sql, values).fetchall()

    def count(self, table: str) -> int:
        """Return how many rows a table of the main file holds, 0 when it does not exist."""
        try:
            return self.query(f"SELECT count(*) FROM {table}")[0][0]  # noqa: S608
        except sqlite3.OperationalError:
            return 0

    def execute(self, sql: str, *values: object) -> None:
        """Run one statement on the main file outside the pipeline, as a person could."""
        with closing(db.connect(self.main_path, readonly=False)) as conn:
            conn.execute(sql, values)


def make_world(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, *, made_up: bool = True
) -> GateWorld:
    """Build the temporary repository; `data_dirs` must already point at temporary folders.

    With `made_up`, it also holds a made-up R result, made-up fits and a small CDNOW main file.
    Without, it holds what the real repository holds, and the caller adds the data.
    """
    root = tmp_path / "repo"
    shutil.copytree(
        REPO / "src" / "clvpipe",
        root / "src" / "clvpipe",
        ignore=shutil.ignore_patterns("__pycache__"),
    )
    shutil.copytree(REPO / "config", root / "config")
    shutil.copy(REPO / "pyproject.toml", root / "pyproject.toml")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setattr(paths, "repo_root", lambda: root)
    cfg = config.load_dataset_config("cdnow", root / "config")
    world = GateWorld(root=root, monkeypatch=monkeypatch, cfg=cfg)
    world.git("init", "-q")
    for name, value in (("user.name", "test"), ("user.email", "test@example.invalid")):
        world.git("config", name, value)
    if made_up:
        world.write_btydplus()
    world.commit()
    if made_up:
        world.stage1()
        world.use_fits()
    return world
