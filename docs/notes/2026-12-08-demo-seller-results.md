# 2026-12-08 DEMO-UI Seller results from a hashed extract, and a raw seller upload

Stage: demo   Driver: Ayes   Reviewer: Ecie   Branch: `feature/demo-ui-local`   PR: into `feature/demo-ui`   Tag: none

Status: reference for Ecie, who builds DEMO-UI (pull request 41, not for merge). UI-10, UI-11, SD-117 and SD-118 initialled by all three on 8 December 2026 (Andre's and Ecie's rows filled in by Ayes at their request).

## What changed, in plain words

The group decided that the panel sees the actual figures of the seller datasets, customer by customer, with customers hashed (SD-117). The custodian writes a hashed extract with a new command, and the viewer shows it on a new "Seller results" page. The custodian guard does not change: the command passes it, and the viewer never opens the raw export, the main file of a seller or the key.

## The raw upload (SD-118, UI-11)

The group decided that the defense shows the pipeline ingesting a raw seller export and hashing it inside the pipeline. The "Seller upload" page takes the Seller Centre export of `ato` or `joenel`. The custodian started the viewer from the plain terminal with `CLV_CUSTODIAN=1`; the guard, unchanged, asks for the dataset ID there before anything is written. The files go owner-only into `local/<id>/raw/` of the demo folder, and Stage 1 hashes every buyer with the demo folder's own key. The page shows the report and hash prefixes, never a raw row. The demo folder carries a `.clvpipe-demo` marker, and an unmarked folder that holds `local/` is refused, so an upload never writes next to the recorded runs.

## Files

| File | Change | What it holds |
|---|---|---|
| `src/clvpipe/demo/local.py` | New | `write_extract` (guard, then the newest succeeded Stage 1 run, read-only, to `extracts/<id>.json`) and `read_extract` (the fixed shape, or a refusal); `ingest_upload` and `seller_view` for the raw upload |
| `src/clvpipe/demo/source.py` | Changed | `demo_folders` marks the demo folder and refuses an unmarked one that holds `local/` (UI-4 as amended by UI-11) |
| `tests/demo/test_ui_11_seller_upload.py` | New | UI-11 and SD-118 |
| `tests/demo/test_ui_3_refused_datasets.py`, `test_ui_4_demo_folders.py` | Changed | No uploader on the synthetic steps; the marker rule |
| `src/clvpipe/demo/__main__.py` | Changed | `extract --dataset <id> --to <folder>`; exit codes of the refusal, class name only for any other error (SD-14) |
| `src/clvpipe/demo/app.py` | Changed | The "Seller results" page with its own banner, opened from steps 1 and 2; the "Seller upload" page with the one uploader, opened from step 1 |
| `tests/demo/test_ui_10_seller_extract.py` | New | UI-10 and SD-117 |
| Demo `DECISIONS.md`, `FREEZE_EXCEPTION.md`, `HANDOVER.md` | Changed | UI-10 with its sign-off; the amendment of FX-1 conditions 5 and 8; the code map and the custodian's steps |

No change to `clvpipe.core`, a stage package, the schema or the configs (FX-1, condition 1).

## What the extract holds

The Stage 1 report of the newest succeeded run (counts, dates and hash prefixes, T1.26) and, for each customer of the `selection` and `reporting` calibration splits: the first 12 characters of the keyed hash, `split_id`, `x`, `t_x` and `t_cal` in weeks, and `m_x_amt` in the dataset's currency. Nothing from the sealed file, so Rule S holds before the freeze. The command refuses to write when a full key would appear in the file, and when two customers of a split share a prefix.

## Tests

- `pytest -q tests/demo`: 67 passed. Removing the guard call from `write_extract` or `ingest_upload` fails a test; writing full keys fails every UI-10 test.
- `pytest -q -m "not local_data"`, `ruff format --check .`, `ruff check .` and `lint-imports` pass.
- Not run on `ato`, and the live guard prompt is not tested: a development session never passes the guard (CONTRIBUTING Section 1, rule 2). The tests play a passed guard as the Stage 1 tests do. The custodian's first upload and first extract are the check.

## Decisions used

- SD-117 and SD-118 (Stage 1 `DECISIONS.md`, Sections 18.4 to 18.7, pull request 37): customer-level results of a seller dataset may be shown, hashed; a raw export may be uploaded and hashed live.
- UI-10, UI-11 and the two FX-1 amendments (this change). UI-3 keeps the synthetic build box without an upload; UI-4's `local/` refusal becomes the marker rule.
- SD-14, SD-41 (the guard), SD-89 (12-character prefixes), T1.26.

## Next

- Stage 2 figures per customer (fitted model, P(alive), expected purchases, CLV) join the extract once S2.3a writes `forecast` rows and the C2 run of `ato` exists.
- The deck and the kit (pull request 40) name the Seller results page in part 7.
