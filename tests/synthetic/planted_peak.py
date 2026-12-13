"""Seeded long-tier purchase histories with and without a planted November and December peak.

T2.23 needs two exports that differ only in the peak: one whose purchase rate doubles in
November and December of every year, and a stationary one. Both follow the Pareto/NBD story
of Section 3.1.4: each customer buys at a rate lambda drawn from Gamma(r, alpha) while alive,
and stays alive for an exponential lifetime with a rate mu drawn from Gamma(s, beta). Only the
purchase rate carries the peak, so a stationary model fitted on the history underpredicts the
peak months and predicts the whole year about right.

``build(seed, peak=...)`` returns the occasions as Stage 1 hands them to the statistics: one
row per customer-day with ``customer_key``, ``occasion_date`` and ``value_minor`` (Stage 1
FRAMES Section 5). The same seed gives the same customers, first purchases, rates and
lifetimes with and without the peak. Every value is made up at test time; nothing is
written to disk.

Basis: thesis 3.1.4, 3.2.5, 3.2.9; Stage 2 SPEC 4.7 and T2.23; H-28 (exports built inside
the test).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

FIRST_DAY = date(2021, 1, 1)
LAST_DAY = date(2023, 12, 31)  # 36 complete months: the long tier (Stage 1 SPEC 4.7)
LAST_FIRST_PURCHASE = date(2022, 6, 30)  # every customer is in the reporting calibration
PEAK_MONTHS = (11, 12)


@dataclass(frozen=True)
class Population:
    """The Pareto/NBD parameters of the simulated customers, in weeks."""

    customers: int = 4000
    r: float = 0.75
    alpha: float = 5.0
    s: float = 0.6
    beta: float = 30.0


def _multiplier(day: date, peak: float) -> float:
    return peak if day.month in PEAK_MONTHS else 1.0


def build(seed: int, *, peak: float = 2.0, population: Population | None = None) -> pd.DataFrame:
    """Return the occasions of one simulated export, ordered by customer and date.

    ``peak`` multiplies the purchase rate on every day of November and December; 1.0 gives
    the stationary export. Purchases follow a Poisson process thinned from the peak rate, so
    the rate outside the peak months is the same in both exports. Purchases on one day are
    one occasion, as Stage 1 counts them (D1.7).
    """
    if peak < 1.0:
        raise ValueError("peak must be at least 1.0")
    pop = population or Population()
    rng = np.random.default_rng(seed)
    n = pop.customers
    first_offsets = rng.integers(0, (LAST_FIRST_PURCHASE - FIRST_DAY).days + 1, size=n)
    rates = rng.gamma(pop.r, 1.0 / pop.alpha, size=n)  # purchases per week
    dropouts = np.maximum(rng.gamma(pop.s, 1.0 / pop.beta, size=n), 1e-12)  # per week
    lifetimes = rng.exponential(1.0 / dropouts)  # weeks
    horizon = (LAST_DAY - FIRST_DAY).days + 1

    rows: list[tuple[str, date, int]] = []
    for index in range(n):
        key = hashlib.sha256(f"planted_peak_{index}".encode()).hexdigest()
        first = FIRST_DAY + timedelta(days=int(first_offsets[index]))
        days = {first}
        end = min(first_offsets[index] + lifetimes[index] * 7.0, float(horizon))
        clock = float(first_offsets[index])
        top = rates[index] * peak / 7.0  # per day, the highest rate of the year
        while top > 0:
            clock += rng.exponential(1.0 / top)
            if clock >= end:
                break
            day = FIRST_DAY + timedelta(days=int(clock))
            if rng.random() < _multiplier(day, peak) / peak:
                days.add(day)
        rows.extend((key, day, 10_000 + 100 * (index % 7)) for day in sorted(days))
    frame = pd.DataFrame(rows, columns=["customer_key", "occasion_date", "value_minor"])
    frame["occasion_date"] = pd.to_datetime(frame["occasion_date"])
    return frame.sort_values(["customer_key", "occasion_date"], ignore_index=True)


def order_header(occasions: pd.DataFrame) -> pd.DataFrame:
    """Return one order per occasion, as the order-header frame that P is counted from."""
    return pd.DataFrame(
        {
            "order_id": [f"pp{number:07d}" for number in range(len(occasions))],
            "customer_key": occasions["customer_key"].to_numpy(),
            "order_date": occasions["occasion_date"].dt.strftime("%Y-%m-%d").to_numpy(),
        }
    )
