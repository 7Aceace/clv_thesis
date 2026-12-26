# 2026-12-26 RD-4: one tuple of the Stage 1 trace steps

Stage: redefense (shows Stage 1)   Driver: Andre   Reviewer: Ecie   Branch: `feature/rd-4-stage1-steps`   Tag: none

Status: **built, ready for review.** Built on `main` at `f1be210`. It merges before the rest of RD-4, so that RD-6a part 2 and RD-4 do not wait for each other.

## What changed, in plain words

`clvpipe.trace.commands` gains `STAGE1_STEPS`, a tuple with the names of the Stage 1 trace steps in the order of `STEPS`. Today it holds `export`, `read`, `canonical`, `hash` and `r1` to `r5`.

RD-6a part 2 writes the trace of every Stage 1 step after a live run and lists those files. RD-4 adds the Stage 2 steps `gate`, `fit`, `validate` and `freeze` to `STEPS`. Without a list of its own, the viewer would run them after every live run too.

No command changes, and no trace file changes.

## Files

| File | Change |
|---|---|
| `src/clvpipe/trace/commands.py` | `STAGE1_STEPS` |
| `tests/trace/test_rd4_stage1_steps.py` | New, 2 tests, written first; both failed before the code |
| `docs/notes/2026-12-26-rd-4-stage1-steps.md` | This note |

No file under `src/clvpipe/core`, `src/clvpipe/stage1` to `stage4`, `config`, `src/clvpipe/__init__.py`, `environment.yml` or `conda-lock.yml` changes. No package is added, removed or re-pinned.

## For the next changes

- A step that RD-3 adds to `STEPS` joins the tuple by itself.
- RD-4 keeps its four steps out of the tuple and adds a test for it.
