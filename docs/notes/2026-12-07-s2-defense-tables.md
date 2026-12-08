# 2026-12-07 S2.1c The Stage 2 defense tables

Stage: 2   Driver: Ayes   Reviewer: Andre   Branch: see the pull request   PR: from this branch   Tag: none

Status: proposed. Ayes initials T1 to T11 and H-23, and Ecie confirms them as they read at `de04103` (her row filled in by Ayes at her request). T5 gained one sentence after that, in answer to Andre's re-review; Andre confirms T1 to T11 and H-23, and Ecie that sentence, in the pull request (`DECISIONS.md`, section "The Stage 2 defense tables").

## What changed, in plain words

`stage2.sql` now holds every table Stage 2 writes before the defense, not only the gate and fit tables. The database itself refuses the rows that would break a rule of the SPEC: a second or changed freeze row, a short-tier choice that does not follow the frozen rule, a reporting-origin score of a long-tier or short-tier dataset before the freeze, a deployment figure before the freeze, a deployment fit outside the frozen family, a forecast built from the wrong fit, and a fit marked converged without a log-likelihood. The tables of a run are append-only, so no update, delete or replacing insert can undo a rule checked on insert. This is the single schema change that decision 10, G7 and R1 asked for, made before the backend lock of SC-1.

## Files

| File | Change | What it holds |
|---|---|---|
| `src/clvpipe/core/schema/stage2.sql` | Changed | Nine new tables, each with its `Basis:` line; two relaxed columns of `model_fit`, two new columns of `model_param`; the triggers of T4 to T7 and T11, and the SD-99 zero rule of T9 |
| `docs/stages/stage2/schema.sql` | Changed | The same text, checked by `test_s2_1c_schema_copy_is_identical` |
| `tests/stage2/test_s2_defense_tables.py` | New | The rules of T1 to T11 and H-23 |
| `tests/stage2/test_s2_1c_gate_rules.py` | Changed | A deployment fit in the CDNOW file is now refused by the freeze rule before its CHECK; `test_t2_24_deployment_fit_names_its_pass` checks that CHECK after a freeze |
| Stage 2 `DECISIONS.md`, `HANDOVER.md` | Changed | T1 to T11 and H-23 with their sign-off table; the code map row of `stage2.sql` |

No Python module changes. `core/db.py`, `stage1.sql`, the configs, `environment.yml` and the lock file stay as they are.

## Tests

The 30 rule tests of the first commit fail against the previous script (missing tables and columns). The T9 tests that followed Andre's review check every column rule of `customer_full_features`; the two SD-99 cases fail without the new triggers. With the new script:

- `pytest -q -m "not local_data"`: every test passes; the skips are the downloaded-file tests (CDNOW, Online Retail II, Pakistan).
- `ruff format --check .`, `ruff check .` and `lint-imports` pass.
- `test_s2_defense_tables.py` covers T2.16 (the freeze row cannot be changed, deleted or replaced), the database half of T2.17 (a reporting metric of either tier before the freeze), the refusal half of T2.24 and the frozen family of a deployment fit, the source fit of a forecast (T4), the append-only tables of a run and a metric that is the score of its own fit (T5), the evidence of the freeze and the long-tier rule (T7), the commit and baselines of the short-tier choice (T11, H-23), R2, the short-tier choice of T11 (lowest MAE, the RMSE tie-break, written once), and the checks of T1 to T5 and T7 to T10. The tests added on 8 December fail against the script of `52280b1`.

## Decisions used

- Decision 9 of S2.1c: no Stage 2 table links to `split`.
- Decision 10, G7, R1 and R2 of S2.1c: all defense tables in one change; `customer_full_features` empty until the freeze.
- H-21: Ayes writes `stage2.sql`.
- D2.3, D2.4, D2.12: the trigger, the independence check and the fallback rows they need.
- T1 to T11 and H-23: made in this change. Ayes initials them; Andre and Ecie confirm the text of 8 December 2026 in the pull request.
- C-37 (manuscript Sections 3.2.5 and 3.2.6): resolved in code by H-23 on 8 December 2026.

## Manuscript basis

- Sections 3.2.4 to 3.2.6 and 3.2.12; Table 3.12; Table 3.13.

## Deviations from the SPEC

- T1: the MBG/NBD decision is kept in `model_trigger` as well as in the run configuration, because `run` stores only the configuration's hash (SPEC 4.3 step 3, SPEC 2).
- T4 and T8: `forecast` adds `horizon` to the Table 3.12 key, and `seasonality_gap` adds `run_id`.
- T6: SPEC 4.5 names the long tier only. The trigger also holds back the short tier's reporting metrics until the freeze, as Rule S requires for every dataset with a sealed reporting holdout.
- T7: `freeze` is not in Table 3.12 (C-25). The short-tier freeze names no model, and its evidence holds the candidates without reporting-origin scores, which SPEC 4.5 places in the freeze row. The evidence names the fit and metric rows it summarises, and the database checks that it matches them.
- T11 and H-23: `freeze_choice` is in neither the Stage 2 contract (SPEC 2) nor Table 3.12. It records the short tier's choice, made by the frozen rule after the sealed file opens. SPEC 4.5 has the short tier select before the freeze, which cannot run (C-37).

## Questions for the group

- None. H-23 resolves C-37, and the header of the increment notes against CONTRIBUTING Section 6 is handled separately, after the lock.

## Next

- Pull request 34 (S2.2) rebases on this change: it drops its own `stage2.sql` edits, writes the T2 columns of `independence_check`, and stores the zero-customer fallback (T3).
- S2.3a and S2.3b write `forecast`, `validation_metric`, `classification_metric`, `freeze` and `freeze_choice` against these columns. S2.4b reads the short tier's model from `freeze_choice`.
- The CDNOW file and every dataset file with Stage 2 tables are rebuilt, and the gate runs again on `backend-lock` (SC-1).
