"""Regional and City-level Analysis page for RetailIQ."""

from __future__ import annotations

import streamlit as st

from modules.analytics import city_performance, has_profit_data, regional_performance
from modules.ui_components import render_filters, render_footer, render_page_header
from modules.visualizations import plot_city_performance, plot_regional_performance


def render() -> None:
    """Render Regional and City sales performance safely."""
    df = st.session_state.get("active_df")
    render_page_header(
        "Regional Analysis",
        "Evaluate revenue, profitability, and order volume across geographic regions and cities.",
    )

    if df is None or df.empty:
        st.warning("No valid data is currently loaded. Please load or upload a dataset first.")
        return

    has_region = "region" in df.columns and not df["region"].isna().all()
    has_city = "city" in df.columns and not df["city"].isna().all()

    if not has_region and not has_city:
        st.info(
            "Regional analysis is unavailable for the active dataset because neither 'region' nor 'city' columns were mapped. "
            "Upload a dataset with location columns or map them on the Data Upload & Cleaning page."
        )
        render_footer()
        return

    filtered_df = render_filters(df, key_prefix="reg_page", allow_date=True, allow_category=True, allow_region=False)
    if filtered_df.empty:
        st.info("No records match the selected date and category filters.")
        return

    reg_df = regional_performance(filtered_df)
    city_df = city_performance(filtered_df)
    profit_ok = has_profit_data(filtered_df)

    if not reg_df.empty:
        col1, col2 = st.columns(2)
        with col1:
            st.plotly_chart(
                plot_regional_performance(reg_df, metric="total_revenue", title="Revenue by Region"),
                width="stretch",
            )
        with col2:
            if profit_ok:
                st.plotly_chart(
                    plot_regional_performance(reg_df, metric="total_profit", title="Profit by Region"),
                    width="stretch",
                )
            else:
                st.plotly_chart(
                    plot_regional_performance(reg_df, metric="total_orders", title="Orders by Region"),
                    width="stretch",
                )

        if profit_ok:
            st.plotly_chart(
                plot_regional_performance(reg_df, metric="total_orders", title="Orders by Region"),
                width="stretch",
            )

        st.markdown("### Regional Summary Table")
        reg_display = reg_df.rename(
            columns={
                "region": "Region",
                "total_revenue": "Revenue ($)",
                "total_profit": "Profit ($)",
                "profit_margin_pct": "Margin (%)",
                "total_orders": "Orders",
                "total_quantity": "Units Sold",
                "revenue_share_pct": "Revenue Share (%)",
            }
        )
        if not profit_ok:
            reg_display = reg_display.drop(columns=["Profit ($)", "Margin (%)"], errors="ignore")
        st.dataframe(reg_display, width="stretch", hide_index=True)
    else:
        st.info("Region column is unavailable; displaying city-level metrics below.")

    if not city_df.empty:
        st.markdown("### City-Level Performance")
        st.plotly_chart(plot_city_performance(city_df, top_n=12), width="stretch")
        city_display = city_df.rename(
            columns={
                "city": "City",
                "region": "Region",
                "total_revenue": "Revenue ($)",
                "total_profit": "Profit ($)",
                "total_orders": "Orders",
                "total_quantity": "Units Sold",
                "revenue_share_pct": "Revenue Share (%)",
            }
        )
        if not profit_ok:
            city_display = city_display.drop(columns=["Profit ($)"], errors="ignore")
        st.dataframe(city_display, width="stretch", hide_index=True)

    render_footer()
