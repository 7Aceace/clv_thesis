"""Fixtures shared by the Stage 1 tests.

`orii_real_file` places the downloaded Online Retail II workbook in the temporary data folder
of `data_dirs`, linked or copied, so the dataset key is written there and never beside the
real file. T1.23 and T1.25 read it under the marker `public_data`; without the file they skip
with a message, as CONTRIBUTING Section 5 asks.
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

ORII_SOURCE = "public/online_retail_ii/raw/online_retail_II.xlsx"
ORII_REAL = Path(os.environ.get("CLV_DATA_DIR", str(Path.home() / "thesis-data"))) / ORII_SOURCE


@pytest.fixture
def orii_real_file(data_dirs) -> Path:
    """Place the downloaded Online Retail II workbook in the temporary data folder, or skip."""
    if not ORII_REAL.is_file():
        pytest.skip(f"Online Retail II is not downloaded: {ORII_REAL}")
    target = data_dirs.data / ORII_SOURCE
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.symlink_to(ORII_REAL)
    except OSError:
        shutil.copyfile(ORII_REAL, target)
    return target
