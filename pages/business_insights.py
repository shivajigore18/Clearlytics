"""Rule-Based Business Insights and SQL Verification page for RetailIQ."""

from __future__ import annotations

import streamlit as st

from modules.database import query_monthly_sales, query_revenue_by_category
from modules.insights import generate_business_insights
from modules.ui_components import render_filters, render_footer, render_insight_cards, render_page_header


def render() -> None:
    """Render deterministic business insights and live SQL analytical queries."""
    df = st.session_state.get("active_df")
    cleaning_report = st.session_state.get("cleaning_report")

    render_page_header(
        "Business Insights",
        "Deterministic, calculation-backed insights derived directly from your validated dataset and SQLite queries.",
        badge_text="Zero Synthetic Insights",
    )

    if df is None or df.empty:
        st.warning("No valid data is currently loaded. Please load or upload a dataset first.")
        return

    filtered_df = render_filters(df, key_prefix="insights_page")
    insights = generate_business_insights(filtered_df, cleaning_report=cleaning_report)

    st.markdown("### Key Findings")
    render_insight_cards(insights)

    st.markdown("### SQLite Parameterized Aggregations")
    st.caption(
        "RetailIQ stores validated transactions in `retailiq.db` and executes parameterized SQL queries for backend aggregations."
    )
    sql_c1, sql_c2 = st.columns(2)
    with sql_c1:
        st.markdown("#### SQL Query: Category Summary")
        st.dataframe(query_revenue_by_category(), width="stretch", hide_index=True)
    with sql_c2:
        st.markdown("#### SQL Query: Monthly Sales Summary")
        st.dataframe(query_monthly_sales(), width="stretch", hide_index=True)

    render_footer()
