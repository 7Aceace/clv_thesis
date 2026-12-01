# Stage 2 decisions for S2.1a

| Item | Choice | Why | Status |
|---|---|---|---|
| H-17 API | Public likelihood and forecast functions use the Stage 1 calibration names `x`, `t_x` and `t_cal`; `fit_mle` accepts the same keys and lives in `stage2.likelihoods` | The S2.1c gate consumes the `customer_calib` frame | Agreed 29 November 2026 |
| H-18 fit API | `fit_mle` uses `pareto_nbd`, `bg_nbd` and `mbg_nbd`; fitted parameter keys match `published.yaml`, and each result includes `params`, `loglik`, `converged` and starts with `params`, `loglik`, `success`, `status` and `message` | Published values and fit results can be passed directly to the likelihood functions | Agreed |
| T2.02 catalogue comparison | Compare each independent BG/NBD, Pareto/NBD and MBG/NBD log-likelihood with PyMC-Marketing's observed log-probability to absolute tolerance `1e-6`; retain the independent numerical-integration checks | Implements the catalogue comparison without losing the integration check | Approved 29 November 2026 |
| T2.04 flat-prior MAP | `fit_map` in `stage2.fit` delegates to the shared multi-start `fit_mle`; flat priors make the MAP equal the MLE, and CDNOW starts must not use published parameter values | Reproduces published CDNOW estimates without leaking the answer into the optimizer starting point | Revised 1 December 2026 |
