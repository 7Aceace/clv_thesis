"""The demo viewer page. Start it with `python -m clvpipe.demo`, never with a bare `streamlit run`.

Every page has a dark top bar that names the app and labels it "Demo viewer", the page banner, and,
on the synthetic and upload pages, a step bar (Ingest file, Run pipeline, Results report); system
fonts only. Step 1, "Ingestion", holds only the build card, a plain card since it takes no file, and
shows nothing as done; its one button is "Build synthetic dataset" (UI-3), with no results
button. A frozen folder refuses a build before its export is replaced (UI-23 (11)), so there a
text link, "Open the newest run", opens the run page of the newest succeeded run. The address
names the open page, so a refresh keeps it (`_restored_step` and `_page_query` give the
exceptions), and a new page opens at its top.
"Build synthetic dataset" opens step 2, "Pipeline run", which builds the export and runs
Stage 1 there: each of six steps is marked running, done or failed when the pipeline logs that it
ended (`progress`), each shown running for at least 5 seconds while the pipeline waits (UI-14),
with no simulation, in rows that keep their size when the numbers appear after the run, read
from its report. A "Hash usernames" sub-step under the reading step ticks with it, and each rule
row shows "removed X of Y" from its own log line once it ends, then from the report's ledger
after a succeeded run, with a second line under R4 for the whole orders it removes (UI-21).
Under the steps of a succeeded synthetic run, a "Before and after Stage 1" card shows five
consecutive rows of the made-up export from a random place, and the same orders in the main file
with each customer key cut to 12 characters; "Show 5 other rows" picks another place (UI-13).
Then "Open results report". The results page, "Results report", has a sidebar (a stepper
of Ingestion, Pipeline run and Results report, then a "Stage 1" group with links to its cards
and a "Stage 2" group, and the newest run ID in an info mark) and shows that run's report fields
in cards (key figures, cleaning ledger with a fixed legend of the rules, complete months and
splits, run), each value in a tile with its field name, and a "Later stages" card
with the CDNOW gate table when a gate pass exists and fixed placeholders for every model result
that does not exist. A refused build or upload marks step 1 failed and shows, under the failed
step, the title in red and the refusal as the pipeline words it, and no error code. A
banner strip right under the top bar says this is a demo viewer, not S4.6, not Figure 3.8 and not
the real upload. A third page, "Seller results", opened from step 1 or the results page only when
the data folder holds an extract, shows the extract the custodian wrote with `python -m clvpipe.demo
extract`: the real report of a seller dataset and one row per customer, each customer named by a
12-character hash prefix only (SD-117, UI-10). The page reads that file only. The page refuses to
render unless the server listens on 127.0.0.1 with usage statistics off. Refusals show their
message; any other error shows its class name only. All HTML on the page is fixed text; no report
value is placed inside HTML.

A fourth page, "Upload a dataset", is step 1 of an upload: the same layout with the upload card
instead of the build card. It offers the public datasets `online_retail_ii` and `pakistan` on every
start (UI-15) and, on a custodian start only, the seller datasets `ato` and `joenel` (UI-11). Its
"Start" hands the dataset and the file bytes to the same Pipeline run page, which runs, for a
seller dataset, the custodian guard, the name and coverage checks and Stage 1 in the demo folder
(SD-118, UI-11, UI-12), and, for a public dataset, the check of the file against the hash its
config pins and Stage 1 (UI-15), with the same live steps; "Open results report" then shows the
report cards and the customers by hash prefix, read from the demo folder's main file through a
read-only connection, under the seller or public banner and without the gate. After a public
upload the Pipeline run page also shows the "Before and after Stage 1" card for the uploaded file,
read up to the chosen rows only (UI-16); after a seller upload no raw row is shown. A
viewer started with `CLV_CUSTODIAN=1` opens on this page; every start shows a small text link to it
at the top right of step 1. Buttons carry no arrows. The main ones are filled in #031e4a and sit at
the bottom right of their card or page (in the middle of the upload card, where Start with no file
chosen says so under it and stays on the page). "Back to step 1" is a text link right above the
page title, greyed on Pipeline run while the run goes on; the switches between the ingestions and to
Seller results are text links at the top right of the title. The sidebar items are text links; the
section last jumped to is marked, by CSS only. The uploader stays on this page only (UI-3, UI-11).
No page opens a sealed file (UI-7).

A fifth page, "Stage 2 results" (UI-18), opens from "Proceed to Stage 2" on the Stage 1
header of the Results report, then from "Stage 2" in its sidebar, only when the data folder holds
the Stage 2 copy of the session's dataset (`synthetic` after a build, the uploaded dataset after
an upload); a new run locks it again. It shows the recorded report of the newest succeeded Stage 2
reporting run of that dataset, which the custodian copied with `python -m clvpipe.demo
stage2-extract` (`stage2view`). The viewer never runs Stage 2. Each value it shows is a report
field, in a tile or a static table with its field path (`STAGE2_CARDS` and the table columns);
nothing is computed here. In synthetic mode its sidebar also reads the main file and Stage 1
report of `synthetic` to mark the steps done (`source.newest_report`), as on the Results report,
and when the newest Stage 1 run failed, that refusal shows on this page.

After a succeeded synthetic run, once its log lines are no longer listened to, the Pipeline run
page writes the trace file of each Stage 1 step of that run (`tracepage.write_run_traces`), and
each row opens the trace files of the run that belong to it, drawn by the renderer of the Data
trace page; a trace that fails leaves the run succeeded and shows its reason and command. The
before-and-after card names the rules that removed an order when the run's R1 to R5 trace files
allow it (UI-21 (3) to (6)). A sixth page, "Data trace", lists the trace files of the newest
succeeded run of the session's dataset and draws the one opened, with no button that writes a
trace (UI-19); it opens from "Open data trace" on the Pipeline run page and from the sidebar.

Basis: FX-1 option b, conditions 5 and 8 as amended; UI-1 to UI-19; UI-21; SD-117 to SD-119;
SD-126; Figure 3.8 (layout only); 3.3.3.
"""

from __future__ import annotations

import functools
import html
import os
import random
from collections.abc import Callable

import pandas as pd
import streamlit as st
from streamlit.delta_generator import DeltaGenerator

from clvpipe.core.errors import ClvError
from clvpipe.demo import figures, local, public, source, stage2view, tablecontrol, tracepage
from clvpipe.demo.progress import R4_RULE, Progress, listening, report_counts
from clvpipe.demo.progress import RULES as RULE_NAMES
from clvpipe.demo.progress import STEPS as PROGRESS_STEPS

APP_NAME = "Customer Intelligence Dashboard"
APP_PILL = "Demo viewer"
APP_RIGHT = "Stage 1 pipeline · demo runs only"
# The top bar's right text on the Stage 2 page, which shows a recorded report, not a demo run.
STAGE2_RIGHT = "Stage 2 results · recorded report only"
# The three steps of the step bar; a run is one call, so step 2 is shown as done, never live.
STEPS = ("Ingest file", "Run pipeline", "Results report")
STEP_BUILD = "Step 1 of 3 · Ingest file"
STEP_RUN = "Step 2 of 3 · Run pipeline"
STEP_RESULTS = "Step 3 of 3 · Results report"
BANNER_LEAD = "**Demo only.** "
BANNER = (
    "Demo viewer for the 50 percent defense: not the Stage 4 dashboard (S4.6), not Figure 3.8"
    " and not the real upload. Synthetic data only; a run started here is a demo run, not a"
    " result of this study (UI-8)."
)
NOT_BUILT = "Not built yet. No results."
NO_GATE = "No valid gate pass in this data folder: no CDNOW main file. No results."
NO_RUN = "No Stage 1 run of synthetic in this data folder yet. Press the build button."
OPEN_LABEL = "Start"
OPEN_REPORT = "Open results report"
BUILD_TITLE = "Ingestion"
RUN_PAGE_TITLE = "Pipeline run"
RUN_CARD_TITLE = "Stage 1 steps"
RUN_LIVE_TEXT = "Each step is marked done when the pipeline logs that it ended."
# What each rule removes, in a few words, beside its sub-step under the cleaning step; fixed
# text, the same for every dataset (`stage1/clean.py`).
RULE_WORDS = {
    "R1_unattributed": "rows without an order or a customer",
    "R2_status": "rows whose status is not completed",
    "R3_duplicate": "exact duplicate lines",
    "R4_non_positive": "rows with a quantity or value at or below 0",
    "R5_outside_months": "rows outside the complete months",
}
# The sub-step under the reading step, the same for every dataset: every column map calls the
# buyer field `username`, whatever the source column (UI-21 (1)).
HASH_LABEL = "Hash usernames"
HASH_WORDS = "each username becomes a keyed hash"
# A rule's count once it has ended: from its log line, then from the report's
# `cleaning_ledger` after a succeeded run (UI-21 (2)).
REMOVED_TEXT = "removed {removed} of {rows_in}"
# R4's second line: from the line that logs its whole orders while a run goes on or after it
# failed, and from `extras.r4_orders_removed` after a succeeded run (UI-21 (2)).
R4_MORE_TEXT = "and {lines} more lines: {orders} whole orders at or below 0 after SD-4"
R4_REPORT_TEXT = "includes the lines of {orders} whole orders at or below 0 after SD-4"
RUN_DONE_TEXT = "The steps of the newest succeeded Stage 1 run of {dataset}, read from its report."
# (block of figures.BLOCKS, card title, one line on what the card holds)
SECTIONS = (
    (
        "Counts",
        "Key figures",
        "What Stage 1 builds from the rows that are kept: aggregates only, no customer or order"
        " rows.",
    ),
    (
        "Cleaning",
        "Cleaning ledger",
        "Five rules remove rows the models cannot use. Every removed row is counted.",
    ),
    (
        "Data",
        "Complete months and splits",
        "What the export covers. The models learn from the calibration months; the holdout"
        " months stay in the sealed file until the freeze.",
    ),
    ("Run", "Run", "The run, commit and configuration these figures come from."),
)
RESULTS_TITLE = "Results report"
# The data the Results report is from, beside "Stage 1" in its header (15 Dec 2026).
RESULTS_TAG = "Synthetic"
# Where the Stage 1 figures come from, in the info mark of the Stage 1 header.
STAGE1_SOURCE = "Source: reports/stage1_run.json of the newest succeeded run"
# What each rule removes, in the words of `stage1/clean.py`; fixed text, not a report value.
RULE_LEGEND = (
    '<dl class="cid-legend">'
    "<dt>R1_unattributed</dt><dd>rows with an empty order ID or an empty username</dd>"
    "<dt>R2_status</dt><dd>rows whose mapped status is not completed</dd>"
    "<dt>R3_duplicate</dt><dd>exact duplicate lines; the first copy is kept</dd>"
    "<dt>R4_non_positive</dt><dd>rows with a quantity or line value at or below 0, then orders"
    " at 0 or less</dd>"
    "<dt>R5_outside_months</dt><dd>rows dated outside the complete months</dd></dl>"
)
# (anchor, label) of the sidebar's section links, in the order of the cards.
SIDE_LINKS = (
    ("figures", "Key figures"),
    ("ledger", "Cleaning ledger"),
    ("months", "Months and splits"),
    ("run", "Run details"),
    ("later", "CDNOW gate"),
)
LATER_TEXT = (
    "Stage 2 and later. Only the CDNOW gate table is shown for a demo run (UI-6); recorded"
    " Stage 2 reports are on the Stage 2 results page when copied (UI-18)."
)
LATER_TILES = (
    ("Forecast", "Forecasts are not shown in this viewer."),
    ("Model results", "Fitted parameters of a demo run are not shown here."),
)
STEP_SELLER = "Seller results"
STAGE2_LABEL = "Stage 2 results"
STEP_STAGE2 = "Recorded Stage 2 report"
STAGE2_BANNER = (
    "Recorded Stage 2 results, shown as saved. The viewer does not run Stage 2."
    " Not S4.6, not Figure 3.8."
)
NO_STAGE2 = (
    "No Stage 2 copy of {dataset} in this data folder. The custodian writes one with python -m"
    " clvpipe.demo stage2-extract --dataset {dataset} --to <this data folder>."
)
TRACE_TITLE = "Data trace"
STEP_TRACE = "Data trace of the newest run"
TRACE_TEXT = (
    "Each step of the newest succeeded Stage 1 run, from its trace file: the function, the exact"
    " command, the counts against the recorded run, and the rows before, removed and after."
)
OPEN_TRACE = "Open data trace"
BACK_TO_RUN = "\u2190 Back to Pipeline run"
NEWEST_LABEL = "Open the newest run"
# The pages that a refresh brings back, by the name the address carries: each draws from files.
PAGE_PARAM = "page"
PAGE_NAMES = {2: "results", 3: "seller", 5: "run", 6: "stage2", 7: "trace"}
# The script of a new page. Only the step number, an int, and a query made of `PAGE_NAMES` go
# in, so the text is fixed and it runs again on another page. It names the page with
# `replaceState`: a write to `st.query_params` adds a history entry instead, and the Back
# button then reruns the script, which stops a build half way and leaves its run failed.
# Streamlit keeps the query it was loaded with and reruns the script when a "#" address
# carries another one, so a section link would rerun it. Just before such a link moves, the
# script puts back the query Streamlit holds (`cidKnown`); after Streamlit has seen the move
# (its listener was added first, so it runs first) the address gets the page's name again.
# A click with Ctrl, Cmd, Shift or Alt moves nothing in this tab, so it leaves the address alone.
# The listeners are added once per page load, before the address is first changed.
SCROLL_MARK = "cid-scroll-top"
# The container of the script. Its name must hold no part that a `[class*=...]` rule of the
# stylesheet matches: as "page_script" it took the page rule and 16 px of room.
SCRIPT_SLOT = "cid_script_slot"
PAGE_SCRIPT = (
    f"<script>{{{{ /* {SCROLL_MARK} {{step}} */"  # a block: it runs again, so no global const
    "const cidName = (query) => history.replaceState("
    "history.state, '', location.pathname + query + location.hash);"
    "if (window.cidKnown === undefined) {{ window.cidKnown = location.search;"
    " addEventListener('popstate', () => {{ cidKnown = location.search; cidName(cidQuery); }});"
    " document.addEventListener('click', (event) => {{"
    " if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;"
    " if (event.target.closest('a[href^=\"#\"]')) cidName(cidKnown); }}, true); }}"
    "window.cidQuery = '{query}';"
    "history.replaceState(history.state, '', location.pathname + '{query}');"
    "document.querySelector('[data-testid=\"stMain\"]')?.scrollTo(0, 0); }}</script>"
)
# The script that names the run page once its run has succeeded. It moves nothing: a reader may
# have scrolled down while the run went on.
NAME_MARK = "cid-name-page"
NAME_DUE = "name_due"  # the session key set from a run's success until its page is named
NAME_SCRIPT = (
    f"<script>{{{{ /* {NAME_MARK} */ window.cidQuery = '{{query}}';"
    "history.replaceState(history.state, '', location.pathname + '{query}' + location.hash);"
    " }}</script>"
)
TRACE_WRITING = "Writing the trace file of each Stage 1 step of this run."
# The fill of a marked tile or table cell, a light tint of the banner's orange, and the marked
# column's heading in the banner's orange (asked by Ecie on 15 Dec 2026).
# Every mark, of a tile, a cell, a row or a column, takes the green of a passed gate; the
# marked column's header is a darker green (asked by Ecie on 16 Dec 2026; was orange).
MARK_FILL = "#e4f8eb"
MARK_HEAD = "#15803d"
# A passed gate: a light tint of #76DD9D with a #76DD9D edge (asked by Ecie on 15 Dec 2026).
GATE_OK_FILL = "#e4f8eb"
GATE_OK_LINE = "#76dd9d"
# The tiles marked on the Stage 2 page: the headline model, and the independence check only
# when it passed (`stage2_mark`; Ayes, pull request 67, fourth review, 24 December 2026).
STAGE2_MARKED = frozenset(
    {"headline_model", "independence_check.pearson_r", "independence_check.passed"}
)
# The column of the splits table that is marked: the share of customers with no repeat.
SPLITS_MARKED = "share_x0"
# Words of a column name written in capitals, as abbreviations; every other name is shown with
# spaces for underscores and a capital first letter only (asked by Ecie on 16 Dec 2026).
HEADING_CAPITALS = frozenset({"mae", "rmse", "tp", "fp", "tn", "fn", "id"})
# The best value of a scored column, marked in its table: the lowest MAE, the score the long
# tier's freeze picks by (RMSE only breaks an exact tie, Spearman decides nothing; Stage 2
# DECISIONS T7), and the highest balanced accuracy. Only a converged fit or a baseline can be
# marked, as only converged fits compete in selection (`stage2/selection.py`, `_converged`).
# The mark is the best recorded value of its table, not the freeze's choice, which is made on
# the selection origin.
STAGE2_ERROR_BEST = {"mae": "low"}
STAGE2_CLASS_BEST = {"balanced_accuracy": "high"}
STAGE2_SAME_DATA = (
    "Short tier: the model was selected and scored on the same twelve months, so these scores"
    " are flagged (selected_and_scored_on_same_twelve_months)."
)
# Each card of the Stage 2 page: its title, a line on what it holds, and its (label, field).
STAGE2_CARDS = (
    (
        "Headline",
        "The frozen model and the context of the reporting-origin scores.",
        (
            ("headline model", "headline_model"),
            ("tier", "freeze.tier"),
            ("selected on", "freeze.selected_on"),
            ("frozen model", "freeze.selected_model"),
            ("new customers excluded", "new_customers_excluded"),
            ("gate passed", "gate.passed"),
        ),
    ),
    (
        "Against the baselines",
        "The headline model against persistence (error) and the hiatus rule (classification).",
        (
            ("persistence has lower MAE", "baseline_comparison.persistence_lower_mae"),
            ("hiatus has fewer errors", "baseline_comparison.hiatus_fewer_errors"),
            ("headline errors", "baseline_comparison.headline_classification_errors"),
            ("hiatus errors", "baseline_comparison.hiatus_classification_errors"),
            ("headline balanced accuracy", "baseline_comparison.headline_balanced_accuracy"),
            ("hiatus balanced accuracy", "baseline_comparison.hiatus_balanced_accuracy"),
        ),
    ),
    (
        "Checks",
        "The independence check of Gamma-Gamma and the MBG/NBD trigger.",
        (
            ("customers checked", "independence_check.n_customers"),
            ("Pearson r", "independence_check.pearson_r"),
            ("CI low", "independence_check.ci_low"),
            ("CI high", "independence_check.ci_high"),
            ("independence passed", "independence_check.passed"),
            ("independence reason", "independence_check.reason"),
            ("share with no repeat", "trigger.share_x0"),
            ("trigger threshold", "trigger.threshold"),
            ("MBG/NBD enabled", "trigger.enabled"),
        ),
    ),
    (
        "Run",
        "The reporting run that wrote this report.",
        (
            ("run ID", "run.run_id"),
            ("commit", "run.git_commit"),
            ("seed", "run.seed"),
            ("started at", "run.started_at"),
            ("gate run (prefix)", "gate.run_id_prefix"),
            ("currency", "dataset.currency"),
        ),
    ),
)
# The sidebar links of the Stage 2 page, to its cards, as SIDE_LINKS are for Stage 1.
STAGE2_SIDE_LINKS = (
    ("s2-headline", "Headline"),
    ("s2-baselines", "Against the baselines"),
    ("s2-checks", "Checks"),
    ("s2-run", "Run details"),
    ("s2-scores", "Scores"),
)
# The button at the right of the Stage 1 header, and the hint on the locked "Stage 2" item.
PROCEED_LABEL = "Proceed to Stage 2"
STAGE2_LOCKED = "Proceed to Step 2"
# The header above each stage's report cards, so it is clear which stage the figures are from.
STAGE_HEADS = {
    1: ("Stage 1", "Ingestion, cleaning, hashing and the calibration and holdout splits."),
    2: ("Stage 2", "Model fitting, selection and validation, from the recorded reporting run."),
}
# The columns of the report's lists, as `stage2/report.py` names them.
STAGE2_ERROR_COLUMNS = ("predictor", "mae", "rmse", "spearman", "n_scored", "converged")
STAGE2_CLASS_COLUMNS = (
    "predictor",
    "threshold",
    "hiatus_months",
    "tp",
    "fp",
    "tn",
    "fn",
    "accuracy",
    "balanced_accuracy",
    "precision",
    "recall",
    "f1",
    "converged",
)
SELLER_LABEL = "Seller results"
BACK_LABEL = "\u2190 Back to step 1"
# The custodian start of UI-11; the guard refuses every upload without it.
CUSTODIAN_ENV = "CLV_CUSTODIAN"
SELLER_BANNER = (
    "Seller results for the 50 percent defense (SD-117): real seller figures, shown under the"
    " NDA and with the sellers' agreement. Each customer is a 12-character hash prefix only, and"
    " the holdout stays sealed. Not S4.6, not Figure 3.8."
)
UPLOAD_LABEL = "Upload a dataset"
PUBLIC_BANNER = (
    "Public upload for the 50 percent defense (UI-15): the published file, byte for byte as its"
    " config pins it. Each customer ID becomes a keyed hash and the holdout stays sealed. A run"
    " started here is a demo run, not a result of this study (UI-8). Not S4.6, not Figure 3.8."
)
UPLOAD_BANNER = (
    "Seller upload for the 50 percent defense (SD-118), on a custodian laptop only: type the"
    " dataset ID at the guard in the terminal that started the viewer. No raw row is shown, only"
    " the report and 12-character hash prefixes. Stop the viewer (Ctrl+C) when the demo ends."
    " Not S4.6, not Figure 3.8."
)
UPLOAD_TITLE = "Upload a dataset"
# The title of the drop box, for every dataset (asked by Ecie on 15 Dec 2026).
DROP_TITLE = "Drop or Upload your files"
# The build card's title and button (was "Build the synthetic export"; renamed by Ecie on
# 16 Dec 2026). The run step that builds the export keeps its own name.
BUILD_LABEL = "Build synthetic dataset"
UPLOAD_WAIT = (
    "The first step waits at the custodian guard: type the dataset ID in the terminal that started"
    " the viewer. Nothing is written before the guard and the file names pass."
)
# The first step of an upload run: (label, what it did, said after a succeeded run).
UPLOAD_FIRST = (
    "Check the guard and the file names, write the upload",
    "the export files are written owner-only to the demo folder's raw folder",
)
# The same for a public upload (UI-15).
PUBLIC_FIRST = (
    "Check the file against its pinned hash, write the upload",
    "the published file is written to the demo folder's raw folder",
)
UPLOAD_FAILED_TITLE = "Error: The upload did not run"
NO_UPLOAD = "No upload run in this session yet. Go back to step 1 and upload the exports."
CUSTOMERS_TEXT = "One row per customer, named by the first 12 characters of a keyed hash."
SYNTHETIC_LABEL = "Use the synthetic export"
NO_FILE = "Choose at least one Seller Centre export file, then press Start."
UPLOAD_SIDE_LINKS = (
    ("figures", "Key figures"),
    ("ledger", "Cleaning ledger"),
    ("months", "Months and splits"),
    ("run", "Run details"),
    ("customers", "Customers"),
)
SAMPLE_TITLE = "Before and after Stage 1"
SAMPLE_TEXT = (
    "Five rows in a row of the made-up export, picked at random, and the same orders after Stage 1."
)
SAMPLE_BEFORE = "Before: as the builder wrote it"
SAMPLE_AFTER = "After: cleaned, each username hashed"
SAMPLE_NONE = "None of these orders is in the main file; the column after Stage 1 says why."
SAMPLE_AGAIN = "Show 5 other rows"
SAMPLE_HEADINGS = {
    "customer_key": "customer_key (first 12 of 64)",
    "line_net_value": "line_net_value (centavos)",
}
# The same card after a public upload (UI-16).
SAMPLE_TEXT_PUBLIC = (
    "Five rows in a row of the published file, picked at random, and the same lines after Stage 1."
)
SAMPLE_BEFORE_PUBLIC = "Before: as uploaded"
SAMPLE_AFTER_PUBLIC = "After: cleaned, each Customer ID hashed"
SAMPLE_NONE_PUBLIC = "None of these lines is in the main file; the column after Stage 1 says why."
# An empty after side, when the main file has a cutoff: why no line can be shown (UI-16).
SAMPLE_NONE_CUTOFF = (
    "None of these {what} is in the main file. It holds the lines dated up to {cutoff}: a later"
    " row is in the sealed holdout unless R1 to R5 removed it, and the viewer never opens that"
    " file; an earlier row that is not here was removed by R1 to R5. The column after Stage 1"
    " says which."
)
SAMPLE_READING = "Reading 5 rows of the published file: up to about 20 seconds for a large file."
BUILD_FAILED_TITLE = "Error: The build did not run"
NO_EXTRACT = (
    "No seller extract in this data folder. The custodian writes one with python -m clvpipe.demo"
    " extract --dataset <id> --to <this folder>."
)
# The most customer rows drawn at once: `st.table` writes every row into the page (UI-10).
CUSTOMER_PAGE_ROWS = 10
PREFIX_ORDER = "hash-prefix order"  # the order the customer table opens in (UI-10; UI-24)
NO_CUSTOMER_PASSES = "No customer of this split passes the filter."
SHOWN_PLACES = 4  # the decimal places `st.table` shows a float with, on the customer table

CUSTOMER_HEADINGS = {
    "customer": "customer (hash prefix)",
    "split_id": "split",
    "x": "repeat purchases (x)",
    "t_x": "weeks from first to last purchase (t_x)",
    "t_cal": "weeks from first purchase to the end of calibration (T)",
    "m_x_amt": "average repeat spend (m_x)",
}

INK = "#0f172a"
BLUE = "#1d4ed8"
# The colour of every filled button and the current sidebar item.
BUTTON = "#031e4a"
BUTTON_HOVER = "#0a2f6b"
MUTED = "#475569"
LINE = "#dbe2ea"
# The hover fill of a sidebar item (C4, asked by Ecie on 15 Dec 2026).
SIDE_HOVER = "#e0e9fb"
PAGE = "#eef2f7"
# The banner strip under the top bar (asked by Ecie on 11 December 2026).
BANNER_BG = "#FF5F15"
# The size of the step names, the rule rows and the state words on the steps card (UI-17).
STEP_PX = "19px"
# System fonts only: the viewer makes no call outside the laptop (UI-9; 3.3.3).
FONT = 'system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif'
# A sidebar section link is marked while the page is scrolled to its card by that link: the
# browser marks the card's anchor as the URL target, and CSS alone marks the link (no script).
ACTIVE = "\n".join(
    f'.stApp:has(#cid-{a}:target) .cid-side-links a[href="#cid-{a}"] {{background: {INK};'
    f" color: #fff; font-weight: 600; box-shadow: 0 0 0 100vmax {INK};"
    f" clip-path: inset(0 -100vmax);}}"
    for a in dict(SIDE_LINKS + UPLOAD_SIDE_LINKS + STAGE2_SIDE_LINKS)
)
STYLE = f"""
<style>
header[data-testid="stHeader"], #MainMenu, footer {{display: none;}}
.stApp {{background: {PAGE}; color: {INK}; font-family: {FONT};}}
.block-container {{padding-top: 64px; max-width: 1200px; padding-left: 32px;
  padding-right: 32px;}}
[data-testid="stMain"] {{overflow-x: hidden;}}
[data-testid="stElementContainer"]:has(.cid-topbar) {{position: absolute;}}
.cid-topbar {{position: fixed; top: 0; left: 0; right: 0; min-height: 64px; z-index: 1000000;
  background: {INK}; color: #fff; display: flex; align-items: center; gap: 16px;
  justify-content: space-between; padding: 0 32px; font-family: {FONT};}}
.cid-brand {{display: flex; align-items: center; gap: 12px;}}
.cid-name {{font-weight: 600; font-size: 17px;}}
.cid-pill {{font-size: 12px; padding: 3px 8px; border: 1px solid #334155; border-radius: 999px;
  color: #cbd5e1;}}
.cid-right {{font-size: 13px; color: #cbd5e1;}}
.st-key-banner {{width: 100vw !important; max-width: 100vw; margin: 0 0 6px calc(50% - 50vw);}}
.stApp:has(section[data-testid="stSidebar"]) .st-key-banner {{width: calc(100vw - 260px) !important;
  margin-left: calc(50% - 50vw + 130px);}}
.st-key-banner [data-testid="stAlertContainer"] {{background: {BANNER_BG}; color: #fff;
  border: 0; border-radius: 0; padding: 10px 32px;}}
.st-key-banner [data-testid="stAlertContainer"] * {{color: #fff;}}
.cid-steps {{background: #fff; border: 1px solid {LINE}; border-radius: 12px;
  padding: 16px 24px; margin: 2px 0 18px 0;}}
.cid-steps ol {{list-style: none; margin: 0; padding: 0; display: flex; align-items: center;
  gap: 16px; flex-wrap: wrap;}}
.cid-steps li {{display: flex; align-items: center; gap: 10px; margin: 0; color: {MUTED};}}
.cid-steps li.cid-bar {{flex: 1 1 60px; height: 2px; background: {LINE};}}
.cid-steps li.cid-bar.cid-on {{background: {INK};}}
.cid-dot {{width: 30px; height: 30px; border-radius: 999px; display: flex; align-items: center;
  justify-content: center; font-weight: 600; font-size: 14px; box-sizing: border-box;
  background: #fff; border: 2px solid #94a3b8; color: {MUTED};}}
/* The step you are on is the banner's orange, apart from the steps done (15 Dec 2026). */
.cid-current .cid-dot {{background: {BANNER_BG}; border-color: {BANNER_BG}; color: #fff;}}
.cid-current {{color: {INK} !important; font-weight: 600;}}
/* The step bar takes the top bar's navy (A6), like the sidebar stepper (15 Dec 2026). */
.cid-done .cid-dot {{background: {INK}; border-color: {INK}; color: #fff;}}
.cid-steps .cid-done .cid-dot svg {{stroke: #fff;}}
.cid-done {{color: {INK} !important;}}
.cid-failed .cid-dot {{background: #fee2e2; border-color: #b91c1c; color: #b91c1c;}}
.cid-failed {{color: #991b1b !important; font-weight: 600;}}
/* The step line is kept for a screen reader only (15 Dec 2026). */
.cid-kicker {{position: absolute; width: 1px; height: 1px; margin: -1px; padding: 0;
  overflow: hidden; clip: rect(0 0 0 0); white-space: nowrap; border: 0;}}
/* The page title is 32px, above the 26px stage name and the 20px card titles (15 Dec 2026). */
.cid-title {{font-size: 32px; font-weight: 700; color: {INK}; margin: 0 0 18px 0;
  line-height: 1.25;}}
.st-key-build_box, .st-key-run_steps, .st-key-sample {{background: #fff; border: 1px solid {LINE};
  border-radius: 12px; padding: 22px;}}
.st-key-upload_box {{border: 1px solid #e3e8f0; border-radius: 8px;
  background: #fff; padding: 26px 24px 18px 24px;}}
.st-key-upload_box [data-testid="stFileUploaderDropzone"] {{background: #f3f5fa;
  border: 2px dashed #b4bfd2; border-radius: 8px; min-height: 102px;}}
.st-key-upload_box [data-testid="stFileUploaderDropzone"] button {{background: {BUTTON};
  border: 1px solid {BUTTON}; color: #fff; font-weight: 600; border-radius: 8px;}}
.cid-h2 {{font-size: 20px; font-weight: 700; color: {INK}; margin: 0 0 4px 0;}}
/* The build box: its mark above its title, both centred (15 Dec 2026). */
.cid-build {{display: flex; flex-direction: column; gap: 8px; align-items: center;
  background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 18px 16px;}}
.cid-build-title {{font-weight: 600; color: {INK}; font-size: 17px; text-align: center;}}
.cid-badge {{display: inline-block; font-size: 12px; font-weight: 600; padding: 3px 10px;
  border-radius: 999px; background: #dcfce7; color: #166534;}}
.cid-badge-run {{background: {INK}; color: #fff;}}
.cid-anchor {{scroll-margin-top: 84px;}}
/* The empty anchor at the top of a card takes no space: the card title then sits as far from
   the card's top edge as the last tile or table does from its bottom edge (15 Dec 2026). */
[data-testid="stElementContainer"]:has(.cid-anchor) {{margin-bottom: calc(-1rem - 1px);}}
section[data-testid="stSidebar"] {{background: #fff; border-right: 1px solid {LINE};
  width: 260px !important; min-width: 260px !important; max-width: 260px !important;
  overflow: hidden;}}
/* Streamlit pulls each markdown block up by 1rem, meant for a paragraph's margin; the sidebar's
   blocks have none, so the pull made the group labels and the run ID overlap (15 Dec 2026). */
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] {{margin-bottom: 0 !important;}}
[data-testid="stSidebarHeader"] {{display: none;}}
[data-testid="stSidebarContent"] {{padding: 0;}}
/* The markers start 12px from the sidebar's left edge (Streamlit adds 10px of its own). */
[data-testid="stSidebarUserContent"] {{padding: 84px 16px 24px 2px;}}
[data-testid="stSidebarUserContent"] [data-testid="stVerticalBlock"] {{gap: 4px;}}
[data-testid="stSidebar"] div.stButton > button[kind="tertiary"] {{width: 100%;
  justify-content: flex-start; padding: 12px 0 12px 4px; border-radius: 0; color: {INK};
  font-weight: 500; gap: 10px;}}
[data-testid="stSidebar"] div.stButton > button[kind="tertiary"] p {{font-size: 16px;
  line-height: 24px; margin-left: 6px;}}
/* The sidebar is a vertical stepper (15 Dec 2026), after the step bar: a light-blue circle
   with a blue tick when done, a grey ring when not, a solid blue circle with a white centre on
   the open page, and a line from the first marker to the last. */
[class*="st-key-side_l"] {{position: relative;}}
[class*="st-key-side_l"]::before {{content: ""; position: absolute; left: 11px; width: 2px;
  z-index: 0;}}
[data-testid="stSidebar"] button[kind="tertiary"] *:has(> [data-testid="stIconMaterial"]) {{
  margin: 0 !important;}}
[class*="st-key-side_lfull_"]::before {{top: -4px; bottom: 0;}}
[class*="st-key-side_lbot_"]::before {{top: 50%; bottom: 0;}}
[class*="st-key-side_ltop_"]::before {{top: -4px; height: calc(50% + 4px);}}
[class*="st-key-side_ltop_"][class*="_now_"]::before {{height: 28px;}}
[class*="st-key-side_lnone_"]::before {{display: none;}}
[class*="st-key-side_l"][class*="_cb_"]::before {{background: {INK};}}
[class*="st-key-side_l"][class*="_cg_"]::before {{background: {LINE};}}
[data-testid="stSidebar"] button[kind="tertiary"] [data-testid="stIconMaterial"] {{
  width: 24px; height: 24px; box-sizing: border-box; border-radius: 999px; margin: 0 !important;
  display: inline-flex; align-items: center; justify-content: center; font-size: 16px;
  font-weight: 700; flex-shrink: 0; position: relative; z-index: 2;}}
[class*="_done_"] button[kind="tertiary"] [data-testid="stIconMaterial"] {{
  background: {INK}; color: #fff;}}
[class*="_todo_"] button[kind="tertiary"] [data-testid="stIconMaterial"] {{
  background: #fff; border: 2px solid {LINE}; color: transparent;}}
/* The markers and the line take the top bar's navy (A6), with a white tick (15 Dec 2026). On
   the open page's navy row the marker keeps a white ring so it still shows. */
.cid-side-now {{display: inline-block; width: 24px; height: 24px; margin: 0 10px 0 0;
  border-radius: 999px; background: #fff; box-shadow: inset 0 0 0 7px {BANNER_BG}, 0 0 0 2px #fff;
  vertical-align: -6px; position: relative; z-index: 2;}}
[data-testid="stSidebar"] div.stButton > button[kind="tertiary"]:hover {{color: {INK};
  text-decoration: none; background: {SIDE_HOVER};
  box-shadow: 0 0 0 100vmax {SIDE_HOVER}; clip-path: inset(0 -100vmax);}}
/* The open page's row takes the top bar's navy (A6) with white text (C3, 15 Dec 2026). */
.cid-side-current {{background: {INK}; color: #fff; font-weight: 600; font-size: 16px;
  line-height: 24px; border-radius: 0; padding: 12px 0; margin: 0 0 4px 0;
  box-shadow: 0 0 0 100vmax {INK}; clip-path: inset(0 -100vmax);}}
/* Results report is the open step: its marker and name, bold, on white (15 Dec 2026). */
.cid-side-step {{font-size: 16px; line-height: 24px; font-weight: 600; color: {INK};
  padding: 12px 0;}}
/* One row per stage under Results report, indented under its name: the open stage marked navy
   with "▾" and its links, the other a "▸" button (15 Dec 2026). */
.cid-side-stage {{font-size: 13px; line-height: 20px; letter-spacing: .06em;
  text-transform: uppercase; padding: 10px 0 10px 34px;}}
/* A locked stage button sits inside Streamlit's hint wrapper, so these rules reach the button
   at any depth, and the hint wrapper takes the full width. */
[class*="st-key-side_stage_shut_"] div.stButton div:has(> button),
[class*="st-key-side_stage_shut_"] div.stButton button[kind="tertiary"] {{width: 100%;}}
[class*="st-key-side_stage_shut_"] div.stButton button[kind="tertiary"] {{
  justify-content: flex-start; padding: 10px 0 10px 34px; border-radius: 0;}}
[class*="st-key-side_stage_shut_"] div.stButton button[kind="tertiary"]:disabled,
[class*="st-key-side_stage_shut_"] div.stButton button[kind="tertiary"]:disabled:hover {{
  color: #94a3b8; background: none; box-shadow: none; cursor: default;}}
[class*="st-key-side_stage_shut_"] div.stButton button[kind="tertiary"] p {{font-size: 13px;
  line-height: 20px; letter-spacing: .06em; text-transform: uppercase; font-weight: 600;
  margin-left: 0;}}
[class*="st-key-side_stage_shut_"] div.stButton button[kind="tertiary"]:disabled p {{
  color: #94a3b8;}}
.cid-side-links {{list-style: none; margin: 0; padding: 0;}}
.cid-side-later {{list-style: none; margin: 0; padding: 0 0 0 20px;}}
.cid-side-links li, .cid-side-later li {{margin: 0; font-size: 14px; line-height: 20px;}}
.cid-side-later li {{padding: 6px 14px; color: #94a3b8;}}
.cid-side-links a {{display: block; padding: 6px 14px 6px 62px; border-radius: 0;
  color: {MUTED}; text-decoration: none;}}
.cid-side-links a:hover {{color: {INK}; background: {SIDE_HOVER};
  box-shadow: 0 0 0 100vmax {SIDE_HOVER}; clip-path: inset(0 -100vmax);}}
.stApp:has(.cid-anchor:target) .cid-side-current {{background: none; color: {INK};
  font-weight: 500; box-shadow: none;}}
{ACTIVE}
/* The run ID sits at the very bottom of the sidebar, as plain text (15 December 2026). */
.st-key-side_run {{position: fixed; left: 0; bottom: 0; width: 260px; box-sizing: border-box;
  padding: 12px 16px 16px 12px; background: #fff; gap: 2px !important; z-index: 2;}}
.st-key-side_run [data-testid="stMarkdownContainer"] p {{margin: 0; font-size: 12px;
  color: {INK};}}
.st-key-side_run code {{background: none; color: {INK}; padding: 0; font-size: 12px;
  word-break: break-all; white-space: normal;}}
.st-key-side_run .cid-side-label {{color: {INK}; font-size: 12px; letter-spacing: 0;
  text-transform: none; font-weight: 600; display: flex; align-items: center; gap: 8px;}}
/* The footer's info mark opens upward and stays inside the sidebar (C6, 15 Dec 2026). */
.st-key-side_run .cid-info:hover::after, .st-key-side_run .cid-info:focus::after {{
  top: auto; bottom: 24px; left: -8px; transform: none; max-width: 230px;
  word-break: break-all;}}
.st-key-side_run [data-testid="stCaptionContainer"] p {{font-size: 11px; color: {INK};}}
.cid-stage-head {{display: flex; align-items: baseline; gap: 12px; margin: 4px 0 12px 0;}}
/* The stage name is 26px, under the 32px page title (15 Dec 2026). */
.cid-stage-name {{font-size: 26px; font-weight: 700; color: {INK};
  text-transform: uppercase; letter-spacing: .04em;}}
.cid-stage-text {{font-size: 15px; color: {MUTED};}}
/* The data the page is from sits right after the title, in blue, at the title's size
   (15 Dec 2026; dark orange until 16 Dec 2026). */
.cid-title-tag {{font-size: 32px; font-weight: 700; color: {BLUE}; margin-left: 14px;
  letter-spacing: 0;}}
/* The info mark's hint is drawn over the cards below it. */
[data-testid="stElementContainer"]:has(.cid-info),
[data-testid="stHorizontalBlock"]:has(.cid-info),
[data-testid="stLayoutWrapper"]:has(.cid-info) {{position: relative; z-index: 30;
  overflow: visible;}}
/* The page's own container holds every info mark, so it is kept out of the rule below: a
   z-index on it would put the fixed top bar under the sidebar (15 Dec 2026). */
[data-testid="stLayoutWrapper"]:has(> [class*="st-key-page_"]), [class*="st-key-page_"] {{
  position: static !important; z-index: auto !important;}}
/* The info mark after a stage's line: hover or focus shows where the figures come from. */
.cid-info {{position: relative; display: inline-flex; align-items: center;
  justify-content: center; width: 16px; height: 16px; border-radius: 999px;
  border: 1.5px solid {MUTED}; color: {MUTED}; font-size: 11px; font-weight: 700;
  font-style: italic; font-family: Georgia, serif; cursor: default; align-self: center;}}
.cid-info:hover::after, .cid-info:focus::after {{content: attr(data-tip); position: absolute;
  left: 50%; top: 24px; transform: translateX(-50%); z-index: 20; width: max-content;
  max-width: 420px; padding: 8px 12px; border-radius: 8px; background: #fff;
  border: 1px solid {LINE}; box-shadow: 0 4px 14px rgba(15, 23, 42, .12); color: {INK};
  font: 400 13px/1.4 {FONT}; white-space: normal;}}
/* A tile's help mark is drawn as the same info mark; its hint is Streamlit's own tooltip
   with the field (UI-5 as amended, 15 Dec 2026). */
[class*="st-key-tile_"] [data-testid="stTooltipIcon"] svg {{display: none;}}
[class*="st-key-tile_"] [data-testid="stTooltipHoverTarget"]::before {{content: "i";
  display: inline-flex; align-items: center; justify-content: center; width: 14px;
  height: 14px; border-radius: 999px; border: 1.5px solid {MUTED}; color: {MUTED};
  font: italic 700 10px/1 Georgia, serif; cursor: default;}}
.cid-h3 .cid-info {{margin-left: 8px; vertical-align: 1px;}}
[data-testid="stElementContainer"]:has(.cid-h3 .cid-info) {{z-index: 31;}}
/* "Show 5 other rows": a small button at the right of the sample card (15 Dec 2026). */
.st-key-sample_again, .st-key-sample_again .stButton {{display: flex; justify-content: flex-end;
  width: 100%;}}
.st-key-sample_again button {{min-height: 0 !important; padding: 4px 14px !important;
  width: auto !important;}}
/* The last rule closes the cleaning step with the line between steps (15 Dec 2026). */
.st-key-run_steps [data-testid="stHorizontalBlock"]:has(.cid-rule-last) {{
  border-bottom: 1px solid #e2e8f0 !important; padding-bottom: 14px !important;}}
.st-key-sample_again button p {{font-size: 13px;}}
/* The customers card: the count tiles at the right of the title, the pager at the right. */
.st-key-cust_pager [data-testid="stCaptionContainer"] p {{text-align: right; margin: 0;}}
[class*="st-key-cust_prev_"] button, [class*="st-key-cust_next_"] button {{min-height: 0;
  padding: 0; width: 100%;}}
[class*="st-key-cust_prev_"] button p, [class*="st-key-cust_next_"] button p {{font-size: 16px;}}
.st-key-cust_pager [data-testid="stCaptionContainer"],
.st-key-cust_pager [data-testid="stCaptionContainer"] * {{color: {INK} !important;
  opacity: 1 !important; font-size: 16px !important; line-height: 24px !important;
  margin: 0 !important;}}
[class*="st-key-cust_prev_"] button p, [class*="st-key-cust_next_"] button p {{
  line-height: 24px !important; margin: 0 !important;}}
.st-key-customers .cid-section-text {{color: {INK} !important;}}
.cid-h2 .cid-info {{margin-left: 8px; vertical-align: 2px;}}
[data-testid="stElementContainer"]:has(.cid-h2 .cid-info) {{z-index: 31;}}
[class*="st-key-tile_mark_cust_"] [data-testid="stMetricLabel"] p {{font-size: 16px !important;
  font-weight: 700 !important;}}
[class*="st-key-tile_mark_cust_"] [data-testid="stMetricValue"] {{font-size: 27px !important;}}
/* "Proceed to Stage 2": a compact button at the right of the Stage 1 header. */
.st-key-proceed_stage2 .stButton {{display: flex; justify-content: flex-end;}}
.st-key-proceed_stage2 button {{min-height: 0; width: auto !important; padding: 6px 16px;}}
.st-key-proceed_stage2 button p {{font-size: 14px;}}
.cid-side-label {{font-size: 11px; font-weight: 600; color: {MUTED}; letter-spacing: .06em;
  text-transform: uppercase;}}
.st-key-run_steps, .st-key-run_steps [data-testid="stVerticalBlock"] {{gap: 0;}}
.st-key-run_steps .cid-h2 {{font-size: 26px; font-weight: 700; margin-bottom: 6px;}}
.st-key-run_steps .cid-section-text {{margin-bottom: 20px;}}
.st-key-run_steps [data-testid="stLayoutWrapper"]:has(+ [data-testid="stLayoutWrapper"] .cid-rule)
  > [data-testid="stHorizontalBlock"] {{border-bottom: 0;}}
.st-key-run_steps [data-testid="stHorizontalBlock"]:has(.cid-rule) {{border-bottom: 0;
  padding: 7px 0;}}
.st-key-run_steps [data-testid="stHorizontalBlock"]:has(.cid-rule-source) {{border-bottom: 1px
  solid #e2e8f0; padding: 4px 0 14px 0;}}
/* A step's report value, blue as the data name after the title (15 Dec 2026; was dark orange). */
.cid-val {{color: {BLUE}; font-weight: 600;}}
.st-key-run_steps .cid-info {{margin-left: 8px; vertical-align: 1px;}}
/* The run's outcome, in green, closes the steps card (item 2, 15 Dec 2026). */
.cid-run-done {{color: #15803d; font-weight: 600; font-size: 15px; padding: 14px 0 0 0;
  border-top: 1px solid #e2e8f0;}}
.cid-rule-mark {{display: inline-flex; justify-content: flex-end; min-width: 40px;}}
.cid-rule-dots {{color: #94a3b8; letter-spacing: 3px; font-weight: 700;}}
.cid-rule-dots-run span {{color: {INK}; animation: cid-dot 1.2s infinite;}}
.cid-rule-dots-run span:nth-child(2) {{animation-delay: .2s;}}
.cid-rule-dots-run span:nth-child(3) {{animation-delay: .4s;}}
@keyframes cid-dot {{0%, 80%, 100% {{opacity: .25;}} 40% {{opacity: 1;}}}}
.cid-rule {{display: flex; align-items: baseline; gap: 14px; padding-left: 24px;
  font-size: {STEP_PX}; line-height: 1.5; color: {INK};}}
.cid-rule-words {{color: {MUTED};}}
/* A rule's count after its words, and R4's second line under it (UI-21 (2)). */
.cid-rule-count {{color: {INK}; font-weight: 600;}}
.cid-rule-more {{padding-left: 24px; font-size: 14px; line-height: 1.5; color: {MUTED};}}
/* R5 keeps as much space under it as R1 has above it, before the line (16 Dec 2026). */
.cid-rule-last {{padding-bottom: 14px;}}
.cid-rule-waiting .cid-rule-name, .cid-rule-waiting .cid-rule-words {{color: #64748b;}}
.st-key-run_steps .cid-state {{font-size: {STEP_PX};}}
.st-key-run_steps .cid-badge {{font-size: {STEP_PX}; padding: 2px 12px;}}
.st-key-run_steps [data-testid="stHorizontalBlock"] {{border-bottom: 1px solid #e2e8f0;
  padding: 10px 0;}}
.st-key-run_steps [data-testid="stLayoutWrapper"]:last-child > [data-testid="stHorizontalBlock"]
  {{border-bottom: 0;}}
.st-key-run_steps [data-testid="stColumn"] [data-testid="stVerticalBlock"] {{gap: 0.1rem;}}
.st-key-run_steps [data-testid="stColumn"] [data-testid="stMarkdownContainer"] p
  {{font-size: {STEP_PX};}}
.st-key-run_steps [data-testid="stCaptionContainer"],
.st-key-run_steps [data-testid="stCaptionContainer"] * {{margin: 0 !important;}}
.st-key-run_steps [data-testid="stCaptionContainer"] p {{font-size: 15px; line-height: 22px;}}
.st-key-run_steps [data-testid="stCaptionContainer"] {{min-height: 22px;}}
/* An opened trace under a row is spaced as on the Data trace page: the rules above space the
   rows, not what a row opens (UI-21 (3); review of pull request 86, 26 Dec 2026). */
.st-key-run_steps [data-testid="stExpander"] [data-testid="stVerticalBlock"] {{gap: 1rem;}}
.st-key-run_steps [data-testid="stExpander"] [data-testid="stHorizontalBlock"] {{
  border-bottom: 0; padding: 0;}}
/* A row that opens something ends where its text ends, so what it opens sits clear of it, and
   the line that closes a step moves under the last thing the step opens: R5 still closes the
   cleaning step (UI-17 look; UI-21 (3); Ecie, 27 Dec 2026). */
.st-key-run_steps [data-testid="stLayoutWrapper"]:has(+ [class*="st-key-trace_open_"])
  > [data-testid="stHorizontalBlock"] {{border-bottom: 0 !important; padding-bottom: 0 !important;}}
.st-key-run_steps [data-testid="stLayoutWrapper"]:has(+ [class*="st-key-trace_open_"])
  [data-testid="stMarkdownContainer"] {{margin-bottom: 0 !important;}}
.st-key-run_steps [data-testid="stLayoutWrapper"]:has(+ [class*="st-key-trace_open_"])
  .cid-rule-last {{padding-bottom: 0 !important;}}
.st-key-run_steps [class*="st-key-trace_open_"] {{margin: 6px 0 8px 0;}}
.st-key-run_steps [class*="st-key-trace_open_"]:has(+ [data-testid="stLayoutWrapper"] .cid-row-dot)
  {{border-bottom: 1px solid #e2e8f0; padding-bottom: 14px; margin-bottom: 0;}}
.st-key-run_steps .cid-trace-none, .st-key-run_steps .cid-trace-failed {{padding-top: 14px;
  padding-bottom: 8px;}}
/* The file index of the Data trace page: one row per file, the open one marked as the sidebar
   marks a link (Ecie, 27 Dec 2026). */
.st-key-data_trace [data-testid="stColumn"]:has([class*="st-key-trace_file_"])
  [data-testid="stVerticalBlock"] {{gap: 4px;}}
[class*="st-key-trace_file_"], [class*="st-key-trace_file_"] [data-testid="stButton"],
[class*="st-key-trace_file_"] button {{width: 100% !important;}}
[class*="st-key-trace_file_"] button {{justify-content: flex-start; min-height: 0 !important;
  height: auto !important; padding: 6px 12px !important; border: 0 !important;
  border-radius: 6px; background: none !important; color: {MUTED} !important;
  box-shadow: none !important;}}
[class*="st-key-trace_file_"] button > div {{width: 100%; justify-content: flex-start;}}
[class*="st-key-trace_file_"] button p {{font-size: 14px; line-height: 22px; margin: 0;
  text-align: left; text-decoration: none !important;}}
[class*="st-key-trace_file_"] button:hover {{background: {SIDE_HOVER} !important;
  color: {INK} !important;}}
[class*="st-key-trace_file_"] button[data-testid="stBaseButton-primary"] {{
  background: {SIDE_HOVER} !important; color: {INK} !important;}}
[class*="st-key-trace_file_"] button[data-testid="stBaseButton-primary"] p {{font-weight: 600;}}
.cid-row-dot {{margin-top: -2px;}}
.cid-row-badge {{text-align: right; margin-top: 1px;}}
.cid-state {{font-size: 15px; font-weight: 700;}}
.cid-state-done {{color: #15803d;}}
.cid-state-fail {{color: #b91c1c;}}
.cid-state-wait {{color: #334155; font-weight: 400;}}
.cid-live-done .cid-dot {{background: {INK}; border-color: {INK};}}
.cid-live-done .cid-dot svg {{stroke: #fff;}}
.cid-live-running .cid-dot {{background: {INK}; border-color: {INK}; color: #fff;}}
.cid-live-failed .cid-dot {{background: #fee2e2; border-color: #b91c1c; color: #b91c1c;}}
.cid-section-text {{font-size: 14px; color: #374151; margin: -6px 0 10px 0;}}
.cid-drop {{text-align: center; color: {INK};}}
.cid-drop .cid-drop-title {{font-size: 17px; font-weight: 700; margin: 8px 0 6px 0;}}
.cid-drop .cid-drop-text {{font-size: 14px; color: #374151;}}
.st-key-block_Data, .st-key-block_Cleaning, .st-key-block_Counts, .st-key-block_Run,
.st-key-models, .st-key-customers, [class*="st-key-s2_card_"], .st-key-s2_tables
  {{background: #fff; border: 1px solid {LINE};
  border-radius: 12px; padding: 22px;}}
/* A table's title is 18px, a step under the card title's 20px (D1, 15 Dec 2026). */
.cid-h3 {{font-size: 18px; font-weight: 600; color: {INK}; margin: 8px 0 6px 0;}}
[class*="st-key-tile_"] {{background: #f1f5f9; border-radius: 8px; padding: 10px 12px;
  gap: 2px; position: relative;}}
/* The headline model and the independence check are marked in a light orange (15 Dec 2026). */
[class*="st-key-tile_mark_"] {{background: {MARK_FILL};
  box-shadow: inset 0 0 0 2px {GATE_OK_LINE};}}
/* "gate passed" is green when the gate passed (item 9, 15 Dec 2026). */
[class*="st-key-tile_pass_"] {{background: {GATE_OK_FILL};
  box-shadow: inset 0 0 0 2px {GATE_OK_LINE};}}
/* The tiles of a row are as tall as the tallest of them (15 Dec 2026). */
[data-testid="stColumn"]:has([class*="st-key-tile_"]) > [data-testid="stVerticalBlock"] {{
  height: 100%;}}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [class*="st-key-tile_"] {{
  flex: 1 1 auto;}}
[data-testid="stColumn"] > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"]:has(
  > [class*="st-key-tile_"]) {{flex: 1 1 auto;}}
[data-testid="stLayoutWrapper"] > [class*="st-key-tile_"] {{height: 100%;}}
/* Tile labels are black and 15px, values 25px bold (15 Dec 2026). */
[class*="st-key-tile_"] [data-testid="stMetricLabel"] p {{font-size: 15px; color: {INK};}}
[class*="st-key-tile_"] [data-testid="stMetricValue"] {{font-size: 25px; font-weight: 700;}}
/* The tile's info mark sits at its bottom right corner: the label and the metric are left
   unpositioned so the mark is placed against the tile itself. */
[class*="st-key-tile_"] span:has(> [data-testid="stTooltipIcon"]),
[class*="st-key-tile_"] [data-testid="stElementContainer"] {{position: static;}}
[class*="st-key-tile_"] [data-testid="stTooltipIcon"] {{position: absolute; right: 12px;
  bottom: 10px; margin: 0;}}
[class*="st-key-tile_"] [data-testid="stCaptionContainer"] p {{font-size: 11.5px;
  font-family: ui-monospace, Consolas, monospace; color: #64748b;}}
[data-testid="stTable"] table {{width: 100%; border-collapse: separate; border-spacing: 0;
  border: 1px solid #e2e8f0; border-radius: 3px; overflow: hidden; font-size: 15px;
  background: #fff;}}
[data-testid="stTable"] th, [data-testid="stTable"] td {{padding: 11px 12px; border: 0;
  border-bottom: 1px solid #e2e8f0; text-align: left; color: {INK};}}
/* The header row takes the top bar's navy with white names; names and values are 15px, as the
   tile labels; every second row is grey (D3 to D6, 15 Dec 2026). */
[data-testid="stTable"] thead th {{background: {INK}; color: #fff; font-size: 15px;
  font-weight: 600; border-bottom-color: {INK};}}
[data-testid="stTable"] thead tr {{background: {INK};}}
/* A value stays on one line; a wide table scrolls sideways (15 Dec 2026). */
[data-testid="stTable"] td, [data-testid="stTable"] th,
[data-testid="stTable"] td *, [data-testid="stTable"] th * {{white-space: nowrap !important;}}
[data-testid="stTable"] td {{font-size: 15px; color: {INK};}}
[data-testid="stTable"] tbody tr:nth-child(even) td,
[data-testid="stTable"] tbody tr:nth-child(even) th {{background: #f1f5f9;}}
[data-testid="stTable"] tbody tr:last-child td, [data-testid="stTable"] tbody tr:last-child th
  {{border-bottom: 0;}}
.cid-legend {{display: grid; grid-template-columns: max-content 1fr; gap: 4px 14px;
  margin: 4px 0 8px 0; font-size: 13px; color: {MUTED};}}
.cid-legend dt {{font-family: ui-monospace, Consolas, monospace; color: {INK};}}
.cid-legend dd {{margin: 0;}}
.cid-later {{border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px 16px;
  background: #f8fafc;}}
.cid-later-head {{display: flex; align-items: center; justify-content: space-between;
  gap: 10px;}}
.cid-later p {{margin: 6px 0 0 0; font-size: 14px; color: {MUTED};}}
.cid-badge-grey {{background: #e2e8f0; color: #334155;}}
.cid-step-err {{font-size: 16px; line-height: 1.5; margin: 2px 0 1rem 0;}}
.cid-step-err-title {{color: #b91c1c; font-weight: 600;}}
.cid-step-err-text {{color: {INK};}}
.cid-trace-title {{font-size: 17px; font-weight: 700; color: {INK}; margin-bottom: 4px;}}
.cid-trace-line {{font-size: 14px; line-height: 1.5; color: {MUTED};}}
.cid-trace-table {{font-size: 14px; font-weight: 600; color: {INK}; margin-top: 8px;}}
.cid-trace-none {{padding-left: 24px; font-size: 14px; color: {MUTED};}}
.cid-trace-failed {{padding-left: 24px; font-size: 14px; color: #b91c1c;}}
.cid-path {{margin-bottom: 12px;}}
.cid-path-title {{font-size: 14px; font-weight: 600; color: {INK}; margin: 8px 0 4px 0;}}
.cid-path-row {{display: flex; flex-wrap: wrap; align-items: center; gap: 6px;}}
.cid-path-step {{border: 1px solid {LINE}; border-radius: 6px; padding: 4px 8px;
  font-size: 13px; line-height: 1.4; color: {INK}; background: #fff;}}
.cid-path-empty {{color: {MUTED}; border-style: dashed;}}
.cid-path-arrow, .cid-path-beyond, .cid-path-links {{font-size: 13px; color: {MUTED};}}
.st-key-step_error_clean {{padding-left: calc(4% + 16px);}}
div.stButton > button {{min-height: 46px; border-radius: 8px; font-size: 15px;}}
div.stButton > button[kind="primary"] {{background: {BUTTON}; border: 1px solid {BUTTON};
  color: #fff; font-weight: 600; padding: 0 22px;}}
div.stButton > button[kind="primary"]:hover {{background: {BUTTON_HOVER};
  border-color: {BUTTON_HOVER}; color: #fff;}}
div.stButton > button[kind="secondary"] {{background: #fff; border: 1px solid #cbd5e1;
  color: {INK}; padding: 0 18px;}}
div.stButton > button[kind="secondary"]:hover {{border-color: {INK}; color: {INK};
  background: #f1f5f9;}}
div.stButton > button[kind="tertiary"] {{min-height: 0; padding: 4px 0; background: none;
  border: 0; color: {BUTTON}; font-size: 14px; font-weight: 600;}}
div.stButton > button[kind="tertiary"]:hover {{color: {BUTTON_HOVER};
  text-decoration: underline;}}
.st-key-switch {{align-items: flex-end;}}
[data-testid="stLayoutWrapper"]:has(> .st-key-{SCRIPT_SLOT}) {{position: absolute; width: 0;
  height: 0; overflow: hidden;}}
div.stButton > button[kind="tertiary"]:disabled,
div.stButton > button[kind="tertiary"]:disabled:hover {{background: none; border: 0;
  color: #94a3b8; text-decoration: none; cursor: not-allowed;}}
.cid-field-error {{color: #b91c1c; font-size: 14px; text-align: center; margin-top: -4px;}}
.st-key-upload_box [data-testid="stFileUploaderDropzone"] {{flex-direction: column;
  align-items: center; justify-content: center; gap: 12px; text-align: center;}}
.st-key-upload_box [data-testid="stFileUploaderDropzoneInstructions"] {{margin: 0;
  justify-content: center; text-align: center;}}
div.stButton > button:disabled, div.stButton > button:disabled:hover {{background: #e2e8f0;
  border-color: #e2e8f0; color: #94a3b8;}}
[data-testid="stMetricValue"] {{font-size: 20px; font-weight: 700; color: {INK};}}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * {{
  white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; overflow-wrap: anywhere !important;
  word-break: break-all;}}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {{
  white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important;}}
[data-testid="stTable"] {{overflow-x: auto;}}
</style>
"""
# The upload mark of the drop box: a tray with an arrow up (15 Dec 2026).
UPLOAD_ICON = (
    '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="' + BLUE + '"'
    ' stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M17 8l-5-5-5 5"/>'
    '<path d="M12 3v12"/></svg>'
)
# The build mark: a file, an arrow over it and its dashed copy with lines (15 Dec 2026).
BUILD_ICON = (
    '<svg width="44" height="40" viewBox="0 0 44 40" fill="none" stroke="' + INK + '"'
    ' stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M4 12h11l5 5v19H4z"/><path d="M15 12v5h5"/>'
    '<path d="M24 12h11l5 5v19H24z" stroke-dasharray="3 2.5"/>'
    '<path d="M28 21h8M28 25h8M28 29h8M28 33h6"/>'
    '<path d="M12 8c4-6 14-7 20-1"/><path d="M33 3l-1 4-4-1"/></svg>'
)
LOGO = (
    '<svg width="28" height="28" viewBox="0 0 28 28" fill="none" stroke="#93c5fd"'
    ' stroke-width="2" aria-hidden="true"><rect x="3" y="15" width="5" height="9" rx="1"/>'
    '<rect x="11.5" y="9" width="5" height="15" rx="1"/>'
    '<rect x="20" y="4" width="5" height="20" rx="1"/></svg>'
)
TICK = (
    '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="' + BLUE + '"'
    ' stroke-width="3" aria-hidden="true"><path d="M5 12l5 5 9-10"/></svg>'
)


def _server_is_local() -> bool:
    return st.get_option("server.address") == "127.0.0.1" and not st.get_option(
        "browser.gatherUsageStats"
    )


def _refusal(exc: Exception) -> str:
    """The text shown when a step stops.

    A refusal of the viewer or the pipeline shows its own message. Any other error shows
    its type only: its message could hold a data value, and nothing is written to the
    terminal either.

    Basis: UI-5; UI-10; 3.3.3.
    """
    if isinstance(exc, source.DemoRefused | ClvError):
        return exc.message
    return (
        f"The step stopped with {type(exc).__name__}."
        " Only the type of the error is shown, not its message."
    )


def _chrome(
    banner: str = BANNER, lead: str = BANNER_LEAD, right: str = APP_RIGHT
) -> DeltaGenerator:
    """Draw the top bar and the banner, and return an empty slot for the step bar and title.

    The top bar names the app and labels it a demo viewer (UI-1). Every banner leads with
    "Demo only." and says one plain sentence (asked by Ecie on 16 Dec 2026). The slot is
    filled by `_head` once the page knows whether its run succeeded or failed. `right` is the
    top bar's right text: the Stage 2 page names its recorded report there (15 Dec 2026). All
    HTML here is fixed text.

    Basis: UI-1; UI-8; UI-9 (system fonts, no outside call).
    """
    st.markdown(
        f'{STYLE}<div class="cid-topbar"><div class="cid-brand">{LOGO}'
        f'<span class="cid-name">{APP_NAME}</span><span class="cid-pill">{APP_PILL}</span></div>'
        f'<span class="cid-right">{right}</span></div>',
        unsafe_allow_html=True,
    )
    with st.container(key="banner"):
        st.warning(lead + banner)
    return st.empty()


def _head(
    slot: DeltaGenerator,
    step: str,
    title: str,
    states: tuple[str, str, str] | None,
    *,
    links: Callable[[], None] | None = None,
    back: Callable[[], None] | None = None,
    tag: str = "",
) -> None:
    """Fill the slot of `_chrome`: the step bar when `states` is given, then the page title.

    `tag` is fixed text right after the title, in blue at the title's size: the data
    the page is from (asked by Ecie on 15 Dec 2026).

    `links` draws the small text links at the top right of the title (the other ingestion and
    Seller results); `back` draws "← Back to step 1" right above the title.

    The page's step line ("Step 3 of 3 · Results report") is no longer shown: the step bar
    says the same (asked by Ecie on 15 Dec 2026). It stays in the page for a screen reader.

    Each of STEPS is "current", "done", "todo" or "failed". Step 2 is never shown as running:
    `stage1.pipeline.run` is one call with no progress, so the bar shows it done only after the
    run, from its report (3.3.5). The Seller results page passes no states: it is outside the
    flow. All HTML here is fixed text.

    Basis: UI-5; UI-11.
    """
    with slot.container():
        if states is not None:
            _steps(states)
        if back is not None:
            back()
        mark = f'<span class="cid-title-tag">{tag}</span>' if tag else ""
        heading = f'<p class="cid-kicker">{step}</p><div class="cid-title">{title}{mark}</div>'
        if links is None:
            st.markdown(heading, unsafe_allow_html=True)
        else:
            left, right = st.columns([3, 1.2], vertical_alignment="bottom")
            left.markdown(heading, unsafe_allow_html=True)
            with right, st.container(key="switch"):
                links()


def _steps(states: tuple[str, str, str]) -> None:
    items: list[str] = []
    for i, (label, state) in enumerate(zip(STEPS, states, strict=True)):
        if i:
            on = " cid-on" if state in ("done", "current") else ""
            items.append(f'<li class="cid-bar{on}" aria-hidden="true"></li>')
        mark = {"done": TICK, "failed": "!"}.get(state, str(i + 1))
        text = f"{label} · failed" if state == "failed" else label
        current = ' aria-current="step"' if state in ("current", "failed") else ""
        items.append(
            f'<li class="cid-{state}"{current}><span class="cid-dot">{mark}</span>'
            f"<span>{text}</span></li>"
        )
    st.markdown(
        f'<nav class="cid-steps" aria-label="Pipeline steps"><ol>{"".join(items)}</ol></nav>',
        unsafe_allow_html=True,
    )


def _build_box() -> None:
    """The build card of step 1: the seed and its one button, "Build synthetic dataset".

    The card takes no file and runs nothing itself: the build button opens the Pipeline run page,
    which builds the export and runs Stage 1 there (UI-3). The results open from that page only,
    after the run, so step 1 offers no results button. Nothing on this page is shown as done.

    Basis: UI-3; UI-5; UI-8.
    """
    with st.container(key="build_box"):
        st.markdown(
            f'<div class="cid-build">{BUILD_ICON}<div class="cid-build-title">{BUILD_LABEL}'
            "</div></div>",
            unsafe_allow_html=True,
        )
        seed_col, _gap, build_col = st.columns([1.1, 2.3, 1.5], vertical_alignment="bottom")
        with seed_col:
            seed = st.number_input(
                "Builder seed", min_value=0, value=source.DEFAULT_BUILD_SEED, step=1, key="seed"
            )
        with build_col:
            if st.button(BUILD_LABEL, key="build", type="primary", use_container_width=True):
                st.session_state["pending"] = {"kind": "synthetic", "seed": int(seed)}
                st.session_state["mode"] = "synthetic"
                st.session_state["step"] = 5
                st.rerun()


def _mode() -> str:
    """ "synthetic" or "upload": which ingestion the run and results pages belong to."""
    return st.session_state.get("mode", "synthetic")


def _ingest_step() -> int:
    """The page of step 1 for the current mode: the build card or the upload card."""
    return 4 if _mode() == "upload" else 1


def _public_upload() -> bool:
    """Whether the upload of this session is a public dataset (UI-15), not a seller export."""
    return bool(st.session_state.get("upload_public"))


def _upload_banner(public_dataset: bool) -> str:
    return PUBLIC_BANNER if public_dataset else UPLOAD_BANNER


def _page_banner() -> tuple[str, str]:
    """The banner and its lead, "Demo only." on every page (asked by Ecie on 16 Dec 2026)."""
    if _mode() == "upload":
        return _upload_banner(_public_upload()), BANNER_LEAD
    return BANNER, BANNER_LEAD


def _upload_first() -> tuple[str, str]:
    return PUBLIC_FIRST if _public_upload() else UPLOAD_FIRST


def _step_labels() -> list[str]:
    """The six step labels; the first is the build or the upload, the rest are Stage 1's."""
    first = _upload_first()[0] if _mode() == "upload" else PROGRESS_STEPS[0][1]
    return [first] + [label for _key, label in PROGRESS_STEPS[1:]]


def _mode_view() -> tuple[dict[str, object] | None, dict[str, object] | None]:
    """The report to show and, for an upload, its seller view with the hashed customers.

    The synthetic mode reads the newest succeeded run of `synthetic` (UI-5); the upload mode
    reads the newest upload run of the dataset uploaded in this session, read-only (UI-11).
    """
    if _mode() != "upload":
        return _newest_report(), None
    shown = st.session_state.get("uploaded")
    if not shown:
        return None, None
    try:
        view = public.public_view(shown) if _public_upload() else local.seller_view(shown)
    except Exception as exc:  # noqa: BLE001
        st.error(_refusal(exc))
        return None, None
    return view["report"], view


# (badge class, word) of each step state.
STEP_BADGES = {
    "done": ("cid-state cid-state-done", "Done"),
    "running": ("cid-badge cid-badge-run", "Running"),
    "waiting": ("cid-state cid-state-wait", "Waiting"),
    "failed": ("cid-state cid-state-fail", "Failed"),
}


def _step_rows(
    states: list[str],
    details: list[tuple[str, str | None]] | None = None,
    *,
    rules: list[str] | None = None,
    error: tuple[str, str] | None = None,
    hash_state: str | None = None,
    counts: dict[str, tuple[int, int]] | None = None,
    r4_line: str | None = None,
    openings: Callable[[str], None] | None = None,
) -> None:
    """The six steps, one row each, drawn the same way while the run goes on and after it.

    Each row has three columns of fixed width: the dot (its number, a tick, or "!"), the text
    and the badge at the right edge, all aligned to the top, so the dot and the badge sit on the
    line of the step's name. The text is the step's name and, after a succeeded run, " · " and
    its value from the report (`details`), blue, with the report field in an info mark
    after it (15 Dec 2026), so a row is one line in every state. The dot and the badge are
    fixed HTML; the value is escaped (UI-5). Under the cleaning step the five rules follow
    as sub-steps, each with its own state (`rules`, from `Progress.rule_states`; all done after
    a succeeded run), in smaller rows with no line between them. Each rule that has ended shows
    its count (`counts`), and R4 its second line (`r4_line`), as `_rule_rows` says. Under the
    reading step one sub-step, "Hash usernames", is drawn like a rule row, in the state of
    `hash_state` (`Progress.hash_state`; done after a succeeded run).

    `error`, after a failed run, is the title and the refusal: they are shown as plain text
    under the failed step, or under the rules when cleaning failed (`_step_error`).

    `openings`, after a succeeded run, draws under each row, the hash sub-step and each rule row
    the trace files of the run that belong to it (`tracepage.step_openings`), by the row's key.

    Basis: UI-5; UI-14; UI-17; UI-21 (1) to (3).
    """
    for i, (label, state) in enumerate(zip(_step_labels(), states, strict=True)):
        line, field = details[i] if details is not None else (None, None)
        mark = {"done": TICK, "failed": "!"}.get(state, str(i + 1))
        css, word = STEP_BADGES[state]
        dot, text, badge = st.columns([0.04, 0.82, 0.14], gap="small", vertical_alignment="top")
        with dot:
            st.markdown(
                f'<div class="cid-row-dot cid-live-{state}"><span class="cid-dot">{mark}</span>'
                "</div>",
                unsafe_allow_html=True,
            )
        with text:
            name = f":gray[{label}]" if state == "waiting" else f"**{label}**"
            st.markdown(_step_text(name, line, field), unsafe_allow_html=True)
            if PROGRESS_STEPS[i][0] != "clean" and error is not None and state == "failed":
                _step_error(*error)
        with badge:
            st.markdown(
                f'<div class="cid-row-badge"><span class="{css}">{word}</span></div>',
                unsafe_allow_html=True,
            )
        if openings is not None:
            openings(PROGRESS_STEPS[i][0])
        if PROGRESS_STEPS[i][0] == "read":
            _hash_row(hash_state or state)
            if openings is not None:
                openings("hash")
        if PROGRESS_STEPS[i][0] == "clean":
            _rule_rows(rules or ["waiting"] * len(RULE_NAMES), counts, r4_line, openings)
            if error is not None and state == "failed":
                with st.container(key="step_error_clean"):
                    _step_error(*error)


def _step_text(name: str, line: str | None, field: str | None) -> str:
    """A step's name, then " · " and its text. A value read from the report (a step with a
    field) is blue, as the data name after the Results report title, and its field is
    the info mark after it (asked by Ecie on 15 Dec 2026). The value is escaped, so no report
    value is placed in HTML as markup (UI-5)."""
    if line is None:
        return name
    if field is None:
        return f"{name} · {html.escape(line, quote=False)}"
    return (
        f'{name} · <span class="cid-val">{html.escape(line, quote=False)}</span>'
        f"{_info(f'source: {field}')}"
    )


def _step_error(title: str, message: str) -> None:
    """The reason a run failed, as text under the failed step: the title in red, then the
    refusal as the pipeline words it, in near-black (`INK`).

    Both lines are one HTML block, so no Streamlit gap sits between them and both are the
    same size; the refusal, which is not fixed text, is HTML-escaped first. Streamlit pulls a
    markdown block up by 1rem at its foot, meant for a paragraph's margin; the block has no
    paragraph, so `.cid-step-err` keeps a 1rem bottom margin, or the refusal would run into
    the line under the step. No error code is
    shown: the pipeline has none. For a local
    dataset the refusal names dates only, never a file (SD-110, UI-12). Asked by Ecie on
    14 December 2026, in place of the red error card.

    Basis: UI-5; UI-11; UI-12; SD-110.
    """
    st.markdown(
        f'<div class="cid-step-err"><div class="cid-step-err-title">{title}</div>'
        f'<div class="cid-step-err-text">{html.escape(message, quote=False)}</div></div>',
        unsafe_allow_html=True,
    )


# The mark of each rule state at the right edge: a green tick, three grey dots, the same dots
# pulsing while the rule runs, or "Failed" in bold red. Each says its state to a screen reader.
RULE_MARKS = {
    "done": ("cid-rule-tick", TICK.replace(BLUE, "#15803d").replace('"16"', '"20"')),
    "running": ("cid-rule-dots cid-rule-dots-run", "<span>.</span><span>.</span><span>.</span>"),
    "waiting": ("cid-rule-dots", "..."),
    "failed": ("cid-state cid-state-fail", "Failed"),
}
RULE_STATE_WORDS = {"done": "Done", "running": "Running", "waiting": "Waiting", "failed": "Failed"}


def _rule_rows(
    states: list[str],
    counts: dict[str, tuple[int, int]] | None = None,
    r4_line: str | None = None,
    openings: Callable[[str], None] | None = None,
) -> None:
    """The five rules under the cleaning step, one row each, indented: name, words, state.

    The names and words are fixed text (`RULE_WORDS`), so they may sit in HTML; the class
    `cid-rule` lets the CSS draw these rows without the line between steps. The state is a mark,
    not a word (`RULE_MARKS`). The cleaning step's field is the info mark after its value.

    A rule that has ended shows "removed X of Y" after its words, from `counts` (the two numbers
    of its log line, or the report's `cleaning_ledger` after a succeeded run); a rule with no
    count shows none. Under R4, `r4_line`, when given, is its second line on the whole orders it
    removes. The counts are integers, written with a thousands comma, and no other value
    reaches the HTML. `openings`, when given, draws each rule's trace files under its row.

    Basis: UI-17; UI-21 (2) and (3).
    """
    for rule, state in zip(RULE_NAMES, states, strict=True):
        count = (counts or {}).get(rule) if state == "done" else None
        more = r4_line if rule == R4_RULE else None
        _sub_row(rule, RULE_WORDS[rule], state, last=rule == RULE_NAMES[-1], count=count, more=more)
        if openings is not None:
            openings(rule)


def _hash_row(state: str) -> None:
    """The "Hash usernames" sub-step under the reading step, drawn like a rule row.

    It closes the reading step with the line between steps, as R5 closes the cleaning step.

    Basis: UI-17 (1) as UI-21 (1) changes it.
    """
    _sub_row(HASH_LABEL, HASH_WORDS, state, last=True)


def _sub_row(
    name: str,
    words: str,
    state: str,
    *,
    last: bool,
    count: tuple[int, int] | None = None,
    more: str | None = None,
) -> None:
    """One sub-step row: fixed name and words, an optional count and second line, the mark."""
    css, mark = RULE_MARKS[state]
    end = " cid-rule-last" if last else ""
    shown = ""
    if count is not None:
        removed, rows_in = count
        text = REMOVED_TEXT.format(removed=f"{int(removed):,}", rows_in=f"{int(rows_in):,}")
        shown = f'<span class="cid-rule-count">{text}</span>'
    second = "" if more is None else f'<div class="cid-rule-more">{html.escape(more)}</div>'
    dot, cell, badge = st.columns([0.04, 0.82, 0.14], gap="small", vertical_alignment="center")
    with dot:
        # The column is drawn empty on purpose: with no element in it, a step's dot that an
        # earlier pass drew in the same place stayed beside the rule (seen beside R2; Ecie,
        # 27 Dec 2026).
        st.empty()
    with cell:
        st.markdown(
            f'<div class="cid-rule cid-rule-{state}{end}">'
            f'<span class="cid-rule-name">{name}</span>'
            f'<span class="cid-rule-words">{words}</span>{shown}</div>{second}',
            unsafe_allow_html=True,
        )
    with badge:
        st.markdown(
            f'<div class="cid-row-badge cid-rule-badge{end}"><span class="cid-rule-mark {css}"'
            f' role="img" aria-label="{RULE_STATE_WORDS[state]}">{mark}</span></div>',
            unsafe_allow_html=True,
        )


def _r4_line(orders: tuple[int, int] | int | None, *, from_report: bool) -> str | None:
    """R4's second line, or None when no whole order was removed (UI-21 (2)).

    While a run goes on, and after a failed one, `orders` is (orders, lines) of the line that
    logs them; after a succeeded run it is `extras.r4_orders_removed`, which holds no line count.
    """
    if from_report:
        if not isinstance(orders, int) or orders <= 0:
            return None
        return R4_REPORT_TEXT.format(orders=f"{orders:,}")
    if not isinstance(orders, tuple):
        return None
    n, lines = orders
    return R4_MORE_TEXT.format(lines=f"{lines:,}", orders=f"{n:,}")


def _details(report: dict[str, object]) -> list[tuple[str, str | None]]:
    """Each step's text after a succeeded run, with its value from the report, and its field.

    Two steps have no report value and say so in words: the build or upload writes the export,
    and the post-run checks all passed, since a run whose check fails is never marked succeeded.

    Basis: UI-5; T1.26; `stage1/pipeline.py` (`run`).
    """
    ledger = report.get("cleaning_ledger")
    last = ledger[-1] if isinstance(ledger, list) and ledger else {}
    kept = figures.shown(last.get("rows_out")) if isinstance(last, dict) else figures.MISSING
    first = _upload_first()[1] if _mode() == "upload" else "the made-up export is written"
    values = {
        "build": (None, first, None),
        "read": (figures.shown(figures.value_at(report, "raw_rows")), "rows read", "raw_rows"),
        "clean": (kept, "rows kept after R1 to R5", "cleaning_ledger[].rows_out"),
        "splits": (
            figures.shown(figures.value_at(report, "dataset.L")),
            "complete months",
            "dataset.L",
        ),
        "report": (figures.shown(figures.value_at(report, "run.run_id")), "run", "run.run_id"),
        "checks": (None, "every post-run check passed; the run is marked succeeded", None),
    }
    out: list[tuple[str, str | None]] = []
    for key, _label in PROGRESS_STEPS:
        value, what, field = values[key]
        out.append((what if value is None else f"{value} {what}", field))
    return out


def _done_steps(report: dict[str, object]) -> None:
    """The six steps of a succeeded run, each done, with its value and field (UI-5).

    Each rule's count and R4's second line come from the report only (`report_counts`), so a
    rerun of the page shows what the end of the live run showed (UI-21 (2)). Each row opens
    the trace files of the report's run that belong to it (`_trace_openings`, UI-21 (3)).
    """
    counts, orders = report_counts(report)
    _step_rows(
        ["done"] * len(PROGRESS_STEPS),
        _details(report),
        rules=["done"] * len(RULE_NAMES),
        hash_state="done",
        counts=counts,
        r4_line=_r4_line(orders, from_report=True),
        openings=_trace_openings(report),
    )


def _trace_dataset() -> str | None:
    """The dataset of the session: `synthetic`, or the dataset uploaded in this session."""
    if _mode() == "upload":
        return st.session_state.get("uploaded") or None
    return source.DATASET_ID


def _trace_openings(report: dict[str, object]) -> Callable[[str], None] | None:
    """The trace files under each row of the run page, for the run of `report`.

    `report` is the report of the newest succeeded run of the session's dataset (UI-5), so its
    run ID is the only one whose files are drawn. A trace that failed when the viewer wrote it
    after that run shows its reason, kept in the session for that run (UI-21 (3)). UI-21 (3)
    gives `export` to the Build row, so after an upload the first row, Upload, opens nothing.
    """
    upload = _mode() == "upload"
    dataset = _trace_dataset()
    run = report.get("run")
    run_id = run.get("run_id") if isinstance(run, dict) else None
    if dataset is None or not isinstance(run_id, str):
        return None
    try:
        cfg = tracepage.session_config(dataset)
    except Exception as exc:  # noqa: BLE001
        st.error(_refusal(exc))
        return None
    kept = st.session_state.get("trace_failed")
    failed = kept[1] if kept is not None and kept[0] == (dataset, run_id) else {}

    def openings(row: str) -> None:
        if upload and row == "build":  # the Upload row shares the key of the Build row
            return
        tracepage.step_openings(cfg, run_id, row, failed)

    return openings


def _write_traces(run_id: str) -> None:
    """After a succeeded synthetic run, write the trace file of each of its Stage 1 steps.

    Called once the run's log lines are no longer listened to, so the trace's own replay of the
    rules ticks nothing on the page. A trace that fails is kept, with its reason, for the rows
    of that run; the run stays succeeded (UI-21 (3); SD-126 point 7).
    """
    steps = tracepage.stage1_steps()
    with st.spinner(TRACE_WRITING):
        try:
            cfg = source.dataset_config(source.DATASET_ID)
            written = tracepage.write_run_traces(cfg, steps)
        except Exception as exc:  # noqa: BLE001
            written = dict.fromkeys(steps, _refusal(exc))
    failed = {step: reason for step, reason in written.items() if reason is not None}
    st.session_state["trace_failed"] = ((source.DATASET_ID, run_id), failed)


def _sample_card(report: dict[str, object]) -> None:
    """The "Before and after Stage 1" card under the steps of a succeeded synthetic or public run.

    Five consecutive rows of the export the newest run read, from a place chosen at random once
    per session and again by "Show 5 other rows", and the `line_item` rows of the same orders
    in the main file, each customer key cut to 12 characters (`source.sample_rows`). Each row
    of the export says where its order is after Stage 1: kept, removed by R1 to R5, or in the
    sealed file, which is not opened. After a seller upload no raw row is shown (UI-11). The
    tables are static (`st.table`); every value goes through the table, never into
    HTML.

    After a public upload (UI-16) the card shows five rows of the uploaded published file and
    the lines of the same invoices and stock codes, read by `public.sample_rows`, which streams
    the workbook up to those rows; the sample is kept in the session until another pick or run,
    so a rerun does not read the workbook again.

    An order the card marks "removed by R1 to R5" is named by the rules that removed it, when
    the run's R1 to R5 trace files allow it (`_card_rows`, UI-21 (5) and (6)).

    Basis: UI-5; UI-7; UI-11; UI-13; UI-16; UI-21 (5) and (6).
    """
    dataset = None
    if _mode() == "upload":
        dataset = st.session_state.get("uploaded")
        if not _public_upload() or dataset not in public.PUBLIC_SAMPLES:
            return
    if "sample_pick" not in st.session_state:
        st.session_state["sample_pick"] = random.randrange(2**31)  # noqa: S311  # not a secret
    pick = st.session_state["sample_pick"]
    with st.container(key="sample"):
        _card_title(SAMPLE_TITLE, SAMPLE_TEXT if dataset is None else SAMPLE_TEXT_PUBLIC)
        try:
            sample = _sample(dataset, pick, str(report["run"]["run_id"]))  # type: ignore[index]
        except Exception as exc:  # noqa: BLE001
            st.error(_refusal(exc))
            return
        if sample is None:
            return
        last = sample.first_row + len(sample.raw) - 1
        sheet = "" if sample.sheet is None else f", sheet {sample.sheet}"
        _sub_title(
            SAMPLE_BEFORE if dataset is None else SAMPLE_BEFORE_PUBLIC,
            f"source: {sample.file}{sheet}, rows {sample.first_row} to {last}, the export run"
            f" {sample.run_id} read",
        )
        _table(pd.DataFrame(_card_rows(sample, dataset, report)), raw=True)
        cutoff = ""
        if sample.cutoff is not None:
            cutoff = (
                f"; rows dated after {sample.cutoff} go to the sealed file unless R1 to R5"
                " removed them"
            )
        lines = ""
        if dataset is not None:
            lines = f"; {sample.clean_total} lines of these invoices in all"
        _sub_title(
            SAMPLE_AFTER if dataset is None else SAMPLE_AFTER_PUBLIC,
            f"source: line_item of the main file, read-only{cutoff}{lines}",
        )
        headings = {
            **SAMPLE_HEADINGS,
            "line_net_value": (
                f"line_net_value ({source.MINOR_UNITS.get(sample.currency, 'minor units')})"
            ),
        }
        if sample.clean:
            _table(pd.DataFrame(sample.clean).rename(columns=headings))
        else:
            what = "orders" if dataset is None else "lines"
            if sample.cutoff is not None:
                st.write(SAMPLE_NONE_CUTOFF.format(what=what, cutoff=sample.cutoff))
            else:
                st.write(SAMPLE_NONE if dataset is None else SAMPLE_NONE_PUBLIC)
        _gap, again = st.columns([3, 1.3])
        with again:
            if st.button(SAMPLE_AGAIN, key="sample_again"):
                st.session_state["sample_pick"] = random.randrange(2**31)  # noqa: S311
                st.rerun()


def _card_rows(
    sample: source.Sample, dataset: str | None, report: dict[str, object]
) -> list[dict[str, str]]:
    """The sample's export rows, with the rules named where the run's trace files allow it.

    Only a row marked `source.REMOVED` changes, and only when `tracepage.removed_by` finds its
    order in the removed tables of the run's five R1 to R5 trace files, all whole and matching
    the report's `cleaning_ledger`; otherwise it keeps "removed by R1 to R5". A kept order and
    one dated after the cutoff keep their words. The sample itself is not changed.

    Basis: UI-21 (5) and (6); UI-13; UI-16.
    """
    rows = [dict(row) for row in sample.raw]
    if not any(row.get(source.AFTER_COLUMN) == source.REMOVED for row in rows):
        return rows
    columns = source.SYNTHETIC_SAMPLE if dataset is None else public.PUBLIC_SAMPLES[dataset]
    ledger = report.get("cleaning_ledger")
    try:
        cfg = tracepage.session_config(dataset or source.DATASET_ID)
        named = tracepage.removed_by(
            cfg,
            sample.run_id,
            ledger if isinstance(ledger, list) else [],
            [row[columns.order] for row in rows],
        )
    except Exception:  # noqa: BLE001  # the card then keeps its words (UI-21 (6))
        named = None
    for row in rows:
        rules = (named or {}).get(row[columns.order].strip())
        if row.get(source.AFTER_COLUMN) == source.REMOVED and rules:
            row[source.AFTER_COLUMN] = tracepage.removed_words(rules)
    return rows


def _sample(dataset: str | None, pick: int, run_id: str) -> source.Sample | None:
    """The sample of the newest run, kept in the session so a redraw does not read it again.

    Reading it opens the export, which took seconds on each redraw and left the page before
    greyed on the screen. A public sample is kept for its dataset and pick, and a new run
    drops it. A synthetic one is kept for its pick, its run and the state of the export
    files, so a rebuilt or changed export is read and checked again.

    Basis: UI-13; UI-16; SD-113.
    """
    key: tuple[object, ...] = (dataset, pick)
    if dataset is None:
        key = (dataset, pick, run_id, source.export_state())
    kept = st.session_state.get("sample_kept")
    if kept is not None and kept[0] == key:
        return kept[1]
    if dataset is None:
        sample = source.sample_rows(pick)
    else:
        with st.spinner(SAMPLE_READING):
            sample = public.sample_rows(dataset, pick)
    st.session_state["sample_kept"] = (key, sample)
    return sample


def _back_run() -> None:
    """ "Back to step 1" above the title of the Pipeline run page, once no run is going on."""
    if st.button(BACK_LABEL, key="back_run", type="tertiary"):
        st.session_state["step"] = _ingest_step()
        st.rerun()


def _back_wait() -> None:
    """The same link, greyed and not clickable while the run goes on: a click would stop it."""
    st.button(BACK_LABEL, key="back_wait", type="tertiary", disabled=True)


def _run_actions(*, can_open: bool) -> None:
    """The bottom-right buttons of the Pipeline run page after a run: "Open data trace" and
    "Open results report"."""
    if not can_open:
        return
    _gap, trace, action = st.columns([1.7, 1.3, 1.3])
    with trace:
        if st.button(OPEN_TRACE, key="open_trace", use_container_width=True):
            st.session_state["step"] = 7
            st.rerun()
    with action:
        if st.button(OPEN_REPORT, key="open_results", type="primary", use_container_width=True):
            st.session_state["step"] = 2
            st.rerun()


def _step_run(name_page: Callable[[], None]) -> None:
    """Step 2, Pipeline run: build or take the upload, run Stage 1, tick each step as it ends.

    Step 1 leaves its pending work in the session: the seed of a synthetic build, or the dataset
    and the file bytes of an upload. This page takes it once, so a rerun never runs again. Each
    step is marked done when the pipeline logs that it ended (`progress`). While the run goes on,
    each rule row shows the two numbers of its own log line and R4 the two of its whole-order
    line; every other number appears only after the run, read from its report, which then gives
    the rule counts too (UI-21 (2)). A failed run keeps the counts it logged. An upload waits
    at the custodian guard in the terminal during its first step (UI-11). A refusal marks the
    running step failed and shows its reason under that step (`_step_error`); a refusal before
    the export was written marks step 1, "Ingest file", failed.
    Opened without pending work, the page shows the steps of the newest succeeded run of the
    mode, or says there is none. After a succeeded synthetic run, and once the `listening`
    block has closed, the trace file of each Stage 1 step is written (`_write_traces`), and each
    row opens the trace files of the run (UI-21 (3)). `name_page` writes the page's name into
    the address; it is called only when a run made here has succeeded and the page shows it, so
    a refresh before that never brings back an older run in its place. A click while the
    finished page is still being drawn starts the script again, without pending work; `NAME_DUE`
    stays in the session until then, so that redraw names the page.

    Basis: UI-3; UI-5; UI-8; UI-11; UI-12; UI-21 (2) and (3); UI-25 (3); SD-126 point 7; 3.3.5.
    """
    banner, lead = _page_banner()
    slot = _chrome(banner, lead=lead)
    pending = st.session_state.pop("pending", None)
    if pending is None:
        report, _view = _mode_view()
        _head(
            slot,
            STEP_RUN,
            RUN_PAGE_TITLE,
            ("done", "done" if report else "current", "todo"),
            back=_back_run,
        )
        if report is None:
            st.info(NO_RUN)
        else:
            with st.container(key="run_steps"):
                shown = (
                    st.session_state.get("uploaded") if _mode() == "upload" else None
                ) or source.DATASET_ID
                _card_title(RUN_CARD_TITLE, RUN_DONE_TEXT.format(dataset=html.escape(str(shown))))
                # The rows sit where the end of the live run drew them: an empty slot, the rows,
                # an empty slot. Laid out otherwise, the first rerun after a run (opening a
                # trace) matched the new rows to the old slots, and the greyed page showed the
                # traces side by side until the rerun ended (Ecie, 27 Dec 2026).
                st.empty()
                with st.empty().container():
                    _done_steps(report)
                st.empty()
            _sample_card(report)
        _run_actions(can_open=report is not None)
        if report is not None:
            _name_when_due(name_page)
        return
    _head(slot, STEP_RUN, RUN_PAGE_TITLE, ("done", "current", "todo"), back=_back_wait)
    st.session_state.pop("sample_kept", None)  # a new run: its rows are read again (UI-16)
    st.session_state.pop(NAME_DUE, None)
    # A build and an upload both start here, so a new run locks Stage 2 again until "Proceed
    # to Stage 2" is pressed on its results (UI-18).
    st.session_state["stage2_open"] = False
    upload = pending["kind"] == "upload"
    if upload and not _public_upload():
        st.info(UPLOAD_WAIT)
    progress = Progress()
    with st.container(key="run_steps"):
        _card_title(RUN_CARD_TITLE, RUN_LIVE_TEXT)
        live = st.empty()
        # Streamlit keeps the elements of the page before, greyed, until this run writes over
        # them; the upload card's Start sat in the slots below the steps for the whole run. Two
        # empty slots write over them at once (asked by Ecie on 16 Dec 2026). The first of them
        # takes the finished rows.
        finished = st.empty()
        st.empty()

    failure: tuple[str, str] | None = None

    def show() -> None:
        with live.container():
            _step_rows(
                progress.states(),
                rules=progress.rule_states(),
                error=failure,
                hash_state=progress.hash_state(),
                counts=progress.counts,
                r4_line=_r4_line(progress.r4_orders, from_report=False),
            )

    def first_done() -> None:
        progress.end(0)
        show()

    show()
    try:
        with listening(progress, show):
            if upload:
                st.session_state.pop("uploaded", None)
                ingest = public.ingest_public if _public_upload() else local.ingest_upload
                outcome = ingest(pending["dataset"], pending["files"], on_written=first_done)
                st.session_state["uploaded"] = pending["dataset"]
            else:
                outcome = source.build_and_run(pending["seed"], on_built=first_done)
    except Exception as exc:  # noqa: BLE001
        progress.failed = True
        failure = (UPLOAD_FAILED_TITLE if upload else BUILD_FAILED_TITLE, _refusal(exc))
        show()
        # Before the export was written the ingestion itself failed, as in the mock-up.
        states = ("failed", "todo", "todo") if progress.done == 0 else ("done", "failed", "todo")
        _head(slot, STEP_RUN, RUN_PAGE_TITLE, states, back=_back_run)
        _run_actions(can_open=False)
        return
    st.session_state[NAME_DUE] = True
    progress.end(len(PROGRESS_STEPS) - 1)  # the post-run checks, held like every step
    show()
    if not upload:  # the listening block has closed: the trace replays no line onto the page
        _write_traces(outcome.run_id)
    name = pending["dataset"] if upload else source.DATASET_ID
    done = f"Stage 1 run {outcome.run_id} of {name} {outcome.status}."
    report, _view = _mode_view()
    if report is not None:
        # Drawn in a new slot: a closed trace expander draws nothing, so over the live rows it
        # would keep what a row left at its place, and show it for a moment when opened. The live
        # rows go only after it is drawn: with neither on the page, the page is for a moment no
        # longer than the window, and the browser takes a reader who scrolled down to the top.
        with finished.container():
            _done_steps(report)
            st.markdown(
                f'<div class="cid-run-done">{html.escape(done, quote=False)}</div>',
                unsafe_allow_html=True,
            )
        live.empty()
        _sample_card(report)
    else:
        st.success(done)
    _head(
        slot,
        STEP_RUN,
        RUN_PAGE_TITLE,
        ("done", "done", "todo"),
        back=_back_run,
    )
    _run_actions(can_open=report is not None)
    if report is not None:
        _name_when_due(name_page)


def _name_when_due(name_page: Callable[[], None]) -> None:
    """Name the run page once, after a run made in this session has succeeded.

    Basis: UI-25 (3).
    """
    if NAME_DUE in st.session_state:
        name_page()
        del st.session_state[NAME_DUE]


def _newest_report() -> dict[str, object] | None:
    try:
        return source.newest_report()
    except Exception as exc:  # noqa: BLE001
        st.error(_refusal(exc))
        return None


def _step_build() -> None:
    """Step 1, Ingestion: the build card only; step 1 is current and nothing is shown as done.

    Basis: UI-3; UI-5; UI-8.
    """

    def links() -> None:
        _newest_run_button()
        _upload_button()
        _seller_button("seller_from_build")

    _head(_chrome(), STEP_BUILD, BUILD_TITLE, ("current", "todo", "todo"), links=links)
    _build_box()


def _is_custodian() -> bool:
    return os.environ.get(CUSTODIAN_ENV) == "1"


def _has_extract() -> bool:
    try:
        return bool(local.extract_names())
    except Exception:  # noqa: BLE001
        return False


def _seller_button(key: str) -> None:
    """Open the Seller results page, shown only when the folder holds an extract (UI-10).

    No rule asks for the button; without an extract the page could only say there is none.
    It does not depend on the custodian start: the presenting laptop may show an extract.
    """
    if _has_extract() and st.button(SELLER_LABEL, key=key, type="tertiary"):
        st.session_state["step"] = 3
        st.rerun()


def _stage2_dataset() -> str:
    """The dataset whose Stage 2 report the session shows: `synthetic` after a build, else the
    dataset uploaded in this session (asked by Ecie on 15 Dec 2026)."""
    if _mode() == "upload":
        return str(st.session_state.get("uploaded") or "")
    return "synthetic"


def _has_stage2() -> bool:
    """Whether the folder holds the Stage 2 copy of the session's dataset."""
    try:
        return _stage2_dataset() in stage2view.copy_names()
    except Exception:  # noqa: BLE001
        return False


def _newest_run_button() -> None:
    """Open the newest run of a frozen folder, which refuses a build.

    The run page draws it from the files of the run, and its buttons open the results report
    and the data trace. A folder that is not frozen shows no such link: step 1 there builds.

    Basis: UI-23 (11); UI-5.
    """
    if source.frozen_with_run() and st.button(NEWEST_LABEL, key="open_newest", type="tertiary"):
        st.session_state["mode"] = "synthetic"
        st.session_state["step"] = 5
        st.rerun()


def _upload_button() -> None:
    """Open the upload page, on every start: public datasets need no custodian (UI-15).

    A seller dataset is offered there on a custodian start only (UI-11).
    """
    if st.button(UPLOAD_LABEL, key="upload_page", type="tertiary"):
        st.session_state["step"] = 4
        st.rerun()


def _section(report: dict[str, object], block: str, title: str, text: str) -> None:
    """One report card: its title, a line on what it holds, and its figures as grey tiles.

    Each tile holds the value; its field is in the info mark beside its label (UI-5, amended
    on 15 Dec 2026).

    Basis: UI-5; figures.FIGURES.
    """
    _card_title(title, text)
    # The Run block holds long identifiers, so it keeps two columns.
    tiles = figures.figures(report, block)
    for i, column in _tile_rows(len(tiles), 2 if block == "Run" else 4):
        label, value, field = tiles[i]
        with column, st.container(key=f"tile_{block}_{i}"):
            st.metric(label, value, help=f"source: {field}")


def _tile_rows(count: int, per_row: int) -> list[tuple[int, DeltaGenerator]]:
    """A row of `per_row` columns for each `per_row` tiles, so a row's tiles line up and are
    as tall as its tallest (asked by Ecie on 15 Dec 2026); (tile number, column) in order."""
    out: list[tuple[int, DeltaGenerator]] = []
    for start in range(0, count, per_row):
        columns = st.columns(per_row)
        out += [(i, columns[i - start]) for i in range(start, min(start + per_row, count))]
    return out


def _card_title(title: str, text: str, source: str = "") -> None:
    """The fixed title and one-line text of a card; `source` goes into an info mark after the
    title, escaped by `_info`. No other report value goes into this HTML."""
    mark = _info(source) if source else ""
    st.markdown(
        f'<div class="cid-h2">{title}{mark}</div><div class="cid-section-text">{text}</div>',
        unsafe_allow_html=True,
    )


def _sub_title(title: str, source: str = "") -> None:
    """A table's title; `source`, its field in the report, is in the info mark after it (UI-5).

    The source is escaped, since the CDNOW gate's holds a run ID read from the database.
    """
    st.markdown(f'<div class="cid-h3">{title}{_info(source)}</div>', unsafe_allow_html=True)


def _info(source: str) -> str:
    """The info mark that shows `source` on hover or focus; nothing when there is none."""
    if not source:
        return ""
    return f'<span class="cid-info" tabindex="0" data-tip="{html.escape(source)}">i</span>'


def heading(name: str) -> str:
    """A column name as shown: underscores as spaces, a capital first letter, abbreviations in
    capitals (MAE, RMSE, TP, ID). A part in brackets, such as (t_x), keeps the report's symbol.
    """
    words, bracket, rest = name.partition(" (")
    shown = [w.upper() if w.lower() in HEADING_CAPITALS else w for w in words.split("_")]
    text = " ".join(shown)
    return text[:1].upper() + text[1:] + bracket + rest


def _table(
    frame: pd.DataFrame,
    *,
    column: str | None = None,
    best: dict[str, set[int]] | None = None,
    rows: set[int] | None = None,
    raw: bool = False,
) -> None:
    """A static table without the row index and with row lines only; the data is unchanged.

    The column names are shown through `heading`, except in a `raw` table, which keeps the
    uploaded file's own names.

    `st.table` is static, so its own headings sort nothing (UI-10); the customer tables are
    filtered and sorted before they reach it, by the control of `tablecontrol` (UI-24; PC-10),
    and the rows are drawn in the order given. `column` is a column marked in the
    banner's orange; `best` holds, per column, the rows whose value is marked as the best
    (asked by Ecie on 15 Dec 2026); `rows` are rows marked whole (16 Dec 2026). The marks are
    colours only; no value changes.
    """
    if not raw:
        names = {c: heading(str(c)) for c in frame.columns}
        frame = frame.rename(columns=names)
        column = names.get(column, column) if column is not None else None
        best = {names.get(k, k): v for k, v in (best or {}).items()}
    if column not in frame.columns and not any(best.values() if best else ()) and not rows:
        st.table(frame, hide_index=True, border="horizontal")
        return

    def paint(data: pd.DataFrame) -> pd.DataFrame:
        css = pd.DataFrame("", index=data.index, columns=data.columns)
        if column in css.columns:
            css[column] = f"background-color: {MARK_FILL};"
        for row in rows or ():
            css.loc[row, :] = f"background-color: {MARK_FILL};"
        for name, best_rows in (best or {}).items():
            for row in best_rows:
                css.loc[row, name] = f"background-color: {MARK_FILL}; font-weight: 700;"
        return css

    styler = frame.style.apply(paint, axis=None).hide(axis="index")
    if column in frame.columns:
        styler = styler.set_table_styles(
            [
                {
                    "selector": f"th.col{frame.columns.get_loc(column)}",
                    "props": [("background-color", MARK_HEAD)],
                }
            ]
        )
    st.table(styler, border="horizontal")


def _stage1_panel(report: dict[str, object], *, proceed: bool = False) -> None:
    """The Stage 1 report as cards: key figures, cleaning ledger, months and splits, run.

    Every value is a report field with its path under it; the tables are the report's lists,
    unchanged. The rule legend under the ledger is fixed text, not a value. With `proceed`,
    the header carries "Proceed to Stage 2" (the Results report with a Stage 2 copy). The
    page's source is the header's info mark.

    Basis: UI-5; UI-18; T1.26; `stage1/report.py`.
    """
    _stage_head(1, proceed=proceed, source=STAGE1_SOURCE)
    titles = {block: (title, text) for block, title, text in SECTIONS}
    with st.container(key="block_Counts"):
        _anchor("figures")
        _section(report, "Counts", *titles["Counts"])
    with st.container(key="block_Cleaning"):
        _anchor("ledger")
        _section(report, "Cleaning", *titles["Cleaning"])
        _sub_title("Rows removed by each rule", "source: cleaning_ledger[]")
        _table(pd.DataFrame(figures.rows(report.get("cleaning_ledger"), figures.LEDGER_COLUMNS)))
        st.markdown(RULE_LEGEND, unsafe_allow_html=True)
        statuses = figures.value_at(report, "extras.status_counts")
        if isinstance(statuses, dict):
            _sub_title("Order status counts", "source: extras.status_counts")
            _table(pd.DataFrame([{"status": k, "count": str(v)} for k, v in statuses.items()]))
    with st.container(key="block_Data"):
        _anchor("months")
        _section(report, "Data", *titles["Data"])
        _sub_title("Splits", "source: splits[]")
        split_rows = figures.rows(report.get("splits"), figures.SPLIT_COLUMNS)
        if split_rows:
            _table(pd.DataFrame(split_rows), column=SPLITS_MARKED)
        else:
            st.write("No split: the tier has no calibration window.")
    with st.container(key="block_Run"):
        _anchor("run")
        _section(report, "Run", *titles["Run"])


def _model_panel() -> None:
    """The "Later stages" card: the CDNOW gate table, then the model results not built yet.

    Fits, forecasts and segments are never shown in the viewer, so their tiles say so (UI-6).

    Basis: UI-6; 3.3.5.
    """
    with st.container(key="models"):
        _anchor("later")
        _card_title("Later stages", LATER_TEXT)
        try:
            gate = source.gate_rows()
        except source.DemoRefused as exc:
            _sub_title("CDNOW gate")
            st.info(exc.message)
        except Exception as exc:  # noqa: BLE001
            _sub_title("CDNOW gate")
            st.error(_refusal(exc))
        else:
            if gate is None:
                _sub_title("CDNOW gate")
                st.info(NO_GATE)
            else:
                run_id, rows = gate
                _sub_title(
                    "CDNOW gate",
                    f"source: gate_check of the pass require_gate accepts, run {run_id}",
                )
                table = [{k: figures.shown(v) for k, v in r.items()} for r in rows]
                _table(pd.DataFrame(table))
        for column, (name, text) in zip(st.columns(2), LATER_TILES, strict=True):
            with column:
                st.markdown(
                    f'<div class="cid-later"><div class="cid-later-head"><span class="cid-h3">'
                    f'{name}</span><span class="cid-badge cid-badge-grey">Not built yet</span>'
                    f"</div><p>{text} {NOT_BUILT}</p></div>",
                    unsafe_allow_html=True,
                )


def _anchor(name: str) -> None:
    """A fixed, empty target the sidebar links jump to; no value goes into it."""
    st.markdown(f'<div id="cid-{name}" class="cid-anchor"></div>', unsafe_allow_html=True)


def _stage_head(stage: int, *, proceed: bool = False, source: str = "") -> None:
    """The header above a stage's report cards: "Stage 1" or "Stage 2" and one fixed line.

    With `proceed`, "Proceed to Stage 2" sits at its right. It opens the recorded Stage 2
    report and unlocks "Stage 2" in the sidebar for the session, so the demo goes from Stage 1
    to Stage 2 in order (asked by Ecie on 15 Dec 2026). It runs nothing: the Stage 2 page
    still says the viewer never runs Stage 2 (UI-18). `source`, where the stage's figures
    come from, is shown when the info mark after the line is hovered (asked by Ecie on 15 Dec
    2026); it is escaped, since the Stage 2 one holds values of the copy.
    """
    name, text = STAGE_HEADS[stage]
    info = _info(source)
    head = (
        f'<div class="cid-stage-head"><span class="cid-stage-name">{name}</span>'
        f'<span class="cid-stage-text">{text}</span>{info}</div>'
    )
    if not proceed:
        st.markdown(head, unsafe_allow_html=True)
        return
    left, right = st.columns([4, 1], vertical_alignment="center")
    with left:
        st.markdown(head, unsafe_allow_html=True)
    with right:
        if st.button(PROCEED_LABEL, key="proceed_stage2", type="primary", use_container_width=True):
            st.session_state["stage2_open"] = True
            st.session_state["step"] = 6
            st.rerun()


def _side_step_now(title: str) -> None:
    """The open step of the sidebar stepper, Results report: its marker and name, no button."""
    st.markdown(
        f'<div class="cid-side-step"><span class="cid-side-now"></span>{title}</div>',
        unsafe_allow_html=True,
    )


def _side_stage_open(name: str, side_links: tuple[tuple[str, str], ...]) -> None:
    """The open stage under Results report, marked, with the links to its cards (fixed text)."""
    links = "".join(f'<li><a href="#cid-{anchor}">{label}</a></li>' for anchor, label in side_links)
    st.markdown(
        f'<div class="cid-side-current cid-side-stage"><span class="cid-side-caret">&#9662;</span> '
        f'{name}</div><ul class="cid-side-links">{links}</ul>',
        unsafe_allow_html=True,
    )


def _side_lines(states: list[str | None]) -> list[tuple[str, str]]:
    """The stepper line and its colour for each sidebar item, in order.

    `states` holds "done", "todo" or "now" for an item with a marker and None for an item
    without one. The line runs from the first marker's centre to the last one's: "lbot" below
    the first marker, "ltop" above the last, "lfull" through the items between, "lnone"
    elsewhere. A piece is navy ("cb") when the marker it leads to is done or open, else grey
    ("cg").
    """
    marks = [i for i, s in enumerate(states) if s is not None]
    out: list[tuple[str, str]] = []
    for i, state in enumerate(states):
        if len(marks) < 2 or i < marks[0] or i > marks[-1]:
            line = "lnone"
        elif i == marks[0]:
            line = "lbot"
        elif i == marks[-1]:
            line = "ltop"
        else:
            line = "lfull"
        lead = state if state is not None else next(states[j] for j in marks if j > i)
        out.append((line, "cb" if lead in ("done", "now") else "cg"))
    return out


def _sidebar(
    report: dict[str, object] | None,
    *,
    current: int = 1,
    run_label: str = "Newest succeeded run",
) -> None:
    """The sidebar of the results pages, after the mock-up's `<aside>`.

    A vertical stepper of the three steps, Ingestion, Pipeline run and Results report, like
    the step bar: a navy circle with a white tick when done, a grey ring when not, a navy
    circle with a white centre on Results report, the open step. Under Results report, one row
    per stage (asked by Ecie on 15 Dec 2026): the open stage is marked "▾" across the full width
    with the links to its cards; the other is a "▸" button that opens its page. "Stage 2" is
    there when the folder holds a Stage 2 copy (UI-18), grey and locked until "Proceed to
    Stage 2" on the Stage 1 report is pressed in the session. The marks are states of the
    viewer, not report values: a succeeded run marks Ingestion and Pipeline run done. The run
    ID of the open page sits at the bottom in an info mark with its field, after its label.

    "Pipeline run" opens the steps of the newest succeeded run and never builds. The section
    links jump to the cards of the open page; the one last used is marked, and the stage is
    marked while none is (CSS `:target` only). The mock-up's "Quality gate" is the CDNOW gate,
    the only gate the viewer shows (UI-6), and its "Last run" box is the run ID with its field
    only: "Gate passed" and the clock time are not report fields (UI-5). All HTML here is fixed
    text; the run ID goes through markdown.

    After an upload the links end with "Customers" instead of the CDNOW gate, since that page
    shows the hashed customer table and no gate (UI-11).

    Basis: UI-5; UI-6; UI-11; UI-18.
    """
    side_links = UPLOAD_SIDE_LINKS if _mode() == "upload" else SIDE_LINKS
    if current == 1:
        stage1_done = report is not None
    elif _mode() == "upload":
        stage1_done = bool(st.session_state.get("uploaded"))
    else:
        stage1_done = _newest_report() is not None
    one = "done" if stage1_done else "todo"
    steps = [(one, BUILD_TITLE, "nav_build"), (one, RUN_PAGE_TITLE, "nav_run")]
    steps.append(("now", RESULTS_TITLE, ""))
    lines = _side_lines([state for state, _, _ in steps])
    stages = [(1, "Stage 1", side_links, "nav_stage1", 2)]
    if current == 2 or _has_stage2():
        stages.append((2, "Stage 2", STAGE2_SIDE_LINKS, "nav_stage2", 6))
    with st.sidebar:
        for n, ((state, label, key), (line, colour)) in enumerate(zip(steps, lines, strict=True)):
            with st.container(key=f"side_{line}_{colour}_{state}_{n}"):
                if state == "now":
                    _side_step_now(label)
                elif st.button(label, key=key, type="tertiary", icon=":material/check:"):
                    st.session_state["step"] = _ingest_step() if key == "nav_build" else 5
                    st.rerun()
        for stage, name, links, key, step in stages:
            if stage == current:
                with st.container(key=f"side_stage_open_{stage}"):
                    _side_stage_open(name, links)
                continue
            locked = stage == 2 and not st.session_state.get("stage2_open")
            with st.container(key=f"side_stage_shut_{stage}"):
                if st.button(
                    f"\u25b8 {name}",
                    key=key,
                    type="tertiary",
                    disabled=locked,
                    help=STAGE2_LOCKED if locked else None,
                ):
                    st.session_state["step"] = step
                    st.rerun()
        if st.button(TRACE_TITLE, key="nav_trace", type="tertiary"):
            st.session_state["step"] = 7
            st.rerun()
        if report is not None:
            with st.container(key="side_run"):
                run_id = figures.shown(figures.value_at(report, "run.run_id"))
                st.markdown(
                    f'<div class="cid-side-label">{run_label}'
                    f"{_info(f'Run ID {run_id} (source: run.run_id)')}</div>",
                    unsafe_allow_html=True,
                )


def _step_results() -> None:
    """Step 3, Results report: the sidebar and the report cards of the mode's newest run.

    After a synthetic build: the cards of the newest succeeded run of `synthetic`, then the
    later stages (UI-5, UI-6). After an upload: the seller banner, the cards of the upload run
    and the customers by 12-character hash prefix, read-only from the demo folder (UI-11); no
    raw row and no gate.

    Basis: UI-5; UI-6; UI-8; UI-10; UI-11.
    """
    upload = _mode() == "upload"
    banner, lead = _page_banner()

    def back() -> None:
        if st.button(BACK_LABEL, key="back", type="tertiary"):
            st.session_state["step"] = _ingest_step()
            st.rerun()

    _head(
        _chrome(banner, lead=lead),
        STEP_RESULTS,
        RESULTS_TITLE,
        ("done", "done", "current"),
        links=lambda: _seller_button("seller"),
        back=back,
        tag=_results_tag(upload),
    )
    report, view = _mode_view()
    _sidebar(report)
    if report is None:
        if _has_stage2():
            # No Stage 1 run to show, but the recorded Stage 2 report can still be opened.
            _stage_head(1, proceed=True)
        st.info(NO_UPLOAD if upload else NO_RUN)
    else:
        if view is not None:
            st.caption(f"Upload of {view['dataset_id']}, Stage 1 run {view['run_id']}")
        _stage1_panel(report, proceed=_has_stage2())
        if view is not None:
            _customer_table(view)
    if not upload:
        _model_panel()


def _results_tag(upload: bool) -> str:
    """The data the Results report is from, after its title: "Synthetic", or the uploaded
    dataset's ID (asked by Ecie on 15 Dec 2026), escaped.

    It replaced the subtitle under the title on 15 Dec 2026 (asked by Ecie): the banner and the
    card texts already say that no customer or order row and no raw row is shown.
    """
    if not upload:
        return RESULTS_TAG
    return html.escape(str(st.session_state.get("uploaded") or ""))


def customer_page(frame: pd.DataFrame, page: int) -> pd.DataFrame:
    """Return page `page` (from 1) of the rows, `CUSTOMER_PAGE_ROWS` at most, order unchanged.

    A page past the last gives the last page and a page below 1 the first, so a page number
    kept from a longer split never shows an empty table.

    Basis: UI-10; UI-11; UI-15 (a public upload holds tens of thousands of customers).
    """
    pages = max(1, -(-len(frame) // CUSTOMER_PAGE_ROWS))
    page = min(max(page, 1), pages)
    start = (page - 1) * CUSTOMER_PAGE_ROWS
    return frame.iloc[start : start + CUSTOMER_PAGE_ROWS]


def _set_customer_page(key: str, page: int) -> None:
    """Show page `page` of the customer table. A button or the filter and sort control runs it
    before the page is drawn again, so one click draws the page once (pull request 98).

    Basis: UI-10; UI-24.
    """
    st.session_state[key] = page


def _split_rows(extract: dict[str, object], split: str) -> list[tuple[object, ...]]:
    """The customers of one split as plain rows, in the columns of `CUSTOMER_HEADINGS`.

    The rows are read from the extract as it holds them, not from a pandas frame, so each cell
    keeps the value the JSON file gives it and the filter and sort control sees a number as a
    number. They are put in hash-prefix order, the order the table opens in.

    Basis: UI-10; UI-24 point 2.
    """
    columns = tuple(CUSTOMER_HEADINGS)
    rows = []
    for customer in extract["customers"]:  # type: ignore[attr-defined]
        if customer["split_id"] == split:
            rows.append(tuple(customer[column] for column in columns))
    return tablecontrol.sorted_rows(columns, rows, "customer")


def _customer_table(extract: dict[str, object]) -> None:
    """Show the customers of the chosen split, `CUSTOMER_PAGE_ROWS` at a time, with the filter
    and sort control above them.

    The table opens in hash-prefix order. The filter and sort control of `tablecontrol`
    (UI-24; PC-10) filters each column and sorts by one, up or down, over every row of the
    split, and only then are the rows cut into pages. A seller extract (role `local`) gets the
    control only when `tablecontrol.filter_sort_offered` says so; with no control its rows stay
    in hash-prefix order. `st.table` stays static and offers no download (SD-127 point 8). It
    draws every row it is given as page text, and 40,377 rows of a Pakistan upload froze the
    browser tab on 14 December 2026, so the rows are shown a page at a time. Since 15 Dec 2026
    (asked by Ecie) a page is 10 rows, stepped through with "Previous" and "Next" at the right,
    the customer count of each split is a marked tile at the right of the title, and the split
    is a choice only when the extract holds more than one. "Previous", "Next" and every change
    of the control set the page before the page is drawn again, so a click draws the page once,
    and a change of the control returns the table to its first page. The page is kept per
    dataset, run and split, and a table shown again after it left the screen opens at page 1 in
    hash-prefix order. A range filter compares a figure as the table shows it, to
    `SHOWN_PLACES` places (pull request 102). Weeks are days divided by 7
    (`stage1/features.py`).

    Basis: UI-10; UI-11; UI-15; UI-24; PC-10; SD-117; SD-127 point 8.
    """
    customers = pd.DataFrame(extract["customers"], columns=list(CUSTOMER_HEADINGS))
    with st.container(key="customers"):
        _anchor("customers")
        counts = customers["split_id"].value_counts().sort_index()
        head, tiles = st.columns([3, 1.2 * max(1, len(counts))], vertical_alignment="top")
        with head:
            _card_title(
                "Customers",
                CUSTOMERS_TEXT,
                f"source: customer_calib of run {extract['run_id']}; weeks are 7-day periods;"
                f" spend in {extract['currency']}; rows open in hash-prefix order,"
                f" {CUSTOMER_PAGE_ROWS} to a page",
            )
        if counts.empty:
            st.info("The extract holds no customer.")
            return
        with tiles:
            for n, (column, (split_id, count)) in enumerate(
                zip(st.columns(len(counts)), counts.items(), strict=True)
            ):
                with column, st.container(key=f"tile_mark_cust_{n}"):
                    st.metric(f"{str(split_id).capitalize()} customers", str(count))
        names = sorted(counts.index)
        # A choice only when there is one to make: a short tier has its reporting split only.
        split = names[0] if len(names) == 1 else st.selectbox("Split", names, key="seller_split")
        columns = tuple(CUSTOMER_HEADINGS)
        split_rows = _split_rows(extract, split)
        # The page is kept per dataset, run and split, so another extract opens at its first
        # page, as its control opens in hash-prefix order (pull request 102).
        key = f"customer_page_{extract['dataset_id']}_{extract['run_id']}_{split}"
        # The control and the view line name each column as the table heads it.
        shown_names = {}
        for column, words in CUSTOMER_HEADINGS.items():
            shown_names[column] = heading(words)
        # The control is keyed by the dataset and run, so another extract opens in hash-prefix
        # order; a change of it goes back to page 1, before the page is drawn again.
        view = tablecontrol.filter_sort_control(
            columns,
            split_rows,
            key=f"cust_view_{extract['dataset_id']}_{extract['run_id']}_{split}",
            role=str(extract["role"]),
            first_order=PREFIX_ORDER,
            first_page=functools.partial(_set_customer_page, key, 1),
            headings=shown_names,
        )
        kept = split_rows
        if view is not None:
            # With nothing set the rows are the split's own, so they are not filtered or sorted
            # again (Ayes's review of pull request 102, point 4).
            if view.is_set:
                # A bound is compared as the table shows a figure, to SHOWN_PLACES places, so a
                # bound typed from the page keeps its row (Ayes's review, point 1).
                kept = tablecontrol.viewed_rows(columns, split_rows, view, places=SHOWN_PLACES)
            st.caption(
                tablecontrol.view_line(
                    view,
                    len(kept),
                    len(split_rows),
                    first_order=PREFIX_ORDER,
                    headings=shown_names,
                )
            )
        if not kept:
            st.info(NO_CUSTOMER_PASSES)
            return
        shown = pd.DataFrame(kept, columns=list(columns)).rename(columns=CUSTOMER_HEADINGS)
        pages = max(1, -(-len(shown) // CUSTOMER_PAGE_ROWS))
        page = min(max(int(st.session_state.get(key, 1)), 1), pages)
        rows = customer_page(shown, page)
        first = (page - 1) * CUSTOMER_PAGE_ROWS + 1
        with st.container(key="cust_pager"):
            _gap, words, prev, nxt = st.columns([5, 2.4, 1, 1], vertical_alignment="center")
            words.caption(f"Rows {first:,} to {first + len(rows) - 1:,} of {len(shown):,}")
            if pages > 1:
                # Each button sets the page before the page is drawn again, so a click draws it
                # once and needs no st.rerun() (pull request 98).
                prev.button(
                    "\u2039 Previous",
                    key=f"cust_prev_{split}",
                    type="tertiary",
                    disabled=page <= 1,
                    on_click=_set_customer_page,
                    args=(key, page - 1),
                )
                nxt.button(
                    "Next \u203a",
                    key=f"cust_next_{split}",
                    type="tertiary",
                    disabled=page >= pages,
                    on_click=_set_customer_page,
                    args=(key, page + 1),
                )
        _table(rows)


def _step_seller() -> None:
    def back() -> None:
        if st.button(BACK_LABEL, key="back_seller", type="tertiary"):
            st.session_state["step"] = 1
            st.rerun()

    _head(_chrome(SELLER_BANNER), STEP_SELLER, "Seller results", None, back=back)
    names = local.extract_names()
    if not names:
        st.info(NO_EXTRACT)
        return
    dataset_id = st.selectbox("Dataset", names, key="seller_dataset")
    try:
        extract = local.read_extract(dataset_id)
    except Exception as exc:  # noqa: BLE001
        st.error(_refusal(exc))
        return
    st.caption(
        f"Extract of {extract['dataset_id']}, Stage 1 run {extract['run_id']}, written"
        f" {extract['created_at']}"
    )
    _stage1_panel(extract["report"])
    _customer_table(extract)


def stage2_text(value: object) -> str:
    """Screen text of a Stage 2 value: a float to four places, as the report's own Markdown
    writes it (`stage2/report.py`, `_cell`); anything else as `figures.shown`."""
    if isinstance(value, float):
        return f"{value:.4f}"
    return figures.shown(value)


def stage2_rows(items: object, columns: tuple[str, ...]) -> pd.DataFrame:
    """The listed columns of each row of a report list, as screen text, in the report's order."""
    rows = items if isinstance(items, list) else []
    return pd.DataFrame(
        [{c: stage2_text(r.get(c)) for c in columns} for r in rows if isinstance(r, dict)],
        columns=list(columns),
    )


def stage2_parameters(report: dict[str, object]) -> list[dict[str, object]]:
    """One row per model and parameter of `parameters[]`, in the report's order."""
    models = report.get("parameters")
    return [
        {"model": m.get("model"), "converged": m.get("converged"), "param": k, "estimate": v}
        for m in (models if isinstance(models, list) else [])
        if isinstance(m, dict) and isinstance(m.get("parameters"), dict)
        for k, v in m["parameters"].items()
    ]


def stage2_best(items: object, column: str, how: str) -> set[int]:
    """The rows of a report list whose value in `column` is the lowest (`how` "low") or the
    highest ("high"); every row on a tie, none when no row has a number.

    A row whose `converged` is False is never picked: selection lets only converged fits
    compete (`stage2/selection.py`, `_converged`). A baseline has `converged` None and stays a
    candidate. It picks among the recorded values only and computes no new figure.

    Basis: UI-18; UI-5 (look, 15 December 2026); Stage 2 DECISIONS T7.
    """
    rows = [r for r in (items if isinstance(items, list) else []) if isinstance(r, dict)]
    values = {
        i: float(v)
        for i, r in enumerate(rows)
        if r.get("converged") is not False
        and isinstance(v := r.get(column), int | float)
        and not isinstance(v, bool)
    }
    if not values:
        return set()
    best = min(values.values()) if how == "low" else max(values.values())
    return {i for i, v in values.items() if v == best}


def _scored_table(
    items: object, columns: tuple[str, ...], best: dict[str, str], *, whole_row: bool = False
) -> None:
    """A Stage 2 list as a static table, the best value of each scored column marked.

    With `whole_row`, the rows of the best value are marked whole and the value stays bold:
    the error tables mark the predictor with the lowest MAE, the classification table the one
    with the highest balanced accuracy (asked by Ecie on 16 Dec 2026).
    """
    frame = stage2_rows(items, columns)
    marks = {c: stage2_best(items, c, how) for c, how in best.items()}
    rows = set().union(*marks.values()) if whole_row and marks else None
    _table(frame, best=marks, rows=rows)


def _stage2_help(report: dict[str, object], field: str) -> str:
    """A tile's info text: its field; the tier tile adds the short-tier flag when it is set."""
    text = f"source: {field}"
    if field == "freeze.tier" and report.get("selected_and_scored_on_same_twelve_months") is True:
        text += f". {STAGE2_SAME_DATA}"
    return text


def stage2_mark(report: dict[str, object], field: str) -> str:
    """The key prefix of a Stage 2 tile: "pass_" for a passed gate, "mark_" for the headline
    model and for the independence tiles when the check passed, else none. A failed or missing
    check is never drawn green (Ayes, pull request 67, fourth review, 24 December 2026).

    Basis: UI-18; UI-5 (look, 15 December 2026).
    """
    if field == "gate.passed":
        return "pass_" if figures.value_at(report, field) is True else ""
    if field not in STAGE2_MARKED:
        return ""
    if field.startswith("independence_check."):
        passed = figures.value_at(report, "independence_check.passed") is True
        return "mark_" if passed else ""
    return "mark_"


def _stage2_panel(report: dict[str, object], *, source: str = "") -> None:
    """The Stage 2 report as cards of tiles, then its lists as static tables, each with its field.

    Basis: UI-18; Stage 2 SPEC 4.6; T2.21.
    """
    _stage_head(2, source=source)
    for n, (title, text, fields) in enumerate(STAGE2_CARDS):
        with st.container(key=f"s2_card_{n}"):
            _anchor(STAGE2_SIDE_LINKS[n][0])
            _card_title(title, text)
            for i, column in _tile_rows(len(fields), 2 if title == "Run" else 3):
                label, field = fields[i]
                mark = stage2_mark(report, field)
                with column, st.container(key=f"tile_{mark}s2_{n}_{i}"):
                    value = stage2_text(figures.value_at(report, field))
                    st.metric(label, value, help=_stage2_help(report, field))
    with st.container(key="s2_tables"):
        _anchor("s2-scores")
        _card_title("Scores", "Each predictor's scores and each model's parameters, as listed.")
        _sub_title("Reporting-origin errors", "source: reporting_origin_metrics[]")
        _scored_table(
            report.get("reporting_origin_metrics"),
            STAGE2_ERROR_COLUMNS,
            STAGE2_ERROR_BEST,
            whole_row=True,
        )
        if report.get("selection_origin_metrics"):
            _sub_title("Selection-origin errors", "source: selection_origin_metrics[]")
            _scored_table(
                report.get("selection_origin_metrics"),
                STAGE2_ERROR_COLUMNS,
                STAGE2_ERROR_BEST,
                whole_row=True,
            )
        _sub_title("Classification", "source: classification_metrics[]")
        _scored_table(
            report.get("classification_metrics"),
            STAGE2_CLASS_COLUMNS,
            STAGE2_CLASS_BEST,
            whole_row=True,
        )
        _sub_title("Fitted parameters", "source: parameters[]")
        columns = ("model", "converged", "param", "estimate")
        _table(stage2_rows(stage2_parameters(report), columns))
        skipped = report.get("skipped_models")
        names = ", ".join(map(str, skipped)) if isinstance(skipped, list) and skipped else "none"
        st.caption(f"Skipped models: {names} (source: skipped_models)")


def _step_stage2() -> None:
    """The Stage 2 results page: the recorded report of a dataset's newest reporting run (UI-18).

    Its Stage 2 figures come from `stage2/<id>.json` of the demo folder only, as the custodian
    copied it, each shown with its field; the few fields left out are named in UI-18. In
    synthetic mode the sidebar also reads Stage 1 of `synthetic` (FX-1 wording of UI-18). It
    is laid out as the Stage 1 report (asked by Ecie on 15 Dec
    2026): the step bar, "Results report" with the dataset after it, then the STAGE 2 header
    and cards. The dataset is the session's: `synthetic` after a build, the uploaded dataset
    after an upload; there is no choice. The short-tier flag is in the info mark of the tier
    tile, no longer a warning above the cards.

    Basis: UI-18; UI-5 (each value with its field); 3.3.5.
    """

    def back() -> None:
        if st.button(BACK_LABEL, key="back_stage2", type="tertiary"):
            st.session_state["step"] = _ingest_step()
            st.rerun()

    dataset_id = _stage2_dataset()
    tag = RESULTS_TAG if dataset_id == "synthetic" else dataset_id
    _head(
        _chrome(STAGE2_BANNER, right=STAGE2_RIGHT),
        STEP_STAGE2,
        RESULTS_TITLE,
        ("done", "done", "current"),
        back=back,
        tag=html.escape(tag),
    )
    if not _has_stage2():
        _sidebar(None, current=2)
        st.info(NO_STAGE2.format(dataset=dataset_id or "<id>"))
        return
    try:
        copy = stage2view.read_copy(dataset_id)
    except Exception as exc:  # noqa: BLE001
        _sidebar(None, current=2)
        st.error(_refusal(exc))
        return
    report = copy["report"]
    _sidebar(report, current=2, run_label="Stage 2 report run")
    source = (
        f"Stage 2 report of {copy['dataset_id']}, run {copy['run_id']}, SHA-256"
        f" {str(copy['report_sha256'])[:12]}, copied {copy['created_at']}"
    )
    _stage2_panel(report, source=source)


def _step_trace() -> None:
    """The Data trace page: the trace files of the newest succeeded run of the session's dataset.

    The dataset is the session's: `synthetic` after a build, the uploaded dataset after an
    upload; there is no choice. Every file is drawn by `tracepage.render_trace`, the code that
    draws the opened steps of the Pipeline run page. The files of `validate` and `deploy` are
    those of the Stage 2 run each trace shows (RD-6c). A seller dataset shows the tables of
    `tracepage.LOCAL_TABLES` and counts only for every other step. There is no button that
    writes a trace or runs a step. An error, such as a main file that is locked or is no
    database, shows its type only, as on the run page.

    Basis: UI-5; UI-18; UI-19; UI-21 (3); SD-126; SD-127 point 8.
    """

    def back() -> None:
        if st.button(BACK_TO_RUN, key="back_trace", type="tertiary"):
            st.session_state["step"] = 5
            st.rerun()

    banner, lead = _page_banner()
    dataset = _trace_dataset()
    tag = RESULTS_TAG if dataset == source.DATASET_ID else (dataset or "")
    _head(
        _chrome(banner, lead=lead), STEP_TRACE, TRACE_TITLE, None, back=back, tag=html.escape(tag)
    )
    if dataset is None:
        st.info(NO_UPLOAD)
        return
    try:
        cfg = tracepage.session_config(dataset)
    except Exception as exc:  # noqa: BLE001
        st.error(_refusal(exc))
        return
    with st.container(key="data_trace"):
        _card_title(TRACE_TITLE, TRACE_TEXT)
        try:
            tracepage.data_trace_page(cfg)
        except Exception as exc:  # noqa: BLE001  # a main file that is locked or no database
            st.error(_refusal(exc))


def upload_choices() -> tuple[str, ...]:
    """The datasets the upload page offers: on a custodian start the seller ones first, then
    on every start the public ones Stage 1 can run now (UI-11, UI-15; `public.WAITING`)."""
    sellers = local.UPLOAD_DATASETS if _is_custodian() else ()
    return (*sellers, *public.offered())


def _chosen_dataset() -> str:
    """The dataset chosen in the box, or the first offered before any choice."""
    choices = upload_choices()
    chosen = st.session_state.get("upload_dataset")
    return chosen if chosen in choices else choices[0]


def _drop_text(dataset_id: str) -> tuple[str, str]:
    """The title and text of the drop box for the chosen dataset; escaped, so fixed in HTML."""
    if dataset_id in public.PUBLIC_DATASETS:
        try:
            name = html.escape(public.expected_name(dataset_id))
        except Exception:  # noqa: BLE001
            name = "the published file"
        return (
            DROP_TITLE,
            f"One file: {name}.",
        )
    return (
        DROP_TITLE,
        "Every monthly file named Order.completed.&lt;first day&gt;_&lt;last day&gt; (.xlsx,"
        " .csv or .zip), together covering the declared range with no missing day (UI-12).",
    )


def _upload_box() -> tuple[str, list, bool]:
    """The drop box of the upload page: the dataset, then the one uploader (UI-11, UI-15).

    The text above the uploader follows the chosen dataset: a public dataset takes its one
    published file, a seller dataset its monthly exports. The uploader and Start sit in the
    middle. Start with no file chosen stays on this page and says so under the button; it never
    opens the Pipeline run page.

    Basis: UI-11; UI-12; UI-15; SD-118.
    """
    title, text = _drop_text(_chosen_dataset())
    with st.container(key="upload_box"):
        st.markdown(
            f'<div class="cid-drop">{UPLOAD_ICON}<div class="cid-drop-title">{title}</div>'
            f'<div class="cid-drop-text">{text}</div></div>',
            unsafe_allow_html=True,
        )
        _left, middle, _right = st.columns([1, 2.4, 1])
        with middle:
            dataset_id = st.selectbox("Dataset", upload_choices(), key="upload_dataset")
            uploads = st.file_uploader(
                "Export or published file (.xlsx, .csv or .zip)",
                type=["xlsx", "csv", "zip"],
                accept_multiple_files=True,
                key="upload_files",
            )
            for reason in public.WAITING.values():
                st.caption(reason)
        _left, start, _right = st.columns([1.35, 1, 1.35])
        with start:
            clicked = st.button(
                OPEN_LABEL, key="upload_run", type="primary", use_container_width=True
            )
        if clicked and not uploads:
            # Nothing to run: stay on this page and say so under Start (fixed text).
            st.markdown(f'<div class="cid-field-error">{NO_FILE}</div>', unsafe_allow_html=True)
            clicked = False
    return dataset_id, list(uploads or []), clicked


def _step_upload() -> None:
    """Step 1 of an upload: the upload card only, the same layout as the build card.

    Opened from the "Upload a dataset" link of step 1 on any start, and first on a custodian
    start. "Start" hands the dataset and the file bytes, which the browser has already read, to
    the Pipeline run page. For a seller dataset that page runs the guard, the name and coverage
    checks and Stage 1 (UI-11, UI-12); for a public dataset, the check of the pinned file and
    Stage 1 (UI-15). Nothing is written from this page. The bytes stay in this session only and
    are taken once. The banner follows the chosen dataset. "Use the synthetic export" opens the
    synthetic step 1 instead.

    Basis: UI-3; UI-11; UI-12; UI-15; SD-118.
    """

    def links() -> None:
        if st.button(SYNTHETIC_LABEL, key="back_upload", type="tertiary"):
            st.session_state["mode"] = "synthetic"
            st.session_state["step"] = 1
            st.rerun()

    _head(
        _chrome(_upload_banner(_chosen_dataset() in public.PUBLIC_DATASETS)),
        STEP_BUILD,
        UPLOAD_TITLE,
        ("current", "todo", "todo"),
        links=links,
    )
    dataset_id, uploads, clicked = _upload_box()
    if clicked:
        st.session_state["pending"] = {
            "kind": "upload",
            "dataset": dataset_id,
            "files": [(f.name, f.getvalue()) for f in uploads],
        }
        st.session_state["upload_public"] = dataset_id in public.PUBLIC_DATASETS
        st.session_state["mode"] = "upload"
        st.session_state["step"] = 5
        st.rerun()


def _restored_step() -> int | None:
    """The page a new session opens for the name in the address; None for any other name.

    A new session is a refresh or a typed address, and the two cannot be told apart, so it
    opens no more than a button could. Stage 2 is locked until "Proceed to Stage 2" is
    pressed (UI-18), so its name opens the results page, which has that button. A custodian
    start opens on the upload page (UI-11); of these pages only the seller results, which
    that page links to, comes back.

    Basis: UI-25; UI-11; UI-18.
    """
    named = st.query_params.get(PAGE_PARAM)
    step = next((step for step, name in PAGE_NAMES.items() if name == named), None)
    if step is not None and _is_custodian() and step != 3:
        return None
    return 2 if step == 6 else step


def _page_query(step: int) -> str:
    """The query that names the open page in the address, so a refresh brings it back.

    An upload page needs what its session holds, so it is not named; the seller results draw
    from their extract file, so they are. The run page is not named while it has work to do: a
    refresh then starts a session that knows nothing of the run, and the page would show the
    run before it as if it were the new one. `_step_run` has it named once the run succeeded.

    Basis: UI-25.
    """
    name = PAGE_NAMES.get(step)
    if name is None or (_mode() == "upload" and step != 3):
        return ""
    if step == 5 and "pending" in st.session_state:
        return ""
    return f"?{PAGE_PARAM}={name}"


def main() -> None:
    st.set_page_config(page_title=f"{APP_NAME} · demo viewer", layout="wide")
    if not _server_is_local():
        st.error(
            "Start the viewer with python -m clvpipe.demo, which listens on 127.0.0.1 only and"
            " turns usage statistics off."
        )
        st.stop()
    try:
        source.demo_folders()
    except Exception as exc:  # noqa: BLE001
        st.markdown(STYLE, unsafe_allow_html=True)
        st.error(_refusal(exc))
        st.stop()
    if "step" not in st.session_state:
        # A refresh brings back the page named in the address. Else a custodian start opens on
        # the upload page, any other start on the synthetic step 1 (UI-11; FX-1 condition 8 as
        # amended).
        st.session_state["step"] = _restored_step() or (4 if _is_custodian() else 1)
    step = st.session_state["step"]
    with st.container(key=SCRIPT_SLOT):  # takes no room on the page (STYLE)
        script = st.empty()  # always drawn, so the page below keeps its place
    # The customer table opens at its first rows each time its page opens, as on `main`, where
    # its page number was a widget that Streamlit drops with its page (Ayes, pull request 67,
    # third review, 24 December 2026).
    if st.session_state.get("shown_step") != step:
        for key in [k for k in st.session_state if str(k).startswith("customer_page_")]:
            del st.session_state[key]
        st.session_state["shown_step"] = step
        # A new page opens at its top: Streamlit keeps the scroll of the page before, and the
        # results report opened half way down after the long run page. Written before the page
        # is drawn, so a run that is being watched is not scrolled again when it ends.
        body = PAGE_SCRIPT.format(step=int(step), query=_page_query(step))
        script.html(body, unsafe_allow_javascript=True)

    # One container per page: when the page changes, the new page's container replaces the old
    # one whole, so no card of the page before lingers, greyed, while the new one draws
    # (Streamlit keeps a run's elements until the next run writes over them; 15 Dec 2026).
    def name_page() -> None:
        body = NAME_SCRIPT.format(query=_page_query(step))
        script.html(body, unsafe_allow_javascript=True)

    with st.container(key=f"page_{step}"):
        _page(step, name_page)


def _page(step: int, name_page: Callable[[], None]) -> None:
    """Draw the page of `step`; `name_page` is for the run page (`_step_run`)."""
    if step == 7:
        _step_trace()
    elif step == 6:
        _step_stage2()
    elif step == 5:
        _step_run(name_page)
    elif step == 4:
        _step_upload()
    elif step == 3:
        _step_seller()
    elif step == 2:
        _step_results()
    else:
        _step_build()


main()
