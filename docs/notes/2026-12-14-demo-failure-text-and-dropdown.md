# 2026-12-14 DEMO-UI Failure text under the step, a plain red "Failed", and a blue dropdown border

Stage: demo   Driver: Ecie   Reviewer: Andre   Branch: `feature/demo-ui`   PR: 36   Tag: none (frontend lock `defense-50`, Tue 15 December 2026, 22:00)

## What changed, in plain words

Three look changes, asked by Ecie on 14 December 2026 after trying the viewer.

1. A refused build or upload showed a large red card under the steps: an icon, a title, the refusal and a fixed hint. It now shows plain text under the step that failed: the title ("Error: The build did not run" or "Error: The upload did not run") in red, #b91c1c, and under it the refusal as the pipeline words it, in near-black, `INK` (#0f172a), the colour of the step names (the "Error:" prefix and the darker refusal asked by Ecie on a third look). Both lines are one HTML block at 16 px, so they are the same size with no gap between them, and the block takes the place of the step's blank line, so it sits right under the step name (a first version, with two Streamlit elements, left a wide gap and drew the refusal larger than the title). Streamlit pulls each markdown block up by 1rem at its foot, to offset a paragraph's margin; this block has no paragraph, so it keeps a 1rem bottom margin, or the refusal runs into the line under the step (seen on Ecie's second look). When cleaning fails, the text sits under the five rule rows. The refusal is HTML-escaped, so it shows as plain text, and still has no error code. The fixed hint lines of the card are dropped; "Back to step 1" and the buttons stay.
2. A focused or open dropdown was drawn in Streamlit's red, the theme's primary colour. `python -m clvpipe.demo` now starts Streamlit with `--theme.primaryColor=#1d4ed8`, the blue of the step bar (`BLUE`, the colour of the current step and the bars between steps), so every focused field takes that blue. A first attempt with CSS on the dropdown did not reach the element Streamlit colours, and was removed.
3. "Failed" was a red pill. It is now plain bold text like "Done", in red, #b91c1c, for a step and for a rule (`STEP_BADGES`, `RULE_MARKS`; the `.cid-badge-fail` CSS is removed). This changes UI-17 (2) and (4), where "Failed" kept its pill; "Running" keeps its pill.

None changes what the viewer shows or reads, so none is a new decision; the change to UI-17 is recorded in the dated paragraph.

## Files

| File | Change |
|---|---|
| `src/clvpipe/demo/app.py` | `_step_rows` takes `error` and draws it under the failed step through `_step_error`; `_step_run` passes the title and the refusal in place of `_error_card`, which is removed with its icon, hint texts and CSS; CSS for the title and the refusal |
| `src/clvpipe/demo/__main__.py` | `FLAGS` sets the theme's primary colour to `#1d4ed8` |
| `tests/demo/test_ui_17_run_page.py` | The theme colour equals `app.BLUE`; "Failed" is `cid-state cid-state-fail` for a step and a rule (the test is renamed) |
| `tests/demo/test_ui_5_viewer.py`, `test_ui_11_seller_upload.py`, `test_ui_15_public_upload.py` | The refused-run tests are renamed; they check the red title in the failed step's column, after its dot, and that no card hint is shown; the refusal is still checked word for word, in UI-5 inside the one block, and the plain red "Failed" |
| `docs/stages/demo/DECISIONS.md` | A dated paragraph after Section 8 |
| `docs/stages/demo/HANDOVER.md` | Code-map row of `app.py` |

## Checks

On 14 December 2026, in WSL, in a throwaway clone at `574efa2` with these files: `ruff format --check`, `ruff check`, `lint-imports` (4 kept, 0 broken), `pytest -q -m "not local_data and not public_data" tests/demo`: 167 passed, after the third change too.

## Questions for review

1. Is "the blue of the step bar" the colour meant, or the darker blue of the buttons (#031e4a)?
