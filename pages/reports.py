"""Reports and Downloads page for RetailIQ."""

from __future__ import annotations

import streamlit as st

from modules.analytics import calculate_kpis, kpis_to_dataframe
from modules.insights import generate_business_insights, insights_to_dataframe, insights_to_text
from modules.ui_components import render_filters, render_footer, render_page_header


def render() -> None:
    """Render report previews and CSV/TXT export buttons."""
    df = st.session_state.get("active_df")
    cleaning_report = st.session_state.get("cleaning_report")
    source_name = st.session_state.get("dataset_source", "RetailIQ Dataset")

    render_page_header(
        "Reports & Downloads",
        "Export cleaned data, filtered subsets, KPI summaries, and rule-based business insight reports.",
    )

    if df is None or df.empty:
        st.warning("No valid data is currently loaded. Please load or upload a dataset first.")
        return

    filtered_df = render_filters(df, key_prefix="reports_page")
    kpis = calculate_kpis(filtered_df)
    kpi_df = kpis_to_dataframe(kpis)
    insights = generate_business_insights(filtered_df, cleaning_report=cleaning_report)
    insights_df = insights_to_dataframe(insights)
    insights_txt = insights_to_text(insights, kpis, dataset_name=source_name)

    st.markdown("### Export Analytical Artifacts")
    d_col1, d_col2 = st.columns(2)

    with d_col1:
        st.markdown(
            """
            <div class="riq-card">
                <div class="riq-card-title">1. Cleaned Full Dataset (CSV)</div>
                <p class="riq-card-body">All validated records currently stored in SQLite after data cleaning.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.download_button(
            label=f"Download Cleaned Dataset ({len(df):,} rows)",
            data=df.to_csv(index=False).encode("utf-8"),
            file_name="retailiq_cleaned_dataset.csv",
            mime="text/csv",
            width="stretch",
        )

        st.markdown(
            """
            <div class="riq-card" style="margin-top: 0.75rem;">
                <div class="riq-card-title">2. Filtered Dataset (CSV)</div>
                <p class="riq-card-body">Subset of cleaned records matching the date, category, and region filters above.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.download_button(
            label=f"Download Filtered Dataset ({len(filtered_df):,} rows)",
            data=filtered_df.to_csv(index=False).encode("utf-8"),
            file_name="retailiq_filtered_dataset.csv",
            mime="text/csv",
            width="stretch",
        )

    with d_col2:
        st.markdown(
            """
            <div class="riq-card">
                <div class="riq-card-title">3. KPI Summary Report (CSV)</div>
                <p class="riq-card-body">Calculated executive KPIs and their exact analytical formulas.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.download_button(
            label="Download KPI Summary (CSV)",
            data=kpi_df.to_csv(index=False).encode("utf-8"),
            file_name="retailiq_kpi_summary.csv",
            mime="text/csv",
            width="stretch",
        )

        st.markdown(
            """
            <div class="riq-card" style="margin-top: 0.75rem;">
                <div class="riq-card-title">4. Business Insights Report (TXT &amp; CSV)</div>
                <p class="riq-card-body">Rule-based business findings computed from your filtered dataset.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        sub_b1, sub_b2 = st.columns(2)
        with sub_b1:
            st.download_button(
                label="Download Insights (TXT)",
                data=insights_txt.encode("utf-8"),
                file_name="retailiq_business_insights.txt",
                mime="text/plain",
                width="stretch",
            )
        with sub_b2:
            st.download_button(
                label="Download Insights (CSV)",
                data=insights_df.to_csv(index=False).encode("utf-8"),
                file_name="retailiq_business_insights.csv",
                mime="text/csv",
                width="stretch",
            )

    st.markdown("### Report Preview")
    tab1, tab2 = st.tabs(["KPI Summary Table", "Formatted Text Report"])
    with tab1:
        st.dataframe(kpi_df, width="stretch", hide_index=True)
    with tab2:
        st.code(insights_txt, language="text")

    render_footer()
