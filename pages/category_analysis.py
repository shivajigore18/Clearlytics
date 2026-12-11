"""Category Analysis page for RetailIQ."""

from __future__ import annotations

import streamlit as st

from modules.analytics import category_performance, has_profit_data
from modules.ui_components import render_filters, render_footer, render_page_header
from modules.visualizations import plot_category_bar, plot_category_share


def render() -> None:
    """Render Category Analysis charts, highlights, and breakdown table."""
    df = st.session_state.get("active_df")
    render_page_header(
        "Category Analysis",
        "Compare product categories across revenue, profit, unit volume, and overall portfolio share.",
    )

    if df is None or df.empty:
        st.warning("No valid data is currently loaded. Please load or upload a dataset first.")
        return

    filtered_df = render_filters(df, key_prefix="cat_page", allow_date=True, allow_category=False, allow_region=True)
    if filtered_df.empty:
        st.info("No records match the selected date and region filters.")
        return

    cat_df = category_performance(filtered_df)
    profit_ok = has_profit_data(filtered_df)

    if not cat_df.empty:
        top_cat = cat_df.iloc[0]
        low_cat = cat_df.iloc[-1]
        h1, h2 = st.columns(2)
        with h1:
            st.markdown(
                f"""
                <div class="riq-kpi-card">
                    <div class="riq-kpi-label">Highest-Performing Category</div>
                    <div class="riq-kpi-value">{top_cat['category']}</div>
                    <div class="riq-kpi-sub">${top_cat['total_revenue']:,.2f} ({top_cat['revenue_share_pct']:.1f}% of revenue)</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with h2:
            st.markdown(
                f"""
                <div class="riq-kpi-card olive">
                    <div class="riq-kpi-label">Lowest-Performing Category</div>
                    <div class="riq-kpi-value">{low_cat['category']}</div>
                    <div class="riq-kpi-sub">${low_cat['total_revenue']:,.2f} ({low_cat['revenue_share_pct']:.1f}% of revenue)</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(plot_category_bar(cat_df, metric="total_revenue", title="Revenue by Category"), width="stretch")
    with c2:
        if profit_ok:
            st.plotly_chart(plot_category_bar(cat_df, metric="total_profit", title="Profit by Category"), width="stretch")
        else:
            st.info("Profit by category chart is unavailable because cost/profit values are missing.")

    c3, c4 = st.columns(2)
    with c3:
        st.plotly_chart(plot_category_bar(cat_df, metric="total_quantity", title="Quantity Sold by Category"), width="stretch")
    with c4:
        st.plotly_chart(plot_category_share(cat_df), width="stretch")

    st.markdown("### Category Contribution Table")
    display_df = cat_df.rename(
        columns={
            "category": "Category",
            "total_revenue": "Revenue ($)",
            "total_profit": "Profit ($)",
            "profit_margin_pct": "Margin (%)",
            "total_quantity": "Units Sold",
            "total_orders": "Orders",
            "revenue_share_pct": "Contribution (%)",
        }
    )
    if not profit_ok:
        display_df = display_df.drop(columns=["Profit ($)", "Margin (%)"], errors="ignore")

    st.dataframe(display_df, width="stretch", hide_index=True)
    render_footer()
