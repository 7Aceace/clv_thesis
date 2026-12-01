"""T1.25, the orii_bench part: the raw row count of the clustering benchmark cut (D1.16).

The count is reported beside the 541,909 rows that Kumar cites for the one-year Online Retail
file. orii_bench reads the "Year 2010-2011" sheet of Online Retail II, which holds 541,910 rows,
all inside the cut of 1 December 2010 to 9 December 2011 (SD-79). The test reads the
downloaded file (marker `public_data`), linked or copied into a temporary data folder so the
dataset key is written there, and skips with a message when the file is absent.
"""

from __future__ import annotations

import os
import shutil
from datetime import date
from pathlib import Path

import pytest

from clvpipe.core.config import load_dataset_config
from clvpipe.stage1 import months
from clvpipe.stage1.loaders import online_retail_ii as orii

SOURCE = "public/online_retail_ii/raw/online_retail_II.xlsx"
_REAL = Path(os.environ.get("CLV_DATA_DIR", str(Path.home() / "thesis-data"))) / SOURCE
KUMAR_ROWS = 541_909


@pytest.fixture
def real_file(data_dirs) -> Path:
    if not _REAL.is_file():
        pytest.skip(f"Online Retail II is not downloaded: {_REAL}")
    target = data_dirs.data / SOURCE
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.symlink_to(_REAL)
    except OSError:
        shutil.copyfile(_REAL, target)
    return target


@pytest.mark.public_data
@pytest.mark.slow
def test_t1_25_orii_bench_row_count_beside_kumar(real_file) -> None:
    cfg = load_dataset_config("orii_bench")
    batch = orii.load(cfg)
    assert len(batch.frame) == 541_910
    assert batch.rows_outside_cut == 0
    # One row more than Kumar's one-year file; the note and the S1.9a report name the gap.
    assert len(batch.frame) - KUMAR_ROWS == 1
    # The cut covers 2010-12-01 to 2011-12-09: twelve complete months and no tier (SD-82).
    cov = months.coverage(cfg, months.observed_dates(batch.frame))
    info = months.months_info(cov, cfg.timezone, role=cfg.role)
    assert (cov.start, cov.end) == (date(2010, 12, 1), date(2011, 12, 9))
    assert (info.L, info.tier) == (12, "none")
