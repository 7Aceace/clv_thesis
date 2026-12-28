# Stage 2 Code Walkthrough and Handover

This repository file records the Stage 2 code map, run instructions, test evidence,
deviations and handover status. `DECISIONS.md` records choices used by the code.

## 2. Code map

Paths are relative to `src/clvpipe/`.

S2.6 offers a Python API and `python -m clvpipe stage2 deploy --dataset <id>`.
The command uses the D2.8 annual rate `100 / 93.410 - 1`. The price comes from the
[7 December 2026 BTr auction](https://www.treasury.gov.ph/wp-content/uploads/2026/12/Treasury-Bills-Auction-Results-on-07-December-2026.pdf).
The group closed D2.8 in pull request 56, now merged into main.
The command passes `--seed`, `--config-dir` and `--allow-dirty` to the deployment API.
Existing reporting-calibration CLV may prevent a later rate change for the same dataset.

`deploy.deploy(cfg, annual_rate=...)` or
`deploy.deploy(cfg, monthly_rate=...)` requires exactly one explicit, finite, nonnegative
rate; zero is allowed only when explicitly supplied for synthetic datasets. Non-synthetic
deployment requires the D2.8 rate; synthetic runs may use a trial rate. The deployment
settings artifact records the input, converted monthly rate and rate status. When a
Gamma-Gamma fit is unusable, its fallback reason is logged and recorded in the settings.
An unusable full-window fit leaves spend and CLV null but retains transaction forecasts.
An unusable reporting fit still produces reporting-window 12-month expected transactions
and P(alive), with monetary fields null; this keeps the transaction input available to
Stage 3 calibration (D3.1). The other fit may still provide monetary values. Available
independent 12-month CLV must agree with PyMC-Marketing. Customers without positive repeat mean spend
have null monetary forecasts and CLV. Full-window results are **unvalidated deployment
forecasts**. A conflicting existing reporting-calibration CLV is refused before the full
window is read or refitted.

`python -m clvpipe stage2 deploy-report --dataset <id>` writes the aggregate report of the
newest succeeded deploy run: `stage2_deploy_run_<run_id>.json` and `.md` in `reports/`,
one row per horizon (customers, expected transactions, mean P(alive), mean expected spend,
and for 12 months the CLV total and mean), every figure labelled "unvalidated deployment
forecast". It fits nothing and reads only the main file: the `full` rows of that run, its
`customer_full_features` count and its settings file, checked against its SHA-256. A CLV
that no customer has shows as "not available" with the fallback reason, never 0. It may
run on a later tag than `deploy` and names both commits (deploy-report decision of S2.6).
The command prints the run ID and the file name only. It needs a clean tree and takes no
`--allow-dirty` (SD-122).

The D1.6 `too_short` and benchmark-cut exceptions keep `customer_full` in main;
`holdout.read_customer_full` reads those from main without opening sealed. These cases need
no `customer_full_features` copy because their source is already in main and R2 forbids a
pre-freeze copy (R2/T9 decision; Andre and Ecie initialled 13 December 2026).
Deployment still requires a freeze.

| File | Job | Basis | Key functions | Tests | Increment | Status |
|---|---|---|---|---|---|---|
| `stage2/likelihoods.py` | Our own log-likelihoods, P(alive), E[Y(t)] and E[M], in NumPy and SciPy; MLE fitting | Equations 4 to 8; Fader, Hardie and Lee (2005), Marketing Science and note 008; Batislam, Denizel and Filiztekin (2007); Gamma-Gamma: Fader, Hardie and Lee (2005), Journal of Marketing Research, Eqs. 3 and 4, and Fader and Hardie (2013), note 025, Eqs. 1a and 5; D2.12 | `ll_bgnbd`, `ll_pareto_nbd`, `ll_mbgnbd`, `ll_gamma_gamma`, `p_alive_*`, `expected_y_*`, `expected_m`, `fit_mle` | T2.01 to T2.03, T2.12 | S2.1 | merged in `s2.1` for the likelihoods and `fit_mle` (S2.1a); `fit_mle` minimizes mean negative log-likelihood (D2.12); the MBG/NBD expected-purchase formula has an independent integration check, but its published correction awaits source review |
| `stage2/fit.py` | Builds the four research models and provides the gate MAP fitter | 3.2.4, D2.2, D2.12; C-13; H-18 | `build(model, data, priors)`, `build_gate_models(data)`, `fit_map(model, data, starts)` | T2.04; S2.1b checks | S2.1, S2.2 | Gate models are `pareto_nbd` and `bg_nbd`; research orchestration is in `research.py` |
| `stage2/research.py` | Runs five-start MAP research fits, records trigger/independence evidence, and registers NetCDF outputs | 3.2.4, 3.2.5; Table 3.6; D2.3, D2.4, D2.12 | `run_research_fits(cfg)`, `fit_research_map(model, data, starts)`, `gamma_gamma_independence(data)` | T2.07 to T2.11 | S2.2 | implemented; each start status and fit fallback are stored in `model_fit.starts`; live runs require a current gate pass and Stage 1 data |
| `stage2/gate.py` | Runs the CDNOW gate: fits, compares 30 numbers, saves the pass, and refuses every other fit without a valid pass | 3.2.1.3, 3.2.2.2, D2.1, D2.12, C-01, C-13; decisions 1 to 22 and R3 of S2.1c | `run_gate(cfg)`, `require_gate()`, `compare(fits, published)`, `read_btydplus(cfg)`, `fingerprint(conn)`, `code_sha256()`, `relevant_files()`, `stage1_run_succeeded(conn)`, `stage1_data_is_current(conn)` | T2.05, T2.06, T2.28; S2.1c rule tests | S2.1c | built; refuses CDNOW data whose newest Stage 1 run, or the run that built its split, did not succeed (R3, 5 Dec 2026); the recorded gate run waits for S1.9b |
| `stage2/commands.py` | The `stage2 gate`, `stage2 fit`, `stage2 validate`, `stage2 freeze`, `stage2 report`, `stage2 seasonality` and `stage2 deploy` command-line steps | Stage 2 SPEC 4.2 to 4.8; decisions 1 of S2.3b, D2.8 and D2.11; decisions 4 and 8 of S2.5 | `COMMANDS` | T2.07 to T2.21, T2.24; S2.1c rule tests; `test_s2_3b_freeze_command_prints_the_record`; `test_s2_5_command_prints_the_rows`; `test_s2_5_command_refuses_with_allow_dirty` | S2.1c to S2.6 | built; deploy uses the D2.8 rate |
| `core/schema/stage2.sql` | The Stage 2 tables and their rules; the same text is in `docs/stages/stage2/schema.sql` | Table 3.12; decisions 8, 9, 10, 15 and 22 of S2.1c; R1, R2; H-23; T1 to T11 of the Stage 2 defense tables | `model_fit`, `model_param`, `gate_check`, `gate_attempt`, `gate_pass`, `model_trigger`, `independence_check`, `forecast`, `validation_metric`, `classification_metric`, `freeze`, `freeze_choice`, `seasonality_gap`, `customer_full_features` | T2.05, T2.07, T2.08, T2.11; S2.1c rule tests; `test_s2_defense_tables.py` | S2.1c, S2.2 | every defense table built; T1 to T11 and H-23 initialled by all three (8 Dec 2026, at `b40e6ed`); T1 to T3 use the agreed trigger, independence and fallback records |
| `stage2/forecast.py` | Expected transactions, P(alive), and optional expected spend for every eligible calibration customer | 3.2.4, 3.2.6, D2.7 | `forecast_split(fit, split, gamma_fit=None)`; `ForecastSplit` carries dates and `customer_calib` | T2.12 | S2.3 | built; supports Pareto/NBD, BG/NBD and MBG/NBD |
| `stage2/metrics.py` | MAE, RMSE, Spearman and classification metrics | Equations 28, 29, D2.6, D2.11 | `mae`, `rmse`, `spearman`, `confusion`, `classification_scores`, `classification_metrics` | T2.13, T2.15, T2.20, T2.21 | S2.3, S2.4 | built |
| `stage2/baselines.py` | Persistence forecast and hiatus activity classifier | 3.2.6, D2.5, D2.6 | `persistence(occ, split)`, `hiatus_h(occ, split)`, `hiatus_active(...)` | T2.14, T2.15 | S2.3 | built |
| `stage2/validation.py` | Scores selection-origin forecasts and baselines and shares forecast and metric writers with S2.4b | 3.2.6; 3.2.12; SPEC 4.4 | `run_selection_validation(cfg)`, `score_selection(conn, run_id, fit_run_id)`, `monetary_fit`, `save_forecasts`, `save_error_metrics`, `save_classification_metrics` | T2.12 to T2.15; `test_s2_3a_validation.py` | S2.3a, S2.4b | built |
| `stage2/selection.py` | Applies the selection rule of Section 3.2.6, writes the freeze row once, and writes the short tier's choice after the sealed file opens | 3.2.5, 3.2.6, Equations 28 and 29; D2.9, D2.12; C-25; H-23; T7, T11; R3 and decision 22 of S2.1c; decisions 1 to 4 of S2.3b | `select_and_freeze(cfg, *, config_dir=None)`, `record_choice(conn, run_id)`, `choose(candidates)` | T2.16, T2.17; the T2.11 selection exclusion; S2.3b refusal tests; `test_t11_written_once_rows_commit_with_their_run_success` | S2.3b | built; the S2.4b reporting run of a short-tier dataset calls `record_choice`; the freeze row and its run's success commit in one transaction (`registry.mark_succeeded`), and `reporting.py` does the same for the scores and the short tier's choice |
| `stage2/holdout.py` | The only reader of the sealed file. It calls `core.sealed.open_sealed_reader`, which checks the custodian guard, the freeze row and the file's SHA-256, and opens read-only; the connection it hands out also refuses ATTACH. The readers return tables, not the connection | 3.2.5, 3.2.12, Table 3.13; Stage 2 SPEC 2, 4.6 to 4.8; SD-1; H-25; decisions 1 to 4 of S2.4a | `open_reporting(dataset)`, `read_holdout_actual(dataset, split_id)`, `read_reporting_occasions(dataset)`, `read_adversarial_calib(dataset)`, `read_customer_full(dataset)` | T2.18; S2.4a rule tests | S2.4a | built |
| `stage2/reporting.py` | Writes reporting-origin forecast rows, scores transaction models and both baselines after the freeze, and records the short-tier choice | 3.2.5, 3.2.6; SPEC 4.6; D2.11; H-23 | `run_reporting_validation(cfg)` | T2.19, T2.20; `test_s2_4b_reporting.py` | S2.4b | built; opens reporting counts only through `stage2.holdout` |
| `stage2/report.py` | Writes aggregate-only JSON and Markdown Stage 2 reports, including accuracy, balanced accuracy, precision, recall and F1 from confusion counts, and registers both artifacts | 3.2.6; SPEC 4.6; D2.6, D2.11 | `build_report(conn, cfg, ...)`, `write_report(conn, cfg, ...)` | T2.21; `test_s2_4b_reporting.py` | S2.4b | built; one report pair per run, with no customer-level rows |
| `stage2/seasonality.py` | Adversarial expectations per month of P, the actual occasions of each month, the seasonality gap against the reporting ratio, the refit of the frozen family on a sealed adversarial calibration, and an aggregate report | 3.2.5, 3.2.9; Stage 2 SPEC 4.7; T8; decisions 1 to 9 of S2.5 | `month_windows`, `expected_by_month`, `actual_by_month`, `gap_table`, `run_seasonality_gap(cfg)` | T2.22, T2.23; `test_s2_5_seasonality_rules.py` | S2.5 | built, not merged; decisions 1 to 9 of S2.5 initialled by Ayes, Andre and Ecie (12 Dec 2026) |
| `stage2/deploy.py` | Full-window refit of the frozen family, horizons of 30 days, 90 days and 12 months | 3.2.6 | `deploy(cfg, *, annual_rate=... or monthly_rate=...)` | T2.24, T2.26 | S2.6 | implemented; non-synthetic runs require D2.8 |
| `stage2/deploy_report.py` | Aggregate JSON and Markdown report of the newest succeeded deploy run, labelled unvalidated | 3.2.6, 3.2.11, 3.2.12, 3.3.1; Stage 2 SPEC 4.8; deploy-report decision of S2.6 | `write_deploy_report(cfg, *, seed=0)`, `horizon_rows(forecast)` | T2.26; `test_s2_6_deploy_report.py` | S2.6 | built, not merged; the decision initialled by Ayes, Andre and Ecie (13 Dec 2026) |
| `stage2/clv.py` | Equation 9 CLV, independent of the library | 3.1.5, Equation 9, D2.8 | `clv(fit, gg_fit, data, months, d)` | T2.25 | S2.6 | implemented |
| `scripts/btydplus_check.R` | The second check of the gate: maximum-likelihood fits in R, saved in `config/constants/btydplus_cdnow.txt` | 3.2.1.3, 3.2.4; G1 to G3 | none | T2.28 | S2.1c | run on 3 December 2026. The Online Retail II run stays in S2.7 |

## 3. How to run

Run the Stage 2 test suite from the repository root with the project environment active:

```powershell
python -m pytest -q -m "not local_data"
```

The CDNOW checks use the registered `cdnow` config and `CLV_DATA_DIR` layout. The loader
verifies the configured SHA-256 before parsing the file.

The R result is already in the repository. It comes from R 4.3.3, BTYD 2.4.3 and BTYDplus 1.2.0. To make it again:

```powershell
Rscript scripts/btydplus_check.R <path of CDNOW_sample.txt> config/constants/btydplus_cdnow.txt
```

Run the gate after Stage 1 has saved the CDNOW file and everything is committed:

```powershell
python -m clvpipe stage2 gate --dataset cdnow
```

| Exit code | Meaning |
|---|---|
| 0 | All 30 numbers pass and the pass is saved |
| 3 | Refused: uncommitted code, old CDNOW data, no valid R result, or something changed during the run |
| 4 | Failed: a number is outside its limit, or a Python fit did not converge |

Run the gate again after a change in `core/`, `stage1/`, `stage2/fit.py`, `stage2/likelihoods.py`,
`stage2/gate.py`, `cdnow.yaml`, `published.yaml` (its CDNOW part), the R result or a library
version, and after a Stage 1 rerun on CDNOW. A change in a document, a test or another stage
needs no rerun.

Run the S2.2 research fits after Stage 1 has saved the dataset's calibration windows and a
current CDNOW gate pass exists:

```powershell
python -m clvpipe stage2 fit --dataset online_retail_ii --seed 0
```

The command records the five MAP optimizer attempts for every fit, the earliest-window MBG/NBD
trigger and a per-split Gamma-Gamma independence result. Fit results and optimizer
attempt/fallback records go to `model_fit`; fitted parameters go to `model_param`. Selected
MAP outputs are saved with the library as NetCDF
artifacts, including calibration data needed to rebuild the model. If Gamma-Gamma has no
eligible customers, its zero-customer fallback is stored in `model_fit` with a NULL
log-likelihood and `converged = 0` (T3 of #39).

Score the latest successful research run on the unsealed selection holdout:

```powershell
python -m clvpipe stage2 validate --dataset synthetic
```

This requires a current gate pass, a successful Stage 1 run, a complete latest research fit
run, calibration occasions and selection actuals for exactly the calibration customers.
It writes forecasts for each transaction model, MAE and RMSE for those models and persistence,
and classification counts for those models and hiatus. Each run records the excluded new-customer
count. Existing forecasts for the same fit and horizon are reused only if they match exactly;
each validation run adds its own metric rows. A transaction fit that did not converge is
skipped when its parameters are missing, not finite or not positive, or when it gives no valid
forecast; its model name is included in the resolved configuration hash and logged. A converged
fit in either state stops the run. When Gamma-Gamma has no finite parameters, is non-converged,
has invalid parameters or has `q <= 1`, the command logs the reason and stores transaction
forecasts without spend. The fallback reason is also included in the run's configuration hash. A repeat buyer without a finite positive mean
spend has no monetary forecast; the command logs the count. If every transaction fit has no
parameters, hiatus gaps are undefined, or transaction forecast parameters are unsupported, the
run fails rather than publishing partial scores. If Gamma-Gamma does not converge on `ato`,
the defense's part 5 and deck should state that its spend forecasts are unavailable.

`stage2 validate` scores only the unsealed selection holdout; reporting-origin scoring is a
separate S2.4b command after the freeze. Online Retail II is short-tier and therefore receives
its candidate scores and model choice only from that reporting run.

Write the freeze after the research fits and, for a long-tier dataset, after the
selection-origin scores of `stage2 validate` (S2.3a). The fits must name the current gate
pass: after a change to a gate file, run `stage2 gate`, `stage2 fit` and `stage2 validate`
again, in that order, before the freeze:

```powershell
python -m clvpipe stage2 freeze --dataset online_retail_ii
```

The freeze row is written once and never changes. Before the command runs on a real dataset,
Ecie and Ayes confirm that no Stage 1 change is pending for that dataset (H-29): after the
freeze, Stage 1 refuses to rerun (SD-8). A dry run uses a temporary `CLV_DATA_DIR`. The
command runs on committed code only, and the recorded runs use the `backend-lock` commit
(SC-1). A long-tier dataset freezes the converged model with the lowest selection-origin MAE.
A short-tier dataset freezes its candidates and the rule; the S2.4b reporting run then opens
the sealed file, scores every converged candidate and both baselines, and calls
`selection.record_choice`, which writes the model to `freeze_choice` (H-23). The choice runs
on the commit recorded in the freeze row (T11).

Run S2.4b after the freeze:

```powershell
python -m clvpipe stage2 report --dataset online_retail_ii
```

The report command requires a current gate pass and a successful reporting fit run from the
freeze evidence. It opens the reporting counts only through `stage2.holdout`, scores each
reporting fit with complete, finite and positive parameters plus the persistence and hiatus
baselines, and skips a fit that did not converge when it has no usable parameters or forecast
(it is listed as not scored in the report). A long-tier headline whose frozen fit did not
converge is scored and marked as not converged; a frozen model that cannot be scored stops the
run and writes no reporting score. It stores the metrics and per-customer reporting forecasts
in one `report` run. A usable converged Gamma-Gamma fit supplies spend forecasts; otherwise the
command logs the fallback and stores transaction forecasts without spend. A short-tier run calls `selection.record_choice` after all
converged candidates and both baselines have been scored. The command refuses if the freeze
commit differs from the reporting run's commit, for both tiers. A long-tier report after later
backend changes therefore requires checking out the freeze commit. A short-tier rerun refuses
before opening the sealed file because its choice is written once. The command writes one
aggregate-only JSON/Markdown pair
under the dataset's `reports/` folder and records both files as artifacts of the run. The report
includes the gate, trigger, fit parameters, independence check, selection and reporting metrics,
freeze evidence, excluded new-customer count and the short-tier same-data flag; it contains no
customer-level rows. It identifies non-converged fits and compares the headline with persistence
on MAE and with hiatus on total classification errors (FP + FN).

| Exit code | Meaning |
|---|---|
| 0 | The freeze row is written |
| 2 | Refused: uncommitted code, or no main file |
| 3 | Refused: the gate has no current pass |
| 4 | Refused: the tier is not validated, the freeze row exists already, a fit or score is missing, failed or out of date, the fits do not name the current gate pass, a failed Stage 1 run built the split, or no model converged |

Run S2.5 after the freeze, on a long-tier dataset whose adversarial split is not skipped:

```powershell
python -m clvpipe stage2 seasonality --dataset ato
```

The command needs a clean tree at the commit recorded in the freeze row, as `stage2 report`
does, so run it on `backend-lock`; `--allow-dirty` does not change that (decision 4 of S2.5).
It also needs a current gate pass and the frozen family's converged reporting fit naming
it. It reads the reporting and adversarial counts, the occasions after the reporting cutoff
and, when `calib_ref` is NULL, the adversarial calibration, all through `stage2.holdout`.
When P opens the reporting holdout (`calib_ref = 'reporting'`) it reuses the reporting fit;
otherwise it fits the frozen family again with five MAP starts, seeded by `--seed`, and
records that fit on split `adversarial`. It writes one `seasonality_gap` row per month of P
and one `all` row for the reporting holdout, prints them, and writes an aggregate-only
`stage2_seasonality_run_<run_id>` JSON and Markdown pair under `reports/`. A rerun adds a
new set of rows (T5). Exit code 2: uncommitted changes, with or without `--allow-dirty`;
3: the gate has no current pass; 4: no freeze, another commit than the freeze row's, not the
long tier, a missing or skipped split, a reporting fit that did not converge or names an old gate pass, a failed Stage 1 run, a refit
that did not converge, or monthly totals that disagree with the sealed counts.

The sealed file has no command of its own. After the freeze row exists, Stage 2 code reads it
through `stage2.holdout` (S2.4a), with a dataset ID or its config:

```python
from clvpipe.stage2 import holdout

actual = holdout.read_holdout_actual("online_retail_ii", "reporting")  # customer_key, y
occasions = holdout.read_reporting_occasions("online_retail_ii")  # holdout_orders
full = holdout.read_customer_full("online_retail_ii")  # customer_full
```

`read_adversarial_calib` and `read_holdout_actual(dataset, "adversarial")` give S2.5 the
adversarial rows. Each call opens the sealed file, checks it and closes it again. A call
before the freeze, or on a sealed file whose hash differs from `sealed_sha256` on the
reporting row, raises `SealedReadRefused` (exit code 3). A local dataset passes the custodian
guard first. `open_reporting` hands out the read-only connection itself, for a query no
reader covers; use it only inside a `with` block, and prefer a reader.

## 4. What the tests prove

- T2.01 checks published CDNOW log-likelihoods from the configured public sample.
- T2.02 checks the independent catalogue likelihoods against PyMC-Marketing and retains
  numerical-integration checks.
- T2.03 checks likelihood fitting, including synthetic BG/NBD and Pareto/NBD recovery;
  the Pareto/NBD regression verifies that optimization leaves its initial point and
  increases the independent log-likelihood.
- T2.04 checks that every free gate-model variable has a `HalfFlat` prior.
- The S2.1b fit check verifies published CDNOW MAP/MLE estimates and likelihoods. The
  S2.1c T2.05 check owns the gate harness and `gate_pass` rows.
- T2.05 checks the gate itself: real CDNOW passes and saves one pass, and one number outside
  its limit saves none.
- T2.06 checks `require_gate`: it refuses without a pass and after a change in the model code.
- T2.03 and T2.04 cover the shared near-tie selection rule when a lower-likelihood converged
  start is within tolerance of the best finite likelihood.
- T2.07 to T2.11 cover the trigger and its ordering, Gamma-Gamma filtering and independence,
  optimizer-status/fallback records, real model reloads, and the NetCDF-to-registry hash. The
  T2.11 selection exclusion is in S2.3b: a fit with no converged start is listed in the freeze
  evidence as not converged and is never selected.
- T2.16 checks the rule through `select_and_freeze` on constructed scores: the lowest MAE wins
  even with the highest RMSE, an MAE tie within 1e-9 goes to the lower RMSE while a gap of
  2e-9 is no tie, a full tie follows D2.9, and a model that did not converge is excluded. The
  short tier's freeze names no model and is flagged, and its choice through `record_choice`
  follows the same rule at the reporting origin. The freeze row refuses an update, a delete
  and a second row.
- T2.17 checks that a reporting-origin score of a long-tier dataset is refused before
  `select_and_freeze` and accepted after it.
- T2.19 checks that S2.4b writes reporting-origin error and classification rows for each
  scored model and both baselines, with the calibration count and excluded new-customer count.
- T2.20 checks Spearman correlation against a hand-computed tied-rank example.
- T2.21 checks that the Stage 2 JSON/Markdown reports are aggregate-only and that the short-tier
  report shows the selected-and-scored-on-the-same-data limitation.
- `test_t11_written_once_rows_commit_with_their_run_success` makes the run's final update fail, for
  both tiers: the freeze row and the choice still name runs that succeeded.
- The S2.3b refusal tests check that nothing is frozen for a tier that is not validated, on
  scores that are missing, failed or of older fits, when a newer fit or validation run
  failed, on fits older than the newest Stage 1 run, on a split built by a failed Stage 1
  run, on fits of a gate pass that is no longer current or with no pass at all, or when no
  model converged; that `choose` refuses a converged candidate whose MAE or RMSE is missing
  or not finite, instead of ranking it; and that the choice needs the short-tier freeze, its
  commit, both baselines and a score for every converged candidate.
- T2.28 checks the R result against `fit_mle` on real CDNOW.
- The S2.1c rule tests check each decision of S2.1c in a small Git repository of their own.
- T2.12 compares expected transactions and P(alive) with PyMC-Marketing at fixed MAP parameters,
  and checks the MBG/NBD formulas against the independent likelihood functions.
- T2.13 checks hand-computed MAE and RMSE and that RMSE is not below MAE.
- T2.14 checks persistence counts, including the first-purchase exclusion, and zero-count customers.
- T2.15 checks the rounded hiatus horizon, active flags and classification metrics.
- The synthetic S2.3a integration tests check persisted model and baseline metrics, fit linkage,
  reruns, missing actuals, atomic rollback and refusal to score without a selection split.
  T2.12's PyMC-Marketing comparison still uses fixed parameters, not a live MAP fit.

- T2.18 builds the sealed file with a real Stage 1 run of the seeded synthetic export in a
  temporary data folder. The reader and every table reader refuse before the freeze row and
  after one holdout count is changed in the sealed file. On the connection, updates, deletes,
  new tables and ATTACH all fail, and neither file changes. A gate dataset refuses a freeze
  row of any tier, so the reader refuses it; with the stand-in freeze table of the Stage 1
  tests, the reader checks the hash on the gate row. `lint-imports` keeps the contract, a
  third importer breaks it, and a reader that stops importing `core.sealed` breaks it too.
- T2.22 checks, for Pareto/NBD, BG/NBD and MBG/NBD, that the months of P add up to the
  whole-holdout forecast of `forecast_split` to 1e-9, for P in November and December, in
  December and January across a year, and in January and February of a leap year; that the
  month bounds meet end to end and end at the holdout length (D2.7); that a month counts the
  occasions of its own days only; and that the stored month rows of a run add up the same way.
  The sum check inside the run confirms the horizon only, because the monthly differences
  telescope to E[Y] at the end of the last month; the partition test is what proves how the
  holdout is split between the months.
- T2.23 builds two seeded exports inside the test (H-28): a Pareto/NBD purchase process with
  the rate doubled in November and December, and the same process without the peak. The
  Stage 1 rule places P on November and December; each month ratio is above 1.3 and above the
  reporting ratio with the peak, and every ratio lies between 0.9 and 1.1 without it. One
  rules test runs the planted export through the split builder, the freeze and the S2.5 run
  and finds the same in the stored rows.
- The S2.5 rule tests check, on files built by the real split builder and frozen by
  `select_and_freeze`: reuse of the reporting fit when P opens the holdout; a refit of the
  frozen family on the sealed calibration, recorded with its NetCDF file; the monthly actuals
  against the sealed counts; reruns that add rows; an aggregate-only report; the command
  output; and refusals, before any run row and without opening the sealed file, for no
  freeze, a short tier, a skipped split, adversarial holdout months that are not P, a
  reporting fit that did not converge, a gate run again after the freeze, a failed Stage 1
  run, uncommitted changes at the freeze commit and a clean tree on another commit, through
  the Python function and through `stage2 seasonality --allow-dirty`. A run row whose commit
  is not the freeze commit fails before the sealed file opens. A refit that does not converge is recorded and stops the run before any gap row, a
  converged refit followed by a failing check leaves no fit and no gap row, a report that
  cannot be written leaves no gap row, a failed second report file leaves neither file and
  quotes no path, a rolled-back refit leaves no NetCDF file, and the table refuses a row
  before the freeze.
- The S2.4a rule tests check that each table reader returns the sealed rows, the reporting
  counts for exactly the reporting calibration customers of the main file, the refusal of the
  adversarial calibration when the split reuses the reporting one (its counts are still
  given), a fixed refusal message for any other split that does not repeat the argument, and
  the custodian guard for a local dataset.

## Deviation and dependency record

- MLE minimizes mean negative log-likelihood over log parameters and restores the summed log-likelihood after optimization.
- Gate MAP fits use five fixed starts, pass each through `map_kwargs={"initvals": start}`, and
  record a finite-difference independent mean-loglikelihood gradient for each start.
- `fit_map`, `fit_mle` and research fits share `_select_best_start`: choose the highest-LL
  converged point within `1e-6 * abs(best finite LL)` of the best finite point; if none qualifies,
  keep the best finite point and mark it non-converged. Gate MAP uses the gradient threshold,
  MLE uses the L-BFGS-B success flag, and research MAP requires optimizer success as well as
  its gradient check (proposed D2.12 amendment, group sign-off pending).
- S2.2 generates one default MAP start and four seeded log-scale perturbations per model/window.
  Trigger and independence rows commit before optimization begins, so they remain available if a
  later fit fails. The starting values and 0.5 log-scale spread are implementation choices.
- The MBG/NBD decision is included in `resolved_config` before `run_context`, so its hash binds
  the trigger; `model_trigger` is the readable copy required by T1 of #39 and is a deviation from
  SPEC 4.3.
- `independence_check` stores `pearson_r`, nullable `passed` and `reason`; undefined results have
  `passed = NULL` and a reason. A finite r with fewer than four eligible customers may have no
  Fisher interval (T2 of #39).
- A Gamma-Gamma fit with no eligible customers stores its fallback with zero customers, NULL
  log-likelihood and `converged = 0` (T3 of #39).
- Selection validation skips a transaction fit that did not converge when its parameters are
  missing, not finite or not positive, or when its forecast is invalid, and records the model
  names in its configuration hash and logs. A converged fit in either state stops the run, and
  so does a run in which no transaction fit can be scored. A missing, non-converged or invalid
  Gamma-Gamma fit leaves spend empty without stopping transaction scores. The expected-value functions reject
  `a = 1` for BG/NBD and MBG/NBD, `s = 1` for Pareto/NBD, and `q <= 1` for Gamma-Gamma.
- The hiatus boundary includes the date `calib_end - h` calendar months. Model classification
  treats `P(alive) >= 0.5` as active and `y >= 1` as the active truth.
- The S2.3a change to the S2.1a MBG/NBD forecast permits `0 < a < 1` and changes a gate file.
  Existing gate passes no longer count. After it merges, rerun the gate, research fits and
  validation in that order before recording results.
- The S2.1b fit check builds its CDNOW calibration with `stage1.features.rfm_t`, because it is older than the S1.7 split module. The gate of S2.1c reads the saved `customer_calib` rows.
- The hash of the model code is saved in `gate_attempt`, and `gate_pass` points to it by `attempt_id`.
- `stage2.sql` holds every defense table (T1 to T11, `DECISIONS.md`, section "The Stage 2 defense tables"). Rows that hold anything dated after the reporting cutoff wait for the `freeze` row, and the triggers say which test or decision refuses them. The short tier freezes its candidates and the rule first, and `freeze_choice` records the model the rule picks after the sealed file opens (H-23). The tables of a run are append-only (T5); `customer_full_features` is the exception, because S2.6 reruns replace it. A file built with the previous script refuses writing and is rebuilt by rerunning Stage 1; the change to `core/` also ends every earlier gate pass (decision 11).
- The R script prints fixed texts for file problems, so no path of a laptop is shown.
- T2.28 and the R script move from S2.7 to S2.1c (G1, G3).
- The freeze has a command of its own, `stage2 freeze`, and its own Stage 2 run
  (`step = 'freeze'`); the kit names no command for it (decision 1 of S2.3b).
- The freeze reads the newest `stage2 fit` run and, for the long tier, the newest
  `stage2 validate` run, as S2.3a reads them. It refuses when either did not succeed, when
  the scores belong to older fits or miss a converged model, when a fit does not name the
  current gate pass, and when the newest Stage 1 run failed or is newer than the fits, or a
  failed run built the split that decides (decision 2 of S2.3b; T5; R3 and decision 22 of
  S2.1c).
- Each candidate of the evidence also names its model, and a scored one its `n_scored` and
  `n_new_excluded`; the evidence also names the research run and the scoring run. T7 requires
  `fit_id` and `converged`, and for a converged long-tier candidate `metric_id`, `mae` and
  `rmse`.
- With no converged model the freeze is refused and the group decides (decision 4 of S2.3b);
  SPEC 4.5 and D2.12 do not cover that case.
- `record_choice` writes `freeze_choice` with the same rule function as the freeze (H-23;
  decision 3 of S2.3b).
- `stage2 freeze` and `stage2 report` mark their own run `succeeded` with
  `registry.mark_succeeded`, as the last write of the transaction that holds their rows. A failed
  final update cannot leave a freeze row or a choice under a run that did not succeed. A write
  added to either step goes before that call (`DECISIONS.md`, section S2.3b).

- S2.4a gives four table readers beside the three names of SPEC 2 and 4.6:
  `read_holdout_actual` and `read_adversarial_calib` join them, and `open_reporting` is a
  context manager that closes the file (decision 1 of S2.4a, H-25).
- The pack of S2.4a says the reader checks the gate row for CDNOW. A gate dataset has tier
  `gate`, and the `freeze` table takes only a long or a short tier (T7), so CDNOW never has a
  freeze row and its sealed file is never read. T2.18 shows both sides (decision 2 of S2.4a).
- The connection that `open_reporting` hands out runs with `query_only` and allows no attached
  database. A connection opened with `mode=ro` can still attach another file for writing,
  the main file included (decision 4 of S2.4a).
- The T2.18 tests freeze the dataset with `selection.select_and_freeze` (S2.3b) on one
  converged research fit and its selection score; the gate pass that the fit names stands in
  for the current one, as in the S2.3b tests.

- S2.5 reads SPEC 4.7 step 2 with month bounds at the end of the day before a month's first
  day, so the months add up to the holdout (decision 1 of S2.5).
- S2.5 runs only on a clean tree at the freeze commit, as S2.4b does, and refuses
  `--allow-dirty` (decision 4 of S2.5; Ecie's review and Andre's reply on pull request 50).
  A freeze is written once and Stage 1 cannot rerun after it (SD-8), so S2.5 must merge
  with the backend pull requests by Sunday 13 December, 10:00, for the recorded freezes on
  `backend-lock` (Sunday 13 December, 12:00) to carry it. The third amendment of SC-1
  (pull request 57) lets it merge until Sunday 14:00 under N5, before any freeze on a real
  dataset, with the next numbered tag; every Stage 2 step of every dataset is then run on
  that tag. A dataset frozen on a commit without S2.5 cannot run it; its treatment is open
  for the group.
- S2.5 writes its own report pair; `report.py` is unchanged (decision 6 of S2.5).
- The T2.23 exports are built inside the test, option b of H-28 (decision 7 of S2.5).
- `stage2 seasonality` is a command of its own; the kit names none (decision 8 of S2.5).

- `environment.yml` holds `arviz`, `arviz-base`, `arviz-plots` and `arviz-stats` below 1.4
  (pull request 71, N5 of 23 December 2026, decided by all three; merge commit `backend-lock-4`).
  `pymc-marketing` 1.5.0 imports `compute_ecdf` from `arviz_stats.ecdf_utils`, which
  `arviz-stats` 1.4.0 removes, so with 1.4.0 `stage2.fit` cannot be imported. The pins match
  `conda-lock.yml`, which is unchanged. Remove them only together with a `pymc-marketing`
  upgrade, by a group decision.

## 5. Panel questions

- Why divide the MLE objective by customer count? It stabilizes optimizer scaling; reporting multiplies back to the summed log-likelihood.
- Why record a MAP gradient when selection is likelihood-based? The gradient determines whether a
  near-tie point qualifies as converged; the shared selector then chooses the highest-LL
  converged point within tolerance.
- Why three ways to fit the same two models? MAP is the method of the thesis, the R fit is other people's code in another language, and `fit_mle` is our own second method.
- Why does only the newest gate run count? An older pass can come from code or data that is no longer used.
- How will later local-data fits reuse the same model implementation? Call `build(model, data, priors)` with their registered model ID, calibration data and chosen priors.
- How is the model of a short export such as Online Retail II chosen? The freeze fixes the candidates and the rule before the sealed holdout opens; the rule then picks the lowest reporting-origin MAE, and every figure carries the same-data flag (H-23).
- What if a model wins on MAE and loses on RMSE? The rule stands; the freeze evidence keeps the MAE and RMSE of every candidate, so the report shows it (SPEC 4.5).

- How large is the seasonality gap, and how do you know the measurement works? Each month of
  P has actual over expected purchases from the adversarial cutoff, beside the same ratio for
  the whole reporting holdout (`seasonality_gap`). On a synthetic export with the rate
  doubled in November and December the code finds month ratios near 1.8 against a reporting
  ratio below 1; on the same export without the peak every ratio stays between 0.9 and 1.1
  (T2.23).
- How do we know no model saw the reporting holdout before the freeze? Only `stage1.splits` writes the sealed file and only `stage2.holdout` reads it (`lint-imports`); the reader refuses without a freeze row and when the file differs from the hash stored at sealing; and the main file refuses a reporting metric before the freeze (T2.17).

## 6. Handover record

- T2.05 is the test of the S2.1c gate harness and its `gate_pass` rows.
- S2.2 calls `gate.require_gate()` before its first fit and saves `run_id` of the returned pass in `model_fit.gate_run_id`.
- S2.2 tests make a pass with `tests/helpers/gate.py`.
- A change in `fit.py` or `likelihoods.py` cancels the pass, so the gate runs again after S2.2.
- The S2.2 registry writes use the defense-table schema from #39: trigger values are bound into
  the run configuration and stored readably, independence values use the agreed columns, and
  empty Gamma-Gamma eligibility is recorded as a fallback row.
- The recorded gate run needs the saved CDNOW file of S1.9b and the R result.
- The CDNOW fit check is an S2.1b check named `test_s2_1b_cdnow_map_and_mle_match_published_values`.
- C-01 is recorded as `-9582.4` with the manuscript page and settled environment decision cited in Stage 1 `DECISIONS.md`.
- H-18 records the reusable `build(model, data, priors)` interface and the MAP fit result contract.
- S2.4b calls `selection.record_choice(run.conn, run.run_id)` inside its reporting run of a
  short-tier dataset, after it writes the reporting `validation_metric` row of every converged
  candidate of the freeze row, the persistence row and the hiatus row. That run is on the
  commit of the freeze row (T11).
- The freeze reads the selection-origin rows of S2.3a (H-22): one `validation_metric` row
  per scored transaction fit, with `predictor` the model and `fit_id` set, and the
  persistence row with no `fit_id`. A fit that did not converge and has no usable parameters or
  forecast gets no row, and the freeze lists it as not converged (D2.12). `record_choice` reads the reporting-origin rows
  of S2.4b the same way, with the hiatus row as `predictor = 'hiatus'` in
  `classification_metric`.

- S2.4b (Andre) reads the reporting counts with `holdout.read_holdout_actual(dataset,
  "reporting")`: the same `customer_key, y` frame that S2.3a reads for the selection split,
  for exactly the reporting calibration customers of the main file. The calibration rows and
  the occasions before the cutoff stay in the main file.
- S2.5 (Ayes) reads `read_reporting_occasions`, `read_adversarial_calib` and
  `read_holdout_actual(dataset, "adversarial")`. A split that reuses the reporting
  calibration is refused by `read_adversarial_calib`, because SPEC 4.7 step 1 reuses the
  reporting fit.
- S2.6 (Andre) reads `read_customer_full`. A dataset without a split (too short) has no
  sealed file and no freeze; its `customer_full` rows are in the main file (S1.7), and T9
  leaves that case to S2.6.
- H-25 (what the reader returns) is agreed: Andre initialled it with decisions 1 to 4 of
  S2.4a in pull request 45 on 9 December 2026, as design agreement and not merge approval;
  Ayes and Ecie initialled the same decisions on 10 December 2026.
- SC-1: the amendment of 9 December 2026 (pull request 46, decided) moved the backend lock to
  Friday 11 December 2026, 22:00. S2.4a merges after S2.3b and before that lock, because
  G2-D item 3 (freeze and reporting metrics) needs both on `backend-lock`. The second
  amendment of 11 December 2026 moved it to Monday 14 December 2026, 22:00, and the third
  amendment of 12 December 2026 moves it to Sunday 13 December 2026, 12:00. The recorded
  runs that read the sealed file are made on `backend-lock` on Sunday 13 December.

- S4.2 (Ecie) reads `seasonality_gap` for the calendar layer: the newest succeeded run with
  step `seasonality` holds one row per month of P on split `adversarial` and one `all` row
  on split `reporting`; `gap` is the month ratio minus the reporting ratio. Rows exist only
  for a long-tier dataset after its freeze (T6, T8).
- The custodian runs `stage2 seasonality --dataset ato` after S2.5 merges (CHECKLIST C).
- The G2-D evidence pack is `CHECKLIST.md` Section D (laid out on 13 December 2026, branch
  `docs/g2d-pack`, pull request 62): the four G2-D items and tables for the recorded gate and
  Stage 2 runs. Andre entered the first recorded evidence on 14 December 2026 (commit `9add22d`):
  run IDs, report sha256 prefixes, the `backend-lock` N8 and the fresh-clone test runs. Every box
  is still unticked; the remaining fields are filled as the evidence is confirmed, and the pack
  cites only runs on `backend-lock` or a numbered tag. The order of the `ato` Stage 2 run and G1
  is decision 4 of the `DECISIONS.md` section "G2-D evidence pack" (Ecie and Andre initialled;
  Ayes after the run-order check). `defense-50` is `c172101` (16 December 2026), with
  `backend-lock-2` (`c3f07c3`, pull request 61) and `backend-lock-3` (`c172101`, pull request 65);
  neither merge touches a gate-hashed file, so the `backend-lock` gate pass holds. G2-D is not
  yet signed: the Section D heading says "to be signed by Andre" (corrected 23 December 2026),
  and the date goes in with the gate signature.

## 7. Explain-it-back check

Before handing this increment over, explain how the independent likelihood is evaluated at
the returned MAP parameters, why five starts are kept, and which S2.1c test owns the
`gate_pass` result.
