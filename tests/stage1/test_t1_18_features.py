"""T1.18: RFM-T statistics agree with the documented equations."""

from __future__ import annotations

import pandas as pd

from clvpipe.stage1.features import rfm_t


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
    result = rfm_t(occasions, "2024-06-30")
    alpha = result.set_index("customer_key").loc["syn_alpha"]
    beta = result.set_index("customer_key").loc["syn_beta"]

    assert alpha["x"] == 1
    assert alpha["t_x"] == 8.0
    assert alpha["t_cal"] == 24.571428571428573
    assert alpha["m_x_amt"] == 400.0
    assert alpha["v1_amt"] == 700.0
    assert alpha["recency_conv"] == 16.571428571428573
    assert alpha["frequency_conv"] == 2
    assert alpha["monetary_conv"] == 550.0
    assert alpha["y"] == 0

    assert beta["x"] == 0
    assert beta["t_x"] == 0.0
    assert beta["m_x_amt"] == 0.0
    assert beta["frequency_conv"] == 1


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
    result = rfm_t(occasions, "2024-01-31", "2024-02-29")

    assert result["customer_key"].tolist() == ["a"]
    assert result.loc[0, "y"] == 1
