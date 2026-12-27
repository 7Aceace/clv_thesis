"""Finished synthetic Stage 1 runs with their trace files, for the tests of the Data trace page
and of the traces on the Pipeline run page (UI-19; UI-21 (3) to (6)).

Every value is synthetic. The trace files are written by `clvpipe.trace.commands.run_step`,
the function behind `python -m clvpipe trace <step>`, so a test of the viewer never depends on
the viewer to make its input.
"""

from __future__ import annotations

import html
import re
import shutil
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest
from streamlit import config as st_config
from streamlit.testing.v1 import AppTest

from clvpipe.core import config, paths, registry
from clvpipe.stage1 import pipeline
from clvpipe.trace import commands
from clvpipe.trace.model import Trace
from helpers.runs import synthetic_export

COMMIT = "0123456789abcdef0123456789abcdef01234567"
FAKE = registry.GitState(commit=COMMIT, dirty=False)
LOCAL_OPTIONS = (("server.address", "127.0.0.1"), ("browser.gatherUsageStats", False))
HEX64 = re.compile(r"[0-9A-Fa-f]{64}")
_TAG = re.compile(r"<[^>]+>")


@contextmanager
def folders(run: SimpleNamespace) -> Iterator[pytest.MonkeyPatch]:
    """The data and secrets folders of `run`, with a fixed commit, for as long as it lasts."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("CLV_DATA_DIR", str(run.data))
        patch.setenv("CLV_SECRETS_DIR", str(run.secrets))
        patch.delenv("CLV_CUSTODIAN", raising=False)
        patch.setattr(registry, "git_state", lambda: FAKE)
        yield patch


@contextmanager
def local_server() -> Iterator[None]:
    """The server options the viewer requires before it draws (UI-9)."""
    saved = [(name, st_config.get_option(name)) for name, _ in LOCAL_OPTIONS]
    for name, value in LOCAL_OPTIONS:
        st_config.set_option(name, value)
    try:
        yield
    finally:
        for name, value in saved:
            st_config.set_option(name, value)


def finished_run(base: Path, seed: int = 7, *, traces: bool = True) -> SimpleNamespace:
    """Build the synthetic export from `seed`, run Stage 1 on it and write every trace step.

    Returns the folders, the run ID, the trace folder of the run and the config.
    """
    run = SimpleNamespace(data=base / "data", secrets=base / "secrets")
    run.data.mkdir(parents=True)
    with folders(run):
        synthetic_export(run.data, seed)
        cfg = config.load_dataset_config("synthetic")
        outcome = pipeline.run(cfg, seed=cfg.seed)
        run.cfg = cfg
        run.run_id = outcome.run_id
        run.folder = paths.reports_dir(cfg) / "trace" / outcome.run_id
        if traces:
            for step in commands.STAGE1_STEPS:
                commands.run_step(cfg, step)
    return run


def copy_run(run: SimpleNamespace, base: Path) -> SimpleNamespace:
    """A copy of `run` in `base`, which a test may change; Stage 1 records relative paths."""
    shutil.copytree(run.data, base / "data")
    if run.secrets.exists():  # the synthetic key is kept in the data folder
        shutil.copytree(run.secrets, base / "secrets")
    copied = SimpleNamespace(**vars(run))
    copied.data, copied.secrets = base / "data", base / "secrets"
    copied.folder = base / "data" / run.folder.relative_to(run.data)
    return copied


def read_trace(path: Path) -> Trace:
    return Trace.from_json(path.read_bytes())


def write_trace(path: Path, trace: Trace) -> None:
    path.write_bytes(trace.to_json())


def plain(text: object) -> str:
    """Markdown or HTML as the reader sees it: no tags, entities read."""
    return html.unescape(_TAG.sub(" ", str(text)))


def screen_text(at: AppTest) -> str:
    """Every text of the page: markdown, code, messages, labels and table cells."""
    parts: list[str] = []
    for kind in ("markdown", "caption", "code", "error", "info", "warning", "success"):
        parts += [plain(e.value) for e in at.get(kind)]
    parts += [str(e.label) for e in at.button]
    parts += [str(e.label) for e in at.expander]
    parts += [str(e.proto.label) for e in at.get("download_button")]
    parts += [t.value.to_string() for t in at.table]
    return "\n".join(parts)


def table_text(rows: object) -> list[list[str]]:
    """Rows of a trace table as the page shows them: each cell as text, a missing one empty."""
    return [["" if cell is None else str(cell) for cell in row] for row in rows]  # type: ignore[attr-defined]
