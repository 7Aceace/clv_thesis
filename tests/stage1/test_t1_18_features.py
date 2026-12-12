"""T1.18: RFM-T statistics agree with the documented equations."""

from __future__ import annotations

import pandas as pd
import pytest

from clvpipe.core.errors import IntegrityFailure
from clvpipe.stage1 import features
from clvpipe.stage1.features import rfm_t, rfm_t_reference


def test_t1_18_worked_example() -> None:
    """Compute the syn_alpha and syn_beta examples from the Stage 1 walkthrough.

    Basis: Equations 2, 3, 11 to 14; Table 3.5.
    """
    occasions = pd.DataFrame(
        {
            "customer_key": ["syn_alpha", "syn_alpha", "syn_beta"],
            "occasion_date": ["2024-01-10", "2024-03-06", "2024-02-14"],
            "value_minor": [70000, 40000, 120000],
        }
    )
    result = rfm_t(occasions, "2024-06-30", minor_unit_exp=2)
    alpha = result.set_index("customer_key").loc["syn_alpha"]
    beta = result.set_index("customer_key").loc["syn_beta"]

    assert alpha["x"] == 1
    assert alpha["t_x"] == 8.0
    assert alpha["t_cal"] == pytest.approx(24.571428571428573, abs=1e-9, rel=0)
    assert alpha["m_x_amt"] == pytest.approx(400.0, abs=1e-9, rel=0)
    assert alpha["v1_amt"] == pytest.approx(700.0, abs=1e-9, rel=0)
    assert alpha["recency_conv"] == pytest.approx(16.571428571428573, abs=1e-9, rel=0)
    assert alpha["frequency_conv"] == 2
    assert alpha["monetary_conv"] == pytest.approx(550.0, abs=1e-9, rel=0)
    assert "y" not in result

    assert beta["x"] == 0
    assert beta["t_x"] == pytest.approx(0.0, abs=1e-9, rel=0)
    assert beta["t_cal"] == pytest.approx(19.571428571428573, abs=1e-9, rel=0)
    assert beta["m_x_amt"] == pytest.approx(0.0, abs=1e-9, rel=0)
    assert beta["v1_amt"] == pytest.approx(1200.0, abs=1e-9, rel=0)
    assert beta["recency_conv"] == pytest.approx(19.571428571428573, abs=1e-9, rel=0)
    assert beta["frequency_conv"] == 1
    assert beta["monetary_conv"] == pytest.approx(1200.0, abs=1e-9, rel=0)


def test_t1_18_counts_only_existing_customers_in_holdout() -> None:
    """Exclude customers first observed after calibration and count existing customers.

    Basis: Table 3.5; T1.18.
    """
    occasions = pd.DataFrame(
        {
            "customer_key": ["a", "a", "new"],
            "occasion_date": ["2024-01-01", "2024-02-01", "2024-02-01"],
            "value_minor": [100, 200, 300],
        }
    )
    result = rfm_t(occasions, "2024-01-31", "2024-02-29", minor_unit_exp=2)

    assert result["customer_key"].tolist() == ["a"]
    assert result.loc[0, "y"] == 1


def test_t1_18_independent_matches_library() -> None:
    """Compare independent RFM-T values with PyMC-Marketing to 1e-9.

    The single same-day row represents already-collapsed source lines; the extra column is ignored.
    """
    occasions = pd.DataFrame(
        {
            "customer_key": [
                "repeat",
                "repeat",
                "repeat",
                "repeat",
                "single-zero",
                "same-day",
                "new",
            ],
            "occasion_date": [
                "2024-01-01",
                "2024-01-15",
                "2024-01-31",
                "2024-02-01",
                "2024-01-31",
                "2024-01-15",
                "2024-02-05",
            ],
            "value_minor": [10000, 2500, 4000, 3000, 0, 5000, 3000],
            "source_line_count": [1, 1, 1, 1, 1, 2, 1],
        }
    )
    independent = rfm_t(occasions, "2024-01-31", "2024-02-10", minor_unit_exp=0).set_index(
        "customer_key"
    )
    library = rfm_t_reference(occasions, "2024-01-31", "2024-02-10", minor_unit_exp=0).set_index(
        "customer_key"
    )

    assert (
        independent.index.tolist()
        == library.index.tolist()
        == [
            "repeat",
            "same-day",
            "single-zero",
        ]
    )
    assert independent.loc["repeat", "x"] == 2
    assert independent.loc["repeat", "y"] == 1
    assert independent.loc["single-zero", "x"] == 0
    assert independent.loc["single-zero", "v1_amt"] == 0
    assert independent.loc["single-zero", "monetary_conv"] == 0
    assert independent.loc["same-day", "x"] == 0
    assert independent["frequency_conv"].dtype == "int64"
    assert "source_line_count" not in independent

    calibration_total = (
        occasions.loc[occasions["occasion_date"] <= "2024-01-31"]
        .groupby("customer_key")["value_minor"]
        .sum()
    )
    library_v1_amt = calibration_total - library["x"] * library["m_x_amt"]
    for column in ("x", "t_x", "t_cal", "m_x_amt", "y"):
        assert independent[column].to_numpy() == pytest.approx(
            library[column].to_numpy(), abs=1e-9, rel=0
        )
    assert independent["v1_amt"].to_numpy() == pytest.approx(
        library_v1_amt.to_numpy(), abs=1e-9, rel=0
    )


def test_t1_18_independent_library_mismatch_raises_integrity_failure(monkeypatch) -> None:
    occasions = pd.DataFrame(
        {
            "customer_key": ["a", "a"],
            "occasion_date": ["2024-01-01", "2024-01-15"],
            "value_minor": [100, 200],
        }
    )
    original = features._library_rfm_t

    def mismatched_library(*args, **kwargs):
        result = original(*args, **kwargs)
        result.loc[0, "x"] += 1
        return result

    monkeypatch.setattr(features, "_library_rfm_t", mismatched_library)
    with pytest.raises(IntegrityFailure, match="rfm_t_library_crosscheck"):
        rfm_t(occasions, "2024-01-31", minor_unit_exp=2)


def test_t1_18_large_amounts_pass_the_cross_check() -> None:
    """About 12.6 million PHP over five purchases: rounding alone exceeds an absolute 1e-9."""
    occasions = pd.DataFrame(
        {
            "customer_key": ["a"] * 5,
            "occasion_date": pd.date_range("2024-01-01", periods=5, freq="7D"),
            "value_minor": [110573244, 266510501, 365286955, 285465133, 229561872],
        }
    )
    result = rfm_t(occasions, "2024-12-31", minor_unit_exp=2).set_index("customer_key")
    assert result.loc["a", "v1_amt"] == pytest.approx(1105732.44, abs=1e-9, rel=0)
    assert result.loc["a", "m_x_amt"] == pytest.approx(
        (266510501 + 365286955 + 285465133 + 229561872) / 4 / 100, rel=1e-12
    )


@pytest.mark.parametrize(
    ("value_minor", "shift"),
    [
        ([100, 200], 2e-9),  # a small amount still needs an absolute 1e-9
        ([500_000_000, 700_000_000], 0.01),  # 7 million: 0.01 is 1.4e-9 relative, still refused
    ],
)
def test_t1_18_real_disagreements_still_fail(monkeypatch, value_minor, shift) -> None:
    occasions = pd.DataFrame(
        {
            "customer_key": ["a", "a"],
            "occasion_date": ["2024-01-01", "2024-01-15"],
            "value_minor": value_minor,
        }
    )
    original = features._library_rfm_t

    def shifted_library(*args, **kwargs):
        result = original(*args, **kwargs)
        result["m_x_amt"] = result["m_x_amt"] + shift
        return result

    monkeypatch.setattr(features, "_library_rfm_t", shifted_library)
    with pytest.raises(IntegrityFailure, match="m_x_amt by more than 1e-9 \\(relative above 1\\)"):
        rfm_t(occasions, "2024-01-31", minor_unit_exp=2)


@pytest.mark.parametrize("column", ["x", "t_x", "t_cal"])
def test_t1_18_counts_and_weeks_keep_the_absolute_tolerance(monkeypatch, column) -> None:
    """1.5e-9 is refused on a count of 2 and on weeks above 4: no relative reading there."""
    occasions = pd.DataFrame(
        {
            "customer_key": ["a"] * 3,
            "occasion_date": ["2024-01-01", "2024-01-15", "2024-01-29"],
            "value_minor": [100, 200, 300],
        }
    )
    original = features._library_rfm_t

    def shifted_library(*args, **kwargs):
        result = original(*args, **kwargs)
        assert result.loc[0, column] >= 2
        result[column] = result[column] + 1.5e-9
        return result

    monkeypatch.setattr(features, "_library_rfm_t", shifted_library)
    with pytest.raises(IntegrityFailure, match=f"{column} by more than 1e-9 \\(absolute\\)"):
        rfm_t(occasions, "2024-01-31", minor_unit_exp=2)


def test_t1_18_a_window_near_300_weeks_keeps_the_absolute_tolerance(monkeypatch) -> None:
    """2e-9 on a `t_cal` of 300 weeks is refused; a relative reading would allow 3e-7."""
    occasions = pd.DataFrame(
        {
            "customer_key": ["a", "a"],
            "occasion_date": ["2020-07-01", "2020-07-15"],
            "value_minor": [100, 200],
        }
    )
    calib_end = pd.Timestamp("2020-07-01") + pd.Timedelta(weeks=300)
    assert rfm_t(occasions, calib_end, minor_unit_exp=2).loc[0, "t_cal"] == 300
    original = features._library_rfm_t

    def shifted_library(*args, **kwargs):
        result = original(*args, **kwargs)
        result["t_cal"] = result["t_cal"] + 2e-9
        return result

    monkeypatch.setattr(features, "_library_rfm_t", shifted_library)
    with pytest.raises(IntegrityFailure, match="t_cal by more than 1e-9 \\(absolute\\)"):
        rfm_t(occasions, calib_end, minor_unit_exp=2)


def test_t1_18_rejects_negative_value_minor() -> None:
    occasions = pd.DataFrame(
        {
            "customer_key": ["a"],
            "occasion_date": ["2024-01-01"],
            "value_minor": [-1],
        }
    )

    with pytest.raises(ValueError, match="non-negative value_minor"):
        rfm_t(occasions, "2024-01-31", minor_unit_exp=2)


def test_t1_18_minor_unit_exponent_zero() -> None:
    """Scale zero-decimal currency values without applying a default cents divisor."""
    occasions = pd.DataFrame(
        {
            "customer_key": ["a", "a"],
            "occasion_date": ["2024-01-01", "2024-01-08"],
            "value_minor": [70000, 40000],
        }
    )
    result = rfm_t(occasions, "2024-01-31", minor_unit_exp=0).iloc[0]

    assert result["m_x_amt"] == pytest.approx(40000.0, abs=1e-9, rel=0)
    assert result["v1_amt"] == pytest.approx(70000.0, abs=1e-9, rel=0)
    assert result["monetary_conv"] == pytest.approx(55000.0, abs=1e-9, rel=0)


def test_t1_18_empty_holdout_and_empty_calibration_shapes() -> None:
    """Omit y without a holdout and preserve typed columns for empty calibration."""
    calibration_occasions = pd.DataFrame(
        {
            "customer_key": ["a"],
            "occasion_date": ["2024-01-01"],
            "value_minor": [100],
        }
    )
    occasions = pd.DataFrame(
        {
            "customer_key": ["a"],
            "occasion_date": ["2024-02-01"],
            "value_minor": [100],
        }
    )
    no_holdout = rfm_t(occasions, "2024-01-31", minor_unit_exp=2)
    empty_holdout = rfm_t(calibration_occasions, "2024-01-31", "2024-02-01", minor_unit_exp=2)
    empty_calibration = rfm_t(occasions, "2024-01-31", "2024-02-01", minor_unit_exp=2)
    empty_library_calibration = rfm_t_reference(
        occasions, "2024-01-31", "2024-02-01", minor_unit_exp=2
    )

    assert "y" not in no_holdout
    assert empty_holdout.loc[0, "y"] == 0
    assert empty_calibration["x"].dtype == "int64"
    assert empty_calibration["frequency_conv"].dtype == "int64"
    assert empty_calibration["y"].dtype == "int64"
    assert empty_calibration["t_cal"].dtype == "float64"
    assert empty_library_calibration["x"].dtype == "int64"
    assert empty_library_calibration["y"].dtype == "int64"
    assert empty_library_calibration["t_cal"].dtype == "float64"
