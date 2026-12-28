# Stage 2 decisions

| Item | Choice | Why | Status |
|---|---|---|---|
| H-17 API | Public likelihood and forecast functions use the Stage 1 calibration names `x`, `t_x` and `t_cal`; `fit_mle` accepts the same keys and lives in `stage2.likelihoods` | The S2.1c gate consumes the `customer_calib` frame | Agreed 29 November 2026 |
| H-17 zero-repeat validation | Transaction-model likelihood, alive-probability, expected-purchase and `fit_mle` inputs with `x = 0` and nonzero `t_x` raise `ValueError` rather than being normalized | The Stage 1 `customer_calib` constraint requires zero recency for zero repeats | Proposed; Ecie signed off 5 December 2026; remaining group sign-off pending |
| D2.1 CDNOW gate tolerances | MAP and MLE parameters are accepted at relative tolerance `1%`; independent log-likelihood values are accepted at absolute tolerance `0.5` | `config/constants/published.yaml` records the settled gate thresholds and uses manuscript §3.2.1.3 | Closed 2 December 2026 |
| D2.2 Estimation method (C-23) | MAP under `HalfFlat` priors (equal to MLE) for the gate, research fits, selection and reporting by 4 December. MCMC with the same priors for the frozen model in S2.7, falling back to the library defaults with a sensitivity note if sampling fails | Meets the defense schedule, keeps the point estimates comparable with BTYDplus, and still delivers the credible intervals Section 3.2.4 promises | Closed 2 December 2026 |
| D2.3 MBG/NBD trigger | Fit MBG/NBD on every calibration split when `share_x0` in the earliest calibration table is strictly above `0.40`. Record the decision before the first fit of the dataset | The SPEC default fixes the threshold before fitting rather than choosing it after seeing results | Proposed SPEC default; see S2.2 D2.3 sign-off below |
| D2.4 Gamma-Gamma independence | On customers with `x >= 1` and `m_x > 0`, pass when the absolute Pearson correlation between `x` and `m_x` is strictly below `0.3`. Report the correlation and its 95% Fisher-transformation interval; fit Gamma-Gamma either way and flag a failed check | The SPEC default uses `0.3` as a weak-correlation boundary; a pass does not prove independence | Proposed SPEC default; see S2.2 D2.4 sign-off below |
| D2.8 CLV discount rate and margin (C-22) | Effective annual rate: `annual_rate = 100 / 93.410 - 1`, approximately `7.0549%`, for the 365-day Treasury bill auctioned on 7 December 2026; convert to a monthly rate for Equation 9. Use margin `1.0` in research and seller-entered margin in the dashboard | The SPEC example is a published Philippine benchmark rate, so this choice is cited, dated and reproducible. It is a near risk-free proxy for the time value of money, not a seller-specific cost of capital. It produces a higher CLV than a 15% cost-of-capital rate: about 4% higher over 12 months with even monthly spending, and less if expected purchases decline. After the first real deployment of a dataset, the rate cannot change for that dataset folder; a different rate needs a new folder | Closed 13 December 2026: Ayes, Andre and Ecie initialled below |
| D2.9 Full-tie order | When two converged candidates tie on MAE to 1e-9 and on RMSE to 1e-9, the order is Pareto/NBD, then BG/NBD, then MBG/NBD (`stage2.selection.TRANSACTION_MODELS`), at the selection origin and in the short tier's choice | Pareto/NBD has no P(alive) = 1 artifact for one-time buyers; MBG/NBD is conditional, so it ranks last (SPEC Section 6). T7 and T11 already apply it | Ayes, Ecie and Andre signed off 9 and 10 December 2026 (S2.3b sign-off below) |
| D2.11 Benchmark comparison metrics | Report MAE and Spearman correlation beside the Jasek et al. figures; do not attribute an RMSE comparison to that benchmark. Reporting metrics still record RMSE for the thesis's model comparison | The Stage 2 SPEC follows manuscript Section 3.2.6, where Jasek et al. report no RMSE | Group sign-off recorded 10 December 2026; see S2.4b sign-off below |
| S2.4b reporting commit | Reporting runs for both long and short tiers use the commit recorded in the freeze. T11 requires this for short-tier choice; S2.4b also applies it to long-tier scoring | Fixes the reporting code before the sealed holdout is read. A long-tier report after later backend changes requires checking out the freeze commit | Group sign-off recorded 10 December 2026; see S2.4b sign-off below |
| S2.4b classification report | Keep the T5 confusion counts as stored evidence; derive accuracy, balanced accuracy, precision, recall and F1 for each model and the hiatus baseline when building the JSON and Markdown report. Zero denominators for precision, recall and specificity yield 0.0; an empty set of counts is refused. For balanced accuracy, average recall and specificity only over classes present in the holdout, matching scikit-learn. Add headline and hiatus balanced accuracy and a `higher`, `equal` or `lower` comparison to the baseline comparison; differences of 1e-9 or less are equal, the D2.9 tolerance. Keep FP + FN as supporting detail | D2.6 and C-17 define the classifier metrics and no primary metric. Balanced accuracy avoids raw-error bias for imbalanced classes; deriving it preserves the signed-off schema and avoids duplicated stored values | Ace (`7Aceace`) and Andre initialled 12 Dec 2026 on this PR; Ecie initialled 12 Dec 2026 on this PR |
| D2.12 Convergence and multiple starts | The gate passes five fixed starts from `gate.STARTS` to both Python methods; research MAP uses one default start plus four seeded perturbations. `fit_map`, `fit_mle` and research fits use one selector: choose the highest-LL converged start within `1e-6 * abs(best finite LL)` of the best finite LL; if none qualifies, keep the best finite start and mark it non-converged. Gate MAP requires the largest absolute gradient of the mean log-likelihood in log parameters to be strictly below `1e-4`; research MAP also requires optimizer success (proposed; see "S2.2 D2.12 research MAP optimizer success amendment" below). In research MAP, a start with optimizer success but a gradient that is non-finite or at least `1e2` cannot set the window (proposed; see "S2.2 D2.12 research MAP degenerate-start amendment" below). MLE uses the L-BFGS-B success flag. Previously `fit_mle` selected the best converged start regardless of its distance below the best finite LL. Now a converged start outside the tolerance is not selected; if no converged start is within tolerance, the fit is non-converged and fails the gate (T2.03). S2.3b excludes a non-converged model from selection for that split (H-22). Every start records optimizer status and message, and a research fit with no finite start records a fallback. | Pareto/NBD likelihoods are flat near the maximum (Section 3.2.2.2) and can stall; the shared selector permits a converged near-tie while retaining each method's own convergence check and per-start evidence | Research MAP amendment proposed; group sign-off pending below |
| H-18 fit API | `build(model, data, priors)` builds a model with the supplied per-parameter priors; `fit_mle` supports `pareto_nbd`, `bg_nbd` and `mbg_nbd`, while `fit_map` supports `pareto_nbd` and `bg_nbd` using the shared `_gate_model()` and `HalfFlat` priors. Parameter keys match `published.yaml`; every fit result includes `params`, `loglik`, `converged` and per-start records. MAP reports the independent log-likelihood at its returned selected point, with gradient and status evidence for every start | A shared build interface lets later research fits use the same model implementation as the gate | Agreed 2 December 2026 |
| T2.02 catalogue comparison | Compare each independent BG/NBD, Pareto/NBD and MBG/NBD log-likelihood with PyMC-Marketing's observed log-probability to absolute tolerance `1e-6`; retain the independent numerical-integration checks | Implements the catalogue comparison without losing the integration check | Approved 29 November 2026 |
| S2.3a MBG/NBD forecast | Permit positive `a < 1` in the finite-horizon MBG/NBD forecast; keep rejecting `a = 1` | T2.02 checks the formula against the latent-probability integral at `a = 0.7`. The S2.1a gate file changes, so rerun the gate, research fits and validation after merge, before recorded runs | Ayes, Ecie and Andre signed off 9 December 2026 |
| S2.3a T2.12 forecast comparison | Compare Pareto/NBD and BG/NBD forecasts with PyMC-Marketing at fixed positive parameters; check MBG/NBD against the independent T2.02 integral | The forecast formula does not depend on how the parameters were fitted. A separate dispatch test checks that MBG/NBD uses its likelihood functions | Ayes, Ecie and Andre signed off 9 December 2026 |
| S2.3a hiatus boundary | An occasion exactly `h` calendar months before calibration end is active; use the calendar-adjusted date as an inclusive boundary | Makes the existing rolling calendar-month interpretation and its boundary explicit | Ayes, Ecie and Andre signed off 9 December 2026 |
| S2.3a Gamma-Gamma fallback | A non-converged Gamma-Gamma fit does not produce monetary forecasts; transaction forecasts and scores continue | Selection scores transaction activity, not monetary spend, so an unusable monetary fit does not block them | Ayes, Ecie and Andre signed off 9 December 2026 |
| SC-1 Defense dates and locks | Option b, decided 2026-12-07 by Ayes, Andre, Ecie: backend lock Wednesday 9 December 2026, 18:00 (`backend-lock`); frontend lock Friday 11 December, 18:00 (`defense-50`); hard stop Monday 14 or Tuesday 15 December, 18:00. G1 and G2-D are signed on Thursday 10 December on `backend-lock`; the new date of G2 is set on Saturday 19 December. Record: `docs/kit_v3/SC-1_Defense_Dates_Decision.md` | The defense moves to Wednesday 16 or Thursday 17 December. The recorded runs and both gates need one fixed backend, because the gate pass stores a fingerprint of the code (`stage2.gate.require_gate`) | Closed 7 December 2026 |
| SC-1 amendment: later locks | Backend lock Friday 11 December 2026, 22:00 (`backend-lock`); frontend lock Saturday 12 December, 22:00 (`defense-50`); G1 and G2-D signed on Saturday 12 December on `backend-lock`; hard stop unchanged. Record: `docs/kit_v3/SC-1_Defense_Dates_Decision.md`, "Amendment of 9 December 2026" | Raised by Ecie on 9 December 2026. SC-1 lets only a decision of all three move a lock | Closed 9 December 2026: Ayes, Andre and Ecie initialled |
| SC-1 second amendment: locks on 14 and 15 December | Defense Thursday 17 December 2026; backend lock Monday 14 December 2026, 22:00 (`backend-lock`); frontend lock Tuesday 15 December, 22:00 (`defense-50`); recorded runs, G1 and G2-D signed on Tuesday 15 December on `backend-lock`; hard stop Wednesday 16 December, 18:00. Record: `docs/kit_v3/SC-1_Defense_Dates_Decision.md`, "Second amendment of 11 December 2026" | Raised by Ecie on 11 December 2026, once the defense day was fixed. SC-1 lets only a decision of all three move a lock | Closed 11 December 2026: Ayes, Andre and Ecie initialled (pull request 49) |
| SC-1 third amendment: backend lock on Sunday 13 December | Backend pull requests merged by Sunday 13 December 2026, 10:00; backend lock Sunday 13 December, 12:00 (`backend-lock`); recorded runs on Sunday 13 December, with G1 at 14:00 and G2-D at 19:00 on `backend-lock`; frontend lock, hard stop and no-change day unchanged. Pull requests 50 (S2.5) and 52 (S2.6) may merge after the lock under N5 by set times, each on the next numbered tag (`backend-lock-2`); tags are added, not moved. Record: `docs/kit_v3/SC-1_Defense_Dates_Decision.md`, "Third amendment of 12 December 2026" | Raised by Ecie on 12 December 2026. The 50 percent documentation is due Monday 14 December, 10:00, and quotes recorded runs only; the gate pass hashes the backend files, and `stage2 report` and `stage2 seasonality` refuse any commit but the freeze's | Closed 12 December 2026: Ayes, Andre and Ecie initialled (pull request 57) |


## D2.8 proposal and sign-off

The [Bureau of the Treasury's 7 December 2026 auction results](https://www.treasury.gov.ph/wp-content/uploads/2026/12/Treasury-Bills-Auction-Results-on-07-December-2026.pdf)
record an average price of `93.410` per `100` face value for the 365-day Treasury bill
(ISIN `PH0000063356`, issued 9 December 2026 and maturing 9 December 2027), and an
average annual rate of `6.958%`.

The proposed effective annual rate is the gross one-year return implied by the published
price, without taxes or transaction costs: `annual_rate = 100 / 93.410 - 1`, about
`7.0549%`. The sheet does not state the basis of its `6.958%` rate, so this proposal derives
the effective annual rate from the published price rather than using that column.
The Stage 2 SPEC converts the effective annual rate to the Equation 9 monthly rate as
`(1 + annual)^(1/12) - 1`, about `0.5697%` per month.

The input is the published price `93.410`. The S2.6 implementation computes the rate
from one D2.8 constant instead of typing a rounded rate into the calculation.
The alternative considered is the plan's 15% cost-of-capital rate (decision H of the
12 December plan). This proposal prefers the cited benchmark because the SPEC names a
published Philippine benchmark as its example, and the resulting 12-month CLV difference
is small: about 4% higher than the 15% case with even monthly spending, and smaller if
expected purchases decline. The rate is a sovereign benchmark proxy, not a seller-specific
cost of capital. The defense should explain this choice and limitation.

After the first real deployment of a dataset, its reporting CLV rows are stored.
`stage2.deploy` refuses a later deployment whose reporting CLVs differ from them, so the
rate cannot change for that dataset folder; a different rate needs a new folder.

Initials mean the member accepts the D2.8 decision above. They do not approve the S2.6
pull request for merge. D2.8 closes when all three members initial; it does not authorize
deployment on a non-synthetic dataset until the S2.6 implementation records the decision.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Andre at Ayes's request (pull request 56, comment of 13 December 2026) | 13 Dec 2026 | none |
| Andre | Andre | 12 Dec 2026 | none |
| Ecie | Ecie, filled in by Andre at Ecie's request (pull request 56, comment of 12 December 2026) | 12 Dec 2026 | none |

## S2.4b decision sign-off

The sign-offs below cover D2.11 and the S2.4b reporting commit decision. They do not replace
the pull request review or the checklist evidence required on `main`.

| Member | Sign-off | Recorded | Evidence |
|---|---|---|---|
| Ace (`7Aceace`) | Both decisions | 10 Dec 2026 | Requested inclusion of his sign-off in the S2.4b re-review, pull request 48 |
| Ecie | Both decisions | 10 Dec 2026 | Approval confirmed by the PR author |
| Andre | Both decisions | 10 Dec 2026 | Approval confirmed by the PR author |

## S2.5 and S2.6 at the defense (12 December 2026)

Ayes proposes this on 12 December 2026 (decision E of the group plan), on branch `docs/c1-custodian-runs`. Status: Closed 12 December 2026; the three members agree in the group chat and group call. Before this, S2.5 was a Should and S2.6 a Could for the defense.

| Question | Decision | Why |
|---|---|---|
| What priority do S2.5 (seasonality gap, pull request 50) and S2.6 (deployment refit and CLV, pull request 52) have for the defense? | Both are Musts for the defense. They leave the cut order (Pakistan, then S2.5, then S2.6) | The freeze row records its commit, and the seasonality run of S2.5 refuses any other commit, so S2.5 merged after the recorded freezes needs new freezes and new reports. S2.6 gives the CLV and the deployment forecasts, and merged before the recorded runs it uses the same locked code as the figures beside it |
| When do they merge? | Before the backend lock. The only later times are those SC-1 allows; pull request 57 sets them and is merged (12 December 2026). This decision moves no lock | The lock dates belong to SC-1 and change only there |
| Who builds and who reviews? | Andre owns both, since both are in `stage2/`. Ayes and Ecie review | One owner for the Stage 2 package |
| What if one misses its last time? | The three members decide under SC-1. A figure of an increment that is not merged is not quoted | A Must does not lower the review or the checklist |

What stays the same: the checklist items of S2.5 and S2.6, the items of G2-D and G2 (SPEC Section 8), the label "unvalidated deployment forecast" on every deployment figure, and D2.8, which closes before a deployment CLV of a real dataset is quoted.

Initials mean the member accepts these four answers. Andre and Ecie give their agreement in the group chat and group call, and Ayes enters their rows. They do not approve pull request 50 or 52 for merge.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes | 12 Dec 2026 | none |
| Andre | Andre, entered by Ayes (agreed in the group chat and group call) | 12 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes (agreed in the group chat and group call) | 12 Dec 2026 | none |

## The check before each recorded freeze, H-29 (12 December 2026)

Ayes proposes this on 12 December 2026 (decision G of the group plan), on branch `docs/c1-custodian-runs`. Status: Closed 12 December 2026; the three members agree in the group chat. The rule itself already stands in `HANDOVER.md` ("Ecie and Ayes confirm that no Stage 1 change is pending for that dataset"); this decision fixes when and how it is confirmed.

| Question | Decision | Why |
|---|---|---|
| What is confirmed? | No Stage 1 change that affects the dataset is pending: no open pull request, agreed fix or unanswered question that would change its Stage 1 tables | After a freeze, Stage 1 refuses to rerun the dataset in that folder (SD-8), so a later change needs a group decision (N5) and a new recorded run |
| Who confirms, and when? | Ayes and Ecie, who own the Stage 1 code, before each recorded `stage2 freeze`, on whichever laptop it runs | The freeze is the last step at which a Stage 1 change costs only a rerun |
| How is it recorded? | One line from each in the group chat, with the dataset, the tag and "H-29 confirmed", and no figures. The member who runs the freeze writes the date and time in the run log | A written line can be checked later, and it holds no seller data |
| Which freezes does it cover? | The recorded freeze of every dataset except `synthetic`. Practice, dry and check runs need no confirmation (SD-124, part 6) | Those runs can be moved aside and repeated, and no figure of theirs is cited |

Initials mean the member accepts these four answers. Andre and Ecie give their agreement in the group chat, and Ayes enters their rows.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes | 12 Dec 2026 | none |
| Andre | Andre, entered by Ayes (agreed in the group chat) | 12 Dec 2026 | none |
| Ecie | Ecie, entered by Ayes (agreed in the group chat) | 12 Dec 2026 | none |

## D2.12 sign-off

Initials mean the member accepts the S2.1b deviation from the SPEC default in D2.12 (caller-supplied fixed starts for S2.1b, seeded perturbation in S2.2). Changing a SPEC default is a group decision (WORKFLOW Section 5).

| Member | Initials | Date | Objections (IDs) |
|---|---|---|---|
| Ecie | Ecie, filled in by Ayes at Ecie's request (pull request 26) | 4 Dec 2026 | Condition: S2.2 aligns the start-selection rules of `fit_map` and `fit_mle`, or records why not, before research fits are used for selection. Ecie confirms it met at `f5f2df1` (pull request 34, 8 Dec 2026) |
| Ayes | Ayes | 4 Dec 2026 | none |
| Andre | Andre | 4 Dec 2026 | Condition met in S2.2: `fit_map`, `fit_mle` and research use the shared start-selection rule |

## S2.2 D2.3 and D2.4 sign-off

Initials mean the member accepts D2.3 and D2.4 above. This sign-off does not approve
the S2.2 pull request for merge.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Andre at Ayes's request (pull request 34) | 8 Dec 2026 | none |
| Andre | Andre | 7 Dec 2026 | none |
| Ecie | Ecie, filled in by Andre at Ecie's request (pull request 34) | 7 Dec 2026 | none |

## S2.2 revised D2.12 sign-off

Initials mean the member accepts the shared near-tie rule for gate MAP, MLE and research in D2.12 above.
This sign-off does not approve the S2.2 pull request for merge.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes, filled in by Andre at Ayes's request (pull request 34) | 8 Dec 2026 | none |
| Andre | Andre | 8 Dec 2026 | none |
| Ecie | Ecie, filled in by Andre at Ecie's request (pull request 34) | 8 Dec 2026 | none |

## S2.2 D2.12 research MAP optimizer success amendment

Proposed in response to issue 64 (pull request 65): a research MAP start passes only when the optimizer
reports success and the existing mean log-likelihood gradient check passes. This applies to
all callers of `fit_research_map`, including deployment and seasonality refits. Gate MAP
keeps its existing gradient-only check. The near-tie selector is unchanged.

Initials mean the member accepts this amendment; they do not approve the pull request for
merge. The amendment remains proposed until all three members initial.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ace, filled in by Andre at Ace's request (pull request 65, comment of 15 Dec 2026) | 15 Dec 2026 | none |
| Andre | Andre | 15 Dec 2026 | none |
| Ecie | | | |

## S2.2 D2.12 research MAP degenerate-start amendment

Proposed in response to issue 66: in `fit_research_map`, a finite start is degenerate when the
optimizer reports success but the mean log-likelihood gradient in log parameters is non-finite
or at least `1e2` (`research.MAP_DEGENERATE_GRADIENT`). A degenerate start cannot set the
near-tie window. The selector then runs over the other finite starts, unchanged: the highest-LL
converged start within `1e-6 * abs(best LL)` of their best LL, else their best start,
non-converged. If every finite start is degenerate, all of them stay candidates, as before.
Every start is still recorded with its optimizer status and gradient.

Why: an MBG/NBD start can end at a degenerate point with a very high LL. Under the current rule
it sets the window, so a converged start at a lower LL cannot be selected, and the fit ends
non-converged with the degenerate parameters. S2.3b then drops the model for that split (H-22).
With this amendment a converged start can be selected in that case.

What it does not do: it does not make a fit converge. In Ecie's case (issue 66, made-up data)
one start ends at LL +4929.235 with gradient 4.25e7 and optimizer success, and the other four
end near LL -1110.37 with gradients from 6.8e-4 to 7.6e-3, all above the `1e-4` check. The fit
is non-converged with and without this amendment; only the kept parameters change, from the
degenerate point to the best of the other four. The +4929 point does not appear on every
machine: Ecie's (WSL) and Andre's (Windows) runs of the same snippet give it, and Ace's (WSL)
does not, with the same pymc, pytensor, numpy and scipy versions. The regression test therefore
patches in Ecie's figures.

Why `1e2`, and why only with optimizer success: at a real optimum the gradient is near zero, so
a reported success with a gradient six orders of magnitude above the `1e-4` check contradicts
itself. A start that stalls near a flat optimum (Section 3.2.2.2) has a far smaller gradient
(at most 7.6e-3 in Ecie's case) and still sets the window. A start that the optimizer reports as
failed also still sets it, whatever its gradient: it may have stopped on the way to a better
optimum, so the fit stays non-converged. In Ace's run one start ended that way, at gradient
7.7e3. The value `1e2` is a judgement between the two observed groups, not a derived bound.

Scope: research MAP only (`research.py`), so research, deployment and seasonality refits.
Gate MAP and `fit_mle` keep the current rule. `fit.py` and `likelihoods.py` do not change, so
the gate fingerprint and the recorded gate passes stay valid (issue 66, question 3).

Evidence so far, from the recorded runs on `backend-lock-4` (`c27d35c`), as reported on issue 66:

| Dataset | Runs | MBG/NBD fits | Starts checked |
|---|---|---|---|
| `ato` | 980527d7 (research) | all converged | not checked per start; read from the pipeline output (Ace) |
| `joenel` | 34af76ab (research) | all converged | not checked per start; read from the pipeline output (Ace) |
| `pakistan` | e5e04e5d (research), 44ea2654 (deployment) | 2, both converged | 10 of 10 passed, largest gradient 5.1e-06 (Andre) |
| `online_retail_ii` | faf0f4c9 (research), 20eb7c1f (deployment) | none, trigger off (share with x = 0 is 0.3535) | none |

No MBG/NBD fit in these runs ended non-converged, so issue 66 did not drop the model from any
of them.

Initials mean the member accepts this amendment; they do not approve the pull request for
merge. The amendment remains proposed until all three members initial.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | | | |
| Andre | | | |
| Ecie | | | |

## S2.1c: the CDNOW gate (3 December 2026)

Ayes builds S2.1c and Andre reviews it. The code calls each row "decision N of S2.1c". The sign-off table at the end of this section shows who agrees.

### Decisions of Ayes and Andre

| # | Question | Decision | Why |
|---|---|---|---|
| 1 | Where does `require_gate` live? (H-19, K-5) | In `gate.py`. The fit command of S2.2 calls it first | A change in `fit.py` cancels the saved pass |
| 2 | Where does the gate get its data? (H-20) | From the saved CDNOW file, split `gate` | The check runs on the same data that Stage 1 saves |
| 3 | Which datasets does it block? | Every dataset except CDNOW, synthetic too. Tests make a pass in their own temporary folder | The SPEC says "any non-CDNOW dataset" |
| 4 | How do two files make one code hash? (H-19, K-6) | Read Windows line endings as Linux ones, hash each file, then hash the sorted list of paths and hashes | Windows and Linux give the same hash |
| 5 | Which rows must pass? (K-7) | All 30: 10 from MAP, 10 from `fit_mle`, 10 from R | MAP and R are the two checks of the thesis; `fit_mle` is the extra one |
| 6 | Which starting points? | The five fixed ones of D2.12, kept in `gate.py` | They match `main`, and `fit.py` does not change |
| 7 | Must each Python fit be marked converged? | Yes | A close number from a failed fit proves nothing |
| 8 | What identifies a `gate_check` row? | `fit_id, param`, with `log_lik` as one of the parameters. `model_fit` and `model_param` come first | Table 3.12 |
| 9 | May a Stage 2 table link to the `split` table? | No. It stores `split_id` as plain text that the code checks | With the link, a Stage 1 rerun fails (tested) |
| 10 | Who owns `stage2.sql`? (H-21) | Ayes. All defense tables go in together, after Andre sends the columns of the other tables. If the columns are late, Ayes adds only the gate tables. The CDNOW file is then rebuilt and the gate runs again, which is safe only until the first dataset is frozen | A table that is added later makes a used file refuse to open for writing (tested) |
| 11 | May a pass come from uncommitted code? | No. The pass saves its exact commit as a record. A hash of the relevant code decides if it is still valid: all of `core/` and `stage1/`, the package file, the gate and fit files of `stage2/`, and `cdnow.yaml`. Only `defense-50` needs the exact commit. The gate refuses CDNOW data built by older Stage 1 code | The newest run alone does not prove the current code. A change in a document does not force a rerun |
| 12 | What are the two new errors? | `GateRefused` (exit 3) and `GateFailed` (exit 4) | Two drafts used different names |
| 13 | What if the CDNOW file or its `gate` rows are missing? | Stop before the run starts and create nothing: `MainFileMissing` for no file, `IntegrityFailure` for no rows | Otherwise the run leaves an empty file behind |
| 14 | What if the CDNOW file has no Stage 2 tables? | `GateRefused`, with the text "no pass recorded" | It is clearer than a database error |
| 15 | Can saved gate rows be changed? | No. The database blocks edits, deletes and replacements. A pass needs all 30 rows and can go only to the newest gate run | A saved result stays true |
| 16 | Where does T2.05 get its data? | It builds CDNOW in a temporary folder | The test needs S1.7 only, not S1.9b |
| 17 | Is T2.05 marked `slow`? | Yes | The four fits take about 76 seconds; the limit is 60 |
| 18 | What if the gap equals the limit? | It passes. One test proves it with made-up numbers that a computer stores exactly. No test checks exactly 1% of a published number | Rounding can push an exact tie with a published number either way |
| 19 | Who checks the second copy of `stage2.sql`? | One Stage 2 test compares the two files | `core/db.py` stays unchanged |
| 20 | Is the hash of `published.yaml` saved? | Yes, with the gate run. The pass stops counting if the published values change | It shows which published numbers were used |
| 21 | What if Stage 1 runs again on CDNOW? | Run the gate again. The old pass stays in the file and stops counting, because each gate run stores the Stage 1 run it used | Without this rule the old pass is still accepted, even when the data changed (tested) |
| 22 | Which pass counts? | Only the newest gate run. If it failed, stopped or is still running, no older pass counts. Seven values are worked out again from the current files and data, and must equal the saved ones: model code, relevant code, published values, R result, library versions, Stage 1 run, CDNOW numbers. Each fit on another dataset saves which pass allowed it | The rule refuses the old pass in every change and failure case tested |

### The R check (BTYDplus)

| Item | Decision | Why |
|---|---|---|
| How it runs | Once, in R, outside the Python environment. The gate only reads the saved result. `environment.yml` and the lock file stay unchanged | The gate needs no R on the other laptops |
| Who | Ayes writes the script and Andre reviews it | Andre wrote `fit_mle`, so another person writes the check |
| Where | Script: `scripts/btydplus_check.R`. Result: `config/constants/btydplus_cdnow.txt`, in Git | Every laptop and the online checks can read the result |
| Functions | Pareto/NBD: `BTYD::pnbd.EstimateParameters`. BG/NBD: `BTYDplus::bgcnbd.EstimateParameters(k = 1)` | BTYDplus has no maximum-likelihood fit of Pareto/NBD; its own CDNOW demo uses BTYD |
| What the result holds | 10 numbers, the R and package versions, the raw-file hash and the two counts (2,357 and 1,411) | The gate refuses a result that is missing, incomplete or from another input |
| Limits | Those of D2.1: 1% for a parameter and 0.5 for a log-likelihood | Same limits for all 30 numbers |
| Tests | T2.28 moves from S2.7 to S2.1c, and `test_t2_05_gate_refuses_without_btydplus_result` is new | The check belongs to the gate |
| Stays in S2.7 | The R run on Online Retail II, and the sampling intervals | Neither is part of the CDNOW gate |

### Group decisions that S2.1c follows

| # | Decision |
|---|---|
| G1 | BTYDplus, with BTYD for Pareto/NBD, is the second check of the gate and counts toward the pass (thesis, PDF p. 77) |
| G2 | The thesis wording becomes "BTYDplus together with BTYD" in 3.2.1.3, 3.2.4 and 3.2.11; the spelling "BYTDplus" and the BG/NBD log-likelihood (-9582.4, not -9682.4; C-01) are fixed |
| G3 | Ayes does the R check in S2.1c, and Andre reviews it |
| G4 | The gate uses the five fixed starting points; seeded ones come with S2.2 (D2.12) |
| G5 | The limits 1% and 0.5 and MAP under flat priors stand (D2.1, D2.2) |
| G6 | `gate_pass` is an addition to Table 3.12. S2.1c adds `gate_attempt` beside it, for decision 22 |
| G7 | Ayes adds all Stage 2 defense tables at once (H-21) |

### Differences to know

| Item | What S2.1c does | Why |
|---|---|---|
| Where the code hash is saved | In `gate_attempt`. `gate_pass` points to it by `attempt_id` | The seven values are saved before the fits start, and a failed run has them too |
| G7 and decision 10 | Five of the 11 defense tables are in `stage2.sql`: `model_fit`, `model_param`, `gate_check`, `gate_attempt` and `gate_pass`. Six wait for final columns. Andre proposes columns for `independence_check`, `forecast`, `validation_metric` and `classification_metric` (pull request 26, 3 December 2026). Ayes still proposes `freeze` and `seasonality_gap`. Andre also asks when `customer_full_features` comes | This is the late-columns case of decision 10. `gate_check` needs the two fit tables (decision 8). G7 has no such case, so this is a deviation from G7. It is open until all three members approve it in the table below. Firm condition (Andre, 4 December 2026): the six tables go in before Stage 1 saves the CDNOW file for the recorded gate run (S1.9b). Nothing then needs a rebuild |
| One more label | `model_fit.label` also accepts `gate` | The six fits of the gate are neither research fits nor deployment fits |
| Name of the R result | `btydplus_cdnow.txt`, not `.csv`. The content is the same comma-separated text | `.gitignore` and the commit check refuse `.csv` files (CONTRIBUTING rule 1). Ayes decided this on 3 December 2026, and Andre accepts it (pull request 26, 4 December 2026) |
| Text of decisions 10 and 18 | Changed after the review of 3 December 2026 | Decision 10 gets its late-columns case, which the shared decision document already holds. Decision 18 names its new test. Both rules stay the same |

### Added after the review of pull request 26 (4 December 2026)

| # | Decision | Why | Status |
|---|---|---|---|
| R1 | `customer_full_features` and two nullable columns of `model_param`, `r_hat` and `ess_bulk` (one value per parameter), go into `stage2.sql` with the six tables, before S1.9b saves the CDNOW file for the recorded gate run. Proposed columns of `customer_full_features`: those of the sealed `customer_full`, namely `customer_key` (key), `x`, `recency_conv`, `frequency_conv`, `monetary_conv` and `run_id`; they become final with the six tables | Any later change to `stage2.sql` makes files built before it refuse writing (`SchemaDriftError` in `core/db.py`), and a frozen file must not be rebuilt. The rows come later: `customer_full_features` in S2.6, `r_hat` and `ess_bulk` in S2.7 | Ayes proposes; Andre agrees (pull request 26, 4 Dec 2026); Ecie agrees, filled in by Ayes at Ecie's request (pull request 26, 4 Dec 2026) |
| R2 | `customer_full_features` stays empty until the dataset's `freeze` row exists. A trigger in `stage2.sql` refuses a row before that | Rule S (Master Specification): until a `freeze` row exists, the main file holds nothing derived from an occasion dated after the reporting cutoff. `customer_full` covers the full window, so its copy is such data, and it stays in the sealed file until the freeze (D1.6). After the freeze, Rule S allows the copy, as it allows the reporting-origin metrics (Stage 2 SPEC 4.6). S2.6 reads `customer_full` only through `stage2.holdout.read_customer_full()`, which needs the freeze row and a matching hash (SPEC 4.8). A too-short dataset and `orii_bench` keep `customer_full` in the main file (D1.6), so S2.6 decides whether they need the copy and records the answer here | Andre asks (pull request 26, 4 Dec 2026); Ayes agrees (4 Dec 2026); Andre agrees (4 Dec 2026), with S2.6 deciding whether those datasets need the copy; Ecie agrees with the same condition, filled in by Ayes at Ecie's request (pull request 26, 4 Dec 2026) |

### S2.6 decision for R2 and T9 (Andre and Ecie initialled 13 December 2026)

The decision is that the too-short and benchmark-cut exceptions need no
`customer_full_features` copy: their `customer_full` is already in main (D1.6), and they
have no freeze permitting the copy (R2). The full-window reader uses main for those
exceptions, not the sealed file. A deployment refit still requires a frozen model. Andre
and Ecie, whose condition on R2 this answers, have both initialled, so this is the R2/T9
decision. It is separate from D2.8, which was closed with a cited rate in
[pull request 56](https://github.com/7Aceace/clv_thesis/pull/56).

Initials mean the member accepts the R2/T9 proposal, not the S2.6 pull request for merge.

| Member | Initials | Date | Status |
|---|---|---|---|
| Andre | Andre | 13 Dec 2026 | accepts |
| Ecie | Ecie | 13 Dec 2026 | accepts |

### S2.6 Gamma-Gamma fallback (Ayes, Andre and Ecie accept 13 December 2026)

Extend the S2.3a fallback to deployment. An unusable full-window Gamma-Gamma fit leaves
spend and CLV null while transaction forecasts continue. If the reporting Gamma-Gamma fit
is unusable, store its reporting-window 12-month expected transactions and P(alive), with
`monetary_fit_id`, spend and CLV null. This gives the Stage 3 calibration run (D3.1) the
reporting transaction forecasts regardless of monetary-fit convergence. The reporting and
full-window fits are handled independently; the other fit may still produce monetary
values if usable. The deployment settings record each fallback reason. The S2.3a initials
do not approve this S2.6 extension.

| Member | Initials | Date | Status |
|---|---|---|---|
| Ayes | Ayes, filled in by Andre at Ayes's request (pull request 52, comment of 13 December 2026) | 13 Dec 2026 | accepts |
| Andre | Andre | 13 Dec 2026 | accepts |
| Ecie | Ecie, filled in by Andre at Ecie's request (pull request 52, comment of 13 December 2026) | 13 Dec 2026 | accepts |

### S2.6 deploy report (Ayes, Andre and Ecie accept 13 December 2026)

Pull request 52 merged without the report pair of item 2 in the tracker's S2.6 plan, so
`stage2 deploy` saves rows and a settings file but no command shows the figures.

Decision: S2.6 gets a separate `stage2 deploy-report` command that writes aggregate
figures only. It may run on a later tag than `deploy`, because it fits nothing; the report
names both commits.

Rules of the command:

1. It reports the newest succeeded `deploy` run of the dataset, or stops and names the
   command to run.
2. It reads only that run's `forecast` rows with split `full` and label
   `deployment_unvalidated`; the reporting-calibration 12-month rows are input for Stage 3
   and stay out of the totals.
3. It stops if a horizon is missing, if the horizons cover different customers, or if the
   count differs from that run's `customer_full_features` rows.
4. It reads the deploy settings file only if its SHA-256 matches its `artifact` row.
5. It records run step `deploy_report` (increment S2.6) and both files as artifacts; a
   failed write removes both files. Every check runs before the run row. It needs a clean
   tree and takes no `--allow-dirty`, as for `stage2 report` and `stage2 seasonality`: the
   help text SD-122 pins in `core/cli.py` names the steps that take it, and `core/cli.py`
   is in the gate pass's hash. This departs from the plan, which gave it `allow_dirty`.
6. It never opens the sealed file or `customer_full`; the custodian guard covers a local
   dataset through `db.open_main`.
7. It prints the run ID and the report file name, not the figures. The report holds totals
   and means only: no customer code, minimum or maximum. A CLV that no customer has is
   shown as "not available" with the fallback reason, never 0.

Why separate: `deploy` can run on `backend-lock` and the report follow without a second
deploy; the merged test `test_t2_24_t2_26_deploy_saves_frozen_forecasts_and_features`
expects exactly three artifacts per deploy run; `deploy.py` stays as reviewed. No schema,
dependency or formula changes, and no file in the gate pass's hash changes.

Known limit: the dirty-tree message in `core/errors.py` (SD-122) names freeze, report and
seasonality as steps that do not take `--allow-dirty`, but not `deploy-report`. Its rule
still holds for this step: commit first, the flag works only for a step that takes it.
Naming `deploy-report` there would change a file in the gate pass's hash, so the text stays
until after the defense.

Initials mean the member accepts the decision and rules 1 to 7, not the pull request for
merge.

| Member | Initials | Date | Status |
|---|---|---|---|
| Ayes | Ayes, filled in by Ecie at Ayes's request (pull request 61, comment of 13 December 2026) | 13 Dec 2026 | accepts |
| Andre | Andre, filled in by Ecie from Andre's comment on pull request 61 (13 December 2026) | 13 Dec 2026 | accepts, with the departure from the plan (no `--allow-dirty`, SD-122) |
| Ecie | Ecie | 13 Dec 2026 | accepts |

Merge after the backend lock: by an N5 of 14 December 2026 that names pull request 61,
Ayes, Andre and Ecie chose option (a): merge once Ace approves, on the next numbered tag,
`backend-lock-2`. The pull request changes no file the gate pass hashes.

### Added after the merge: the status of the Stage 1 run (5 December 2026)

| # | Decision | Why | Status |
|---|---|---|---|
| R3 | The gate refuses the CDNOW data when the newest Stage 1 run in the file, or the run that built its split, did not succeed: it says `failed`, or it still says `running`. The refusal comes before the attempt row, as for data from older Stage 1 code (decision 11). `stage1_run_succeeded(conn)` in `gate.py` holds the rule | A Stage 1 run whose checks fail keeps its files for inspection (S1.9b), so its split stays in the file. Without this rule the gate passes 30 of 30 on that data (tested). Section 11 of the Stage 1 to Stage 2 contract says Stage 2 refuses a dataset whose latest Stage 1 run did not succeed. `require_gate` needs no change: the pass saves the Stage 1 run it used, so a later run that rewrites the split cancels it (decision 21) | Accepted (5 Dec 2026); closes when all three members initial below |

Initials mean the member accepts R3.

| Member | Initials | Date | Status or objections |
|---|---|---|---|
| Ayes | Ayes | 6 Dec 2026 | none |
| Andre | Andre | 5 Dec 2026 | none |
| Ecie | Ecie | 6 Dec 2026 | none |

### Sign-off for S2.1c

Initials mean the member accepts decisions 1 to 22 and the R check.

| Member | Initials | Date | Status or objections (numbers) |
|---|---|---|---|
| Ayes | Ayes | 3 Dec 2026; new wording of 10 and 18 on 4 Dec 2026 | none |
| Andre | Andre | 4 Dec 2026 | Accepts decisions 1 to 22 and the R check. Did not independently rerun the 14 R path-error runs (pull request 26, 4 Dec 2026) |

Initials mean the member accepts G1 to G7.

| Member | Initials | Date | Status or objections (numbers) |
|---|---|---|---|
| Ayes | Ayes | 3 Dec 2026 | none |
| Andre | Andre | 4 Dec 2026 | Agrees to G1 to G7; the D2.12 and six-table deviation approvals are recorded with their conditions |
| Ecie | Ecie, filled in by Ayes at Ecie's request (pull request 26) | 4 Dec 2026 | none |

Initials mean the member approves the deviation from G7: five tables now, and six before Stage 1 saves the CDNOW file for the recorded gate run.

| Member | Initials | Date | Status or objections |
|---|---|---|---|
| Ayes | Ayes | 4 Dec 2026 | none |
| Andre | Andre | 4 Dec 2026 | Approves five tables now; the six tables, `customer_full_features`, `r_hat` and `ess_bulk` go into `stage2.sql` before S1.9b saves the CDNOW file for the recorded gate run. `customer_full_features` stays empty until a freeze row exists, enforced by a trigger; S2.6 decides whether too-short datasets and `orii_bench` need the copy |
| Ecie | Ecie, filled in by Ayes at Ecie's request (pull request 26) | 4 Dec 2026 | Conditions recorded: the six tables and R1 go in before S1.9b saves the CDNOW file for the recorded gate run (Stage 2 checklist); Andre's question on `customer_full_features` is answered by R1 and R2 |

## The Stage 2 defense tables (7 December 2026)

Ayes writes `stage2.sql` (H-21). Decision 10 and G7 put every defense table in at once, and R1 adds `customer_full_features`, `r_hat` and `ess_bulk`. Five tables went in with S2.1c; this change adds the rest in one step, so the file changes once more and then stays as it is through the backend lock of SC-1 (Friday 11 December 2026, 22:00, as amended on 9 December; first Wednesday 9 December, 18:00). The columns of `independence_check`, `forecast`, `validation_metric` and `classification_metric` are Andre's proposal in pull request 26 (3 December 2026); `freeze` and `seasonality_gap` are Ayes's. The answers to Andre's four schema questions on pull request 34 (7 December 2026) are T1 to T3 and the single change itself. T11 and H-23 answer Ecie's review of pull request 39 (8 December 2026).

| # | Question | Decision | Why |
|---|---|---|---|
| T1 | Where is the MBG/NBD trigger (D2.3) recorded? | In both places. S2.2 adds the decision to `resolved_config` before `run_context`, so `run.config_sha256` binds it. The readable copy is a row of `model_trigger`: `share_x0`, `threshold` and `enabled`, with `enabled = (share_x0 > threshold)` enforced by the database | SPEC 4.3 step 3 puts the decision in the run row's configuration, but `run` stores only the hash of that configuration. A readable column in `run` would change `stage1.sql`, which forces every Stage 1 file to be rebuilt. The Stage 2 report (SPEC 4.6) prints the decision, so it needs a readable value. This is a deviation from SPEC 4.3 and the Stage 2 contract (SPEC 2), and it is listed in the sign-off below |
| T2 | What does `independence_check` hold? | The columns of pull request 26: `check_id`, `split_id`, `n_customers`, `pearson_r`, `ci_low`, `ci_high`, `passed`, `reason`, `run_id`. One row per run and split (`UNIQUE (run_id, split_id)`). `passed` is NULL exactly when `pearson_r` is NULL, and a row without a verdict carries its `reason`. The interval is both ends or neither, low before high | D2.4 reports r and its 95% interval for every split and allows an undefined result (fewer than two eligible customers, or constant data). The 0.3 threshold stays in the code with its `Basis: D2.4` line, so a changed threshold is a code change, not a schema change |
| T3 | How is a fit with no finite start recorded (D2.12)? | `model_fit.loglik` may be NULL and `n_customers` may be 0, so the fallback and the optimizer attempts are kept. A converged fit must have a log-likelihood and at least one customer, and a gate fit must have a log-likelihood | Before this change S2.2 had to stop or misreport the count (review of pull request 34). The two checks keep a failed fit from ever reading as converged, which S2.3b relies on to exclude it (H-22) |
| T4 | What does `forecast` hold? | The columns of pull request 26, one row per fit, customer and horizon: `holdout` for validation, `30_days`, `90_days` and `12_months` for deployment, and `12_months` also for the CLV of the reporting-calibration fit (SPEC 4.8 step 6). The label decides the split: `deployment_unvalidated` exactly when `split_id = 'full'`. Spend and CLV need the Gamma-Gamma fit in `monetary_fit_id`. The database checks the source of each row: a transaction fit of the same split, a research fit for a validated forecast and a deployment fit for a deployment one, and a spend fit that is the Gamma-Gamma fit of the same split and label | Table 3.12 keys `forecast` by `fit_id, customer_key`; the three deployment horizons (Section 3.2.13) need `horizon` in the key as well. This is a deviation from Table 3.12. The source checks answer Ecie's review of pull request 39 (8 December 2026), so S2.3a and S2.6 cannot pair a forecast with the wrong fit |
| T5 | What do `validation_metric` and `classification_metric` hold, and which run counts? | The columns of pull request 26. One row per run, split and predictor (`UNIQUE (run_id, split_id, predictor)`), so a rerun adds a new set and never replaces an old one; S2.3b and the report read the newest run. A baseline has no `fit_id` and a model has one. A model's row is the score of its own fit: `predictor` is the fit's model, and the fit is a research fit of the row's split, so the selection rules of T7 and T11 compare each model's own score (Andre's re-review of pull request 39 at `de04103`, 8 December 2026). RMSE is never below MAE (T2.13). The four confusion counts add up to `n_scored`; the hiatus row carries `hiatus_months` and no threshold, a model row the reverse (D2.6). Every table of a run is append-only: `model_fit`, `model_param`, `validation_metric`, `classification_metric`, `forecast`, `independence_check`, `model_trigger` and `seasonality_gap` refuse any update, delete or replacing insert (`INSERT OR REPLACE`), as the gate tables do | Andre's open point on uniqueness across reruns. Rows are kept rather than replaced, as for every other run in the file. Ecie's review of pull request 39 (8 December 2026) showed that the rules of T4, T6 and T2.24 were checked on insert only, so an update or delete could get around them, and could change the evidence of a choice after T11 recorded it (T2.16). No Stage 2 code updates or deletes these rows (checked against pull request 34), so append-only costs nothing |
| T6 | Which rows wait for the freeze? | A reporting-origin metric of a long-tier or a short-tier dataset (T2.17, Rule S), a deployment fit and a deployment forecast (T2.24; a deployment fit is also on split `full` and of the frozen family or Gamma-Gamma, the family being `freeze.selected_model`, or `freeze_choice.selected_model` for the short tier), every `seasonality_gap` row (SPEC 4.7) and every `customer_full_features` row (R2). A trigger refuses each before the `freeze` row exists | SPEC 4.5, 4.7 and 4.8; Rule S. Each refusal names its test or decision. SPEC 4.5 names the long tier only, but Rule S covers every dataset with a sealed reporting holdout, and both tiers have one. The short tier's reporting holdout is read only through `stage2.holdout`, which refuses before the freeze (SPEC 2, 4.6), so no shape of H-23 writes a short-tier reporting metric before the freeze row. The trigger covers both tiers, so the rule holds without another schema change after the lock. The short tier's choice follows these metrics (T11, H-23). The rules hold after insert because the tables are append-only (T5). One gap stays open: the tier is read from `dataset`, a Stage 1 table whose row a statement could still change after the freeze. Only the code refuses that (`StageFrozenError`, SD-8), because `stage1.sql` cannot change before the lock without rebuilding every Stage 1 file. This is a stricter reading of SPEC 4.5, listed in the sign-off below (Andre's review of pull request 39, 8 December 2026) |
| T7 | What does `freeze` hold? | One row per dataset, keyed by `dataset_id`: `tier`, `selected_on` (`selection` for the long tier, `reporting` for the short tier), `selected_model`, `selected_fit_id`, `flagged_same_data` (1 exactly for the short tier), `evidence`, `rule` (the rule text), `git_commit`, `created_at` (UTC, SD-32) and `run_id`. `evidence` is JSON with a `candidates` list of at least one entry. Each entry gives `fit_id` and `converged`, equal to its fit row. A converged long-tier candidate also gives the `metric_id` of its selection-split `validation_metric` row and that row's `mae` and `rmse`, all from one run; a short-tier candidate gives no score. The long tier's selected fit has the lowest MAE among the converged candidates; an exact tie (to 1e-9) goes to the lower RMSE, and a remaining tie follows D2.9 in the code (T2.16). Every candidate is a research fit on the split named in `selected_on`, and each is a different model, so each can receive its one reporting metric of a run (T5, T11). The long tier names its selected fit, which is one of the candidates and a converged research fit of the selected model on the selection split. The short tier names none: `selected_model` and `selected_fit_id` are NULL, and the choice is recorded in `freeze_choice` after the sealed file opens (T11, H-23). The row needs its own running Stage 2 run of committed code, as `gate_attempt` does. It cannot be edited, deleted or replaced | SPEC 4.5 lists the contents. `core.db.has_freeze` and the Stage 1 refusals (SD-8, H-29) already look for a table named `freeze` with one row. For the short tier no reporting-origin MAE or RMSE exists at freeze time (T6), so its evidence holds the candidates and their convergence, and the scores that decide are the reporting `validation_metric` rows named by `freeze_choice` (Ecie's review of pull request 39, 8 December 2026). The fit and metric rows are the evidence of record; the JSON names them and the database checks that it matches them, so the freeze row reads on its own and cannot disagree with the rows (Andre's re-review of pull request 39, 8 December 2026). The freeze is not in Table 3.12 (C-25) |
| T8 | What does `seasonality_gap` hold? | One row per month of P on the `adversarial` split (`month` as `YYYY-MM`, with `gap` = that month's ratio minus the reporting ratio) and one `all` row on the `reporting` split with no gap. Columns: `fit_id`, `actual`, `expected`, `ratio`, `gap`, `run_id`; `ratio` must equal `actual / expected`. Long tier only, after the freeze | SPEC 4.7 steps 2 and 3. Table 3.12 keys it by `split_id, month`; `run_id` joins the key so that a rerun adds rows, as in T5 |
| T9 | What does `customer_full_features` hold? | The R1 columns: `customer_key`, `x`, `recency_conv`, `frequency_conv`, `monetary_conv`, `run_id`, with the checks of `customer_full` for those columns, including SD-99: a zero `monetary_conv` is allowed only in the gate dataset. Rows only after the freeze (R2). Unlike the tables of T5, it is not append-only: it is keyed by customer, so an S2.6 rerun replaces its rows, and the SD-99 rule also checks an update | R1 and R2. Whether a too-short dataset and `orii_bench` need the copy is still for S2.6 to decide |
| T10 | Where do the MCMC diagnostics go? | `model_param.r_hat` (above 0) and `model_param.ess_bulk` (0 or more), both nullable | R1; filled in S2.7 |
| T11 | Where is the short tier's choice recorded? | In `freeze_choice`, one row per short-tier dataset, written once after the freeze: `dataset_id`, `selected_model`, `selected_fit_id`, `metric_id` (the reporting `validation_metric` row of the selected fit), `created_at` and `run_id`. The choice is written in a running Stage 2 run of the commit recorded in the freeze row, and that run also scores both baselines at the reporting origin (H-23). The database refuses a choice that is not a converged candidate of the freeze row, whose metric row is not the selected fit's reporting metric from the same run, that leaves a converged candidate unscored in that run, or that loses to another candidate on MAE, or on RMSE after an exact MAE tie (to 1e-9). A remaining tie follows D2.9 in the code (T2.16). The row cannot be edited, deleted or replaced. For the short tier, the frozen family of T2.24 is `freeze_choice.selected_model` | Section 3.2.6 selects a short export at the reporting origin, and the freeze row cannot change (SPEC 4.5), so the choice needs a write-once row of its own. The metric row ties the choice to the scores that decided it: a rerun adds a new set of metrics (T5) but cannot move the choice. The commit ties it to the code that was frozen with the candidates and the rule, so changed code cannot compute the choice (Andre's re-review of pull request 39, 8 December 2026). The recorded runs use the `backend-lock` commit (SC-1), so the freeze and the choice share it; a code change between them means the group decides whether to discard the freeze (H-29, N5). Ecie's review of pull request 39 (8 December 2026) asks for the choice to be recorded before the lock. `freeze_choice` is in neither the Stage 2 contract (SPEC 2) nor Table 3.12; this is a deviation |
| H-23 | How is the short tier selected, when selection reads the sealed reporting holdout (C-37)? | Freeze first. The freeze row fixes the candidate fits, the rule text and the git commit, with no selected model. `stage2.holdout` then opens the sealed file, every candidate and both baselines are scored at the reporting origin, and the rule picks the model mechanically into `freeze_choice` (T11). `flagged_same_data = 1`, and the report prints the limitation beside every figure. The database requires both baselines in the run that writes the choice (T11) | Section 3.2.5 keeps the reporting holdout sealed until the selected model is frozen; Section 3.2.6 selects a short export at the reporting origin. Selecting first cannot run: the sealed reader refuses before the freeze (SPEC 2, 4.6), and T6 refuses the metrics. Freezing first keeps the rule of Section 3.2.6 and its flag, and everything that decides the choice is fixed and committed before the holdout opens (Dependencies and Git Flow, Section 5.2). For a short export it reads "frozen" in Section 3.2.5 as the frozen candidates and rule. This resolves manuscript conflict C-37 (Sections 3.2.5 and 3.2.6, opened by H-23 on 1 December 2026): resolved in code by H-23 on 8 December 2026, with no change to the selection rule of Section 3.2.6. S2.3b writes the freeze and the choice; S2.4b reads the short tier's model from `freeze_choice`. Decided by Ayes on 8 December 2026 for the group's sign-off below |

What this costs:

- A file built with the previous `stage2.sql` refuses writing (`SchemaDriftError` in `core/db.py`). The CDNOW file and any dataset file that holds Stage 2 tables are rebuilt by rerunning Stage 1. No dataset is frozen yet, so nothing is lost.
- `core/schema/stage2.sql` is one of the relevant files of the gate (decision 11), so any gate pass made before this change stops counting. The recorded gate run is made on `backend-lock` (SC-1).
- `test_s2_1c_a_research_fit_names_its_pass` changes: a deployment fit in the CDNOW file is now refused by the freeze rule (T6) before its CHECK is reached, so the test checks that refusal instead. `test_t2_24_deployment_fit_names_its_pass` checks the CHECK for a deployment fit after a freeze, in a dataset file.
- Pull request 34 drops its own `stage2.sql` changes and rebases on this one. Its `model_trigger` inserts fit T1 as they are; its `independence_check` insert moves to the T2 columns; its zero-customer fallback can now be stored (T3).

Initials mean the member accepts T1 to T11 and H-23, including the deviations from SPEC 4.3 (T1), from Table 3.12 (T4, T8), the short-tier reporting metrics that wait for the freeze (T6), the short-tier freeze that names no model (T7) and `freeze_choice` (T11, H-23). T4, T6, T7, T11 and H-23 are new or changed on 8 December 2026 after the reviews of Andre and Ecie in pull request 39, so the initials of 7 December cover the earlier text; Andre and Ecie confirm the new text in pull request 39. After Ecie's re-review of `adbebdb`, T5, T6, T7 and T9 gained the append-only rule, the open `dataset` gap, the distinct candidate models and the open copy of `customer_full`. After Andre's re-review of `5a59318`, T7, T11 and H-23 gained the shape of the evidence and the long-tier rule, the commit of the choice and the baselines it needs, and the resolution of C-37. Ecie confirms them as they read at `de04103` (pull request 39, 8 December 2026). After Andre's re-review of `de04103`, T5 gained the rule that a metric is the score of its own fit. Andre and Ecie confirm T1 to T11 and H-23 as they read at `b40e6ed` (pull request 39, 8 December 2026).

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes | 8 Dec 2026 | none |
| Andre | Andre, filled in by Ayes from Andre's confirmation in pull request 39 (at `b40e6ed`) | 8 Dec 2026 | none |
| Ecie | Ecie, filled in by Ayes at Ecie's request (pull request 39) | 8 Dec 2026 | none |

## S2.3b: selection and the freeze (9 December 2026)

The freeze uses the tables and rules of T6, T7 and T11 above, so S2.3b changes no schema. The SPEC and the decisions above leave four questions open; this section answers them.

| # | Question | Decision | Why |
|---|---|---|---|
| 1 | How is the freeze run? | `python -m clvpipe stage2 freeze --dataset <id>`, a command of its own that writes the row in its own Stage 2 run (`step = 'freeze'`, `increment = 'S2.3b'`), after `stage2 fit` and, for the long tier, after `stage2 validate` (S2.3a) | The kit names no command for the freeze (Master Specification, CLI; Code Walkthrough Section 4). The freeze cannot be undone and ends Stage 1 reruns (SD-8), so it is never a side effect of a step that is run again, and `stage2 validate` stays free to rerun |
| 2 | Which rows does the freeze read? | The newest `stage2 fit` run and, for the long tier, the newest `stage2 validate` run, as S2.3a reads them. Both succeeded; every fit names the current gate pass; the scores belong to those fits and cover every converged one; the newest Stage 1 run succeeded and is older than the fit run, and a run that succeeded built the split that decides. Otherwise the freeze is refused | T5: a rerun adds rows, and S2.3b reads the newest run, as S2.3a does. A freeze on fits or scores of older data, or of model code without the current gate pass, cannot be repaired, because Stage 1 refuses to rerun after it (SD-8). A change to a gate file ends the pass (decision 11 of S2.1c), so the gate, the fits and the scores run again first; the split check is R3 of S2.1c |
| 3 | Who writes the short tier's choice? | `selection.record_choice(conn, run_id)`. The S2.4b reporting run calls it after it opens the sealed file and writes, in that run, the reporting-origin score of every converged candidate and both baselines. It applies the rule of the freeze row (`choose`, with D2.9) and writes `freeze_choice` once | H-23 gives the freeze and the choice to S2.3b and the reading of the choice to S2.4b. One function applies the rule at both origins, so the choice cannot follow another rule than the one frozen |
| 4 | What if no candidate converged? | No freeze: the command refuses, and the group decides (N5) | D2.12 excludes a model with no converged start from selection, and SPEC 4.5 has no rule for a field with no converged model. A freeze cannot be undone, so the safe answer writes nothing. For the long tier, `stage2 validate` already fails when no transaction fit has finite parameters, and the freeze then refuses its failed run |

Initials mean the member accepts D2.9 above and decisions 1 to 4 of S2.3b. This sign-off does not approve the S2.3b pull request for merge.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes | 10 Dec 2026 | none |
| Andre | Andre, filled in by Ayes at Andre's request in pull request 44 | 9 Dec 2026 | none |
| Ecie | Ecie, filled in by Ayes at Ecie's request from the group chat | 10 Dec 2026 | none |

### Added in the review of pull request 54: the run's success commits with its written-once rows (12 December 2026)

Ecie's review of pull request 50 (issue 3) found the gap, and the review of pull request 54 asks for this record. It carries out SPEC 4.5 and T11, and changes no rule, schema or score.

| Step | Before | Now |
|---|---|---|
| `stage2 freeze` (S2.3b, `selection._write_freeze`) | The freeze row committed first, and `run_context` marked its run `succeeded` in a later transaction | `registry.mark_succeeded` marks the run in the transaction that writes the freeze row, after the row |
| `stage2 report` (S2.4b, `reporting.run_reporting_validation`) | The scores and, for the short tier, the choice committed first, and the run was marked `succeeded` later | `registry.mark_succeeded` marks the run in the transaction of the scores, the choice and the artifact rows, after all of them. Both tiers do this |

Why: the freeze row and the choice cannot be changed or deleted. If the later update failed, or the process stopped between the two commits, the row stayed under a run that said `failed` or `running`, and `reporting._read_freeze` and S2.5 then refused the dataset for good. Now both commit or both roll back. If the run cannot be marked, the `IntegrityFailure` rolls the rows back too, so the step can run again.

The call is the last write of each step. A write added later to either step goes before it, because `run_context` keeps `succeeded` even if the step fails afterwards.

## S2.4a: the sealed reader (9 December 2026)

The reader calls `core.sealed.open_sealed_reader` (SD-1), which checks the custodian guard, the freeze row and the file's SHA-256, and opens the file read-only; S2.4a adds no check of its own to those and changes no schema. H-25 asks the group to agree what the reader returns before code. Decision 1 answers it, and the sign-off below records the agreement for S2.4b and S2.6 (pull request 45, 9 December 2026).

| # | Question | Decision | Why |
|---|---|---|---|
| 1 | What does the reader hand out (H-25)? | `open_reporting(dataset)` is a context manager that yields the read-only connection and closes it on exit. Four readers return tables and close the file again: `read_holdout_actual(dataset, split_id)` gives `customer_key, y` for `reporting` or `adversarial`, ordered by customer; `read_reporting_occasions(dataset)` gives `holdout_orders`; `read_adversarial_calib(dataset)` gives the adversarial `customer_calib` rows; `read_customer_full(dataset)` gives `customer_full`. Each takes a dataset ID or its config and leaves out `run_id`. The selection counts stay in the main file | SPEC 2 and 4.6 name `open_reporting`, `read_reporting_occasions` and `read_customer_full`. The pack of S2.4a prefers tables to the connection, so no caller runs a query of its own on the sealed file, and names the reporting counts by split and the adversarial calibration as likely needs. S2.4b needs the reporting counts in the frame that S2.3a reads for the selection split (pull request 43); S2.5 needs the occasions, the adversarial calibration and its counts (SPEC 4.7); S2.6 needs `customer_full` (SPEC 4.8). All five go in at once, so S2.5 and S2.6 need no second change to the only module that may open the sealed file |
| 2 | Where is the hash of a gate dataset checked? | On the `gate` split row, as `core.sealed` does, but no gate dataset ever opens: its tier is `gate`, and the `freeze` table takes only a long or a short tier (T7), so the reader refuses for want of a freeze row. T2.18 shows both: the rules of `stage2.sql` refuse a gate freeze row of any tier, and with a stand-in freeze table the reader checks the gate row's hash | The pack of S2.4a (item 2) says the reader checks the gate row for CDNOW. T7 of the defense tables, initialled on 8 December 2026, closes that path, and the gate uses the calibration rows only (SPEC 4.2), so nothing needs the CDNOW holdout. A change to the `freeze` table would change the schema after its sign-off and before the backend lock |
| 3 | What if the adversarial split is missing, skipped or reuses the reporting calibration? | `read_adversarial_calib` and `read_holdout_actual(dataset, "adversarial")` refuse a split that is missing or skipped (`IntegrityFailure`). `read_adversarial_calib` also refuses a split whose `calib_ref` is `reporting`, and says the rows are the reporting rows of the main file | An empty table would read as a split with no customers. The sealed file holds no adversarial calibration when the reporting one is reused (S1.7), and SPEC 4.7 step 1 then reuses the reporting fit |
| 4 | Can a statement on the handed-out connection write anywhere? | No. Besides `mode=ro`, the connection runs with `query_only` and allows no attached database, so ATTACH fails | A connection opened with `mode=ro` can still attach another file for writing. In this environment, a read-only connection to the sealed file wrote a table into the main file that way. The pack of S2.4a (item 3) says any write through the connection fails |

Initials mean the member accepts decisions 1 to 4 of S2.4a; Andre's initials also record the H-25 agreement for S2.4b and S2.6. This sign-off does not approve the S2.4a pull request for merge.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes | 10 Dec 2026 | none |
| Andre | Andre, filled in by Ayes from Andre's comment in pull request 45 (at `06ff1d1`), which also agrees H-25 | 9 Dec 2026 | none; design agreement, not merge approval (SC-1) |
| Ecie | Ecie, filled in by Ayes at Ecie's request from the group chat | 10 Dec 2026 | none |

## S2.5: the adversarial split and the seasonality gap (11 December 2026)

SPEC 4.7 and T8 fix what the table holds; S2.5 adds no D decision (SPEC Section 3) and changes no schema. The choices below are how the code reads SPEC 4.7 where it leaves room, and H-28, which leaves the T2.23 exports open. They were Proposed until the three members initialled them; all three did on 12 December 2026, so they are **Accepted**.

| # | Question | Decision | Why |
|---|---|---|---|
| 1 | Where does a month of P start and end in model time? | From the end of the day before its first day to the end of its last day, in weeks from the end of the adversarial cutoff day: t_start = (first day − 1 − cutoff) / 7 and t_end = (last day − cutoff) / 7. The months meet end to end, and the last ends at the holdout length of D2.7 | `y` (S1.6) counts occasions dated after the cutoff up to the holdout end, and D2.7 measures the horizon the same way. "To the month's first day", read literally, leaves one day of every month out, so the months would not add up to the holdout and T2.22 would fail |
| 2 | What is the `all` row? | The frozen family's reporting research fit of the frozen fit run (`freeze.evidence.fit_run_id`), forecast over the reporting holdout for every reporting calibration customer with `forecast_split`; actual is the sum of `y` of the reporting holdout. `fit_id` names that fit | SPEC 4.7 step 3 and T8. The same function and fit give S2.4b's reporting forecasts, so the expected total equals the sum of those rows |
| 3 | How is the frozen family refitted when `calib_ref` is NULL? | Five MAP starts under flat priors through `research.fit_research_map`, the default start and four seeded by the run seed (D2.2, D2.12). The fit is recorded as a `research` fit on split `adversarial` inside the S2.5 run, with its starts, parameters and NetCDF file, and names the current gate pass. A refit that does not converge is recorded and stops the run before any gap row. A converged refit is recorded with the gap rows, in one transaction | SPEC 4.7 step 1 and 4.3 step 5. A non-converged fit is not used for selection (D2.12); the same rule keeps it out of the gap |
| 4 | What must hold before the run starts? | A clean tree at the commit recorded in the freeze row, as for the S2.4b reporting run: `--allow-dirty` does not apply, and the Python function has no such option. Both are checked before the run row, and the run row's commit again before the sealed file opens. Also a current gate pass; the freeze row of a long tier whose freeze run and fit run succeeded; the frozen family's reporting fit, converged, with finite parameters, naming the current pass; a successful newest Stage 1 run that built the reporting and adversarial rows; an adversarial split that is present and not skipped | The two checks are separate: a clean tree can be on another commit, and the freeze commit can carry uncommitted changes. Together they tie the rows and the report to the frozen code, which a gate pass alone does not, since `seasonality.py` is not among its relevant files (Ecie's review of pull request 50; Andre's reply, 11 December 2026). The first proposal did not require the freeze commit, because a freeze is written once and Stage 1 cannot rerun after it (SD-8). The third amendment of SC-1 (pull request 57) puts the recorded freezes on `backend-lock` on Sunday 13 December, 12:00, so S2.5 must merge by Sunday 10:00 for them to carry it and for the gap run to share their commit; under N5 it may merge until Sunday 14:00, before any freeze on a real dataset, and the steps then run on the next numbered tag. A dataset frozen on a commit without S2.5 cannot run it; no recorded freeze exists yet, and the treatment of such a dataset is open for the group (Andre) |
| 5 | What does the run check against Stage 1? | The monthly actuals add up to the sum of `y` of the sealed adversarial holdout; the monthly expectations add up to the whole-holdout forecast to 1e-9, relative (T2.22); the calibration rows and the counts name the same customers | Two routes to the same number. A disagreement means the sealed file and the code read different windows, and no row is written |
| 6 | Where is the result reported? | An aggregate-only pair `stage2_seasonality_run_<run_id>.json` and `.md` in the dataset's `reports/` folder, recorded in `artifact`. `report.py` (S2.4b) is unchanged | The S2.4b report is written by its own run, before S2.5 can run. Whether the main Stage 2 report should also carry a section is a question for the group |
| 7 | Where do the T2.23 exports come from (H-28)? | Option b of H-28: built inside the test by `tests/synthetic/planted_peak.py`, a seeded Pareto/NBD purchase process over 36 complete months, with the purchase rate doubled in November and December of every year, or not at all for the stationary export. The catalogue tests fit with `fit_mle`; one rules test runs the planted export through the split builder, the freeze and the run | The Shopee-like export of S1.2 has about 250 buyers and no stationary twin, so its ratios cannot meet the 0.9 to 1.1 band. Under flat priors the MAP point is the maximum-likelihood point (D2.2) |
| 8 | How is S2.5 run? | `python -m clvpipe stage2 seasonality --dataset <id>`; run step `seasonality`, increment `S2.5` | The kit names no command (as for the freeze, decision 1 of S2.3b) |
| 9 | What sign does the gap have? | Month ratio minus reporting ratio (T8). A positive gap means the stationary model misses the month by more than it misses the year | SPEC 4.7: a stationary model underpredicts a peak, so a sale month is expected to show a positive gap |

Known limit, unchanged: `model_fit` has no freeze trigger for split `adversarial`. Only the code stops an adversarial refit before the freeze, because the sealed reader refuses. A trigger would change `stage2.sql` after its sign-off and after the backend lock.

A converged adversarial refit is recorded in the same transaction as the gap rows and the report, so a check or a report that fails leaves neither a fit nor a row under the failed run. Its NetCDF file and the report files are written inside that transaction; when it rolls back, the run removes them, and a write that fails is named without its path (3.3.1).

Initials mean the member accepts decisions 1 to 9 of S2.5. This sign-off does not approve the S2.5 pull request for merge.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | Ayes | 12 Dec 2026 | none |
| Andre | Andre, filled in by Ayes (pull request 50) | 12 Dec 2026 | none; Andre's caveat on a dataset frozen on a commit without S2.5 stays open as question 5 of the S2.5 note |
| Ecie | Ecie, filled in by Ayes from Ecie's re-review in pull request 50 (at `4f30ea1`) | 12 Dec 2026 | none |

## G2-D evidence pack (proposed 13 December 2026; decision 4 added 14 December 2026)

Ecie proposes this on 13 December 2026, on branch `docs/g2d-pack`. It lays out `CHECKLIST.md` Section D as the G2-D evidence pack, in the form of the G1 pack (pull request 35). Note: `docs/notes/2026-12-13-g2d-pack.md`.

| # | Decision | Why |
|---|---|---|
| 1 | G2-D cites the `gate_pass` of the recorded `cdnow` gate runs on `backend-lock`, not one made on `defense-50` (Stage 2 SPEC Section 8, item 2). The `defense-50` box checks that `stage2 gate` still passes on that tag | The SC-1 third amendment signs G2-D on `backend-lock`, two days before `defense-50` exists. Between the two tags no file in the gate pass's hash may change (`stage2.gate.relevant_files`), so the pass holds for both |
| 2 | G2-D covers Stage 2 only. It cites the recorded Stage 2 runs of every dataset with a freeze, and the Stage 1 records stay in G1. The S2.5 and S2.6 runs are recorded in Section D for the deck, but are not G2-D conditions; G2 asks for them (items 2 and 3) | Stage 2 SPEC Section 8 lists four G2-D items, none of them about Stage 1, seasonality or deployment |
| 3 | The evidence formats and the rules of the G1 pack apply: only runs on `backend-lock` or a numbered tag are cited, a check run (SD-124) never is, and the local datasets give no path, no hash and only the figures the NDA allows | One rule for both gate packs; Real Data Protocol Section 4 |

Initials mean the member accepts decisions 1 to 3, not the pull request for merge.

Andre accepted decisions 1 to 3 in a pull request 62 comment of 13 December 2026 (issue comment 7668012104) and said he will add his initials himself once his acceptance is recorded here. He entered them on 15 December 2026.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | | | |
| Andre | Andre | 15 Dec 2026 | none (accepted in pull request 62, 13 Dec 2026) |
| Ecie | Ecie | 13 Dec 2026 | none |

### Decision 4: the order of the `ato` Stage 2 run and G1 (proposed 14 December 2026)

Added on 14 December 2026 at Ayes's request (pull request 62 review, 14 December 2026, point 5). It changes the reading of `CHECKLIST.md` Section C, so it needs the initials of all three members; it is separate from decisions 1 to 3.

| # | Decision | Why |
|---|---|---|
| 4 | In `CHECKLIST.md` Section C, "`ato` Stage 2 fit and validate run in a plain terminal after G1" means after the recorded Stage 1 `ato` run, not after G1 is signed. The `ato` Stage 2 runs cited in Section D are valid only if they started after that recorded Stage 1 `ato` run | G1 moved to Monday 14 December 2026 after 10:00 (N5 of 13 December 2026), while the recorded Stage 2 runs stayed on Sunday 13 December. What the Stage 2 runs need from Stage 1 is the recorded Stage 1 `ato` run, not the signature. Andre proposed this reading in pull request 62 (13 December 2026, issue comment 7668012104) |

Before initialling, Ayes confirms on the custodian laptop that the `ato` Stage 2 freeze run (`1a50c78b1cff4dde941a3044549fb387`) started after the recorded Stage 1 `ato` run. If it did not, decision 4 is withdrawn and the `ato` Stage 2 runs are repeated after G1.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | | | |
| Andre | Andre | 15 Dec 2026 | none; subject to Ayes's run-order check |
| Ecie | Ecie | 15 Dec 2026 | none |

Correction of 23 December 2026 (Ecie, after Andre's review of 22 December 2026, pull request 62, issue comment 7956702027): commit `15e2741` gave G2-D a signing date of Wednesday 16 December 2026 in the `CHECKLIST.md` Section D heading, but G2-D has not been signed. The heading now says it is to be signed by Andre; the date is entered when the gate signature is filled. No decision above changes.

## CI-1 arviz below 1.4 (proposed 23 December 2026)

Raised by Ecie on 23 December 2026. Note: `docs/notes/2026-12-23-ci-arviz-pin.md`.

| # | Decision | Why |
|---|---|---|
| CI-1 | `environment.yml` holds `arviz`, `arviz-base`, `arviz-plots` and `arviz-stats` below 1.4. `conda-lock.yml` is not changed | `arviz-stats` 1.4.0 is now on conda-forge. `pymc-marketing` 1.5.0 imports `compute_ecdf` from `arviz_stats.ecdf_utils`, which 1.4.0 removes, so `stage2.fit` and every test that imports it fail at collection. CI builds from `environment.yml` when its cache is cold, and on 23 December 2026 it installed 1.4.0 (`main` at `98d19cb`, pull requests 62, 69 and 70). The pins hold the versions `conda-lock.yml` already locks: `arviz` 1.3.0, `arviz-base` 1.3.1, `arviz-plots` 1.3.2, `arviz-stats` 1.3.3 |

Merge after the hard stop: re-pinning a package needs an N5 (`CONTRIBUTING.md` Section 7), and after the hard stop of 16 December 2026 only the one exception of SC-1 lets a fix merge: a test that fails, fixed on its own branch with the initials of all three members. The N5 of 23 December 2026, sent by Ecie in the group chat, names this pull request and asks two questions. Q1: accept CI-1 (a) or object (b). Q2: (a) merge once reviewed and tag the merge commit `backend-lock-4`, the next numbered tag (SC-1 third amendment); or (b) merge without a tag and leave the next tag to the fourth amendment (pull request 69).

No recorded run is repeated: no file under `src/`, `config/` or `tests/` changes, no file the gate pass hashes changes, and a run made with `arviz-stats` 1.4.0 could not have started, because `stage2.fit` cannot be imported with it.

| Member | Q1 | Q2 | Initials | Date |
|---|---|---|---|---|
| Ayes | a | a | Ayes, filled in by Ecie at Ayes's request (group chat, 23 December 2026) | 23 Dec 2026 |
| Andre | a | a | Andre, filled in by Ecie at Andre's request (group chat, 23 December 2026) | 23 Dec 2026 |
| Ecie | a | a | Ecie | 23 Dec 2026 |

All three answered (a) to both questions, so the N5 decides: CI-1 is accepted, and the merge commit of pull request 71 gets `backend-lock-4` once the pull request is reviewed.
