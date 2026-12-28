# 2026-12-14 DEMO-UI Pakistan offered on the upload page, with its before-and-after card

Stage: demo   Driver: Ecie   Reviewer: Ayes or Andre   Branch: `feature/demo-ui`   PR: 36   Tag: none (frontend lock `defense-50`, Tue 15 December 2026, 22:00)

## What changed, in plain words

The "Upload a dataset" page showed "Pakistan is not offered yet: Stage 1 refuses the published file until SD-86 is implemented". That was true on 10 December 2026. SD-86 (15 rows of the published file with an empty status cell) closed on 12 December 2026 and is implemented in pull request 55, which is on `main` and in `backend-lock`. Pull request 36 took `main` on 14 December 2026 (`bf0be26`). UI-15 said Pakistan joins the list once Stage 1 runs the published file, so the hold-back is removed: `public.WAITING` is empty and the page offers `online_retail_ii` and `pakistan`.

The "Before and after Stage 1" card (UI-16) now works for Pakistan too. It read workbooks only, and the Pakistan file is a CSV. The file is not converted: converting would change its bytes, and the upload checks them against the SHA-256 the config pins. Instead the card reads the CSV as published:

- `public._csv_window` streams the file twice, never whole: once to find the records that hold a value, once to keep the shown columns of five consecutive ones. The published file ends in 464,052 records of commas only, which Stage 1 skips as blank rows; a window is never taken from them.
- The card shows `increment_id`, `Customer ID`, `created_at`, `status`, `sku`, `qty_ordered` and `price`. `status` explains why a line is "removed" (cancelled, refunded). `Customer ID` is a running number the published file holds, as UI-16 shows the UCI Customer ID.
- Dates are written month/day/year. `SampleColumns.day_format` (`%m/%d/%Y`, as the Pakistan column map reads them) lets `source._day` read them, so a pick after the reporting cutoff is picked again and a sealed row is labelled as such.
- Stage 1 trims identifiers (SD-12), and the file writes some `sku` cells with a trailing space (`MYWALET_MW-055-Black `), so a kept line did not show. `source.sample_of_run` now matches order IDs and stock codes trimmed; the before table still shows each cell as the file writes it.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/public.py` | `WAITING` is empty, with a comment saying when an entry goes back; `PUBLIC_SAMPLES["pakistan"]`; `streamed_window` sends a CSV to the new `_csv_window` |
| `src/clvpipe/demo/source.py` | `SampleColumns.day_format`; `_day` reads a text date with it; `pick_window` passes it; `sample_of_run` matches identifiers trimmed (SD-12) |
| `src/clvpipe/demo/app.py` | The reading message says "published file", not "published workbook" |
| `tests/demo/test_ui_15_public_upload.py` | `WAITING` is empty and `offered()` is `("online_retail_ii", "pakistan")`; the two page tests of the upload list expect `pakistan` and no "not offered yet" caption |
| `tests/demo/test_ui_16_public_sample.py` | A made-up Pakistan CSV (header with five empty cells, quoted commas, month/day/year dates, a comma-only tail): the window is five consecutive records, never from the tail, and reaches the last record; a CSV of blank records is refused; `_day` with and without a format; a Pakistan window after the cutoff is picked again; every public dataset has sample columns. The test that a CSV is refused becomes one that a `.txt` file is |
| `docs/stages/demo/HANDOVER.md` | Code-map row of `public.py`; "How to run": the Pakistan upload, its card and its times, and that any member may download either public file from its source |
| `docs/stages/demo/DECISIONS.md` | A dated paragraph under Section 6 (UI-15): Pakistan offered, the card extended, and the run that checked both |

## Decisions

None new. UI-15, as initialled, already names `pakistan` and says when it is offered; FX-1 condition 5 as amended names it too. UI-16 covers "a public upload", so the card for Pakistan carries it out for the second public dataset.

## Checks (14 December 2026, WSL)

- `PYTHONPATH=src pytest -q tests/demo`: 163 passed, 1 skipped (the slow Online Retail II test, whose file was not in the scratch data folder). `ruff format --check` and `ruff check` on `src/clvpipe/demo` and `tests/demo` pass. `lint-imports` runs in CI on the pushed commit.
- A throwaway clone of the branch with these changes, and a scratch data folder holding the published Pakistan CSV (SHA-256 `aa1344e8dde4…`, as pinned): `stage1 run --dataset pakistan` succeeded in 1 min 26 s. `public.sample_rows("pakistan", pick)` for three picks took about 4 seconds each, with the reporting cutoff 2017-07-31; complete orders were "in the main file" with their lines shown, cancelled and refunded ones "removed by R1 to R5". After the trimming fix, the kept order with the trailing-space `sku` shows its line. The clone and the folder were deleted.
- `_csv_window` on the published file over `/mnt/c`: 5 to 11 seconds a pick.

## Questions for review

1. Showing Pakistan's `Customer ID` on the before side, as UI-16 does for the UCI file: agreed? It is a running number in a published file, not a name; the after side shows the keyed hash prefix only.
