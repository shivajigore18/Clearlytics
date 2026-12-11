"""Home page: Smart CSV/Excel upload, automatic profiling preview, and quick overview."""

from __future__ import annotations

import streamlit as st

from modules.data_loader import SAMPLE_CLEAN_PATH, SAMPLE_RAW_PATH, load_dataset_with_metadata
from modules.ui_components import render_footer
from modules.workflow_state import register_uploaded_dataset


def _navigate_to(page_name: str) -> None:
    st.session_state["active_page"] = page_name


def render() -> None:
    """Render the streamlined Home upload & overview page."""
    st.markdown(
        """
        <div class="riq-hero">
            <span class="riq-hero-eyebrow">Clearlytics &bull; Smart Data Cleaning &amp; Analytics Platform</span>
            <h1>Upload. Clean. Understand.</h1>
            <p>
                Upload any dataset — sales, customer, employee, or general tabular data. Clearlytics automatically
                profiles columns, detects data-quality issues, lets you approve safe cleaning in one click,
                and unlocks tailored KPIs, visualizations, and reports.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # Prominent Upload Section
    st.markdown("### Upload Your Dataset")
    uploaded = st.file_uploader(
        "Upload a CSV, XLSX, or XLS file",
        type=["csv", "xlsx", "xls"],
        help="Any tabular CSV or Excel dataset is supported. Uploading a new file resets previous cleaning and analytics results.",
    )

    if uploaded is not None:
        token = f"{uploaded.name}::{uploaded.size}"
        if st.session_state.get("upload_token") != token:
            try:
                with st.spinner("Reading file and running automatic data profiling..."):
                    df, meta = load_dataset_with_metadata(uploaded, filename=uploaded.name)
                    register_uploaded_dataset(st.session_state, df, meta)
                    st.session_state["upload_token"] = token
                st.success(f"Loaded '{meta['filename']}' ({meta['row_count']:,} rows x {meta['column_count']} columns). Ready for Clearlytics Data Cleaning.")
            except Exception as exc:
                st.error(f"Could not process file '{uploaded.name}': {exc}")

    # Optional Sample Dataset Quick-Try
    with st.expander("Or try Clearlytics with a bundled synthetic demo dataset"):
        s_col1, s_col2 = st.columns(2)
        with s_col1:
            if st.button("Load Messy Retail Demo (468 rows - Synthetic)", width="stretch", key="load_raw_sample"):
                df, meta = load_dataset_with_metadata(SAMPLE_RAW_PATH)
                meta["filename"] = "sample_retail_data_raw.csv (Synthetic Demo)"
                register_uploaded_dataset(st.session_state, df, meta)
                st.session_state["upload_token"] = "sample_raw"
                st.success("Loaded messy synthetic demo dataset. Review detected issues in Data Cleaning.")
        with s_col2:
            if st.button("Load Clean Retail Demo (1,500 rows - Synthetic)", width="stretch", key="load_clean_sample"):
                df, meta = load_dataset_with_metadata(SAMPLE_CLEAN_PATH)
                meta["filename"] = "sample_retail_data.csv (Synthetic Demo)"
                register_uploaded_dataset(st.session_state, df, meta)
                st.session_state["upload_token"] = "sample_clean"
                st.success("Loaded clean synthetic demo dataset. Proceed to Data Cleaning to approve.")

    original_df = st.session_state.get("original_df")
    file_meta = st.session_state.get("file_metadata")
    profile = st.session_state.get("original_profile")

    if original_df is None or profile is None:
        st.markdown("### How It Works")
        c1, c2, c3 = st.columns(3)
        cards = [
            ("1. Upload Any Dataset", "Drop in any CSV, XLSX, or XLS file. Clearlytics detects encodings, column types, and potential issues automatically."),
            ("2. One-Click Cleaning", "Inspect plain-English recommendations, optionally check sparse/constant column removals, and click Approve & Clean Dataset."),
            ("3. Instant Analytics & Reports", "Explore adaptive KPIs, interactive Plotly charts, data-supported insights, and downloadable Excel/CSV reports."),
        ]
        for col, (title, body) in zip((c1, c2, c3), cards):
            with col:
                st.markdown(
                    f"""
                    <div class="riq-card">
                        <div class="riq-card-title">{title}</div>
                        <p class="riq-card-body">{body}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
        render_footer()
        return

    # Dataset Overview
    summary = profile["summary"]
    st.markdown("### Uploaded File Summary")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Filename", str(file_meta.get("filename", "Dataset"))[:26])
    m2.metric("Rows", f"{summary['total_rows']:,}")
    m3.metric("Columns", f"{summary['total_columns']:,}")
    m4.metric("File Size", f"{file_meta.get('file_size_label', 'N/A')} ({file_meta.get('file_format', '')})")

    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Missing Cells", f"{summary['missing_cells']:,}")
    q2.metric("Duplicate Rows", f"{summary['duplicate_rows']:,}")
    q3.metric("Detected Issues", f"{summary['issues_count']:,}")
    q4.metric("Completeness", f"{summary['completeness_pct']:.1f}%")

    # Action CTA to proceed to Data Cleaning
    cta1, cta2, _ = st.columns([1.6, 1.6, 2.8])
    with cta1:
        st.button(
            "Review & Clean Dataset",
            type="primary",
            width="stretch",
            on_click=_navigate_to,
            args=("Data Cleaning",),
        )
    if st.session_state.get("cleaning_approved"):
        with cta2:
            st.button(
                "Open Analytics",
                width="stretch",
                on_click=_navigate_to,
                args=("Analytics",),
            )

    tab_preview, tab_types = st.tabs(["First 10 Rows Preview", "Detected Column Types"])
    with tab_preview:
        st.dataframe(original_df.head(10), width="stretch", hide_index=True)
    with tab_types:
        col_types = profile["column_types"].rename(
            columns={
                "column_name": "Column",
                "pandas_dtype": "Raw Type",
                "semantic_type": "Detected Category",
                "non_null_count": "Non-Null",
                "missing_count": "Missing",
                "missing_pct": "Missing (%)",
                "unique_count": "Unique Values",
                "sample_values": "Sample Values",
            }
        )
        st.dataframe(col_types, width="stretch", hide_index=True)

    render_footer()
