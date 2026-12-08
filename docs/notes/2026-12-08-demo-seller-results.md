# 2026-12-08 DEMO-UI Seller results from a hashed extract

Stage: demo   Driver: Ayes   Reviewer: Ecie   Branch: `feature/demo-ui-local`   PR: into `feature/demo-ui`   Tag: none

Status: UI-10 and SD-117 initialled by all three on 8 December 2026 (Andre's and Ecie's rows filled in by Ayes at their request).

## What changed, in plain words

The group decided that the panel sees the actual figures of the seller datasets, customer by customer, with customers hashed (SD-117). The custodian writes a hashed extract with a new command, and the viewer shows it on a new "Seller results" page. The custodian guard does not change: the command passes it, and the viewer never opens the raw export, the main file of a seller or the key.

## Files

| File | Change | What it holds |
|---|---|---|
| `src/clvpipe/demo/local.py` | New | `write_extract` (guard, then the newest succeeded Stage 1 run, read-only, to `extracts/<id>.json`) and `read_extract` (the fixed shape, or a refusal) |
| `src/clvpipe/demo/__main__.py` | Changed | `extract --dataset <id> --to <folder>`; exit codes of the refusal, class name only for any other error (SD-14) |
| `src/clvpipe/demo/app.py` | Changed | The "Seller results" page with its own banner; a button on steps 1 and 2 opens it, so it works without a synthetic run |
| `tests/demo/test_ui_10_seller_extract.py` | New | UI-10 and SD-117 |
| Demo `DECISIONS.md`, `FREEZE_EXCEPTION.md`, `HANDOVER.md` | Changed | UI-10 with its sign-off; the amendment of FX-1 conditions 5 and 8; the code map and the custodian's steps |

No change to `clvpipe.core`, a stage package, the schema or the configs (FX-1, condition 1).

## What the extract holds

The Stage 1 report of the newest succeeded run (counts, dates and hash prefixes, T1.26) and, for each customer of the `selection` and `reporting` calibration splits: the first 12 characters of the keyed hash, `split_id`, `x`, `t_x` and `t_cal` in weeks, and `m_x_amt` in the dataset's currency. Nothing from the sealed file, so Rule S holds before the freeze. The command refuses to write when a full key would appear in the file, and when two customers of a split share a prefix.

## Tests

- `pytest -q tests/demo`: 48 passed, 20 of them new. Removing the guard call fails the guard test; writing full keys fails every test of the module.
- `pytest -q -m "not local_data"`, `ruff format --check .`, `ruff check .` and `lint-imports` pass.
- Not run on `ato`: a development session never does (CONTRIBUTING Section 1, rule 2). The custodian's first extract is the check.

## Decisions used

- SD-117 (Stage 1 `DECISIONS.md`, Section 18, pull request 37): customer-level results of a seller dataset may be shown, hashed.
- UI-10 and the FX-1 amendment (this change). UI-3 and UI-4 stay as they are for everything the viewer opens.
- SD-14, SD-41 (the guard), SD-89 (12-character prefixes), T1.26.

## Next

- Stage 2 figures per customer (fitted model, P(alive), expected purchases, CLV) join the extract once S2.3a writes `forecast` rows and the C2 run of `ato` exists.
- The deck and the kit (pull request 40) name the Seller results page in part 7.
