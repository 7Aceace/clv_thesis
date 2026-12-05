"""Fixtures shared by the Stage 1 tests.

`orii_real_file` and `pakistan_real_file` place a downloaded public file in the temporary data
folder of `data_dirs`, linked or copied, so the dataset key is written there and never beside
the real file. T1.23 and T1.25 read the Online Retail II workbook, and T1.24 the Pakistan CSV,
under the marker `public_data`; without the file they skip with a message, as CONTRIBUTING
Section 5 asks. The message names the file by its path inside the data folder, never by its
full path, which holds the home folder and so the machine's username (SD-106).
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

ORII_SOURCE = "public/online_retail_ii/raw/online_retail_II.xlsx"
PAKISTAN_SOURCE = "public/pakistan/raw/Pakistan Largest Ecommerce Dataset.csv"
_DATA_DIR = Path(os.environ.get("CLV_DATA_DIR", str(Path.home() / "thesis-data")))
ORII_REAL = _DATA_DIR / ORII_SOURCE
PAKISTAN_REAL = _DATA_DIR / PAKISTAN_SOURCE


def _place(real: Path, source: str, data_dirs, name: str) -> Path:
    """Link or copy a downloaded public file into the temporary data folder, or skip.

    The skip message gives `source`, the path inside the data folder, and not `real`, whose
    home folder holds the username (SD-106; CONTRIBUTING Section 5).
    """
    if not real.is_file():
        pytest.skip(
            f"{name} is not downloaded: {source} under the data folder"
            " (CLV_DATA_DIR, default ~/thesis-data)"
        )
    target = data_dirs.data / source
    target.parent.mkdir(parents=True, exist_ok=True)
    try:
        target.symlink_to(real)
    except OSError:
        shutil.copyfile(real, target)
    return target


@pytest.fixture
def orii_real_file(data_dirs) -> Path:
    """Place the downloaded Online Retail II workbook in the temporary data folder, or skip."""
    return _place(ORII_REAL, ORII_SOURCE, data_dirs, "Online Retail II")


@pytest.fixture
def pakistan_real_file(data_dirs) -> Path:
    """Place the downloaded Pakistan CSV in the temporary data folder, or skip (T1.24)."""
    return _place(PAKISTAN_REAL, PAKISTAN_SOURCE, data_dirs, "The Pakistan dataset")
