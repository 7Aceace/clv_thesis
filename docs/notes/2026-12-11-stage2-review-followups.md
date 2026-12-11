# 2026-12-11 Stage 2 follow-ups from the review of pull request 50

Raised by: Ecie (review of pull request 50, issues 1, 4 and 6 of "Issues found elsewhere")
Driver: Ayes
Reviewer: Andre (owner of S2.3a and S2.4b)
Branch: `fix/stage2-review-followups`
PR: not opened
Tag: none

These three fixes change Stage 2 files outside `gate.relevant_files` (`validation.py`, `reporting.py`, `report.py`, `research.py`), so a merge keeps the current gate pass. Issues 2, 3 and 5 of the same review change `core` or `stage1` files and are on `fix/stage1-core-review-followups`.

## Issue 1: a fit that did not converge can stop a whole run

Checked against the code: valid. `validation._research_fits` and `reporting._score_reporting` score every fit that has parameters, converged or not; D2.12 and H-22 keep a fit that did not converge out of selection but still score it as evidence. `forecast_split` raises `ValueError` when a parameter is not positive or the forecast is invalid, so one unusable fit that did not converge stopped the selection or reporting run, and with it the freeze.

Fix: `validation.usable_parameters` and `validation.transaction_forecast`, used at both origins.
- A fit that did not converge, with parameters that are not finite and positive, is skipped and listed in `skipped_models`, as a fit with no parameters already was.
- A fit that did not converge whose forecast is invalid is skipped with a warning.
- A converged fit in either state still stops the run. With parameters that are not finite and positive, the selection origin now names it (`IntegrityFailure`) instead of failing in `forecast_split`; an invalid forecast from a converged fit stops the run as before.
- If no transaction fit can be scored, the selection run refuses.

The report's sentence on skipped models now names all three reasons.

## Issue 4: the long-tier headline accepted a fit that did not converge

Checked against the code: valid. The long-tier check in `reporting.py` required only that the frozen model was scored at the reporting origin. `seasonality._reporting_fit` (S2.5) refuses the same fit when it did not converge, so the two steps disagreed.

Fix: `reporting._require_converged_headline` refuses a long-tier reporting run whose frozen model's reporting fit did not converge (D2.12). As with a field with no converged candidate (decision 4 of S2.3b), the run writes nothing and the group decides (N5). The short tier is unchanged: `freeze_choice` already takes only a converged candidate (T11).

This changes what S2.4b accepts, so Andre should confirm it.

## Issue 6: an unclosed connection in the research fits

Checked against the code: valid. `research.py` opened the main file with `with db.open_main(...) as source:`. That form commits or rolls back but does not close the connection; every other caller uses `closing()`.

Fix: `with closing(db.open_main(...)) as source:`.

## Tests

| Test | Shows |
|---|---|
| `test_nonconverged_fit_with_a_negative_parameter_is_skipped` | Selection origin: the fit is skipped, the others are scored |
| `test_converged_fit_with_a_negative_parameter_is_refused` | Selection origin: a converged fit with a negative parameter stops the run, nothing written |
| `test_nonconverged_fit_with_an_invalid_forecast_is_skipped` | Selection origin: an invalid forecast from a fit that did not converge is skipped |
| `test_t2_19_nonpositive_nonconverged_fit_skipped` | Reporting origin: the same skip, listed in `skipped_models` |
| `test_t2_19_long_tier_refuses_a_frozen_fit_that_did_not_converge` | Issue 4: the run fails and writes no reporting metric |
| `test_research_closes_its_read_connection_when_it_refuses` | Issue 6: the connection is closed after a refusal |

Each test fails on `main` and passes with the fix.

## Questions for the group

1. Andre: is refusing the long-tier reporting run (issue 4) right, or should the report flag the fit instead?
