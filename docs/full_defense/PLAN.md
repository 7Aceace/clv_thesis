# Plan for the 100 percent defense: Stage 3 and Stage 4

Status: **Proposed**, 23 December 2026. It becomes the plan once Ayes, Ecie and Andre initial Section 8. The rules, tests and gates come from the Stage 3 and Stage 4 specifications of the kit (documents 13 and 16). This file changes only their dates, and it proposes a second driver for four increments.

The redefense comes first. Until the lock of Wednesday 6 January 2027, 12:00, this work takes no time from `docs/redefense/PLAN.md`.

## 1. The three dates

| Date | Is the full pipeline ready? | Use it for |
|---|---|---|
| **Tuesday 12 January** | No. It is two working days after the redefense. Stage 3 is half merged, and Stage 4 is not | A checkpoint: show the adviser the eight configurations on Online Retail II |
| **Friday 22 January** | Only if nothing slips. Every increment merges on its day, no seller run fails, and the panel asks for no change to Stage 1 or 2 | The internal finish: everything works, full rehearsal |
| **Friday 29 January** | Yes, with five days for defects, 23 to 27 January | **The date to ask for** |

The kit gave this work until 14 March: Gate G3 on 24 January and Gate G4 on 14 March. The plan below does it in two weeks after the redefense. The code is not the slow part. The slow parts are 15 reviews by three people, 24 decisions, and the seller runs that a custodian starts by hand.

If the school needs one date now, ask for 29 January. If the calendar offers only 12 or 22 January, take 22 January and decide on Saturday 16 January with the check in Section 6.

## 2. What is left to build

| Stage | Increments | Tests | Decisions | Gate |
|---|---|---|---|---|
| 2, the rest | S2.7: MCMC intervals of the frozen model | T2.27 | D2.13, optional | G2 |
| 3, segmentation | S3.1 to S3.6 | T3.01 to T3.18 | D3.1 to D3.11 | G3 |
| 4, interpretation and dashboard | S4.1 to S4.7 | T4.01 to T4.20 | D4.1 to D4.12 | G4 |

`src/clvpipe/stage3/` and `stage4/` hold an empty package today. The schema files `stage3.sql` and `stage4.sql` do not exist yet. Stage 3 starts from the Stage 2 deployment forecast, which is on `main`.

**What the seller sees at the end:** a dashboard on the seller's own laptop with four tabs, "Store Health", "Future Value and Risk", "Customer Groups" and "What to Do and When".

## 3. Decisions the group makes first

These are documents, so they may merge before the lock. The first three hold up the rest.

| # | Decision | Proposal | By |
|---|---|---|---|
| F1 | The date to request | 29 January; 22 January is the internal finish | Wed 23 Dec |
| F2 | **The seller exports stay longer.** SD-128 proposes to delete them on 9 January. Gate G4 needs one production run for each seller, and that run starts from a raw export | Delete on the first Saturday after the 100 percent defense | Wed 23 Dec, before SD-128 is initialled |
| F3 | **The sellers' permission** covers the new defense date, and the new results: segments, suggested actions and budget ceilings | Ayes reads the signed NDAs. If they stop at the redefense, each seller signs an extension | Sat 26 Dec |
| F4 | When Stage 3 and 4 may merge | A new SC record opens `stage3/`, `stage4/` and their tests after `redefense-lock`. Before that the branches exist and nothing merges | Sat 9 Jan |
| F5 | D3.1 to D3.11 and D4.1 to D4.12 | Accept the recommended defaults of the specifications; discuss only the ones a member marks | D3: Wed 30 Dec. D4: Tue 12 Jan |
| F6 | A dataset without a spend model has no CLV, so configurations E to H cannot run on it. The specification does not cover this case | Run A to D, report E to H as "not available" with the reason, and let the vote use A to D | With D3 |
| F7 | A second driver, and an earlier start for Stage 4 | S4.1 to S4.4 start before G3, on the file of F-0. Andre takes S3.3, S3.5 and S4.7; Ayes takes S4.5 | Wed 30 Dec |

**Three questions for the sellers.** Ask now, because answers take days: does the shop have Chat Broadcast, how many days back do its Shopee filters reach, and what profit margin may the dashboard use? Owner: Ayes.

## 4. Work packages

One branch and one pull request each, tests first. The author never reviews their own pull request.

| ID | What | Driver | Reviewer | Tests |
|---|---|---|---|---|
| S2.7 | MCMC fit of the frozen model, R-hat, ESS, credible intervals | Andre | Ayes | T2.27 |
| F-0 | `stage3.sql`, `stage4.sql`, and a small synthetic main file that already holds clusters. With it Ecie builds Stage 4 without waiting for Stage 3 | Ayes | Ecie | Schema tests |
| S3.1 | The two feature spaces, Yeo-Johnson, the single-purchase cohort | Ayes | Andre | T3.01 to T3.03 |
| S3.2 | K-Means with elbow, silhouette and gap statistic; Ward | Ayes | Andre | T3.04 to T3.06 |
| S3.3 | Gaussian mixture, DBSCAN, HDBSCAN fallback | Andre | Ayes | T3.07, T3.08 |
| S3.4 | Three validity indices, Table 3.9, the vote | Ayes | Andre | T3.09 to T3.11 |
| S3.5 | Bootstrap Jaccard stability | Andre | Ayes | T3.12 to T3.14 |
| S3.6 | Benchmarks and the Stage 3 report | Ayes | Andre | T3.15 to T3.18 |
| S4.1 | Segment profiles and names | Ecie | Ayes | T4.01 to T4.04 |
| S4.2 | Philippine retail calendar and the seasonality-lift table | Ecie | Ayes | T4.05 to T4.08 |
| S4.3 | Rules: intent, budget ceiling, time window, channel | Ecie | Ayes | T4.09 to T4.12 |
| S4.4 | Shopee filter translation | Ecie | Andre | T4.13, T4.14 |
| S4.5 | Locked configuration and the production run | Ayes | Ecie | T4.15 to T4.17 |
| S4.6 | The dashboard, four tabs | Ecie | Ayes | T4.18 |
| S4.7 | Every figure on screen equals SQL; the timing test | Andre | Ecie | T4.19, T4.20 |

**The panel can follow every step here too.** Each increment adds its own `trace` steps, in the same pull request and in the file format of RD-1. The "Data trace" page of RD-6a shows any trace file without new code, so the terminal, Excel and the UI are covered from the first merge.

### Order of work

```
S2.7 ----------------------------------------------> G2 --+
F-0 -> S3.1 -> S3.2 --+                                    |
          \--> S3.3 --+-> S3.4 -> S3.5 -> S3.6 ----------> G3 --+
F-0 -> S4.1 -> S4.2 -> S4.3 --+                                 |
          \--> S4.4 ----------+-> S4.5 -> S4.6 -> S4.7 -------> G4
```

The kit starts S4.1 after G3. Here S4.1 to S4.4 start on the made-up clusters of F-0, and S4.5 waits for the real ones. Part of F7.

## 5. Schedule

### Before the lock: decisions only, 30 minutes a day at most

| Day | What | Who |
|---|---|---|
| Wed 23 and Thu 24 Dec | F1 and F2; tell the adviser both dates; send the sellers the three questions | Ayes; all initial |
| Sat 26 Dec | F3 | Ayes |
| Sat 26 to Wed 30 Dec | F5 for D3, F6 and F7, in one documents pull request. Claude drafts F-0, S3.1, S3.2 and S3.3 on branches, on synthetic data only | All; nobody reviews code yet |
| Thu 31 Dec to Fri 8 Jan | Nothing. The redefense has every hour | |

### After the redefense

| Day | Ayes | Andre | Ecie | On `main` at the end of the day |
|---|---|---|---|---|
| **Sat 9 Jan** | List the panel's comments and the verdict; F4; open F-0 and S3.1 | Review S3.1; start S2.7 | Review F-0; start S4.1 | The SC record, F-0, S3.1 |
| **Sun 10** | Open S3.2; review S3.3 | Open S3.3; review S3.2 | S4.1 | S3.2, S3.3 |
| **Mon 11** | Open S3.4; review S4.1 | Review S3.4; S2.7 runs | Open S4.1; start S4.2 | S3.4, S4.1 |
| **Tue 12, first date** | Show Table 3.9 to the adviser; review S2.7 | Open S2.7; start S3.5 | D4.1 to D4.12 initialled; S4.2 | S2.7. **Checkpoint 1** |
| **Wed 13** | Review S3.5 and S4.2; start S3.6 | Open S3.5; **G2** | Open S4.2; start S4.3 | S3.5, S4.2 |
| **Thu 14** | Open S3.6; review S4.3 | Review S3.6; public data runs overnight | Open S4.3; start S4.4 | S3.6, S4.3 |
| **Fri 15** | Seller runs of Stage 3, by hand; start S4.5 | Review S4.4 | Open S4.4; start S4.6 | S4.4 |
| **Sat 16** | Open S4.5 | Check and sign **G3** | Review S4.5 | S4.5. **Checkpoint 2** |
| **Sun 17** | Review S4.6 | Start S4.7 | Open S4.6 | S4.6 |
| **Mon 18** | Lock the configuration of each seller, by hand | Open S4.7 | Review S4.7 | S4.7 |
| **Tue 19** | Production run for each seller, by hand | Check G4 | Fix what the runs show | Fixes |
| **Wed 20** | Final report | Sign **G4** | Deck and screenshots | Tag `full-lock-1`. **Checkpoint 3** |
| **Thu 21** | Rehearse twice | Same | Same | No code |
| **Fri 22, second date** | Defense, or a full rehearsal in front of the adviser | Same | Same | |
| Sat 23 to Wed 27 | Defects, one pull request each | Same | Same | Fixes only |
| **Thu 28, 12:00** | Final check | Tag `full-lock` | Rehearse | Nothing merges after this |
| **Fri 29** | **100 percent defense** | | | |

## 6. Checkpoints: go or no-go

| When | Go if | If not |
|---|---|---|
| **Sat 9 Jan** | The panel accepts the redefense and asks for no change to Stage 1 or 2 | Stage 3 waits for that change and for new recorded runs. 22 January is off |
| **1: Tue 12 Jan** | S3.1 to S3.4 are on `main` and Table 3.9 is full for Online Retail II | Tell the adviser the same day that the date is 29 January |
| **2: Sat 16 Jan** | G3 is signed and S4.1 to S4.5 are on `main` | 22 January becomes the rehearsal |
| **3: Wed 20 Jan** | G4 is signed | 22 January becomes the rehearsal |

**Never cut:** any of the eight configurations, the bootstrap, the label "unvalidated deployment forecast", or a gate. "100 percent" means every method of the manuscript runs. **Cut first if time is short:** chart styling, extra dashboard filters, and the second benchmark variant that follows each paper's own preprocessing. The last one is part of T3.15, so cutting it needs three initials.

## 7. Risks

| Risk | What was checked | Answer |
|---|---|---|
| The bootstrap of Ward is slow | On made-up points, one core, 23 December: one Ward fit of 20,000 customers takes 25 seconds and 3.3 GB, so 100 resamples take about 41 minutes for each feature space. K-Means, the Gaussian mixture and DBSCAN take 1 to 3 minutes for 100 resamples of 40,000 | Only Pakistan is that large. It runs overnight on 14 January. At 5,000 customers Ward takes about 2 minutes |
| A spend model does not converge on a dataset | `forecast.clv_amt` is then empty | F6 |
| A seller run fails | Not testable here, because no session reads seller data | Seller runs start on 15 January, five days before G4 |
| The exports are deleted too early | SD-128 proposes 9 January | F2 |
| MCMC does not converge | Not run yet | D2.2 already sets the fallback, with a sensitivity note |
| `environment.yml` pulls a new release that breaks a build | It happened on 21 December: ArviZ 1.4.0 removed a function that `pymc-marketing` 1.5.0 imports, and CI fails on `main` | Pin `arviz-stats=1.3.3`, as `conda-lock.yml` already has it |

## 8. Sign-off

Initials mean the member accepts the dates of Section 1, the decisions F1 to F7 and the work packages.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | | | |
| Ecie | | | |
| Andre | | | |
