# 2026-12-24 RD-2: the steps from the export to R5, and the seller table

Stage: redefense (shows Stage 1)   Driver: Ayes   Reviewer: Ecie   Branch: `feature/rd-2-cleaning-steps`   Tag: none

Status: **built, ready for review.** Built on `main` at `0c93478`. Brief: `docs/redefense/CLAUDE_BRIEF.md`, RD-2.

## What changed, in plain words

RD-1 shows cleaning rule R1. This change adds the other Stage 1 steps up to R5, each as one command: `python -m clvpipe trace <step> --dataset <id>`. Each prints its counts and tables and writes them to `<step>.xlsx` and `<step>.json`.

| Step | Shows |
|---|---|
| `export` | Synthetic data only (PC-3): what the builder's `manifest.json` says it planted beside what Stage 1 reads |
| `read` | The rows of each file and sheet, as the file holds them |
| `canonical` | Each cell of the export beside the field made from it, with money in minor units |
| `hash` | Each username, the text the loader reads, its normal form and the first 12 characters of its customer key |
| `r2` | The rows removed, counted by the export's own status label |
| `r3` | Each repeated line and the place of the copy that is kept, within one file or across files |
| `r4` | The lines at 0 or less, then the lines of orders at 0 or less, and the orders |
| `r5` | The rows removed, counted by month |

The rows after one step are the rows before the next, from `read` to `r5`. Two short content codes prove it on every run. `hash` stands beside the chain, because the loader hashes while it makes the canonical rows.

No rule is written a second time. The steps call `clean`, `occasions`, `months`, `formats` and `pseudonymize`, and read the username and the status label with the loader's own field reader. A count that differs from the run's `cleaning_ledger` stops the command with exit code 4.

## Files

| File | Created or changed | Job |
|---|---|---|
| `src/clvpipe/trace/cleaning.py` | Changed | The eight steps |
| `src/clvpipe/trace/raw.py` | Created | Reads the export again and joins each raw row to its canonical row |
| `src/clvpipe/trace/planted.py` | Created | Compares the builder's manifest with the rows read |
| `src/clvpipe/trace/policy.py` | Changed | `make_local_table`, the one table a seller dataset may give |
| `src/clvpipe/trace/source.py` | Changed | Keeps the configuration folder, for the steps that read the export again |
| `src/clvpipe/trace/writers.py` | Changed | Lines up long count names; only `before` and `after` start at the first removed row |
| `src/clvpipe/trace/commands.py` | Changed | Eight lines in `STEPS` |
| `tests/trace/test_rd2_cleaning.py`, `tests/trace/test_rd2_policy.py` | Created | The tests |

## Decisions and constraints

- SD-126: usernames of synthetic data are shown, a public customer number only up to the reporting cutoff until the freeze, and a seller's never. The three steps that show a name are `read`, `canonical` and `hash`.
- SD-127: `ato` and `joenel` give counts only in all these steps. `make_local_table` takes its columns from one fixed list, refuses any other, refuses `actual` before the freeze, and sorts by the key. No step calls it yet; RD-5 does.
- `export` refuses any dataset that is not synthetic with exit code 3, and `r5` refuses `orii_bench`, which has no R5.
- The brief asks for `canonical._text` and then the map's `empty` list. The step calls the loader's field reader, which does both, so the two cannot drift apart.
- No file under `core`, `stage1` to `stage4` or `config` changes, so the gate pass and the recorded runs stand.

## For the reviewer

- `raw.py` and `_first_copies` use names of `canonical` and `clean` that start with an underscore (`_FieldReader`, `_EMPTY`, `_is_blank`, `_source_order`). The other choice is a second version of those rules.
- `export`, `read`, `canonical`, `hash` and `r2` read the export a second time, because the loader does not keep the raw rows. That adds time on Online Retail II.
