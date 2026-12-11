"""Data Upload, Column Mapping, Data Cleaning, and SQLite Persistence page."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.data_cleaning import clean_retail_data
from modules.data_loader import (
    STANDARD_COLUMNS,
    apply_column_mapping,
    load_sample_dataset,
    load_uploaded_file,
    suggest_column_mapping,
)
from modules.database import get_database_summary, replace_sales_data
from modules.ui_components import render_footer, render_page_header


def _commit_cleaned_dataset(raw_df: pd.DataFrame, mapping: dict[str, str | None], source_name: str) -> None:
    """Apply mapping, run data cleaning, persist to SQLite, and update session state."""
    mapped_df = apply_column_mapping(raw_df, mapping)
    result = clean_retail_data(mapped_df)

    replace_sales_data(
        result.cleaned_df,
        source_name=source_name,
        profit_available=result.report["profit_available"],
    )

    st.session_state["raw_df"] = raw_df
    st.session_state["active_df"] = result.cleaned_df
    st.session_state["excluded_df"] = result.excluded_df
    st.session_state["cleaning_report"] = result.report
    st.session_state["dataset_source"] = source_name


def render() -> None:
    """Render the Data Upload, Column Mapping, and Data Cleaning workflow."""
    render_page_header(
        "Data Upload & Data Cleaning",
        "Upload CSV or Excel retail files, map custom column names, inspect validation checks, and persist clean data into SQLite.",
        badge_text="Transparent Validation Pipeline",
    )

    # Section 1: Sample & Upload controls
    st.markdown("### 1. Choose Data Source")
    btn_col1, btn_col2 = st.columns(2)
    with btn_col1:
        if st.button("Load Clean Sample Dataset (1,500 rows - Synthetic)", width="stretch", type="primary"):
            sample_df = load_sample_dataset(raw=False)
            st.session_state["pending_raw_df"] = sample_df
            st.session_state["pending_source_name"] = "Sample Retail Dataset (Synthetic - Clean)"
            st.session_state["pending_mapping_id"] = f"clean_{len(sample_df)}"
            _commit_cleaned_dataset(
                sample_df,
                suggest_column_mapping(sample_df.columns.tolist()),
                "Sample Retail Dataset (Synthetic - Clean)",
            )
            st.success("Loaded clean synthetic sample dataset and replaced active SQLite records.")

    with btn_col2:
        if st.button("Load Raw Demo Dataset with Quality Issues (Synthetic)", width="stretch"):
            raw_demo = load_sample_dataset(raw=True)
            st.session_state["pending_raw_df"] = raw_demo
            st.session_state["pending_source_name"] = "Sample Retail Dataset (Synthetic - Raw Demo)"
            st.session_state["pending_mapping_id"] = f"raw_{len(raw_demo)}"
            _commit_cleaned_dataset(
                raw_demo,
                suggest_column_mapping(raw_demo.columns.tolist()),
                "Sample Retail Dataset (Synthetic - Raw Demo)",
            )
            st.success("Loaded raw synthetic demo dataset, ran data cleaning, and updated SQLite.")

    uploaded_file = st.file_uploader(
        "Or upload your own retail dataset (.csv or .xlsx)",
        type=["csv", "xlsx"],
        help="Supported formats: UTF-8/Latin-1 CSV or Excel (.xlsx). All existing SQLite records will be replaced when you apply the cleaned dataset.",
    )

    if uploaded_file is not None:
        file_token = f"{uploaded_file.name}_{uploaded_file.size}"
        if st.session_state.get("last_uploaded_token") != file_token:
            try:
                loaded_df = load_uploaded_file(uploaded_file, filename=uploaded_file.name)
                st.session_state["pending_raw_df"] = loaded_df
                st.session_state["pending_source_name"] = f"Uploaded File: {uploaded_file.name}"
                st.session_state["pending_mapping_id"] = file_token
                st.session_state["last_uploaded_token"] = file_token
                st.info(f"Loaded '{uploaded_file.name}' ({len(loaded_df):,} rows, {len(loaded_df.columns)} columns). Review column mapping below and click Apply.")
            except Exception as exc:
                st.error(f"Could not read uploaded file: {exc}")

    # Section 2: Column Mapping Interface
    pending_df = st.session_state.get("pending_raw_df", st.session_state.get("raw_df"))
    pending_name = st.session_state.get("pending_source_name", st.session_state.get("dataset_source", "Active Dataset"))

    if pending_df is not None and not pending_df.empty:
        st.markdown("### 2. Column Mapping")
        st.caption(
            "Map your file's column headers to RetailIQ standard fields. Common alternatives like 'Sales', 'Transaction ID', or 'Location' are auto-detected."
        )

        source_cols = pending_df.columns.tolist()
        options = ["(Not present)"] + source_cols
        suggested = suggest_column_mapping(source_cols)
        mapping_id = st.session_state.get("pending_mapping_id", "default")

        selected_mapping: dict[str, str | None] = {}
        map_cols = st.columns(4)
        for idx, std_col in enumerate(STANDARD_COLUMNS):
            default_src = suggested.get(std_col)
            default_index = options.index(default_src) if default_src in options else 0
            with map_cols[idx % 4]:
                choice = st.selectbox(
                    label=std_col,
                    options=options,
                    index=default_index,
                    key=f"colmap_{mapping_id}_{std_col}",
                )
                selected_mapping[std_col] = None if choice == "(Not present)" else choice

        if st.button("Apply Mapping, Clean & Replace Active Dataset", type="primary"):
            _commit_cleaned_dataset(pending_df, selected_mapping, pending_name)
            st.success(f"Cleaned dataset from '{pending_name}' has replaced the active SQLite dataset.")

    # Section 3: Data Quality Report
    report = st.session_state.get("cleaning_report")
    active_df = st.session_state.get("active_df")
    excluded_df = st.session_state.get("excluded_df")
    raw_df = st.session_state.get("raw_df")

    if report:
        st.markdown("### 3. Data-Quality Report")
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Total Uploaded Rows", f"{report['total_uploaded_rows']:,}")
        m2.metric("Valid Rows Retained", f"{report['valid_rows']:,}")
        m3.metric("Excluded Rows", f"{report['removed_rows']:,}")
        m4.metric("Duplicate Rows Flagged", f"{report['duplicate_rows']:,}")

        if not report["profit_available"]:
            st.warning(report["profit_message"])
        else:
            st.info(report["profit_message"])

        q_col1, q_col2 = st.columns(2)
        with q_col1:
            st.markdown("#### Cleaning Operations Performed")
            if report["operations_performed"]:
                for op in report["operations_performed"]:
                    st.markdown(f"- {op}")
            else:
                st.write("No corrective operations were required.")

        with q_col2:
            st.markdown("#### Missing Values Detected (Before Cleaning)")
            missing_map = report.get("missing_by_column", {})
            if missing_map:
                miss_df = pd.DataFrame(
                    [{"Column": k, "Missing Count": v} for k, v in missing_map.items()]
                ).sort_values("Missing Count", ascending=False)
                st.dataframe(miss_df, width="stretch", hide_index=True)
            else:
                st.success("Zero missing values detected in uploaded columns.")

        # Excluded rows audit table
        st.markdown("#### Excluded Rows Audit Log")
        if excluded_df is not None and not excluded_df.empty:
            st.caption("No records are silently deleted. Every excluded row and its validation reason are shown below.")
            breakdown = report.get("issue_breakdown", {})
            if breakdown:
                bd_df = pd.DataFrame(
                    [{"Exclusion Reason": k, "Row Count": v} for k, v in breakdown.items()]
                ).sort_values("Row Count", ascending=False)
                st.dataframe(bd_df, width="stretch", hide_index=True)
            st.dataframe(excluded_df.head(200), width="stretch", hide_index=True)
        else:
            st.success("No rows were excluded; 100% of records passed validation.")

        # Original vs Cleaned Preview
        st.markdown("### 4. Original vs. Cleaned Dataset Preview")
        tab_clean, tab_orig = st.tabs(["Cleaned Dataset", "Original Dataset"])
        with tab_clean:
            if active_df is not None and not active_df.empty:
                st.dataframe(active_df.head(100), width="stretch", hide_index=True)
            else:
                st.warning("Cleaned dataset has 0 valid rows.")
        with tab_orig:
            if raw_df is not None and not raw_df.empty:
                st.dataframe(raw_df.head(100), width="stretch", hide_index=True)
            else:
                st.info("Original dataset preview is unavailable.")

    # Section 5: SQLite Database Status
    st.markdown("### 5. SQLite Database Status (`retailiq.db`)")
    db_info = get_database_summary()
    db_c1, db_c2 = st.columns(2)
    with db_c1:
        st.write(f"**Table:** `{db_info['table_name']}`")
        st.write(f"**Stored Valid Rows:** `{db_info['row_count']:,}`")
        st.write(f"**Unique Orders:** `{db_info['unique_orders']:,}`")
        st.write(f"**Active Source:** {db_info['source_name']}")
    with db_c2:
        st.write(f"**Date Coverage:** `{db_info['min_date']}` to `{db_info['max_date']}`")
        st.write(f"**Active Indexes:** `{', '.join(db_info['indexes']) or 'None'}`")
        st.write(f"**Replace-Dataset Policy:** Replacing source clears prior `sales` rows atomically before inserting validated records.")

    render_footer()
