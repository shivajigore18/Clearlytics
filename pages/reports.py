"""Reports page: Download cleaned CSV/Excel, quality report, cleaning log, and analytics summary."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.analytics import detect_dataset_domain, generate_dynamic_kpis
from modules.insights import generate_auto_insights
from modules.profiler import detect_column_types
from modules.report_builder import (
    build_analytics_summary_text,
    build_data_quality_report_text,
    dataframe_to_csv_bytes,
    dataframe_to_excel_bytes,
)
from modules.ui_components import render_footer, render_page_header


def _navigate_to(page_name: str) -> None:
    st.session_state["active_page"] = page_name


def render() -> None:
    """Render report previews and downloadable files for the cleaned dataset."""
    file_meta = st.session_state.get("file_metadata") or {}
    original_profile = st.session_state.get("original_profile")
    cleaned_df = st.session_state.get("cleaned_df")
    cleaning_approved = st.session_state.get("cleaning_approved", False)

    render_page_header(
        "Reports & Downloads",
        "Export your cleaned dataset, data-quality audit, cleaning operation log, and analytics summary.",
        badge_text=f"Source: {file_meta.get('filename', 'None')}",
    )

    if st.session_state.get("original_df") is None or original_profile is None:
        st.info("Upload a dataset on the Home page to generate reports.")
        st.button("Go to Home", type="primary", on_click=_navigate_to, args=("Home",))
        render_footer()
        return

    if not cleaning_approved or cleaned_df is None:
        st.warning("Cleaning approval is pending. Approve cleaning on the Data Cleaning page to unlock Reports.")
        st.button("Go to Data Cleaning", type="primary", on_click=_navigate_to, args=("Data Cleaning",))
        render_footer()
        return

    before_stats = original_profile["summary"]
    after_stats = st.session_state.get("after_stats") or before_stats
    cleaning_log = st.session_state.get("cleaning_log") or []

    col_types_df = detect_column_types(cleaned_df)
    domain = st.session_state.get("detected_domain") or detect_dataset_domain(cleaned_df, col_types_df)
    kpis = st.session_state.get("auto_kpis") or generate_dynamic_kpis(cleaned_df, col_types_df, domain=domain)
    insights = st.session_state.get("auto_insights") or generate_auto_insights(
        cleaned_df, col_types_df, domain=domain, before_stats=before_stats, after_stats=after_stats
    )

    quality_report_txt = build_data_quality_report_text(file_meta, original_profile, after_stats=after_stats)
    analytics_summary_txt = build_analytics_summary_text(
        file_meta, before_stats, after_stats, domain=domain, kpis=kpis, insights=insights
    )
    log_df = pd.DataFrame(cleaning_log) if cleaning_log else pd.DataFrame(
        [{"timestamp": "", "operation": "None", "column": "All", "affected_count": 0, "action": "No changes required", "status": "Approved"}]
    )

    # Original vs Cleaned comparison summary
    st.markdown("### Dataset Comparison Summary")
    cmp_df = pd.DataFrame(
        [
            {"Metric": "Total Rows", "Original": f"{before_stats['total_rows']:,}", "Cleaned": f"{after_stats['total_rows']:,}"},
            {"Metric": "Total Columns", "Original": f"{before_stats['total_columns']:,}", "Cleaned": f"{after_stats['total_columns']:,}"},
            {"Metric": "Missing Cells", "Original": f"{before_stats['missing_cells']:,}", "Cleaned": f"{after_stats['missing_cells']:,}"},
            {"Metric": "Duplicate Rows", "Original": f"{before_stats['duplicate_rows']:,}", "Cleaned": f"{after_stats['duplicate_rows']:,}"},
            {"Metric": "Completeness (%)", "Original": f"{before_stats['completeness_pct']:.2f}%", "Cleaned": f"{after_stats['completeness_pct']:.2f}%"},
        ]
    )
    st.dataframe(cmp_df, width="stretch", hide_index=True)

    st.markdown("### Download Files")
    d1, d2 = st.columns(2)
    with d1:
        st.download_button(
            label=f"Download Cleaned Dataset (CSV - {len(cleaned_df):,} rows)",
            data=dataframe_to_csv_bytes(cleaned_df),
            file_name="clearlytics_cleaned_dataset.csv",
            mime="text/csv",
            width="stretch",
            type="primary",
        )
        st.download_button(
            label="Download Data-Quality Report (TXT)",
            data=quality_report_txt.encode("utf-8"),
            file_name="clearlytics_data_quality_report.txt",
            mime="text/plain",
            width="stretch",
        )
        st.download_button(
            label="Download Analytics Summary (TXT)",
            data=analytics_summary_txt.encode("utf-8"),
            file_name="clearlytics_analytics_summary.txt",
            mime="text/plain",
            width="stretch",
        )

    with d2:
        st.download_button(
            label=f"Download Cleaned Dataset (Excel .xlsx - {len(cleaned_df):,} rows)",
            data=dataframe_to_excel_bytes(cleaned_df),
            file_name="clearlytics_cleaned_dataset.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            width="stretch",
            type="primary",
        )
        st.download_button(
            label="Download Cleaning Operation Log (CSV)",
            data=dataframe_to_csv_bytes(log_df),
            file_name="clearlytics_cleaning_log.csv",
            mime="text/csv",
            width="stretch",
        )

    st.markdown("### Report Previews")
    t1, t2, t3 = st.tabs(["Data-Quality Report", "Cleaning Log", "Analytics Summary"])
    with t1:
        st.code(quality_report_txt, language="text")
    with t2:
        st.dataframe(log_df, width="stretch", hide_index=True)
    with t3:
        st.code(analytics_summary_txt, language="text")

    render_footer()
