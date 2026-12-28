"""The figures the demo viewer shows, each tied to one field of the Stage 1 report.

A figure is a label and a dotted path into the report dictionary of `stage1.report.build_report`.
The screen prints the path under each value, so every number can be traced to its field. No
figure is computed here: there are no quantiles, sums or recency, frequency or monetary values.

Basis: UI-5; T1.26; `stage1/report.py` (`build_report`); SD-89; SD-90.
"""

from __future__ import annotations

from collections.abc import Mapping

MISSING = "not in the report"

# (block, label, field)
FIGURES: tuple[tuple[str, str, str], ...] = (
    ("Data", "Coverage start", "dataset.coverage_start"),
    ("Data", "Coverage end", "dataset.coverage_end"),
    ("Data", "First complete month", "dataset.first_complete_month"),
    ("Data", "Last complete month", "dataset.last_complete_month"),
    ("Data", "Complete months (L)", "dataset.L"),
    ("Data", "Tier", "dataset.tier"),
    ("Data", "Currency", "dataset.currency"),
    ("Data", "Time zone", "dataset.timezone"),
    ("Cleaning", "Rows read", "raw_rows"),
    ("Cleaning", "Orders removed by R4 at order level", "extras.r4_orders_removed"),
    ("Cleaning", "Money cells rounded", "extras.money_cells_rounded"),
    ("Cleaning", "Case-fold collisions", "extras.case_fold_collisions"),
    ("Counts", "Line items", "counts.line_items"),
    ("Counts", "Orders", "counts.orders"),
    ("Counts", "Purchase occasions", "counts.occasions"),
    ("Counts", "Customers", "counts.customers"),
    ("Counts", "First occasion", "counts.first_occasion"),
    ("Counts", "Last occasion", "counts.last_occasion"),
    ("Counts", "Counted through", "counts_through"),
    ("Run", "Run ID", "run.run_id"),
    ("Run", "Git commit", "run.git_commit"),
    ("Run", "Working tree dirty", "run.git_dirty"),
    ("Run", "Seed", "run.seed"),
    ("Run", "Config hash prefix", "run.config_sha256_prefix"),
)
BLOCKS = ("Data", "Cleaning", "Counts", "Run")
LEDGER_COLUMNS = ("rule", "seq", "rows_in", "rows_removed", "rows_out")
SPLIT_COLUMNS = (
    "split_id",
    "tier",
    "calib_start",
    "calib_end",
    "holdout_start",
    "holdout_end",
    "calib_months",
    "holdout_months",
    "n_customers_calib",
    "n_new_in_holdout",
    "share_x0",
    "n_x0_calib",
    "peak_window",
    "skipped",
    "skipped_reason",
)


def value_at(report: Mapping[str, object], field: str) -> object:
    """Return the report value at a dotted path, or `MISSING` when a part is absent."""
    value: object = report
    for part in field.split("."):
        if not isinstance(value, Mapping) or part not in value:
            return MISSING
        value = value[part]
    return value


def shown(value: object) -> str:
    """Return a value as screen text: `n/a` for none, yes or no for a flag."""
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "yes" if value else "no"
    return str(value)


def figures(report: Mapping[str, object], block: str) -> list[tuple[str, str, str]]:
    """Return (label, screen text, field) for every figure of one block."""
    return [
        (label, shown(value_at(report, field)), field) for b, label, field in FIGURES if b == block
    ]


def rows(items: object, columns: tuple[str, ...]) -> list[dict[str, str]]:
    """Return the listed columns of each row of a report list as screen text."""
    if not isinstance(items, list):
        return []
    return [{c: shown(item.get(c)) for c in columns} for item in items if isinstance(item, Mapping)]
