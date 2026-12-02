# Stage 2 Code Walkthrough and Handover

This repository file records the Stage 2 code map, run instructions, test evidence,
deviations and handover status. `DECISIONS.md` records choices used by the code.

## 2. Code map

Paths are relative to `src/clvpipe/`.

| File | Job | Basis | Key functions | Tests | Increment | Status |
|---|---|---|---|---|---|---|
| `stage2/likelihoods.py` | Independent BG/NBD, Pareto/NBD, MBG/NBD and Gamma-Gamma likelihoods and forecasts; MLE fitting | Stage 2 SPEC §§4.1, 4.2; D2.12 | `ll_pareto_nbd`, `ll_bgnbd`, `ll_mbgnbd`, `ll_gamma_gamma`, `fit_mle` | T2.01-T2.03 | S2.1a | available on this branch |
| `stage2/fit.py` | Shared model construction and MAP fitting for gate and later research fits | Manuscript §3.2.1.3; Stage 2 SPEC §4.2; C-13; D2.12; H-18 | `build`, `build_gate_models`, `fit_map` | T2.04; S2.1b checks | S2.1b | branch in review |

## 3. How to run

Run the Stage 2 test suite from the repository root with the project environment active:

```powershell
python -m pytest -q -m "not local_data"
```

The CDNOW checks use the registered `cdnow` config and `CLV_DATA_DIR` layout. The loader
verifies the configured SHA-256 before parsing the file.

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

## Deviation and dependency record

- MLE minimizes mean negative log-likelihood over log parameters and restores the summed log-likelihood after optimization.
- MAP fits use five fixed starts, pass each start through `map_kwargs={"initvals": start}`, keep the highest-LL point, and record a finite-difference independent mean-loglikelihood gradient for each start.
- CDNOW calibration uses `stage1.features.rfm_t`; this is an S1.7 gap because the S1.7 split module is not merged.

## 5. Panel questions

- Why divide the MLE objective by customer count? It stabilizes optimizer scaling; reporting multiplies back to the summed log-likelihood.
- Why record a MAP gradient when MAP is selected by highest likelihood? It makes optimizer status observable; the highest-LL point, not the illustrative gradient threshold alone, is selected.
- How will later local-data fits reuse the same model implementation? Call `build(model, data, priors)` with their registered model ID, calibration data and chosen priors.

## 6. Handover record

- T2.05 is reserved for the S2.1c gate harness and its `gate_pass` rows.
- The CDNOW fit check is an S2.1b check named `test_s2_1b_cdnow_map_and_mle_match_published_values`.
- C-01 is recorded as `-9582.4` with the manuscript page and settled environment decision cited in Stage 1 `DECISIONS.md`.
- H-18 records the reusable `build(model, data, priors)` interface and the MAP fit result contract.

## 7. Explain-it-back check

Before handing this increment over, explain how the independent likelihood is evaluated at
the returned MAP parameters, why five starts are kept, and which S2.1c test owns the
`gate_pass` result.
