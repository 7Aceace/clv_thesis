# 2026-12-23 CI-1: arviz below 1.4 in environment.yml

Stage: all (CI environment)   Driver: Ecie   Reviewers: Andre, Ayes   Branch: `fix/ci-arviz-pin`   Tag: `backend-lock-4` (N5 Q2 (a)), on the merge commit

Status: **decided, not merged.** Pull request 71, built from `main` at `98d19cb` (pull request 40). The N5 of 23 December 2026 is decided: Ayes, Andre and Ecie answered (a) to both questions in the group chat on 23 December 2026, and Ecie entered Ayes's and Andre's initials at their request. The pull request merges once reviewed, and its merge commit gets `backend-lock-4`.

## What changed, in plain words

On 23 December 2026 CI failed on `main` (`98d19cb`) and on pull requests 62, 69 and 70. In each run, `pytest` stopped before any test ran: every test module that imports `clvpipe.stage2.fit` raised `ImportError: cannot import name 'compute_ecdf' from 'arviz_stats.ecdf_utils'`. The import chain is `stage2/fit.py`, then `pymc_marketing.clv`, then `pymc_marketing/clv/plotting.py`, which imports `compute_ecdf`.

`arviz-stats` 1.4.0 removes that name. `environment.yml` pinned `pymc-marketing` (1.5.0) but not the arviz packages. The CI environment cache went unused for seven days and expired, so CI built a fresh environment from `environment.yml` and took 1.4.0 of `arviz`, `arviz-base`, `arviz-plots` and `arviz-stats`. Pull requests 36 and 59 passed on the same day only because they restored an older cache. Pull requests 69 and 70 restored a cache that already held 1.4.0.

This change holds the four packages below 1.4 in `environment.yml`. The versions that result are the ones `conda-lock.yml` already locks, so a laptop that installed from the lock file (`README.md`) sees no change. A new `environment.yml` also gives CI a new cache key, so the next run builds a fresh environment with the 1.3 line.

## Files

| File | Created or changed | Job |
|---|---|---|
| `environment.yml` | Changed | Holds `arviz`, `arviz-base`, `arviz-plots` and `arviz-stats` below 1.4, with the reason in a comment |
| `docs/stages/stage2/DECISIONS.md` | Changed | Section "CI-1 arviz below 1.4": the decision, the N5 and its initials table |
| `docs/stages/stage2/HANDOVER.md` | Changed | Dependency record: the pins and when they may be removed |
| `docs/notes/2026-12-23-ci-arviz-pin.md` | Created | This note |

## Decisions and constraints

- `CONTRIBUTING.md` Section 7: re-pinning a package needs an N5 and a note in the increment note. This is that note.
- SC-1: after the hard stop of 16 December 2026, only the one exception lets a fix merge, with the initials of all three members on an N5 naming it, on its own branch and review. The pull request changes no file under `src/`, `config/` or `tests/`.
- The proposed fourth amendment (pull request 69) keeps `environment.yml` closed and opens it only by the same exception, so the N5 holds under it too.
- `conda-lock.yml` is not regenerated. A re-solve could move other packages after the recorded runs. Its `content_hash` still records the old `environment.yml`; the packages it lists already meet the new pins.
- No recorded run is repeated: no gate-hashed file changes, and a run with `arviz-stats` 1.4.0 could not have imported `stage2.fit`.
- The pins come off only together with a `pymc-marketing` release that works with `arviz-stats` 1.4, by a group decision.

## Validation

- CI on this pull request builds a fresh environment from the changed `environment.yml` and runs `ruff format --check .`, `ruff check .`, `lint-imports` and `pytest -q -m "not local_data and not public_data"`.
- After the merge, each open pull request merges `main` so that its next CI run uses the new environment.
