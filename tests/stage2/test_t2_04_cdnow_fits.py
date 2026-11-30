from __future__ import annotations

import os
from pathlib import Path

import pandas as pd
import pytest
import yaml

from clvpipe.stage2.fit import fit_mle


def _cdnow_calibration_frame(path: Path) -> pd.DataFrame:
    """Build the published 39-week CDNOW calibration summaries from the raw sample."""
    raw = pd.read_csv(path, sep=r"\s+", header=None, dtype=str, engine="python")
    if raw.shape[1] == 5:
        customer_key, date_value = raw.iloc[:, 1], raw.iloc[:, 2]
    elif raw.shape[1] == 4:
        customer_key, date_value = raw.iloc[:, 0], raw.iloc[:, 1]
    else:
        raise ValueError(f"CDNOW file has {raw.shape[1]} columns; expected 4 or 5")

    orders = pd.DataFrame(
        {
            "customer_key": customer_key.str.strip(),
            "date": pd.to_datetime(date_value, format="%Y%m%d", errors="raise"),
        }
    )
    calibration_end = pd.Timestamp("1997-09-30")
    grouped = (
        orders.loc[orders["date"] <= calibration_end]
        .groupby("customer_key", sort=True)["date"]
        .agg(first="min", last="max", occasions="nunique")
    )
    return pd.DataFrame(
        {
            "x": grouped["occasions"].to_numpy() - 1,
            "t_x": (grouped["last"] - grouped["first"]).dt.days.to_numpy() / 7.0,
            "t_cal": (calibration_end - grouped["first"]).dt.days.to_numpy() / 7.0,
        }
    )


def _cdnow_sample_path() -> Path:
    if os.getenv("CLV_CDNOW_SAMPLE"):
        return Path(os.environ["CLV_CDNOW_SAMPLE"])
    candidates = (
        Path.home() / "Documents" / "Thesis" / "thesis-data" / "public" / "CDNOW_sample.txt",
        Path.home() / "thesis-data" / "public" / "CDNOW_sample.txt",
        Path.home() / "thesis-data" / "public" / "cdnow" / "CDNOW_sample.txt",
    )
    for path in candidates:
        if path.is_file():
            return path
    return candidates[0]


@pytest.mark.public_data
def test_t2_04_cdnow_flat_prior_fits_match_published_parameters() -> None:
    path = _cdnow_sample_path()
    if not path.is_file():
        pytest.skip(f"CDNOW public data is unavailable: {path}")

    published_path = Path(__file__).parents[2] / "config" / "constants" / "published.yaml"
    published = yaml.safe_load(published_path.read_text(encoding="utf-8"))["cdnow"]
    data = _cdnow_calibration_frame(path)

    cases = [
        (
            "pareto_nbd",
            published["pareto_nbd"],
            [
                {"r": 0.5533, "alpha": 10.5773, "s": 0.6064, "beta": 11.6736},
                {"r": 0.45, "alpha": 9.0, "s": 0.7, "beta": 12.0},
            ],
        ),
        (
            "bg_nbd",
            published["bg_nbd"],
            [
                {"r": 0.243, "alpha": 4.414, "a": 0.793, "b": 2.426},
                {"r": 0.30, "alpha": 5.0, "a": 1.0, "b": 3.0},
            ],
        ),
    ]

    tolerance = published["parameter_tolerance_relative"]
    for model, published_model, starts in cases:
        fit = fit_mle(model, data, starts)
        assert fit["converged"] is True
        assert len(fit["starts"]) == len(starts)
        for name in starts[0]:
            assert fit["params"][name] == pytest.approx(
                published_model[name],
                rel=tolerance,
            )
