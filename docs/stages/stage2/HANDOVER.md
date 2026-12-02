# Stage 2 Code Walkthrough and Handover

## 2. Code map

Paths are relative to `src/clvpipe/`.

| File | Job | Basis | Key functions | Tests | Increment | Status |
|---|---|---|---|---|---|---|
| `stage2/likelihoods.py` | Independent BG/NBD, Pareto/NBD, MBG/NBD and Gamma-Gamma likelihoods and forecasts; MLE fitting | Stage 2 SPEC §§4.1, 4.2; D2.12 | `ll_pareto_nbd`, `ll_bgnbd`, `ll_mbgnbd`, `ll_gamma_gamma`, `fit_mle` | T2.01-T2.03 | S2.1a | merged on the S2.1 branch |
| `stage2/fit.py` | Shared PyMC-Marketing gate model construction and MAP fitting | Manuscript §3.2.1.3; Stage 2 SPEC §4.2; C-13; D2.12; H-18 | `_gate_model`, `build_gate_models`, `fit_map` | T2.04-T2.05 | S2.1b | branch in review |

## Deviation and dependency record

- MLE minimizes mean negative log-likelihood over log parameters and restores the summed log-likelihood after optimization.
- MAP fits use five fixed starts, pass each start through `map_kwargs={"initvals": start}`, keep the highest-LL point, and record a finite-difference independent mean-loglikelihood gradient for each start.
- CDNOW calibration uses `stage1.features.rfm_t`; this is an S1.7 gap because the S1.7 split module is not merged.

## Handover checks

- T2.05 is the fit test. The S2.1c gate harness owns T2.06 and `gate_pass` rows.
- C-01 is closed at `-9582.4`.
- H-18 remains an explicit MAP fit API decision in `DECISIONS.md`.
