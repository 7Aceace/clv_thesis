"""The seasonality gap of the adversarial split, after the freeze (S2.5).

A stationary model forecasts each month of the peak window P from the adversarial cutoff, and
the forecast is compared with the occasions that happened. The same ratio of actual to
expected purchases over the whole reporting holdout is the yardstick; the gap of a month is
its ratio minus that one. The direction is known before the run (a stationary model
underpredicts a peak); the run measures the size of the miss for the calendar layer of
Stage 4.

Pure functions compute the table from frames, so T2.22 and T2.23 test the arithmetic without
a database. `run_seasonality_gap` reads the frozen model and the windows from the main file,
the sealed rows only through `stage2.holdout`, refits the frozen family when the adversarial
calibration is not the reporting one, writes the `seasonality_gap` rows and an
aggregate-only report. Like the S2.4b reporting run, it runs only on a clean tree at the
commit recorded in the freeze row.
"""

from __future__ import annotations

import json
import logging
import math
import sqlite3
from collections.abc import Mapping, Sequence
from contextlib import closing, suppress
from dataclasses import asdict, dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import TYPE_CHECKING

import numpy as np
import pandas as pd

from clvpipe.core import db, paths, registry
from clvpipe.core.errors import DirtyTreeError, IntegrityFailure
from clvpipe.stage1.report import _redacted
from clvpipe.stage2 import gate, holdout, research
from clvpipe.stage2.forecast import ForecastSplit, forecast_split
from clvpipe.stage2.likelihoods import (
    expected_y_bgnbd,
    expected_y_mbgnbd,
    expected_y_pareto_nbd,
)

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

log = logging.getLogger(__name__)

REPORT_PREFIX = "stage2_seasonality_run_"
SUM_TOLERANCE = 1e-9  # T2.22: the months add up to the whole holdout, relative
EXPECTED = {
    "pareto_nbd": (("r", "alpha", "s", "beta"), expected_y_pareto_nbd),
    "bg_nbd": (("r", "alpha", "a", "b"), expected_y_bgnbd),
    "mbg_nbd": (("r", "alpha", "a", "b"), expected_y_mbgnbd),
}
DIRECTION = (
    "A stationary model cannot represent a sale, so it is expected to underpredict the months"
    " of P. A month ratio above the reporting ratio (a positive gap) is that miss."
)

type DayLike = str | date | datetime | pd.Timestamp


@dataclass(frozen=True)
class MonthWindow:
    """One calendar month of P, with its bounds in weeks from the adversarial cutoff."""

    month: str
    first_day: date
    last_day: date
    t_start: float
    t_end: float


@dataclass(frozen=True)
class GapRow:
    """One row of `seasonality_gap` before it is stored."""

    split_id: str
    month: str
    actual: int
    expected: float
    ratio: float
    gap: float | None


@dataclass(frozen=True)
class GapTable:
    """The month rows of P, then the `all` row of the reporting holdout, with their totals."""

    rows: tuple[GapRow, ...]
    adversarial_expected: float
    adversarial_customers: int
    reporting_customers: int


@dataclass(frozen=True)
class SeasonalityResult:
    """The S2.5 run, its rows, the fits they name and the report files."""

    run_id: str
    rows: tuple[GapRow, ...]
    adversarial_fit_id: int
    reporting_fit_id: int
    reused_reporting_fit: bool
    report_json: Path
    report_markdown: Path


def _day(value: DayLike, name: str) -> date:
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is not None:
        raise ValueError(f"{name} must be a timezone-naive local date")
    return stamp.date()


def month_windows(
    calib_end: DayLike, holdout_start: DayLike, holdout_end: DayLike
) -> tuple[MonthWindow, ...]:
    """Return the calendar months of the adversarial holdout with their bounds in weeks.

    A month runs from the end of the day before its first day to the end of its last day,
    measured in weeks from the end of the cutoff day, so the months meet end to end and the
    last one ends at the holdout length of D2.7. Each month therefore holds exactly the
    occasions dated on its own days, as `y` counts them (S1.6), and the monthly expectations
    add up to the expectation over the whole holdout (T2.22). The holdout must start the day
    after the cutoff and consist of whole calendar months, as S1.7 builds it.

    Basis: 3.2.5; Stage 2 SPEC 4.7 step 2; D2.7; T2.22; decision 1 of S2.5.
    """
    cutoff = _day(calib_end, "calib_end")
    first = _day(holdout_start, "holdout_start")
    last = _day(holdout_end, "holdout_end")
    if first != cutoff + timedelta(days=1):
        raise ValueError("the adversarial holdout must start the day after the cutoff")
    if first.day != 1 or (last + timedelta(days=1)).day != 1 or last < first:
        raise ValueError("the adversarial holdout must be whole calendar months")
    months: list[MonthWindow] = []
    start = first
    while start <= last:
        end = (pd.Timestamp(start) + pd.offsets.MonthEnd(0)).date()
        months.append(
            MonthWindow(
                month=f"{start:%Y-%m}",
                first_day=start,
                last_day=end,
                t_start=(start - timedelta(days=1) - cutoff).days / 7.0,
                t_end=(end - cutoff).days / 7.0,
            )
        )
        start = end + timedelta(days=1)
    return tuple(months)


def _calibration_arrays(calibration: pd.DataFrame) -> tuple[np.ndarray, ...]:
    required = {"x", "t_x", "t_cal"}
    if not required.issubset(calibration.columns):
        raise ValueError("the calibration must contain x, t_x and t_cal")
    if calibration.empty:
        raise ValueError("the calibration must contain at least one customer")
    values = calibration.loc[:, ["x", "t_x", "t_cal"]].to_numpy(dtype=float)
    if not np.isfinite(values).all():
        raise ValueError("the calibration statistics must be finite")
    return tuple(values.T)


def expected_by_month(
    model: str,
    params: Mapping[str, float],
    calibration: pd.DataFrame,
    months: Sequence[MonthWindow],
) -> np.ndarray:
    """Return the expected occasions of all calibration customers in each month of P.

    Each customer's expectation for a month is E[Y(t_end)] - E[Y(t_start)] at the fitted
    parameters (Equations 5 and 6), with E[Y(0)] = 0; the sum over customers is the month's
    expectation. The same independent functions give the forecasts of S2.3a and S2.4b.

    Basis: 3.1.4, 3.1.5, Equations 5 and 6; Stage 2 SPEC 4.7 step 2; T2.22.
    """
    if model not in EXPECTED:
        raise ValueError("model must be 'pareto_nbd', 'bg_nbd', or 'mbg_nbd'")
    names, expected_fn = EXPECTED[model]
    if set(params) != set(names):
        raise ValueError(f"params for {model} must contain exactly: {', '.join(names)}")
    parameters = {name: float(params[name]) for name in names}
    if not all(math.isfinite(value) and value > 0 for value in parameters.values()):
        raise ValueError("fit parameters must be finite and positive")
    x, t_x, t_cal = _calibration_arrays(calibration)
    cumulative = [np.zeros_like(x)]
    for month in months:
        if month.t_end <= month.t_start:
            raise ValueError("each month must end after it starts")
        cumulative.append(
            np.asarray(
                expected_fn(**parameters, x=x, t_x=t_x, t_cal=t_cal, t=month.t_end), dtype=float
            )
        )
    stacked = np.vstack(cumulative)
    if not np.isfinite(stacked).all() or np.any(np.diff(stacked, axis=0) < -1e-12):
        raise ValueError("the model returned invalid expected purchases")
    return np.diff(stacked, axis=0).sum(axis=1)


def actual_by_month(
    occasions: pd.DataFrame, customers: Sequence[str] | pd.Series, months: Sequence[MonthWindow]
) -> np.ndarray:
    """Return the occasions of the calibration customers dated in each month of P.

    One `holdout_orders` row is one occasion (one customer-day, D1.7). Occasions of customers
    outside the calibration, such as new customers of the holdout, are not counted (D2.10).

    Basis: 3.2.5; Stage 2 SPEC 4.7 step 2; D1.7; D2.10.
    """
    if not {"customer_key", "occasion_date"}.issubset(occasions.columns):
        raise ValueError("occasions must contain customer_key and occasion_date")
    keys = set(customers)
    days = pd.to_datetime(occasions["occasion_date"], errors="raise").dt.date
    ours = occasions["customer_key"].isin(keys).to_numpy()
    counts = []
    for month in months:
        inside = ((days >= month.first_day) & (days <= month.last_day)).to_numpy()
        counts.append(int(np.count_nonzero(ours & inside)))
    return np.asarray(counts, dtype=np.int64)


def _ratio(actual: int, expected: float, what: str) -> float:
    """Return actual over expected purchases; refuse an expectation that is not positive.

    Basis: Stage 2 SPEC 4.7 step 3; Table 3.12 (`seasonality_gap.ratio`); T8 (`ratio = actual
    / expected`, `expected > 0`).
    """
    if not math.isfinite(expected) or expected <= 0:
        raise IntegrityFailure(
            "seasonality_gap", f"the expected purchases of {what} are not positive"
        )
    return actual / expected


def gap_table(
    model: str,
    *,
    adversarial: ForecastSplit,
    adversarial_params: Mapping[str, float],
    holdout_start: DayLike,
    occasions: pd.DataFrame,
    reporting: ForecastSplit,
    reporting_params: Mapping[str, float],
    reporting_actual: pd.DataFrame,
) -> GapTable:
    """Return the month rows of P and the `all` row of the reporting holdout.

    Month rows: actual and expected occasions of the adversarial calibration customers, their
    ratio, and the gap, the ratio minus the reporting ratio. The `all` row: the sum of `y`
    over the reporting holdout against the frozen model's forecast for the same customers,
    with no gap. The monthly expectations must add up to the whole-holdout forecast of
    `forecast_split` (T2.22). The monthly differences telescope to E[Y] at the end of the last
    month, so this check confirms the horizon; `month_windows` and its T2.22 partition test
    prove how the holdout is split between the months.

    Basis: 3.2.5, 3.2.9; Stage 2 SPEC 4.7 steps 2 and 3; Table 3.12; T2.22, T2.23; T8;
    decisions 1, 2 and 9 of S2.5.
    """
    months = month_windows(adversarial.calib_end, holdout_start, adversarial.holdout_end)
    calibration = adversarial.customer_calib
    expected = expected_by_month(model, adversarial_params, calibration, months)
    whole = float(
        forecast_split({"model": model, "params": dict(adversarial_params)}, adversarial)[
            "expected_txn"
        ].sum()
    )
    if abs(expected.sum() - whole) > SUM_TOLERANCE * max(1.0, abs(whole)):
        raise IntegrityFailure(
            "seasonality_gap", "the monthly expectations do not add up to the holdout (T2.22)"
        )
    actual = actual_by_month(occasions, calibration["customer_key"], months)

    if (
        not reporting.customer_calib["customer_key"]
        .reset_index(drop=True)
        .equals(reporting_actual["customer_key"].reset_index(drop=True))
    ):
        raise IntegrityFailure(
            "reporting_actual", "reporting holdout actuals must match the calibration customers"
        )
    reporting_expected = float(
        forecast_split({"model": model, "params": dict(reporting_params)}, reporting)[
            "expected_txn"
        ].sum()
    )
    reporting_total = int(reporting_actual["y"].sum())
    reporting_ratio = _ratio(reporting_total, reporting_expected, "the reporting holdout")

    rows = []
    for month, count, mean in zip(months, actual, expected, strict=True):
        ratio = _ratio(int(count), float(mean), month.month)
        rows.append(
            GapRow(
                "adversarial", month.month, int(count), float(mean), ratio, ratio - reporting_ratio
            )
        )
    rows.append(
        GapRow("reporting", "all", reporting_total, reporting_expected, reporting_ratio, None)
    )
    return GapTable(tuple(rows), whole, len(calibration), len(reporting.customer_calib))


# The run on a dataset.


@dataclass(frozen=True)
class _Frozen:
    model: str
    fit_run_id: str
    run_id: str
    git_commit: str


@dataclass(frozen=True)
class _Fit:
    fit_id: int
    model: str
    params: dict[str, float]


@dataclass(frozen=True)
class _Refit:
    model: str
    params: dict[str, float]
    result: Mapping[str, object]


@dataclass(frozen=True)
class _Windows:
    peak_window: str | None
    reporting: tuple[str, str, str]
    adversarial: tuple[str, str, str, str]
    calib_ref: str | None
    n_reporting: int


def _read_frozen(conn: sqlite3.Connection, cfg: DatasetConfig) -> _Frozen:
    """Return the frozen long-tier model and the research fit run it was chosen from.

    Basis: 3.2.5, 3.2.6; Stage 2 SPEC 4.5, 4.7; Rule S; T6, T7, T8.
    """
    dataset = conn.execute("SELECT dataset_id, tier FROM dataset").fetchone()
    if dataset is None or dataset[0] != cfg.dataset_id:
        raise IntegrityFailure("dataset", "the main file does not match the configured dataset")
    if not conn.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'freeze'"
    ).fetchone():
        raise IntegrityFailure("freeze", "the seasonality gap needs the freeze row (SPEC 4.7)")
    row = conn.execute(
        "SELECT tier, selected_model, evidence, run_id, git_commit FROM freeze"
    ).fetchone()
    if row is None:
        raise IntegrityFailure("freeze", "the seasonality gap needs the freeze row (SPEC 4.7)")
    if dataset[1] != "long" or row[0] != "long" or row[1] is None:
        raise IntegrityFailure(
            "seasonality_gap", "only a long-tier dataset has an adversarial split (SPEC 4.7, T8)"
        )
    try:
        fit_run_id = json.loads(row[2])["fit_run_id"]
    except (json.JSONDecodeError, KeyError, TypeError) as exc:
        raise IntegrityFailure("freeze", "the freeze evidence has no research fit run") from exc
    if not isinstance(fit_run_id, str):
        raise IntegrityFailure("freeze", "the freeze evidence has no research fit run")
    status = "SELECT status, step FROM run WHERE run_id = ?"
    if conn.execute(status, (row[3],)).fetchone() != ("succeeded", "freeze"):
        raise IntegrityFailure("freeze", "the freeze run did not succeed")
    if conn.execute(status, (fit_run_id,)).fetchone() != ("succeeded", "fit"):
        raise IntegrityFailure("research_fits", "the frozen research fit run did not succeed")
    return _Frozen(str(row[1]), fit_run_id, str(row[3]), str(row[4]))


FREEZE_COMMIT = (
    "the seasonality run must use the commit recorded in the freeze row"
    " (decision 4 of S2.5; S2.4b reporting commit decision)"
)


def _require_freeze_commit(frozen: _Frozen) -> None:
    """Refuse unless the tree is clean and at the commit recorded in the freeze row.

    The two checks are separate: a clean tree can be on another commit, and the freeze
    commit can carry uncommitted changes. `--allow-dirty` does not apply to this step, as to
    the S2.4b reporting run, so the rows and the report come from the frozen code.

    Basis: 3.2.11; Stage 2 SPEC 4.5, 4.7; SD-31; T11; decision 4 of S2.5; S2.4b reporting
    commit decision.
    """
    state = registry.git_state()
    if state.commit != frozen.git_commit:
        raise IntegrityFailure("freeze", FREEZE_COMMIT)
    if state.dirty:
        raise DirtyTreeError()


def _read_windows(conn: sqlite3.Connection, cfg: DatasetConfig) -> _Windows:
    """Return the reporting and adversarial windows; refuse a missing or skipped split.

    The two holdout months of the adversarial split must be the peak window P stored on the
    reporting row, so the rows the run stores are the months of P.

    Basis: 3.2.5; Table 3.7; Stage 2 SPEC 4.7; SD-96; D1.8; decision 3 of S2.4a.
    """
    reporting = conn.execute(
        "SELECT calib_start, calib_end, holdout_end, n_customers_calib, peak_window, skipped"
        " FROM split WHERE split_id = 'reporting'"
    ).fetchone()
    if reporting is None or reporting[5] == 1 or None in reporting[:4]:
        raise IntegrityFailure("reporting_split", f"{cfg.dataset_id} has no reporting split")
    adversarial = conn.execute(
        "SELECT calib_start, calib_end, holdout_start, holdout_end, calib_ref, skipped,"
        " skipped_reason, holdout_months FROM split WHERE split_id = 'adversarial'"
    ).fetchone()
    if adversarial is None:
        raise IntegrityFailure("adversarial_split", f"{cfg.dataset_id} has no adversarial split")
    if adversarial[5] == 1:
        raise IntegrityFailure(
            "adversarial_split",
            f"the adversarial split of {cfg.dataset_id} is skipped ({adversarial[6]})",
        )
    if None in adversarial[:4] or adversarial[7] != 2:
        raise IntegrityFailure("adversarial_split", "the adversarial split is incomplete")
    if adversarial[4] not in (None, "reporting"):
        raise IntegrityFailure("adversarial_split", "the adversarial split names another split")
    if adversarial[4] == "reporting" and adversarial[1] != reporting[1]:
        raise IntegrityFailure(
            "adversarial_split", "a reused calibration must end on the reporting cutoff"
        )
    holdout_pair = f"{adversarial[2][5:7]}-{adversarial[3][5:7]}"
    if holdout_pair != reporting[4]:
        raise IntegrityFailure(
            "adversarial_split",
            f"the adversarial holdout months {holdout_pair} are not the peak window P"
            f" {reporting[4]}",
        )
    return _Windows(
        peak_window=reporting[4],
        reporting=(reporting[0], reporting[1], reporting[2]),
        adversarial=(adversarial[0], adversarial[1], adversarial[2], adversarial[3]),
        calib_ref=adversarial[4],
        n_reporting=int(reporting[3]),
    )


def _params(conn: sqlite3.Connection, fit_id: int) -> dict[str, float]:
    return {
        str(name): float(value)
        for name, value in conn.execute(
            "SELECT param, estimate FROM model_param WHERE fit_id = ? ORDER BY param", (fit_id,)
        )
    }


def _usable(model: str, params: Mapping[str, float]) -> bool:
    names, _ = EXPECTED[model]
    return set(params) == set(names) and all(
        math.isfinite(value) and value > 0 for value in params.values()
    )


def _reporting_fit(conn: sqlite3.Connection, frozen: _Frozen, gate_run_id: str) -> _Fit:
    """Return the frozen family's converged reporting fit of the frozen research run.

    Basis: Stage 2 SPEC 4.5, 4.7 step 1; D2.12; decisions 2 and 4 of S2.5.
    """
    rows = conn.execute(
        "SELECT fit_id, converged, gate_run_id FROM model_fit WHERE run_id = ?"
        " AND split_id = 'reporting' AND label = 'research' AND method = 'map' AND model = ?",
        (frozen.fit_run_id, frozen.model),
    ).fetchall()
    if len(rows) != 1:
        raise IntegrityFailure(
            "research_fits", f"the frozen run has no single {frozen.model} reporting fit"
        )
    fit_id, converged, fit_gate = rows[0]
    if fit_gate != gate_run_id:
        raise IntegrityFailure("research_fits", "the reporting fit does not use the current gate")
    params = _params(conn, int(fit_id))
    if converged != 1 or not _usable(frozen.model, params):
        raise IntegrityFailure(
            "research_fits",
            f"the {frozen.model} reporting fit did not converge or has incomplete parameters",
        )
    return _Fit(int(fit_id), frozen.model, params)


def _reporting_calibration(conn: sqlite3.Connection, windows: _Windows) -> pd.DataFrame:
    frame = pd.read_sql_query(
        "SELECT customer_key, x, t_x, t_cal, m_x_amt FROM customer_calib"
        " WHERE split_id = 'reporting' ORDER BY customer_key",
        conn,
    )
    if frame.empty or len(frame) != windows.n_reporting:
        raise IntegrityFailure(
            "reporting_calibration", "reporting calibration count does not match"
        )
    return frame


def _refit(
    run: registry.RunHandle,
    model: str,
    calibration: pd.DataFrame,
    gate_run_id: str,
) -> _Refit:
    """Fit the frozen family on the adversarial calibration; record it at once only if it fails.

    Five MAP starts under flat priors, the first the default and four seeded by the run seed;
    the best converged start is kept (D2.12). A fit that does not converge is recorded on split
    `adversarial` as for S2.2 and stops the run before any gap row. A converged fit is held in
    memory and recorded by `_save_refit` with the gap rows, so a check that fails after it
    leaves no converged fit under a failed run.

    Basis: 3.2.4, 3.2.5; Stage 2 SPEC 4.3 step 5, 4.7 step 1; D2.2, D2.12; decision 3 of S2.5.
    """
    data = calibration.loc[:, ["x", "t_x", "t_cal", "m_x_amt"]].reset_index(drop=True)
    starts = research._starts_for(model, np.random.default_rng(run.seed))
    result = research.fit_research_map(model, data, starts)
    params = {name: float(value) for name, value in result["params"].items()}
    if not result["converged"] or not _usable(model, params):
        research._save_fit(run.conn, run.cfg, run.run_id, gate_run_id, "adversarial", model, result)
        raise IntegrityFailure(
            "adversarial_fit",
            f"the {model} fit on the adversarial calibration did not converge (D2.12)",
        )
    return _Refit(model, params, result)


def _save_refit(run: registry.RunHandle, refit: _Refit, gate_run_id: str) -> _Fit:
    """Record a converged refit, its parameters, every start and its NetCDF file.

    Called inside the transaction of the gap rows, so the fit and the rows commit together.

    Basis: Stage 2 SPEC 4.3, 4.7 step 1; D2.12; Table 3.12; decision 3 of S2.5.
    """
    fit_id = research._save_fit(
        run.conn, run.cfg, run.run_id, gate_run_id, "adversarial", refit.model, refit.result
    )
    return _Fit(fit_id, refit.model, refit.params)


def _check_counts(
    table: GapTable, adversarial_actual: pd.DataFrame, calibration: pd.DataFrame
) -> None:
    """Refuse when the monthly actuals disagree with the counts Stage 1 sealed.

    Basis: 3.2.5; Table 3.13; S1.7; decision 5 of S2.5.
    """
    if (
        not calibration["customer_key"]
        .reset_index(drop=True)
        .equals(adversarial_actual["customer_key"].reset_index(drop=True))
    ):
        raise IntegrityFailure(
            "adversarial_actual", "adversarial holdout actuals must match the calibration customers"
        )
    months = sum(row.actual for row in table.rows if row.split_id == "adversarial")
    if months != int(adversarial_actual["y"].sum()):
        raise IntegrityFailure(
            "adversarial_actual", "the monthly occasions do not add up to the sealed counts"
        )


def _insert_rows(
    conn: sqlite3.Connection, run_id: str, table: GapTable, adversarial: _Fit, reporting: _Fit
) -> None:
    """Write one row per month of P and the `all` row; the table refuses any later change.

    Basis: Table 3.12; Stage 2 SPEC 4.7 step 3; T5, T6, T8.
    """
    with db.transaction(conn):
        for row in table.rows:
            fit_id = adversarial.fit_id if row.split_id == "adversarial" else reporting.fit_id
            conn.execute(
                "INSERT INTO seasonality_gap (split_id, month, fit_id, actual, expected, ratio,"
                " gap, run_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    row.split_id,
                    row.month,
                    fit_id,
                    row.actual,
                    row.expected,
                    row.ratio,
                    row.gap,
                    run_id,
                ),
            )


def _report_data(
    cfg: DatasetConfig,
    run_id: str,
    frozen: _Frozen,
    windows: _Windows,
    table: GapTable,
    adversarial: _Fit,
    reporting: _Fit,
    gate_run_id: str,
) -> dict[str, object]:
    return {
        "dataset_id": cfg.dataset_id,
        "run_id": run_id,
        "increment": "S2.5",
        "gate_run_id": gate_run_id,
        "freeze_run_id": frozen.run_id,
        "freeze_git_commit": frozen.git_commit,
        "fit_run_id": frozen.fit_run_id,
        "frozen_model": frozen.model,
        "peak_window": windows.peak_window,
        "adversarial_window": {
            "calib_start": windows.adversarial[0],
            "calib_end": windows.adversarial[1],
            "holdout_start": windows.adversarial[2],
            "holdout_end": windows.adversarial[3],
            "calib_ref": windows.calib_ref,
            "customers": table.adversarial_customers,
        },
        "reporting_window": {
            "calib_start": windows.reporting[0],
            "calib_end": windows.reporting[1],
            "holdout_end": windows.reporting[2],
            "customers": table.reporting_customers,
        },
        "fits": {
            "adversarial": {"fit_id": adversarial.fit_id, "parameters": adversarial.params},
            "reporting": {"fit_id": reporting.fit_id, "parameters": reporting.params},
            "reused_reporting_fit": adversarial.fit_id == reporting.fit_id,
        },
        "adversarial_expected_total": table.adversarial_expected,
        "rows": [asdict(row) for row in table.rows],
        "direction": DIRECTION,
    }


def _markdown(data: Mapping[str, object]) -> str:
    window = data["adversarial_window"]
    lines = [
        f"# Stage 2 seasonality gap: {data['dataset_id']}",
        "",
        f"- Run: {data['run_id']} (S2.5); freeze run {data['freeze_run_id']}",
        f"- Frozen model: {data['frozen_model']}; peak window P: {data['peak_window']}",
        f"- Adversarial calibration: {window['calib_start']} to {window['calib_end']};"
        f" holdout {window['holdout_start']} to {window['holdout_end']};"
        f" {window['customers']} customers",
        "- Adversarial fit: "
        + ("the reporting fit, reused" if data["fits"]["reused_reporting_fit"] else "refitted")
        + f" (calib_ref {window['calib_ref']})",
        "",
        "| Split | Month | Actual | Expected | Ratio | Gap |",
        "|---|---|---|---|---|---|",
    ]
    for row in data["rows"]:
        gap = "" if row["gap"] is None else f"{row['gap']:.4f}"
        lines.append(
            f"| {row['split_id']} | {row['month']} | {row['actual']} | {row['expected']:.4f}"
            f" | {row['ratio']:.4f} | {gap} |"
        )
    lines += ["", str(data["direction"])]
    return "\n".join(lines) + "\n"


def _write_report(
    conn: sqlite3.Connection, cfg: DatasetConfig, data: dict[str, object], written: list[Path]
) -> tuple[Path, Path]:
    """Write and record the aggregate JSON and Markdown report of the run.

    The report holds windows, parameters and monthly totals only, never a customer row. Each
    path joins `written` before its file is written, so the run can remove both files when a
    later step fails.

    Basis: 3.2.12, 3.3.1; Stage 2 SPEC 4.6, 4.7; T2.21; decision 6 of S2.5.
    """
    run_id = str(data["run_id"])
    folder = paths.reports_dir(cfg)
    folder.mkdir(parents=True, exist_ok=True)
    json_path = folder / f"{REPORT_PREFIX}{run_id}.json"
    markdown_path = folder / f"{REPORT_PREFIX}{run_id}.md"
    written.append(json_path)
    json_path.write_bytes(
        (
            json.dumps(
                _redacted(data), sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False
            )
            + "\n"
        ).encode("utf-8")
    )
    written.append(markdown_path)
    markdown_path.write_bytes(_markdown(_redacted(data)).encode("utf-8"))
    base = paths.dataset_dir(cfg)
    registry.record_artifact(conn, run_id, json_path, "report_json", base)
    registry.record_artifact(conn, run_id, markdown_path, "report_md", base)
    return json_path, markdown_path


def _remove_files(run: registry.RunHandle, written: Sequence[Path]) -> None:
    """Remove the report files and the refit's NetCDF file of a run whose rows rolled back.

    The NetCDF file is found by the run ID that `research._save_fit` puts in its name; no other
    run writes that name. A file that cannot be removed is left, so the first error stands.

    Basis: 3.2.12; decisions 3 and 6 of S2.5.
    """
    refit_files = (paths.artifacts_dir(run.cfg) / "research").glob(f"{run.run_id}_adversarial_*")
    for path in [*written, *refit_files]:
        with suppress(OSError):
            path.unlink(missing_ok=True)


def _write_failure(exc: OSError) -> IntegrityFailure:
    """Name a failed file write without its path, which can hold the account folder.

    The command line prints the whole traceback of an unnamed error on a dataset that is not
    local, and an `OSError` quotes the path it failed on.

    Basis: 3.3.1; Section 4.5; SD-63; SD-68.
    """
    reason = f"{type(exc).__name__}, errno {exc.errno}" if exc.errno else type(exc).__name__
    return IntegrityFailure(
        "seasonality_files", f"a file of the seasonality run could not be written ({reason})"
    )


def run_seasonality_gap(
    cfg: DatasetConfig,
    *,
    seed: int = 0,
    config_dir: Path | None = None,
) -> SeasonalityResult:
    """Measure the seasonality gap of a frozen long-tier dataset and record it.

    Before the run row: a current gate pass, the freeze row of a long tier, a clean tree at
    the commit recorded in that row (there is no `allow_dirty`), the frozen family's
    converged reporting fit naming that pass, a successful newest Stage 1 run that built
    both splits, and an adversarial split that is not skipped. Inside the run: the run row's
    commit against the freeze row's, before any sealed read; the sealed rows through
    `stage2.holdout`; the reporting fit reused when the adversarial calibration is the
    reporting one, otherwise a refit of the frozen family; the gap table; its checks against
    the sealed counts and T2.22; then, in one transaction, a converged refit, the rows and
    the report.

    Basis: 3.2.5, 3.2.9, 3.2.11; Stage 2 SPEC 4.7; Rule S; T2.22, T2.23; T5, T6, T8, T11;
    decisions 1 to 8 of S2.5; S2.4b reporting commit decision.
    """
    gate_pass = gate.require_gate(config_dir=config_dir)
    with closing(db.open_main(cfg, readonly=True)) as source:
        frozen = _read_frozen(source, cfg)
        _require_freeze_commit(frozen)
        if not gate.stage1_run_succeeded(source, ["reporting", "adversarial"]):
            raise IntegrityFailure(
                "stage1_run", "the newest Stage 1 run or a split builder did not succeed"
            )
        windows = _read_windows(source, cfg)
        reporting_fit = _reporting_fit(source, frozen, gate_pass.run_id)
        reporting_calib = _reporting_calibration(source, windows)

    resolved_config = {
        "dataset": cfg.model_dump(mode="json"),
        "freeze_run_id": frozen.run_id,
        "fit_run_id": frozen.fit_run_id,
        "gate_run_id": gate_pass.run_id,
        "frozen_model": frozen.model,
        "calib_ref": windows.calib_ref,
        "month_bounds": "end of the day before the first day to the end of the last day",
    }
    with registry.run_context(
        cfg,
        stage=2,
        step="seasonality",
        increment="S2.5",
        resolved_config=resolved_config,
        seed=seed,
    ) as run:
        # The run row records the commit `run_context` read; HEAD may have moved since the
        # check above, so the row itself must name the freeze commit before any sealed read.
        (run_commit,) = run.conn.execute(
            "SELECT git_commit FROM run WHERE run_id = ?", (run.run_id,)
        ).fetchone()
        if run_commit != frozen.git_commit:
            raise IntegrityFailure("freeze", FREEZE_COMMIT)
        db.migrate(run.conn, [2])
        reporting_actual = holdout.read_holdout_actual(cfg, "reporting")
        adversarial_actual = holdout.read_holdout_actual(cfg, "adversarial")
        occasions = holdout.read_reporting_occasions(cfg)
        refit: _Refit | None = None
        if windows.calib_ref == "reporting":
            adversarial_calib = reporting_calib
            adversarial_params = reporting_fit.params
        else:
            adversarial_calib = holdout.read_adversarial_calib(cfg)
            if adversarial_calib.empty:
                raise IntegrityFailure(
                    "adversarial_calibration", "the adversarial calibration is empty"
                )
            refit = _refit(run, frozen.model, adversarial_calib, gate_pass.run_id)
            adversarial_params = refit.params

        calib_start, calib_end, holdout_start, holdout_end = windows.adversarial
        table = gap_table(
            frozen.model,
            adversarial=ForecastSplit(
                "adversarial", calib_start, calib_end, holdout_end, adversarial_calib
            ),
            adversarial_params=adversarial_params,
            holdout_start=holdout_start,
            occasions=occasions,
            reporting=ForecastSplit("reporting", *windows.reporting, reporting_calib),
            reporting_params=reporting_fit.params,
            reporting_actual=reporting_actual,
        )
        _check_counts(table, adversarial_actual, adversarial_calib)
        # A converged refit, the rows and the report commit together: a report that cannot
        # be written leaves no row or fit behind under a failed run, since the table refuses
        # any later delete (T5), and the files written before the failure are removed.
        written: list[Path] = []
        try:
            with db.transaction(run.conn):
                adversarial_fit = (
                    reporting_fit if refit is None else _save_refit(run, refit, gate_pass.run_id)
                )
                _insert_rows(run.conn, run.run_id, table, adversarial_fit, reporting_fit)
                data = _report_data(
                    cfg,
                    run.run_id,
                    frozen,
                    windows,
                    table,
                    adversarial_fit,
                    reporting_fit,
                    gate_pass.run_id,
                )
                report_json, report_markdown = _write_report(run.conn, cfg, data, written)
        except BaseException as exc:
            _remove_files(run, written)
            if isinstance(exc, OSError):
                raise _write_failure(exc) from None
            raise
        log.info(
            "%s: seasonality gap recorded for %d months of P",
            cfg.dataset_id,
            len(table.rows) - 1,
        )
        return SeasonalityResult(
            run.run_id,
            table.rows,
            adversarial_fit.fit_id,
            reporting_fit.fit_id,
            adversarial_fit.fit_id == reporting_fit.fit_id,
            report_json,
            report_markdown,
        )
