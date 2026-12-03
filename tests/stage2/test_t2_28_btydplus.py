"""T2.28: the saved R result agrees with `fit_mle` and with the published values."""

from __future__ import annotations

import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml
from helpers.gate import PARAMS

from clvpipe.core import paths
from clvpipe.core.config import load_dataset_config
from clvpipe.core.errors import ConfigError
from clvpipe.stage1.features import rfm_t
from clvpipe.stage1.loaders import cdnow
from clvpipe.stage2 import gate
from clvpipe.stage2.likelihoods import fit_mle


@pytest.fixture
def cdnow_file() -> Path:
    """Return the downloaded CDNOW sample, found before the data folder is replaced."""
    try:
        sources = paths.raw_paths(load_dataset_config("cdnow"))
    except ConfigError as exc:
        pytest.skip(f"CDNOW public data folder is unavailable: {exc}")
    if len(sources) != 1 or not sources[0].is_file():
        pytest.skip("CDNOW public data is unavailable")
    return sources[0]


@pytest.mark.public_data
def test_t2_28_btydplus_estimates_within_1pct_of_fit_mle(cdnow_file, request) -> None:
    dirs = request.getfixturevalue("data_dirs")
    cfg = load_dataset_config("cdnow")
    target = dirs.data / cfg.files[0].path
    target.parent.mkdir(parents=True)
    shutil.copy(cdnow_file, target)
    occasions = cdnow.load(cfg).occasions
    data = rfm_t(occasions, pd.Timestamp("1997-09-30"), minor_unit_exp=cfg.minor_unit_exp)

    for saved in gate.read_btydplus(cfg):
        own = fit_mle(saved.model, data, gate.STARTS[saved.model])
        assert own["converged"] is True
        for name in PARAMS[saved.model]:
            assert saved.params[name] == pytest.approx(own["params"][name], rel=0.01)


def test_s2_1c_saved_btydplus_result_passes_the_published_limits() -> None:
    cfg = load_dataset_config("cdnow")
    constants = paths.repo_root() / "config" / "constants" / "published.yaml"
    published = yaml.safe_load(constants.read_text(encoding="utf-8"))["cdnow"]
    rows = gate.compare(gate.read_btydplus(cfg), published)
    assert len(rows) == 10
    assert [(row.model, row.param) for row in rows if not row.passed] == []
