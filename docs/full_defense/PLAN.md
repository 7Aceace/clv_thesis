# Plan for the 100 percent defense: Stage 3 and Stage 4

Status: **Proposed**, 23 December 2026. It becomes the plan once Ayes, Ecie and Andre initial Section 8. The rules, tests and gates come from the Stage 3 and Stage 4 specifications of the kit (documents 13 and 16). This file changes their dates. It also proposes a second driver for four increments, a first package F-0 that the specifications do not have, a rule for a dataset without a spend model (F6) and two starts earlier than the specifications allow (F7).

Changed 25 December 2026: the paths that F4 opens (Section 3.1), the two early starts of F7 (Section 3.2) and the contents of F-0 (Section 4).

Changed 27 December 2026, after the two reviews of pull request 80: the closed test files and `scripts/` (Section 3.1), a condition on F7 (Section 3.2), the contents of F-0 (Section 4) and a new decision, F8. Changed again the same day, after their second check: F8 also amends UI-6 and UI-19, the production tables have their own names, S4.2 reads one named fit, and each run records the seller answers (Section 4). A new decision, F9, covers the sellers' results at the 100 percent defense (Section 3).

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
| F2 | **The seller exports stay longer.** Gate G4 needs one production run for each seller, and that run starts from a raw export. SD-128 says so and is Closed. Its deletion day needs G4 to be held first (Stage 1 `DECISIONS.md`, Section 25.4, asked by Andre): this plan moves G4 from 14 March to Wednesday 20 January | Delete on the first Saturday after the 100 percent defense | Wed 23 Dec, with SD-128: agreed by all three |
| F3 | **The sellers' permission** covers the new defense date, and the new results: segments, suggested actions and budget ceilings | Ayes reads the signed NDAs. If they stop at the redefense, each seller signs an extension | ✓ Confirmed by Ayes, 27 Dec: the signed NDAs cover all of it |
| F4 | When Stage 3 and 4 may merge | A new SC record reopens merging after the redefense and opens the paths of Section 3.1. SC-1 lets nothing merge after Thursday 7 January, 18:00. Before the record the branches exist and nothing of Stage 3 or 4 merges | Sat 9 Jan |
| F5 | D3.1 to D3.11 and D4.1 to D4.12 | Accept the recommended defaults of the specifications; discuss only the ones a member marks | D3: Wed 30 Dec. D4.1 to D4.4 and D4.9: Sat 9 Jan. The rest: Tue 12 Jan |
| F6 | A dataset without a spend model has no CLV, so configurations E to H cannot run on it. The specification does not cover this case | Run A to D, report E to H as "not available" with the reason, and let the vote use A to D | With D3 |
| F7 | A second driver, and two earlier starts | S3.1 starts before G2. S4.1 to S4.4 start before G3, on the file of F-0 (Section 3.2). Andre takes S3.3, S3.5 and S4.7; Ayes takes S4.5 | Wed 30 Dec |
| F8 | **The trace of Stage 3 and 4.** SD-126 covers the steps of Stage 1 and Stage 2 only | A new decision widens SD-126 to the steps of Stage 3 and 4, for public and synthetic data. The same decision amends UI-6 and UI-19 (`docs/stages/demo/DECISIONS.md`): UI-6 says "Segments are not shown", and the "Data trace" page may then show the Stage 3 and 4 traces of public and synthetic data. Nothing of Stage 3 or 4 is shown for `ato` or `joenel`, and SD-127 does not change. So the panel sees no seller segment, action or budget ceiling on 29 January, unless F3 covers them and F9 widens SD-127 first | Wed 30 Dec |
| F9 | **The sellers' results at the 100 percent defense.** SD-127 covers the redefense only | After F3, a new decision widens SD-127 to the 100 percent defense: what SD-127 lists today, and the segments, suggested actions and budget ceilings. Its entry sets the terms. The results of a seller who does not permit it are not shown | Tue 12 Jan |

**Three questions for the sellers.** Ask now, because answers take days: does the shop have Chat Broadcast, how many days back do its Shopee filters reach, and what profit margin may the dashboard use? Owner: Ayes. The answers go into `<id>_seller.yaml` in the dataset folder, outside the repository, and Stage 4 reads them there. `config/datasets/` stays closed, and no margin is committed to Git.

### 3.1 What F4 opens

| Path | For | Limit |
|---|---|---|
| `src/clvpipe/stage3/`, `stage4/`, `tests/stage3/`, `tests/stage4/`, `tests/integration/` | S3.1 to S4.7 | |
| `src/clvpipe/stage2/`, `tests/stage2/` | S2.7 | A new file and its entry in `stage2/commands.py`. The four Stage 2 files that the gate hashes (`__init__.py`, `fit.py`, `gate.py`, `likelihoods.py`) do not change |
| `src/clvpipe/core/`, `tests/stage1/`, `tests/test_s1_1_core_rules.py` | F-0 only | The list under Section 4. `schema/stage1.sql` does not change. In `tests/test_s1_1_core_rules.py`: new tests, and one changed assertion, the `--allow-dirty` help text. New fixtures go under `tests/stage1/`; `tests/conftest.py`, `tests/helpers/` and `tests/test_s1_0_packaging.py` stay closed |
| `scripts/` | S2.7 | The R run on Online Retail II. The CDNOW run and `config/constants/btydplus_cdnow.txt` do not change |
| `tests/synthetic/` | F-0 | A new builder for the made-up clusters. The existing builders do not change |
| `src/clvpipe/__main__.py` | Every increment with a command | Only to register commands |
| `src/clvpipe/trace/`, `tests/trace/` | Every increment | Its own steps. SD-126, as F8 widens it, and SD-127 hold |
| `pyproject.toml` | Any increment | Only import contracts, added or tightened, as in the fourth amendment of SC-1 |
| `config/calendar/ph_retail_calendar.yaml`, `.streamlit/config.toml` | S4.1, S4.6 | New files |
| `docs/` | All | |

Everything else stays closed, `stage1/`, the other files of `config/`, `environment.yml`, `conda-lock.yml`, `src/clvpipe/demo/` and `.github/` among it.

**Seller data in `trace` needs its own decision.** SD-127 lists what may be shown for `ato` and `joenel` (Stage 1 `DECISIONS.md`, Section 25.3). Segments, actions and budget ceilings are not on that list. F3 asks the sellers for permission; it does not change the list, and neither does F8. F9 records what the panel may see on 29 January.

### 3.2 F7: the two early starts

| Start | The specification says | Why the plan departs | If it is not initialled |
|---|---|---|---|
| S3.1 before G2 | S3.1 depends on G2 (document 13, Section 3) | It reads the deployment forecast of S2.6, which is on `main`. G2 adds S2.7, the intervals, which Stage 3 does not read | S3.1 waits for Wednesday 13 January. S3.1 to S3.4 then miss checkpoint 1, and 22 January is at risk. 29 January holds |
| S4.1 to S4.4 before G3 | S4.1 depends on G3 (document 16, Section 3), and S4.2 to S4.4 follow S4.1 | They are built on the made-up clusters of F-0. S4.5 still waits for G3, and for the condition below | S4.1 waits for Saturday 16 January. G4 moves about a week, to about 27 January, which leaves no day for defects |

If both are refused, G3 moves to about 20 January and G4 to about 31 January, after the date of Section 1. These dates are estimates: they shift the dates of Section 5 and keep each duration.

**Condition on the early start of S4.1 to S4.4** (Ecie): after G3, their tests are run again on the clusters that G3 selects, and every failure is fixed before S4.5 merges. The F7 entry in `docs/stages/stage4/DECISIONS.md` records this condition.

F7 is a departure from the specifications, so it is recorded with three sets of initials in the decision records of Stage 3 and Stage 4 (`docs/stages/stage3/DECISIONS.md` and `docs/stages/stage4/DECISIONS.md`, both new) before the first early merge.

## 4. Work packages

One branch and one pull request each, tests first. The author never reviews their own pull request.

| ID | What | Driver | Reviewer | Tests |
|---|---|---|---|---|
| S2.7 | MCMC fit of the frozen model, R-hat, ESS, credible intervals | Andre | Ayes | T2.27 |
| F-0 | Every change to `core/` for Stages 3 and 4, and a small synthetic main file that already holds clusters (both below). With it Ecie builds Stage 4 without waiting for Stage 3 | Ayes | Ecie | Schema and schema-copy tests; the new option; one made-up production run; the reset |
| S3.1 | The two feature spaces, Yeo-Johnson, the single-purchase cohort | Ayes | Andre | T3.01 to T3.03; one with the rows of two fits |
| S3.2 | K-Means with elbow, silhouette and gap statistic; Ward | Ayes | Andre | T3.04 to T3.06 |
| S3.3 | Gaussian mixture, DBSCAN, HDBSCAN fallback | Andre | Ayes | T3.07, T3.08 |
| S3.4 | Three validity indices, Table 3.9, the vote | Ayes | Andre | T3.09 to T3.11 |
| S3.5 | Bootstrap Jaccard stability | Andre | Ayes | T3.12 to T3.14 |
| S3.6 | Benchmarks and the Stage 3 report | Ayes | Andre | T3.15 to T3.18 |
| S4.1 | Segment profiles and names; the windows of the Philippine retail calendar | Ecie | Ayes | T4.01 to T4.05; one with the rows of two fits |
| S4.2 | The seasonality-lift table, its labels and the dating rule | Ecie | Ayes | T4.06 to T4.08; one with the rows of two fits |
| S4.3 | Rules: intent, budget ceiling, time window, channel | Ecie | Ayes | T4.09 to T4.12 |
| S4.4 | Shopee filter translation | Ecie | Andre | T4.13, T4.14 |
| S4.5 | Locked configuration and the production run | Ayes | Ecie | T4.15 to T4.17; one for the hash of the seller answers |
| S4.6 | The dashboard, four tabs | Ecie | Ayes | T4.18 |
| S4.7 | Every figure on screen equals SQL; the timing test | Andre | Ecie | T4.19, T4.20 |

**The panel can follow every step here too.** Each increment adds its own `trace` steps, in the same pull request and in the file format of RD-1. The "Data trace" page of RD-6a shows any trace file without new code, so the terminal, Excel and the UI are covered from the first merge. The page may show them only once F8 has amended UI-6 and UI-19, and for public and synthetic data only.

### Prerequisites

A pull request merges only when everything in its row is true. Its branch may start earlier, on the "Start" date of Section 5. "Merged" is the "Depends on" column of the specifications (Section 3 of documents 10, 13 and 16), with the changes of F7. "Decisions" are in Section 6 of documents 13 and 16. The December drafts use synthetic data and the recommended defaults, so they need neither the merges nor the initials.

| ID | Merged first | Decisions initialled | Data, runs and answers |
|---|---|---|---|
| F-0 | SC record (F4) | F4, F7; the entry that amends SD-122 | None. It uses made-up data |
| S2.7 | F-0 | D2.2, closed. D2.13 only if the group wants the extra check | A new CDNOW gate pass after F-0. The recorded reporting and deployment fits. R with BTYD and BTYDplus |
| S3.1 | F-0 | D3.1, D3.10, F6, F7, F8 | A freeze and a finished `stage2 deploy` for each dataset: `customer_full_features` and the 12-month `forecast` rows |
| S3.2 | S3.1 | D3.2, D3.3, D3.4 | None |
| S3.3 | S3.1 | D3.6, D3.11 | None |
| S3.4 | S3.2, S3.3 | D3.5, D3.7, F6 | None. If the vote splits, D3.7 also needs the names of Table 3.10: S4.1, or the group names the clusters by hand |
| S3.5 | S3.4 | D3.8 | None |
| S3.6 | S3.5 | D3.9 | Stage 1 run of `orii_bench`; Stage 2 runs of `online_retail_ii` and `pakistan`; the four benchmark papers of document 13, Section 4.9 |
| **Stage 3 runs** | S3.6 | F3 | `stage2 deploy` finished for `ato` and `joenel` on the custodian's laptop |
| S4.1 | F-0. The kit says G3 | D4.1, D4.2, D4.3, D4.9, F8 | The made-up main file of F-0 |
| S4.2 | S4.1 | D4.3, D4.4 | A finished `stage2 report`: the forecast of the holdout window. The sealed file, which opens only after the freeze |
| S4.3 | S4.2 | D4.5 to D4.8 | Seller answer: does the shop have Chat Broadcast? |
| S4.4 | S4.1 | D4.9 | Seller answer: how many days back do its Shopee filters reach? |
| S4.5 | **G3**, S4.3, S4.4 | D4.10 | The saved model files of Stage 2 and Stage 3, with their hashes. The tests of S4.1 to S4.4 pass on the clusters of G3 |
| S4.6 | S4.5 | D4.11, D4.12 | A production file made from a synthetic upload. Seller answer: which profit margin? Until it arrives, the dashboard uses 1.0 (D4.6) |
| S4.7 | S4.6 | D4.11 | A made-up export of 50,000 order lines and a laptop with 16 GB |
| **Seller production runs** | S4.7 | F2, F3 | The raw export and the key of each seller, still on the custodian's laptop; one locked configuration for each seller |

| Gate | Needs |
|---|---|
| **G2** | S2.7 merged; T2.01 to T2.28 pass; the deployment fit, CLV and MCMC intervals of every dataset with a freeze |
| **G3** | G2; S3.6 merged; the Stage 3 runs of the public datasets and the sellers |
| **G4** | G3; S4.7 merged; the seller production runs; the timing test recorded |

**Already true on 23 December:** the code of S2.1 to S2.6 is on `main`, and `environment.yml` holds every library these packages use (scikit-learn 1.9, SciPy, kneed, Streamlit 1.67.0). `joblib` is not listed there: it is installed with scikit-learn and is in `conda-lock.yml`. No new package is needed.

**Start these now, because other people answer them:**

1. The three seller questions of Section 3. They hold up S4.3, S4.4 and S4.6. ✓ Asked by Ayes (reported 30 December). The answers are still to be written down.
2. The sellers' permission (F3). It holds up every seller run. ✓ Confirmed by Ayes on 27 December.
3. The recorded runs of Sat 26 Dec go up to `stage2 deploy` for `online_retail_ii`, `pakistan`, `ato` and `joenel`. They hold up the real data of S3.1. Ayes and Andre. ✓ Reported done by Andre on 26 December and by Ayes on 27 December.
4. The D3 decisions, F6, F7 and F8. They hold up S3.1. All, Wed 30 Dec.

**What the check of the code and the specifications found:**

- **F-0 ends the CDNOW gate pass.** The gate hashes every Python and SQL file of `src/clvpipe/core/` and `stage1/`, the package `__init__.py`, `config/datasets/cdnow.yaml` and four Stage 2 files (`relevant_files` in `stage2/gate.py`). Two new schema files change that hash, so `stage2 deploy` and any new fit refuse to run until the gate passes again. Therefore F-0 merges after the redefense only, S2.7 waits for F-0, and each laptop that fits repeats `stage1 run --dataset cdnow` and then `stage2 gate --dataset cdnow`. Reading the recorded runs needs no new pass.
- **All changes to `core/` go into F-0,** so the gate is repeated once:
  - `schema/stage3.sql` and `schema/stage4.sql`, complete, with their copies `docs/stages/stage3/schema.sql` and `docs/stages/stage4/schema.sql` and a test that each copy matches. A later change to either script needs another gate pass, and a main file that holds the earlier script is refused.
  - a reset in `db.py` for such a file. It drops the Stage 3 and 4 tables and their `schema_version` rows only, leaves every Stage 1 and 2 table as it is, and refuses when a locked configuration is stored. Without it, a frozen file could only be set aside and every run repeated from Stage 1. After a lock that is still the cost.
  - the path of `<id>_production.sqlite` in `paths.py`, and a function in `db.py` that creates and opens it. `open_main` opens only the main file. The production file gets `stage1.sql` and `stage4.sql`, not `stage2.sql`: the Stage 2 `forecast` table refuses a deployment row without a freeze row, which an upload does not have. So `stage4.sql` holds the production forecasts, segments and actions in tables that reference no Stage 2 or Stage 3 table. A test writes one full made-up production run.
  - names that keep the two sets of Stage 4 tables apart. There is one script for each stage, so both files hold both sets. The main file uses `segment`, `seasonality_lift`, `action`, `filter_translation` and `locked_config`. The production file uses only the tables whose names start with `production_`. A row written into the wrong set of the production file fails when its table references a Stage 3 table ("no such table"), but a production row written into the main file would not fail. So a test checks that the production run leaves the main file unchanged and writes no Stage 4 table without the prefix.
  - in `registry.py`, `run_context` takes the file it writes to. Today it always opens the main file, so a recorded run could not write into the production file.
  - the path of `<id>_seller.yaml` in `paths.py` (Section 3).
  - `joblib` in the recorded library versions, and in the package list of `tests/stage1/test_t1_03_run_ledger.py`.
  - the option `--purpose` in `cli.py`. The Stage 3 walkthrough (document 14, Section 3) runs `stage3 run --purpose calibration` and `--purpose deployment`, and the command line has no such option today.
  - the `--allow-dirty` help text in `cli.py`, which names only Stage 1 and Stage 2 steps. It adds `stage3 run`, `stage3 benchmark` and `stage4 interpret`. `stage3 report`, `stage4 lock` and the production run need a clean tree. SD-122 pins the text, so a new entry with three initials amends it.
- **The made-up main file of F-0 holds what Stage 4 reads:** the clusters and their stability, the forecast rows of both runs, the seasonality gaps, a freeze row, and a sealed holdout file whose hash matches the one on the reporting split. Without the last two, `stage2.holdout` refuses, and S4.1 and S4.2 cannot run.
- **`schema/stage1.sql` does not change.** It allows a file to be only `main` or `sealed`, and it fixes the kinds of artifact. So the production file registers as `main`, and Stages 3 and 4 use the existing kinds. A change to this script would refuse every Stage 1 file that exists.
- **No change to `stage1/` is planned.** `stage4/production.py` is to call the public Stage 1 functions for cleaning and occasions, without the split. This is not tried. If S4.5 does need a `stage1/` change, it needs its own SC entry and a new gate pass.
- **S2.7 goes into a new file,** not into `fit.py`, `gate.py` or `likelihoods.py`. The gate hashes these three as well, with `stage2/__init__.py`.
- **S2.7 also has the R check.** The Stage 2 checklist and Stage 2 SPEC 4.9 ask for the BTYDplus comparison on Online Retail II, and `scripts/btydplus_check.R` accepts only the CDNOW sample. So Section 3.1 opens `scripts/` for S2.7.
- **S3.1 reads one named fit.** `forecast` is append-only, so the intervals of S2.7 are new rows under a fit of their own. In both runs, S3.1 reads only the rows of the MAP fit that the recorded run used, and a test has both present.
- **S4.2 follows the same rule.** S2.7 also fits the frozen model on the reporting calibration (document 10, Section 4.9), so its rows can sit beside the holdout forecast. S4.2 reads only the rows of the MAP fit that the recorded `stage2 report` run used, and a test has both present. S4.1 reads the forecast rows for its profiles in the same way.
- **The seller answers are recorded with the run.** `<id>_seller.yaml` is outside Git, and its margin changes the budget ceilings. Each Stage 4 run that reads it puts its values and its SHA-256 into the run's resolved configuration. The `run` table keeps only the hash of that configuration, which shows that a value changed but not which one. So the locked configuration holds the values and the SHA-256 of the file, as it holds the hash of the calendar file (document 16, Section 4.6).
- **S4.1 and S4.2 keep their holdout reads in a module of their own,** which `trace` does not import. `trace` may not reach `stage2.holdout`, directly or through another module (`pyproject.toml`).
- **S4.1 needs the calendar one step early.** Its figure CC(c), the share of orders inside a sale window, uses the windows of D4.3, which the kit delivers in S4.2. The calendar file, `window_type` and their test T4.05 therefore move into S4.1. The lift table and the dating stay in S4.2.
- **S4.1 also needs D4.9** for the flags "substantial" and "reachable". S4.1 fills the first. S4.4 fills the second, because it comes from the filter overlap.

### Merge map

![Merge map of Stage 3 and Stage 4, 9 to 29 January 2027](merge_map.svg)

A number is a pull request, in merge order. Its row is the day it is done, and "from" is the day it starts. An arrow means "needs this first". A yellow box is a gate, and a dashed box is work by hand with no merge. Stage 3 and Stage 4 run side by side and meet at 14, S4.5, which waits for Gate G3.

| # | Merges | Waits for | Driver, reviewer | Day |
|---|---|---|---|---|
| 1 | SC record (F4) | The redefense, tag `redefense-lock` | Ayes, both | Sat 9 Jan |
| 2 | F-0 schemas and made-up clusters | 1 | Ayes, Ecie | Sat 9 |
| 3 | S3.1 feature spaces | 2, D3 decisions | Ayes, Andre | Sat 9 |
| 4 | S3.2 K-Means, Ward | 3 | Ayes, Andre | Sun 10 |
| 5 | S3.3 Gaussian mixture, DBSCAN | 3 | Andre, Ayes | Sun 10 |
| 6 | S3.4 indices and vote | 4, 5 | Ayes, Andre | Mon 11 |
| 7 | S4.1 profiles, names, calendar windows | 2, D4.1 to D4.3, D4.9 | Ecie, Ayes | Mon 11 |
| 8 | S2.7 MCMC intervals | 2, a new gate pass | Andre, Ayes | Tue 12 |
| 9 | S3.5 bootstrap stability | 6 | Andre, Ayes | Wed 13 |
| 10 | S4.2 lift table and dating | 7, D4.4 | Ecie, Ayes | Wed 13 |
| | **Gate G2** | 8 | Andre | Wed 13 |
| 11 | S3.6 benchmarks and report | 9 | Ayes, Andre | Thu 14 |
| 12 | S4.3 rules | 10, D4.5 to D4.8 | Ecie, Ayes | Thu 14 |
| 13 | S4.4 Shopee filters | 7 | Ecie, Andre | Fri 15 |
| | **Gate G3** | G2, 11, the Stage 3 seller runs | Andre | Sat 16 |
| 14 | S4.5 locked configuration, production run | **G3**, 12, 13, D4.10 | Ayes, Ecie | Sat 16 |
| 15 | S4.6 dashboard | 14, D4.11, D4.12 | Ecie, Ayes | Sun 17 |
| 16 | S4.7 integration and timing | 15 | Andre, Ecie | Mon 18 |
| | **Gate G4**, tag `full-lock-1` | 16, the seller production runs | Andre | Wed 20 |

- After each merge, the next branch merges `main` before its review ends. Every increment adds lines to `__main__.py` and to the `STEPS` table of the trace, so these two files conflict most. Keep both sides.
- 4 and 5 can swap, and so can 9 and 10, 11 and 12. Nothing passes 14 before G3.
- **Two starts are earlier than the kit allows,** and both are part of F7. S3.1 starts before Gate G2: it reads the deployment forecast of S2.6, which is on `main`, and S2.7 adds only the intervals. S4.1 to S4.4 start before Gate G3, on the made-up clusters of F-0.

## 5. Schedule

### Dates by ID

"Done" means merged into `main`: tests pass, the checklist is ticked, the increment note exists and the `trace` steps of that ID run. A pull request opens and is reviewed on its "Done" day. The draft of F-0 is on its branch before the lock of Wednesday 6 January, 12:00, so that Ecie can review it on Saturday 9 January. If it slips, its "Latest" date holds.

| ID | Features | Start | Done | Latest | Done when |
|---|---|---|---|---|---|
| F-0 | Schemas of Stage 3 and 4 and the other `core/` changes; the made-up clusters | Sat 26 Dec | **Sat 9 Jan** | Thu 14 Jan | Both schemas apply to a synthetic main file and their copies match; a made-up production run is written; the reset leaves Stage 1 and 2 rows unchanged; `--purpose` is accepted |
| S2.7 | Credible intervals of the frozen model | Sat 9 Jan | **Tue 12 Jan** | Sun 17 Jan | T2.27 passes; R-hat and ESS recorded for each fit |
| **G2** | Stage 2 complete | Wed 13 Jan | **Wed 13 Jan** | Mon 18 Jan | Andre signs; tag `s2-g2` |
| S3.1 | RFM space, RFM and CLV space, Yeo-Johnson, single-purchase cohort | Sun 27 Dec | **Sat 9 Jan** | Thu 14 Jan | T3.01 to T3.03 pass |
| S3.2 | K-Means with its count search; Ward with its memory cap | Mon 28 Dec | **Sun 10 Jan** | Fri 15 Jan | T3.04 to T3.06 pass |
| S3.3 | Gaussian mixture; DBSCAN; HDBSCAN fallback | Tue 29 Dec | **Sun 10 Jan** | Fri 15 Jan | T3.07 and T3.08 pass |
| S3.4 | Three indices; Table 3.9; the vote | Sun 10 Jan | **Mon 11 Jan** | Sat 16 Jan | T3.09 to T3.11 pass; one configuration is selected |
| S3.5 | Bootstrap Jaccard and its bands | Tue 12 Jan | **Wed 13 Jan** | Mon 18 Jan | T3.12 to T3.14 pass |
| S3.6 | Benchmarks; the Stage 3 report | Wed 13 Jan | **Thu 14 Jan** | Tue 19 Jan | T3.15 to T3.18 pass |
| Runs | Stage 3 on the public datasets and on both sellers | Thu 14 Jan | **Fri 15 Jan** | Wed 20 Jan | Calibration and deployment runs recorded for each dataset |
| **G3** | Stage 3 complete | Sat 16 Jan | **Sat 16 Jan** | Thu 21 Jan | Andre signs; tag `s3-g3` |
| S4.1 | Segment profiles, names, provisional flags; calendar windows | Sat 9 Jan | **Mon 11 Jan** | Sat 16 Jan | T4.01 to T4.05 pass |
| S4.2 | Seasonality-lift table; dating | Mon 11 Jan | **Wed 13 Jan** | Mon 18 Jan | T4.06 to T4.08 pass |
| S4.3 | Intent, budget ceiling, time window, channel | Wed 13 Jan | **Thu 14 Jan** | Tue 19 Jan | T4.09 to T4.12 pass |
| S4.4 | Shopee filter rules and their overlap | Thu 14 Jan | **Fri 15 Jan** | Wed 20 Jan | T4.13 and T4.14 pass |
| S4.5 | Locked configuration; production run on an upload | Fri 15 Jan | **Sat 16 Jan** | Thu 21 Jan | T4.15 to T4.17 pass; no model is refitted |
| S4.6 | Upload screen, header figures, four tabs | Fri 15 Jan | **Sun 17 Jan** | Fri 22 Jan | T4.18 passes; every tab opens on synthetic data |
| S4.7 | Every figure equals SQL; the timing test | Sun 17 Jan | **Mon 18 Jan** | Sat 23 Jan | T4.19 and T4.20 pass |
| Runs | Lock and production run for each seller | Mon 18 Jan | **Tue 19 Jan** | Sun 24 Jan | One locked configuration and one run for each seller |
| **G4** | Stage 4 complete | Wed 20 Jan | **Wed 20 Jan** | Mon 25 Jan | Andre signs; tags `s4-g4` and `full-lock-1` |

- **Latest** is five days after "Done". If the whole plan slips that far, G4 is on Monday 25 January, two days are left for defects, and 29 January still holds. 22 January does not.
- A start in December is a draft by Claude on synthetic data. The driver starts reading it on 9 January.
- **S4.6 by screen:** the upload screen and the header on Friday 15 January, "Store Health" and "Future Value and Risk" on Saturday 16, "Customer Groups" and "What to Do and When" on Sunday 17.

### Before the lock: decisions only, 30 minutes a day at most

| Day | What | Who |
|---|---|---|
| Wed 23 and Thu 24 Dec | F1 and F2; ✓ tell the adviser the dates; ✓ send the sellers the three questions | Ayes; all initial |
| Sat 26 Dec | F3 | Ayes |
| Sat 26 to Wed 30 Dec | F5 for D3, F6, F7 and F8, in one documents pull request. Claude drafts F-0 (26), S3.1 (27), S3.2 (28) and S3.3 (29) on branches, on synthetic data only | All; nobody reviews code yet |
| Thu 31 Dec to Fri 8 Jan | Nothing. The redefense has every hour | |

### After the redefense

| Day | Ayes | Andre | Ecie | On `main` at the end of the day |
|---|---|---|---|---|
| **Sat 9 Jan** | List the panel's comments and the verdict; F4; open F-0 and S3.1 | Review S3.1; repeat the CDNOW gate after F-0; start S2.7 | Review F-0; D4.1 to D4.4 and D4.9; start S4.1 | The SC record, F-0, S3.1 |
| **Sun 10** | Open S3.2; review S3.3; start S3.4 | Open S3.3; review S3.2 | S4.1 | S3.2, S3.3 |
| **Mon 11** | Open S3.4; review S4.1 | Review S3.4; S2.7 runs | Open S4.1; start S4.2 | S3.4, S4.1 |
| **Tue 12, first date** | Show Table 3.9 to the adviser; review S2.7 | Open S2.7; start S3.5 | The other D4 decisions initialled; S4.2 | S2.7. **Checkpoint 1** |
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
| The exports are deleted too early | The first text of SD-128 said 9 January | F2, now in SD-128 |
| MCMC does not converge | Not run yet | D2.2 already sets the fallback, with a sensitivity note |
| `environment.yml` pulls a new release that breaks a build | It happened on 21 December: ArviZ 1.4.0 removed a function that `pymc-marketing` 1.5.0 imports, and CI failed on `main` | Pull request 71 (Ecie) holds the four `arviz` packages below 1.4. It is on `main` since 23 December, and CI is green |

## 8. Sign-off

Initials mean the member accepts the dates of Section 1, the decisions F1 to F9 and the work packages.

| Member | Initials | Date | Objections |
|---|---|---|---|
| Ayes | | | |
| Ecie | | | |
| Andre | | | |
