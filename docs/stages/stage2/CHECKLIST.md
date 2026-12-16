# Stage 2 Checklist

This file is the repository copy of the kit document "12 Stage 2 Checklist". Tick a box only when its evidence exists on `main`. References: Stage 2 SPEC.md (SP), Master Spec (MS), REAL_DATA_PROTOCOL (RD).

## A. Before S2.1

- [x] config/constants/published.yaml holds every CDNOW value with its table and page (Stage 1 checklist A)
- [ ] D2.1, D2.2 closed in SP 6
- [ ] Each likelihood formula in SP 4.1 checked against its source PDF by Andre and one other member

## B. Increments

### S2.1 Independent likelihoods and the CDNOW gate (Must, 27 Nov)

- [ ] T2.01 to T2.06 written first, then passing
- [ ] python -m clvpipe stage2 gate --dataset cdnow prints the full table with pass marks
- [ ] The six other defense tables, customer_full_features, and r_hat and ess_bulk in model_param are in stage2.sql before S1.9b saves the CDNOW file for the recorded gate run (firm condition of the deviation from G7; R1)
- [ ] gate_pass row written with the code hash and commit
- [ ] T2.28 passes, and the BTYDplus result is stored in config/constants/btydplus_cdnow.txt (moved from S2.7, G1 and G3)
- [ ] Increment note; HANDOVER code map updated; tag s2.1

### S2.2 Research fits (Must, 1 Dec)

- [ ] D2.3, D2.4, D2.12 closed
- [ ] Shared near-tie selector is used by gate MAP, MLE and research fits, with regression cases for a converged lower-LL start (D2.12; T2.03, T2.04 and T2.11)
- [ ] Fits for online_retail_ii (and pakistan if ready) with converged status recorded
- [ ] MBG/NBD trigger recorded before the first fit of each dataset
- [ ] Independence check stored per split
- [ ] T2.07 to T2.11 pass
- [ ] T2.11 selection-exclusion regression added in S2.3b
- [ ] Increment note; tag s2.2

### S2.3 Forecasts, selection-origin validation, freeze (Must, 2 Dec)

- [ ] D2.5, D2.6, D2.7, D2.9, D2.10 closed
- [ ] T2.12 to T2.17 pass
- [ ] T2.11 verifies S2.3b excludes a fit with no converged start
- [ ] Freeze rows exist for every dataset run so far
- [ ] Increment note; tag s2.3

### S2.4 Reporting-origin validation (Must, 3 Dec)

- [ ] D2.11 closed
- [ ] T2.18 passes: the sealed reader `stage2.holdout` (S2.4a)
- [ ] H-25 agreed: Andre's initials on decisions 1 to 4 of S2.4a (pull request 45, 9 Dec)
- [ ] T2.18 to T2.21 pass
- [ ] Stage 2 reports written for every dataset with a freeze
- [ ] Increment note; tag s2.4

### S2.5 Adversarial split and seasonality gap (Should, 4 Dec)

- [ ] T2.22, T2.23 pass
- [ ] Synthetic planted-peak result in the Stage 2 report
- [ ] Increment note; tag s2.5

### S2.6 Deployment refit and CLV (Could for the defense; Must for G2)

- [x] D2.8 closed with a cited discount-rate source
- [ ] customer_full_features gets rows only after the freeze row exists, and a trigger refuses earlier rows (Rule S; R2)
- [ ] DECISIONS.md records whether a too-short dataset and orii_bench need the copy in customer_full_features (condition of Andre and Ecie on R2)
- [ ] T2.24 to T2.26 pass
- [ ] Every deployment figure labelled “unvalidated deployment forecast”
- [ ] Increment note; tag s2.6

### S2.7 MCMC intervals and cross-checks (after the defense)

- [ ] T2.27 passes
- [ ] R-hat and ESS recorded for every MCMC fit
- [ ] BTYDplus comparison CSV of Online Retail II stored under reports/
- [ ] Increment note; tag s2.7

## C. Real data (custodian, RD)

- [ ] ato Stage 2 fit and validate run in a plain terminal after G1
- [ ] Ato freeze record read on the laptop; reporting-origin table transcribed by hand where the NDA allows
- [ ] ato seasonality gap run after S2.5 merges

## D. Gate G2-D (Sunday 13 December, 19:00, on `backend-lock`; SC-1 as amended on 12 December 2026)

- [ ] All items in SP 8 (G2-D) met on a fresh clone of `backend-lock`
- [ ] Tag backend-lock on main (Sunday 13 December, 12:00, Andre)
- [ ] Backend lock notification sent with the tag (NOTIFICATIONS, event N8, 13 December)

## D2. Frontend lock (Tuesday 15 December, 22:00; SC-1 as amended on 12 December 2026)

- [ ] Fresh clone of main passes the checks; tag defense-50 on main at 22:00 (on the backend-lock commit if the viewer was dropped)
- [ ] Frontend lock notification sent with the tag (NOTIFICATIONS, event N8, 15 December)

## E. Gate G2 (date set on Saturday 19 December, after the defense on Thursday 17 December; SC-1 as amended on 12 December 2026)

- [ ] All items in SP 8 (G2) met
- [ ] Tag s2-g2 on main, signed off by Andre
- [ ] Gate notification sent (NOTIFICATIONS, event N6)
