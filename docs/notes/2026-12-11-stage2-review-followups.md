# 2026-12-11 Stage 2 follow-ups from the review of pull request 50

Raised by: Ecie (review of pull request 50, issues 1, 4 and 6 of "Issues found elsewhere")
Driver: Ayes
Reviewer: Andre (owner of S2.3a and S2.4b)
Branch: `fix/stage2-review-followups`
PR: #53
Tag: none

The fixes of issues 1 and 6 change Stage 2 files outside `gate.relevant_files` (`validation.py`, `reporting.py`, `report.py`, `research.py`), so a merge keeps the current gate pass. Issues 2, 3 and 5 of the same review change `core` or `stage1` files and are on `fix/stage1-core-review-followups`.

## Issue 1: a fit that did not converge can stop a whole run

Checked against the code: valid. `validation._research_fits` and `reporting._score_reporting` score every fit that has parameters, converged or not; D2.12 and H-22 keep a fit that did not converge out of selection but still score it as evidence. `forecast_split` raises `ValueError` when a parameter is not positive or the forecast is invalid, so one unusable fit that did not converge stopped the selection or reporting run, and with it the freeze.

Fix: `validation.usable_parameters` and `validation.transaction_forecast`, used at both origins.
- A fit that did not converge, with parameters that are not finite and positive, is skipped and listed in `skipped_models`, as a fit with no parameters already was.
- A fit that did not converge whose forecast is invalid is skipped with a warning.
- A converged fit in either state still stops the run. With parameters that are not finite and positive, the selection origin now names it (`IntegrityFailure`) instead of failing in `forecast_split`; an invalid forecast from a converged fit stops the run as before.
- If no transaction fit can be scored, the selection run refuses.

The report's sentence on skipped models now names all three reasons.

Changes after the review of pull request 53 (Ecie, 12 December 2026):
- Only an invalid forecast from a fit that did not converge is skipped. `forecast.InvalidForecast`, a `ValueError`, is raised for it, and `transaction_forecast` catches only that. An error about the split's customer data or the Gamma-Gamma spend does not depend on the fit and stops the run with its own message (`test_nonconverged_fit_does_not_hide_an_error_of_the_split`).
- The reporting origin names a converged fit with a negative parameter as "incomplete parameters or parameters that are not finite and positive", as the selection origin does.
- The sentence on skipped models in the report reads "Models not scored (the fit did not converge, and its parameters were incomplete, not finite or not positive, or its forecast was invalid)". `test_t2_19_incomplete_nonconverged_fit_skipped` checks the new wording.
- The two paragraphs of `HANDOVER.md` that broke at odd places are reflowed.

## Issue 4: S2.4b and S2.5 treat a headline fit that did not converge differently

Checked against the code: the difference is real, and both steps keep their own rule. The long-tier check in `reporting.py` requires that the frozen model is scored at the reporting origin, not that its reporting fit converged. `seasonality._reporting_fit` (S2.5) refuses a fit that did not converge.

A first version of this branch made S2.4b refuse such a fit too. Andre, as owner of S2.4b, asked for the opposite in the review of pull request 53, and that version is withdrawn:
- SPEC 4.6 scores every transaction model at the reporting origin, with the frozen model as the headline.
- D2.12 excludes a fit that did not converge from selection. It sets no such rule for the reporting origin.

The behavior of S2.4b on a long-tier dataset:
- A frozen model whose reporting fit did not converge, with usable parameters and a valid forecast, is scored. Its metrics are in the report as the headline, marked `converged: false` in the JSON and `no` in the Converged column of the Markdown.
- A frozen model that cannot be scored still stops the run, and the run writes no reporting score.

The check in `reporting.py` is the one on `main`, so issue 4 changes no code. Two tests now cover the behavior. The short tier is unchanged: `freeze_choice` takes only a converged candidate (T11). S2.5 keeps its own requirement, so on such a dataset the report is written and the seasonality gap is refused.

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
| `test_t2_19_long_tier_scores_a_frozen_fit_that_did_not_converge` | Issue 4: the headline metrics are reported and marked as not converged |
| `test_t2_19_long_tier_refuses_a_frozen_fit_that_cannot_be_scored` | Issues 1 and 4: the run fails with a named error and writes no reporting score |
| `test_research_closes_its_read_connection_when_it_refuses` | Issue 6: the connection is closed after a refusal |

Each test fails on `main` and passes with the fix, except `test_t2_19_long_tier_scores_a_frozen_fit_that_did_not_converge`. That test passes on `main`, because it covers behavior this branch keeps, and it fails on the withdrawn version.

## Questions for the group

None open. Andre answered the question on issue 4 in the review of pull request 53 (12 December 2026): report the fit and mark it.
