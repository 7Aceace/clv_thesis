"""The demo viewer page. Start it with `python -m clvpipe.demo`, never with a bare `streamlit run`.

The page follows the two-step flow of Figure 3.8 with its layout and colours: step 1 builds the
synthetic export in a box where the figure has its drop zone, and "Open my dashboard" stays disabled
until a succeeded Stage 1 run of `synthetic` exists; step 2 shows that run's report fields, each
with its field name, the CDNOW gate table when a gate pass exists, and fixed placeholders for every
model result that does not exist. A banner on both steps says this is a demo viewer, not S4.6, not
Figure 3.8 and not the real upload. A third page, "Seller results", opened from either step, shows
the extract the custodian wrote with `python -m clvpipe.demo extract`: the real report of a seller
dataset and one row per customer, each customer named by a 12-character hash prefix only (SD-117,
UI-10). The page reads that file only. The page refuses to render unless the server listens on
127.0.0.1 with usage statistics off. Refusals show their message; any other error shows its class
name only. All HTML on the page is fixed text; no report value is placed inside HTML.

A fourth page, "Seller upload", takes the raw export of a local dataset and runs Stage 1 on it in
the demo folder after the custodian guard (SD-118, UI-11); it shows the same report and hashed
customer table, read from the demo folder's main file through a read-only connection, never a
raw row. No page opens a sealed file (UI-7).

Basis: FX-1 option b; UI-1 to UI-12; SD-117 to SD-119; Figure 3.8 (layout only); 3.3.3.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from clvpipe.core.errors import ClvError
from clvpipe.demo import figures, local, source

APP_NAME = "Customer Intelligence Dashboard"
STEP_BUILD = "Step 1 of 2 · Build"
STEP_RESULTS = "Step 2 of 2 · Results"
BANNER = (
    "Demo viewer for the 50 percent defense. This is not the Stage 4 dashboard (S4.6), not"
    " Figure 3.8 and not the real upload. Synthetic data only on these two steps: every value"
    " is made up by the synthetic builder, and no file is uploaded here. The seller pages"
    " (Seller results, Seller upload) are separate, run only on a custodian laptop and carry"
    " their own banner (UI-10, UI-11). A run started here is a demo run, not a result of this"
    " study (UI-8)."
)
FOOTER = (
    "Demo viewer for the defense. On these two steps every figure is read from the Stage 1"
    " report of a synthetic run and labelled with its field; none is a study result. The"
    " seller pages are separate (UI-10, UI-11)."
)
CARDS = (
    "Press Build to make a synthetic, Shopee-like order export from a seed. Every value is"
    " made up.",
    "The export comes as two period files whose dates overlap, as when a seller exports each"
    " period.",
    "Stage 1 reads both files together. Lines repeated across the files are counted once"
    " (rule R3).",
)
NOT_BUILT = "Not built yet. No results."
NO_GATE = "No valid gate pass in this data folder: no CDNOW main file. No results."
NO_RUN = "No Stage 1 run of synthetic in this data folder yet. Press the build button."
OPEN_LABEL = "Open my dashboard →"
STEP_SELLER = "Seller results"
SELLER_LABEL = "Seller results →"
SELLER_BANNER = (
    "Seller results for the 50 percent defense (SD-117). These are real figures of a seller"
    " dataset, shown to the panel under its NDA and with the sellers' agreement. Each customer"
    " appears only as the first 12 characters of a keyed hash: the extract holds no name,"
    " username, phone, address, order ID or province, and the holdout stays sealed."
)
STEP_UPLOAD = "Seller upload"
UPLOAD_LABEL = "Upload a seller export →"
UPLOAD_BANNER = (
    "Seller upload for the 50 percent defense (SD-118). The raw Seller Centre export of a local"
    " dataset goes into this demo folder on a custodian laptop only (each member's laptop,"
    " SD-119). The member at this laptop types the dataset ID at the guard in the terminal that"
    " started the viewer; Stage 1 then loads the export and replaces every buyer by a keyed hash"
    " inside the pipeline. No raw row is shown: only the report and each customer's 12-character"
    " hash prefix. The dates in the file names must cover the dataset's declared range, one"
    " Shopee export after another with no missing day (UI-12). Stop the viewer (Ctrl+C in its"
    " terminal) when the demo ends; until then the guard stays open."
)
UPLOAD_WAIT = (
    "Running Stage 1 on the upload. Type the dataset ID at the guard in the custodian terminal."
)
NO_EXTRACT = (
    "No seller extract in this data folder. The custodian writes one with python -m clvpipe.demo"
    " extract --dataset <id> --to <this folder>."
)
CUSTOMER_HEADINGS = {
    "customer": "customer (hash prefix)",
    "split_id": "split",
    "x": "repeat purchases (x)",
    "t_x": "weeks from first to last purchase (t_x)",
    "t_cal": "weeks from first purchase to the end of calibration (T)",
    "m_x_amt": "average repeat spend (m_x)",
}

NAVY = "#233982"
INK = "#111827"
STYLE = f"""
<style>
header[data-testid="stHeader"], #MainMenu, footer {{display: none;}}
.stApp {{background: #f3f5fa;}}
.block-container {{padding-top: 4.6rem; max-width: 900px;}}
.cid-topbar {{position: fixed; top: 0; left: 0; right: 0; height: 48px; z-index: 999990;
  background: {INK}; color: #fff; display: flex; align-items: center;
  justify-content: space-between; padding: 0 24px; font-size: 15px; font-weight: 700;}}
.cid-topbar span.cid-step {{font-weight: 400; font-size: 14px;}}
.cid-title {{font-size: 2.1rem; font-weight: 800; color: {INK}; margin: 4px 0 18px 0;}}
.cid-cards {{display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px;
  margin-bottom: 20px;}}
.cid-card {{background: #fff; border: 1px solid #e3e8f0; border-radius: 8px; padding: 16px;
  display: flex; gap: 12px; font-size: 14px; line-height: 1.5; color: #1f2937;}}
.cid-num {{flex: 0 0 26px; height: 26px; border-radius: 50%; background: {NAVY}; color: #fff;
  font-weight: 700; font-size: 13px; display: flex; align-items: center;
  justify-content: center;}}
.st-key-build_box {{border: 2px dashed #b4bfd2; border-radius: 10px; background: #fff;
  padding: 26px 24px 18px 24px;}}
.cid-drop {{text-align: center; color: {INK};}}
.cid-drop .cid-drop-title {{font-size: 17px; font-weight: 700; margin: 8px 0 6px 0;}}
.cid-drop .cid-drop-text {{font-size: 14px; color: #374151;}}
.st-key-block_Data, .st-key-block_Cleaning, .st-key-block_Counts, .st-key-block_Run,
.st-key-tables, .st-key-models, .st-key-customers {{background: #fff; border: 1px solid #e3e8f0;
  border-radius: 8px; padding: 14px;}}
div.stButton > button[kind="primary"] {{background: {NAVY}; border: 1px solid {NAVY};
  color: #fff; font-weight: 700; border-radius: 6px; padding: 0.55rem 1.3rem;}}
div.stButton > button[kind="primary"]:hover {{background: #1b2d68; border-color: #1b2d68;
  color: #fff;}}
div.stButton > button[kind="primary"]:disabled {{background: #a7b1cc; border-color: #a7b1cc;
  color: #f3f5fa;}}
[data-testid="stMetricValue"] {{font-size: 1.45rem; color: {INK};}}
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * {{
  white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important; overflow-wrap: anywhere !important;
  word-break: break-all;}}
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * {{
  white-space: normal !important; overflow: visible !important;
  text-overflow: clip !important;}}
[data-testid="stTable"] {{overflow-x: auto;}}
.cid-footer {{font-size: 12px; color: #4b5563; margin-top: 26px;}}
</style>
"""
ICON = (
    '<svg width="34" height="34" viewBox="0 0 24 24" fill="none" stroke="' + NAVY + '"'
    ' stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">'
    '<path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1'
    ' 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><path d="M3.3 7 12 12l8.7-5"/>'
    '<path d="M12 22V12"/></svg>'
)


def _server_is_local() -> bool:
    return st.get_option("server.address") == "127.0.0.1" and not st.get_option(
        "browser.gatherUsageStats"
    )


def _refusal(exc: Exception) -> str:
    if isinstance(exc, source.DemoRefused | ClvError):
        return exc.message
    return f"The step stopped with {type(exc).__name__}. See the terminal."


def _chrome(step: str, title: str, banner: str = BANNER) -> None:
    st.markdown(STYLE, unsafe_allow_html=True)
    st.markdown(
        f'<div class="cid-topbar"><span>{APP_NAME}</span>'
        f'<span class="cid-step">{step}</span></div>'
        f'<div class="cid-title">{title}</div>',
        unsafe_allow_html=True,
    )
    st.warning(banner)


def _cards() -> None:
    cards = "".join(
        f'<div class="cid-card"><div class="cid-num">{n}</div><div>{text}</div></div>'
        for n, text in enumerate(CARDS, start=1)
    )
    st.markdown(f'<div class="cid-cards">{cards}</div>', unsafe_allow_html=True)


def _build_box() -> None:
    with st.container(key="build_box"):
        st.markdown(
            f'<div class="cid-drop">{ICON}'
            '<div class="cid-drop-title">Build the synthetic export</div>'
            '<div class="cid-drop-text">Made-up Shopee-like orders from a seed, written to the'
            " demo's own data folder. This box takes no file; a real export goes only through"
            " the Seller upload page, on a custodian laptop (UI-11).</div></div>",
            unsafe_allow_html=True,
        )
        _left, middle, _right = st.columns([1, 1.4, 1])
        with middle:
            seed = st.number_input(
                "Builder seed", min_value=0, value=source.DEFAULT_BUILD_SEED, step=1, key="seed"
            )
            clicked = st.button(
                "Build the synthetic export", key="build", type="primary", use_container_width=True
            )
        if clicked:
            try:
                with st.spinner("Building the export and running Stage 1 of synthetic"):
                    outcome = source.build_and_run(int(seed))
                st.success(f"Stage 1 run {outcome.run_id} of synthetic {outcome.status}.")
            except Exception as exc:  # noqa: BLE001
                st.error(_refusal(exc))


def _newest_report() -> dict[str, object] | None:
    try:
        return source.newest_report()
    except Exception as exc:  # noqa: BLE001
        st.error(_refusal(exc))
        return None


def _footer() -> None:
    st.markdown(f'<div class="cid-footer">{FOOTER}</div>', unsafe_allow_html=True)


def _step_build() -> None:
    _chrome(STEP_BUILD, "Build your demo orders")
    _cards()
    _build_box()
    report = _newest_report()
    _hint, right = st.columns([2.6, 1])
    with _hint:
        if report is None:
            st.caption(NO_RUN)
    with right:
        if st.button(
            OPEN_LABEL,
            key="open",
            type="primary",
            disabled=report is None,
            use_container_width=True,
        ):
            st.session_state["step"] = 2
            st.rerun()
    _seller_button("seller_from_build")
    _upload_button()
    _footer()


def _seller_button(key: str) -> None:
    """Open the Seller results page; it works without a synthetic run (UI-10)."""
    _gap, right = st.columns([2.6, 1])
    with right:
        if st.button(SELLER_LABEL, key=key, use_container_width=True):
            st.session_state["step"] = 3
            st.rerun()


def _upload_button() -> None:
    """Open the Seller upload page (UI-11)."""
    _gap, right = st.columns([2.6, 1])
    with right:
        if st.button(UPLOAD_LABEL, key="upload_page", use_container_width=True):
            st.session_state["step"] = 4
            st.rerun()


def _stage1_panel(report: dict[str, object]) -> None:
    st.caption("Source: reports/stage1_run.json of the newest succeeded run")
    for pair in (figures.BLOCKS[:2], figures.BLOCKS[2:]):
        for column, block in zip(st.columns(2), pair, strict=True):
            with column, st.container(key=f"block_{block}"):
                st.subheader(block)
                # The Run block holds long identifiers, so it keeps one column.
                inner = st.columns(1 if block == "Run" else 2)
                for i, (label, text, field) in enumerate(figures.figures(report, block)):
                    with inner[i % len(inner)]:
                        st.metric(label, text)
                        st.caption(f"source: {field}")
    with st.container(key="tables"):
        st.subheader("Cleaning ledger")
        st.table(pd.DataFrame(figures.rows(report.get("cleaning_ledger"), figures.LEDGER_COLUMNS)))
        st.caption("source: cleaning_ledger[]")
        statuses = figures.value_at(report, "extras.status_counts")
        if isinstance(statuses, dict):
            st.subheader("Order status counts")
            st.table(pd.DataFrame([{"status": k, "count": str(v)} for k, v in statuses.items()]))
            st.caption("source: extras.status_counts")
        st.subheader("Splits")
        split_rows = figures.rows(report.get("splits"), figures.SPLIT_COLUMNS)
        if split_rows:
            st.table(pd.DataFrame(split_rows))
        else:
            st.write("No split: the tier has no calibration window.")
        st.caption("source: splits[]")


def _model_panel() -> None:
    with st.container(key="models"):
        st.subheader("Model results")
        st.markdown("**CDNOW gate**")
        try:
            gate = source.gate_rows()
        except source.DemoRefused as exc:
            st.info(exc.message)
        except Exception as exc:  # noqa: BLE001
            st.error(_refusal(exc))
        else:
            if gate is None:
                st.info(NO_GATE)
            else:
                run_id, rows = gate
                table = [{k: figures.shown(v) for k, v in r.items()} for r in rows]
                st.table(pd.DataFrame(table))
                st.caption(f"source: gate_check of the pass require_gate accepts, run {run_id}")
        st.markdown("**Fitted parameters, forecasts, segments**")
        st.info(NOT_BUILT)


def _step_results() -> None:
    _chrome(STEP_RESULTS, "Your dashboard (demo)")
    if st.button("← Back to step 1", key="back"):
        st.session_state["step"] = 1
        st.rerun()
    _seller_button("seller")
    report = _newest_report()
    if report is None:
        st.info(NO_RUN)
    else:
        _stage1_panel(report)
    _model_panel()
    _footer()


def _customer_table(extract: dict[str, object]) -> None:
    """Show one row per customer of the chosen split, by hash prefix.

    `st.table` is static, so nobody can re-sort the rows by spend and bring the largest buyers
    to the top; the rows stay in hash-prefix order. Weeks are days divided by 7
    (`stage1/features.py`).

    Basis: UI-10; UI-11; SD-117.
    """
    customers = pd.DataFrame(extract["customers"], columns=list(CUSTOMER_HEADINGS))
    with st.container(key="customers"):
        st.subheader("Customers")
        counts = customers["split_id"].value_counts().sort_index()
        if counts.empty:
            st.info("The extract holds no customer.")
            return
        for column, (split_id, count) in zip(st.columns(len(counts)), counts.items(), strict=True):
            with column:
                st.metric(f"customers in {split_id}", str(count))
        split = st.selectbox("Split", sorted(counts.index), key="seller_split")
        shown = (
            customers[customers["split_id"] == split]
            .sort_values("customer", kind="stable")
            .reset_index(drop=True)
            .rename(columns=CUSTOMER_HEADINGS)
        )
        st.table(shown)
        st.caption(
            f"source: customer_calib of run {extract['run_id']}; weeks are 7-day periods;"
            f" spend in {extract['currency']}; rows in hash-prefix order"
        )


def _step_seller() -> None:
    _chrome(STEP_SELLER, "Seller results", SELLER_BANNER)
    if st.button("← Back to step 1", key="back_seller"):
        st.session_state["step"] = 1
        st.rerun()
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


def _step_upload() -> None:
    _chrome(STEP_UPLOAD, "Upload a seller export", UPLOAD_BANNER)
    if st.button("← Back to step 1", key="back_upload"):
        st.session_state["step"] = 1
        st.rerun()
    dataset_id = st.selectbox("Local dataset", local.UPLOAD_DATASETS, key="upload_dataset")
    uploads = st.file_uploader(
        "Seller Centre order export (.xlsx, .csv or .zip)",
        type=["xlsx", "csv", "zip"],
        accept_multiple_files=True,
        key="upload_files",
    )
    if st.button("Run Stage 1 on the upload", key="upload_run", type="primary"):
        try:
            with st.spinner(UPLOAD_WAIT):
                outcome = local.ingest_upload(
                    dataset_id, [(f.name, f.getvalue()) for f in uploads or []]
                )
            st.success(f"Stage 1 run {outcome.run_id} of {dataset_id} {outcome.status}.")
            st.session_state["uploaded"] = dataset_id
        except Exception as exc:  # noqa: BLE001
            st.error(_refusal(exc))
    shown = st.session_state.get("uploaded")
    if shown:
        try:
            view = local.seller_view(shown)
        except Exception as exc:  # noqa: BLE001
            st.error(_refusal(exc))
            return
        st.caption(f"Upload of {view['dataset_id']}, Stage 1 run {view['run_id']}")
        _stage1_panel(view["report"])
        _customer_table(view)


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
    step = st.session_state.get("step", 1)
    if step == 4:
        _step_upload()
    elif step == 3:
        _step_seller()
    elif step == 2:
        _step_results()
    else:
        _step_build()


main()
