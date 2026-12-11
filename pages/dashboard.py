"""Executive Dashboard page for RetailIQ."""

from __future__ import annotations

import streamlit as st

from modules.analytics import (
    calculate_kpis,
    category_performance,
    monthly_performance,
    payment_method_distribution,
    product_performance,
    regional_performance,
    city_performance,
)
from modules.ui_components import render_filters, render_footer, render_kpi_row, render_page_header
from modules.visualizations import (
    plot_category_bar,
    plot_city_performance,
    plot_monthly_profit_trend,
    plot_monthly_revenue_trend,
    plot_payment_distribution,
    plot_regional_performance,
    plot_top_products,
)


def render() -> None:
    """Render the Executive Dashboard with live filters, KPIs, and interactive charts."""
    df = st.session_state.get("active_df")
    source_label = st.session_state.get("dataset_source", "No dataset loaded")

    render_page_header(
        "Executive Dashboard",
        "Monitor revenue, profitability, product leaders, and geographic performance across your active retail dataset.",
        badge_text=f"Active Source: {source_label}",
    )

    if df is None or df.empty:
        st.warning("No valid data is currently loaded. Go to 'Data Upload & Cleaning' to upload a file or load the sample dataset.")
        return

    filtered_df = render_filters(df, key_prefix="exec_dash")
    if filtered_df.empty:
        st.info("No transactions match the selected filters. Adjust your date, category, or region selections.")
        return

    kpis = calculate_kpis(filtered_df)
    render_kpi_row(kpis)

    monthly_df = monthly_performance(filtered_df)
    cat_df = category_performance(filtered_df)
    prod_df = product_performance(filtered_df)
    reg_df = regional_performance(filtered_df)
    city_df = city_performance(filtered_df)
    pay_df = payment_method_distribution(filtered_df)

    # Row 1: Monthly trends
    col1, col2 = st.columns(2)
    with col1:
        st.plotly_chart(plot_monthly_revenue_trend(monthly_df), width="stretch")
    with col2:
        if kpis["profit_available"]:
            st.plotly_chart(plot_monthly_profit_trend(monthly_df), width="stretch")
        else:
            st.info("Monthly profit trend is unavailable because cost/profit values are missing in this dataset.")

    # Row 2: Category performance
    col3, col4 = st.columns(2)
    with col3:
        st.plotly_chart(plot_category_bar(cat_df, metric="total_revenue", title="Revenue by Category"), width="stretch")
    with col4:
        if kpis["profit_available"]:
            st.plotly_chart(plot_category_bar(cat_df, metric="total_profit", title="Profit by Category"), width="stretch")
        else:
            st.info("Profit by category is unavailable because cost/profit values are missing in this dataset.")

    # Row 3: Top 10 Products & Regional/City Sales
    col5, col6 = st.columns(2)
    with col5:
        top10 = prod_df.head(10)
        st.plotly_chart(
            plot_top_products(top10, metric="total_revenue", title="Top 10 Products by Revenue"),
            width="stretch",
        )
    with col6:
        if not reg_df.empty:
            st.plotly_chart(
                plot_regional_performance(reg_df, metric="total_revenue", title="Sales Revenue by Region"),
                width="stretch",
            )
        elif not city_df.empty:
            st.plotly_chart(plot_city_performance(city_df), width="stretch")
        else:
            st.info("Regional sales chart is unavailable because neither region nor city columns exist in the dataset.")

    # Row 4: Payment method distribution if available + summary table
    if not pay_df.empty:
        col7, col8 = st.columns([1.1, 1.3])
        with col7:
            st.plotly_chart(plot_payment_distribution(pay_df), width="stretch")
        with col8:
            st.markdown("#### Payment Method Summary")
            st.dataframe(
                pay_df.rename(
                    columns={
                        "payment_method": "Payment Method",
                        "total_orders": "Orders",
                        "total_revenue": "Revenue ($)",
                        "revenue_share_pct": "Share (%)",
                    }
                ),
                width="stretch",
                hide_index=True,
            )

    render_footer()
