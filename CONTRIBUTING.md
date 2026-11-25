# Contributing to the CLV Pipeline

These rules apply to every member and to every change, however it is made. They are short on purpose. When a rule and a stage SPEC disagree, stop and ask (WORKFLOW Section 5).

## 1. Hard rules

1. **Seller data never enters the repository or any shared service.** Raw exports, database files, keys, model files and reports live under `~/thesis-data` and `~/thesis-secrets`, outside the repository. The pre-commit hook refuses data files. Local datasets run only under `docs/process/REAL_DATA_PROTOCOL.md`.
1. **Development work uses synthetic and public data only.** A development session never opens `~/thesis-data/local/` or `~/thesis-secrets/`, never runs a command with `--dataset ato` or `--dataset joenel`, and never reads a report of a local dataset. Problems found on local data are reproduced on synthetic data.
1. **The manuscript is the source of truth.** Every rule in code carries a `Basis:` line naming the section, table, equation or decision it implements. No threshold, window, formula or published constant changes without a recorded group decision and a manuscript conflict entry.
1. **The reporting holdout stays sealed until a freeze exists.** Only `clvpipe.stage1.splits` writes the sealed file and only `clvpipe.stage2.holdout` reads it. Import contracts enforce this.
1. **Tests come first.** Each increment’s catalogue tests are written before its code and named after their IDs.
1. **Results are reproducible.** Seeds come from the run configuration; sorts are explicit; library versions are pinned; every run writes a `run` row.
1. **One dataset per file, never pooled.**

## 2. Setup

```text
git clone <repository URL> clv-thesis        # outside ~/thesis-data
cd clv-thesis
git config core.hooksPath .githooks
conda env create -f environment.yml          # or: conda-lock install -n clv-thesis conda-lock.yml
conda activate clv-thesis
pip install -e . --no-deps
pytest -q -m "not local_data"
```

Development laptops run Linux, macOS or Windows Subsystem for Linux 2.

Under WSL 2, key files must stay owner-only (`0o600`), and a Windows drive mounted without the `metadata` option cannot store that mode. Keep `~/thesis-data` and `~/thesis-secrets` on the Linux file system, or set `options = "metadata,umask=22,fmask=111"` under `[automount]` in `/etc/wsl.conf` and restart WSL (SD-29 and `docs/stages/stage1/CORE_INTERFACE.md` Section 6).

## 3. Commands

| Purpose | Command |
|---|---|
| Format check | `ruff format --check .` |
| Lint | `ruff check .` |
| Package boundaries | `lint-imports` |
| Fast tests | `pytest -q -m "not local_data"` |
| Tests that need public files | `pytest -q -m "public_data"` |
| Slow tests | `pytest -q -m "slow"` |
| Run a stage step | `python -m clvpipe <stage> <step> --dataset <id>` |

The full list of stage steps is in each stage HANDOVER file, Section “How to run”.

## 4. Code conventions

- Python 3.12, type hints on every public function, `from __future__ import annotations` at the top of each module.
- Docstrings in plain sentences. Every function that implements a rule ends its docstring with `Basis: <section, table, equation, decision>.`
- Package layout and import boundaries: Master Spec Section 4.2.
- Money: INTEGER minor units in Stage 1 tables; currency units as `float` only from `stage1.features` onward, in columns ending `_amt`.
- Time: naive local timestamps in the data; model time in weeks; the zone in `dataset.timezone`. Ledger times in `*_at` columns are UTC, written `YYYY-MM-DDTHH:MM:SSZ` (SD-32).
- Errors: raise named exceptions from `clvpipe.core.errors`; user-facing refusals use the exact messages of Tables 3.3 and 3.4.
- Logging: loggers come from `logging.getLogger(__name__)`. `clvpipe.core.logs.setup` installs every handler with its redacting filter, so stage code never adds a handler (SD-33). Counts, dates and dataset IDs only. Never a customer key, username, phone, email or address.
- Pipeline code makes no network calls. Downloads happen by hand in S1.0 and are recorded with their SHA-256.
- Database access only through `clvpipe.core.db` and `clvpipe.core.sealed`.

## 5. Test conventions

- File and function names carry the catalogue ID: `tests/stage1/test_t1_19_cutoff_day.py::test_t1_19_occasion_at_2330_lands_in_calibration`.
- Markers: `public_data`, `slow`, `local_data`. CI never runs `local_data`.
- Synthetic data comes from `tests/synthetic/`, built from a seed at test time, never committed as a data file.
- A test that needs a public file skips with a clear message when the file is absent.

## 6. Writing rules for code comments, docstrings and documents

- Describe what the code does and why, with the manuscript reference. Describe the method, not the history of how a file was written.
- No banners, attribution lines or credits in code, comments, docstrings, documents, commit messages or pull request descriptions. Authorship is the git history and the review record.
- Commit messages and pull request descriptions carry no co-author trailers and no “generated with” lines.
- In documents: plain present tense; no em dashes; no “Furthermore”, “Moreover” or “Notably”; varied sentence length; “the researchers” or “this study”, never “the researcher”.
- Manuscript prose stays in the group’s own words. Code documents may quote section numbers and table titles, not manuscript paragraphs.

## 7. Dependencies

Versions are pinned in `environment.yml` and `conda-lock.yml` and recorded in every run row. Adding, removing or re-pinning a package needs a group decision (N5) and a note in the increment note.

## 8. Pull requests

See `docs/process/WORKFLOW.md`: branch names, commit messages, the pull request template, review questions and the definition of done.
