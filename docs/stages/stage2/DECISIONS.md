# Stage 2 decisions for S2.1

| Item | Choice | Why | Status |
|---|---|---|---|
| H-17 API | Public likelihood and forecast functions use the Stage 1 calibration names `x`, `t_x` and `t_cal`; `fit_mle` accepts the same keys and lives in `stage2.likelihoods` | The S2.1c gate consumes the `customer_calib` frame | Agreed 29 November 2026 |
| D2.1 CDNOW gate tolerances | MAP and MLE parameters are accepted at relative tolerance `1%`; independent log-likelihood values are accepted at absolute tolerance `0.5` | `config/constants/published.yaml` records the settled gate thresholds and uses manuscript Â§3.2.1.3 | Closed 2 December 2026 |
| D2.2 Estimation method (C-23) | MAP under `HalfFlat` priors (equal to MLE) for the gate, research fits, selection and reporting by 4 December. MCMC with the same priors for the frozen model in S2.7, falling back to the library defaults with a sensitivity note if sampling fails | Meets the defense schedule, keeps the point estimates comparable with BTYDplus, and still delivers the credible intervals Section 3.2.4 promises | Closed 2 December 2026 |
| D2.12 Convergence and multiple starts | SPEC default: five starts per MAP fit (default start plus four from seeded perturbations); keep the highest LL; if no start converges, mark the model non-converged and exclude it from selection for that split. S2.1b keeps the exclusion rule: `converged` is `False` when the kept start fails the check below, and S2.3b excludes such a model (H-22). **S2.1b deviation, open for sign-off (sign-off table below):** `fit_map` and `fit_mle` take the starts from the caller, and the CDNOW gate passes five fixed starts; seeded perturbation of the default start arrives with S2.2. `fit_map` forwards each start as `map_kwargs={"initvals": start}`, keeps the highest-LL start whatever its status, and records for each start the maximum absolute gradient of the independent mean log-likelihood in log parameters. A start has succeeded when that gradient is below `1e-4`; this is the threshold the code uses, and `converged` comes from it. `fit_mle` keeps the highest-LL start among those that converged under L-BFGS-B, and the highest-LL finite start when none did; the two selection rules differ as they stand, and S2.2 aligns them or records why not | Pareto/NBD likelihoods are flat near the maximum (Section 3.2.2.2) and can stall; several starts protect the gate while keeping per-start optimizer evidence | Pending group sign-off |
| H-18 fit API | `build(model, data, priors)` builds a model with the supplied per-parameter priors; `fit_mle` supports `pareto_nbd`, `bg_nbd` and `mbg_nbd`, while `fit_map` supports `pareto_nbd` and `bg_nbd` using the shared `_gate_model()` and `HalfFlat` priors. Parameter keys match `published.yaml`; every fit result includes `params`, `loglik`, `converged` and per-start records. MAP reports the independent log-likelihood at its returned highest-LL point, with gradient and status evidence for every start | A shared build interface lets later research fits use the same model implementation as the gate | Agreed 2 December 2026 |
| T2.02 catalogue comparison | Compare each independent BG/NBD, Pareto/NBD and MBG/NBD log-likelihood with PyMC-Marketing's observed log-probability to absolute tolerance `1e-6`; retain the independent numerical-integration checks | Implements the catalogue comparison without losing the integration check | Approved 29 November 2026 |


## D2.12 sign-off

Initials mean the member accepts the S2.1b deviation from the SPEC default in D2.12 (caller-supplied fixed starts for S2.1b, seeded perturbation in S2.2). Changing a SPEC default is a group decision (WORKFLOW Section 5).

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | | | |
| Ayes | | | |
| Andre | | | |
