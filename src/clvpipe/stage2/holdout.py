"""The only reader of the sealed holdout file, after the freeze.

`core.sealed.open_sealed_reader` refuses without a freeze row, refuses when the file's
SHA-256 differs from the hash stored at sealing, runs the custodian guard and opens the file
read-only (SD-1). This module is its only caller, and the import contracts keep it so. Later
stages use the readers below, which return tables rather than the connection, so no caller
runs a query of its own on the sealed file. Nothing here writes to either file.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from typing import TYPE_CHECKING

import pandas as pd

from clvpipe.core import config, db, sealed
from clvpipe.core.errors import IntegrityFailure

if TYPE_CHECKING:
    from clvpipe.core.config import DatasetConfig

# The splits whose holdout counts are in the sealed file and readable after the freeze. The
# selection counts are in the main file; the gate dataset never has a freeze row (T7).
SEALED_COUNTS = ("reporting", "adversarial")
COUNTS_SQL = "SELECT customer_key, y FROM holdout_actual WHERE split_id = ? ORDER BY customer_key"
OCCASIONS_SQL = (
    "SELECT occasion_id, customer_key, occasion_date, value_minor, n_orders,"
    " n_orders_discounted, platform_voucher_minor, seller_voucher_minor,"
    " bundle_discount_minor, coin_cashback_minor, card_discount_minor"
    " FROM holdout_orders ORDER BY customer_key, occasion_date"
)
FULL_SQL = (
    "SELECT customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv, frequency_conv,"
    " monetary_conv FROM customer_full ORDER BY customer_key"
)
ADVERSARIAL_SQL = (
    "SELECT customer_key, x, t_x, t_cal, m_x_amt, v1_amt, recency_conv, frequency_conv,"
    " monetary_conv FROM customer_calib WHERE split_id = 'adversarial' ORDER BY customer_key"
)


def _config(dataset: str | DatasetConfig) -> DatasetConfig:
    """Return the dataset's config, reading `config/datasets/<id>.yaml` for an ID."""
    return config.load_dataset_config(dataset) if isinstance(dataset, str) else dataset


@contextmanager
def open_reporting(dataset: str | DatasetConfig) -> Iterator[sqlite3.Connection]:
    """Open the sealed holdout file read-only after the freeze, and close it on exit.

    The main file is opened read-only for the checks of `core.sealed.open_sealed_reader`: the
    custodian guard, the freeze row, and the file's SHA-256 against `sealed_sha256` on the
    reporting split row, or on the gate row of a gate dataset. The main file is closed before
    the sealed file is handed out. The connection also runs with `query_only` and allows no
    attached database, so no statement on it can write to the sealed file or reach another
    file, the main file included.

    Basis: 3.2.5; 3.2.12; Table 3.13 (Integrity Rules Enforced by the Project Database);
    Stage 2 SPEC 2, 4.6; SD-1; T2.18; decision 4 of S2.4a.
    """
    cfg = _config(dataset)
    with closing(db.open_main(cfg, readonly=True)) as main:
        conn = sealed.open_sealed_reader(cfg, main)
    try:
        conn.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        conn.execute("PRAGMA query_only = ON")
        yield conn
    finally:
        conn.close()


def _adversarial(conn: sqlite3.Connection, dataset_id: str) -> str | None:
    """Return the adversarial split's `calib_ref`; refuse a split that is missing or skipped.

    Basis: 3.2.5; Table 3.7 (Calibration and Holdout Windows); Stage 2 SPEC 4.7; SD-96.
    """
    row = conn.execute(
        "SELECT skipped, calib_ref FROM split WHERE split_id = 'adversarial'"
    ).fetchone()
    if row is None:
        raise IntegrityFailure("adversarial_split", f"{dataset_id} has no adversarial split")
    if row[0] == 1:
        raise IntegrityFailure(
            "adversarial_split", f"the adversarial split of {dataset_id} is skipped"
        )
    return row[1]


def read_holdout_actual(dataset: str | DatasetConfig, split_id: str) -> pd.DataFrame:
    """Return the holdout count y of every calibration customer of a sealed split.

    Columns `customer_key` and `y`, ordered by customer, as S2.3a reads the selection counts
    from the main file. `split_id` is `reporting` or `adversarial`; an adversarial split that
    is missing or skipped is refused. Any other split is refused with a fixed message that
    does not repeat the argument, so a wrong argument cannot carry personal data into a log.

    Basis: 3.2.5; 3.2.6; Stage 2 SPEC 2, 4.6, 4.7; D2.10; H-25; decision 1 of S2.4a;
    CONTRIBUTING (logging: counts, dates and dataset IDs only); WORKFLOW Section 4.
    """
    if split_id not in SEALED_COUNTS:
        raise ValueError(
            "the sealed file gives the reporting or adversarial holdout counts only;"
            " the selection counts are in the main file"
        )
    cfg = _config(dataset)
    with open_reporting(cfg) as conn:
        if split_id == "adversarial":
            _adversarial(conn, cfg.dataset_id)
        return pd.read_sql_query(COUNTS_SQL, conn, params=(split_id,))


def read_reporting_occasions(dataset: str | DatasetConfig) -> pd.DataFrame:
    """Return the occasions after the reporting cutoff, as `holdout_orders` holds them.

    Every column but `run_id`, ordered by customer and date.

    Basis: 3.2.5; 3.2.9; Stage 2 SPEC 2, 4.7; H-25; decision 1 of S2.4a.
    """
    with open_reporting(dataset) as conn:
        return pd.read_sql_query(OCCASIONS_SQL, conn)


def read_adversarial_calib(dataset: str | DatasetConfig) -> pd.DataFrame:
    """Return the calibration rows of the adversarial split from the sealed file.

    The columns of `customer_calib` but `split_id` and `run_id`, ordered by customer. A split
    that reuses the reporting calibration (`calib_ref`) has no rows here: its rows are the
    reporting rows of the main file, and SPEC 4.7 step 1 reuses the reporting fit, so the
    call is refused, as for a missing or skipped split.

    Basis: 3.2.5; 3.2.9; Table 3.7 (Calibration and Holdout Windows); Stage 2 SPEC 2, 4.7;
    H-25; decision 1 of S2.4a.
    """
    cfg = _config(dataset)
    with open_reporting(cfg) as conn:
        reused = _adversarial(conn, cfg.dataset_id)
        if reused is not None:
            raise IntegrityFailure(
                "adversarial_split",
                f"the adversarial split of {cfg.dataset_id} reuses the {reused} calibration,"
                " which the main file holds; Stage 2 SPEC 4.7 reuses that fit",
            )
        return pd.read_sql_query(ADVERSARIAL_SQL, conn)


def read_customer_full(dataset: str | DatasetConfig) -> pd.DataFrame:
    """Return full-window summaries from their D1.6 location.

    Too-short and benchmark-cut datasets have no sealed full window: their rows remain
    in main. All other datasets use the post-freeze sealed reader.

    Basis: 3.2.5; 3.2.6; Stage 2 SPEC 2, 4.8; H-25; decision 1 of S2.4a.
    """
    cfg = _config(dataset)
    with closing(db.open_main(cfg, readonly=True)) as conn:
        row = conn.execute("SELECT dataset_id, tier, role FROM dataset").fetchone()
        if row is None or row[0] != cfg.dataset_id or row[2] != cfg.role:
            raise IntegrityFailure("dataset", "the main file does not match the configured dataset")
        if row[1] == "too_short" or row[2] == "benchmark_cut":
            return pd.read_sql_query(FULL_SQL, conn)
    with open_reporting(cfg) as conn:
        return pd.read_sql_query(FULL_SQL, conn)
