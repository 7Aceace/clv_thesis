"""Coverage, complete months, L and the tier of a dataset.

`coverage` finds the date range a dataset covers from its config (D1.4); for an observed
basis it reads `observed_dates`, every parsed order date before cleaning (SD-78). `complete_months`
lists the months whose first and last day both lie inside that range, in the source's local
time (D1.14); their number is L. `tier` turns L into the split tier. `months_info` holds
all of it in one `MonthsInfo`, the value S1.6 and S1.7 read (H-11), and `record_months`
writes it into the file's `dataset` row (SD-37). R5 removes the rows dated outside the
complete months through `clean.apply_r5`.

Basis: Section 3.2.5; Stage 1 SPEC Section 4.7; D1.4; D1.14; H-11; SD-37; SD-78.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, NamedTuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import pandas as pd

from clvpipe.core import db
from clvpipe.core.config import DatasetConfig
from clvpipe.core.errors import IntegrityFailure

Basis = Literal["declared", "observed", "published"]
Tier = Literal["long", "short", "too_short", "gate", "none"]

LONG_MIN = 36
SHORT_MIN = 24


class Coverage(NamedTuple):
    """The first and last covered day, both inclusive, and where the range came from.

    Basis: D1.4; Table 3.12 (`dataset.coverage_start`, `coverage_end`, `coverage_basis`).
    """

    start: date
    end: date
    basis: Basis


def observed_dates(frame: pd.DataFrame) -> list[date]:
    """Return the distinct local order dates of every parsed `order_timestamp`, oldest first.

    The caller passes the canonical frame that intake returns, before R1 to R4, so cleaning
    cannot narrow an observed coverage. An empty timestamp, which only a row that R1 removes
    can hold, is passed over.

    Basis: D1.4; FRAMES.md rule 3; SD-52; SD-78.
    """
    stamps = frame["order_timestamp"].dropna()
    return sorted({date.fromisoformat(str(ts)[:10]) for ts in stamps})


def coverage(
    cfg: DatasetConfig,
    order_dates: Iterable[date],
    *,
    published: tuple[date, date] | None = None,
) -> Coverage:
    """Return the dataset's coverage by its `coverage_basis`.

    Declared coverage runs from the earliest `declared_start` to the latest `declared_end` of
    the files; intake has already refused a gap between them (SD-16). Observed coverage runs
    from the first to the last order date, so the caller passes `observed_dates` of the
    canonical frame, before cleaning (SD-78). Published coverage is the range the source
    publishes, passed by its loader; a published basis without it, or a published range for
    another basis, is refused.

    Basis: Stage 1 SPEC Section 4.7; D1.4; SD-16; SD-78.
    """
    if published is not None and cfg.coverage_basis != "published":
        raise IntegrityFailure(
            "coverage",
            f"{cfg.dataset_id} has {cfg.coverage_basis} coverage but was given a published range",
        )
    if cfg.coverage_basis == "declared":
        starts = [f.declared_start for f in cfg.files if f.declared_start is not None]
        ends = [f.declared_end for f in cfg.files if f.declared_end is not None]
        if not starts:
            raise IntegrityFailure("coverage", f"{cfg.dataset_id} declares no export range")
        return Coverage(min(starts), max(ends), "declared")
    if cfg.coverage_basis == "observed":
        days = list(order_dates)
        if not days:
            raise IntegrityFailure("coverage", f"{cfg.dataset_id} has no order dates to observe")
        return Coverage(min(days), max(days), "observed")
    if published is None:
        raise IntegrityFailure(
            "coverage", f"{cfg.dataset_id} has published coverage but no published range"
        )
    return Coverage(published[0], published[1], "published")


def complete_months(cov: Coverage, tz: str) -> list[str]:
    """List the complete months (`YYYY-MM`) of the coverage, oldest first.

    A month is complete when the coverage holds both its first and its last day. Coverage
    days are local dates; an endpoint given as a time with a zone is first converted to the
    source's local time `tz`.

    Basis: Section 3.2.5; Stage 1 SPEC Section 4.7; D1.14.
    """
    try:
        zone = ZoneInfo(tz)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError(f"{tz!r} is not a known time zone name") from exc
    first, last = _local_day(cov.start, zone), _local_day(cov.end, zone)
    if first > last:
        raise ValueError(f"coverage starts on {first}, after it ends on {last}")
    out = []
    month = first.replace(day=1)
    while month <= last:
        following = _next_month(month)
        if first <= month and date.fromordinal(following.toordinal() - 1) <= last:
            out.append(f"{month:%Y-%m}")
        month = following
    return out


def tier(n_months: int, *, role: str | None = None) -> Tier:
    """Return the split tier for L complete months.

    Long from 36 months, short from 24 to 35, too short below 24; CDNOW (role `gate`) is the
    gate tier whatever its length, and a benchmark cut (role `benchmark_cut`), which has no
    split and no models, has tier `none`. The reporting calibration holds L - 12 months and
    the selection calibration L - 24, so these bounds keep each calibration at twelve months
    or more.

    Basis: Section 3.2.5; Stage 1 SPEC Section 4.7; Table 3.12 (`dataset.tier`); D1.16; SD-82.
    """
    if n_months < 0:
        raise ValueError(f"the number of complete months must be 0 or more, not {n_months}")
    if role == "gate":
        return "gate"
    if role == "benchmark_cut":
        return "none"
    if n_months >= LONG_MIN:
        return "long"
    if n_months >= SHORT_MIN:
        return "short"
    return "too_short"


@dataclass(frozen=True)
class MonthsInfo:
    """Coverage, complete months and tier of one dataset, as the `dataset` row holds them.

    The fields have the names and order of the CDNOW loader's `MonthsInfo` (S1.8c), so S1.6,
    S1.7 and that loader read one type. `L` is `n_complete_months`.

    Basis: Section 3.2.5; Table 3.12 (`dataset`); Stage 1 SPEC Section 4.7; H-11; SD-75.
    """

    first_complete_month: str | None
    last_complete_month: str | None
    n_complete_months: int
    tier: Tier
    coverage_basis: Basis
    coverage_start: date
    coverage_end: date

    @property
    def L(self) -> int:
        """Return L, the manuscript's symbol for the number of complete months.

        Basis: Section 3.2.5; Stage 1 SPEC Section 4.7.
        """
        return self.n_complete_months


def months_info(cov: Coverage, tz: str, *, role: str | None = None) -> MonthsInfo:
    """Return the complete months, L and tier of the coverage in one value.

    Basis: Section 3.2.5; Stage 1 SPEC Section 4.7; D1.4; D1.14; H-11; SD-75.
    """
    full = complete_months(cov, tz)
    return MonthsInfo(
        first_complete_month=full[0] if full else None,
        last_complete_month=full[-1] if full else None,
        n_complete_months=len(full),
        tier=tier(len(full), role=role),
        coverage_basis=cov.basis,
        coverage_start=_local_day(cov.start, ZoneInfo(tz)),
        coverage_end=_local_day(cov.end, ZoneInfo(tz)),
    )


def record_months(conn: sqlite3.Connection, info: MonthsInfo) -> None:
    """Write coverage, complete months and tier into the file's `dataset` row.

    `register_dataset` leaves these columns NULL; S1.5 fills them for every basis. The row's
    `coverage_basis`, taken from the config, must equal the basis of `info`.

    Basis: Table 3.12 (`dataset`); D1.4; SD-37; SD-75.
    """
    with db.transaction(conn):
        done = conn.execute(
            "UPDATE dataset SET coverage_start = ?, coverage_end = ?, first_complete_month = ?,"
            " last_complete_month = ?, n_complete_months = ?, tier = ? WHERE coverage_basis = ?",
            (
                info.coverage_start.isoformat(),
                info.coverage_end.isoformat(),
                info.first_complete_month,
                info.last_complete_month,
                info.n_complete_months,
                info.tier,
                info.coverage_basis,
            ),
        ).rowcount
        if done != 1:
            raise IntegrityFailure(
                "coverage", f"the dataset row has no {info.coverage_basis} coverage basis to fill"
            )


def _local_day(value: date, zone: ZoneInfo) -> date:
    """Return the local calendar day of a date, or of a time with a zone converted to `zone`.

    Basis: D1.14; Stage 1 SPEC Section 4.7.
    """
    if isinstance(value, datetime):
        return (value.astimezone(zone) if value.tzinfo else value).date()
    return value


def _next_month(month: date) -> date:
    """Return the first day of the month after the one that starts on `month`.

    Basis: Section 3.2.5 (complete months).
    """
    return date(month.year + month.month // 12, month.month % 12 + 1, 1)
