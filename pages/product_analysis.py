"""Product Performance analysis page for RetailIQ."""

from __future__ import annotations

import streamlit as st

from modules.analytics import has_profit_data, product_performance
from modules.ui_components import render_filters, render_footer, render_page_header
from modules.visualizations import NAVY, OLIVE, plot_top_products


def render() -> None:
    """Render Product Performance analytics with category and date filtering."""
    df = st.session_state.get("active_df")
    render_page_header(
        "Product Performance",
        "Evaluate top-selling and underperforming SKUs by revenue, profit, unit volume, and revenue contribution.",
    )

    if df is None or df.empty:
        st.warning("No valid data is currently loaded. Please load or upload a dataset first.")
        return

    filtered_df = render_filters(df, key_prefix="prod_page", allow_date=True, allow_category=True, allow_region=False)
    if filtered_df.empty:
        st.info("No product records match the selected date and category filters.")
        return

    prod_df = product_performance(filtered_df)
    profit_ok = has_profit_data(filtered_df)

    # Top 10 Revenue & Top 10 Profit
    col1, col2 = st.columns(2)
    with col1:
        top10_rev = prod_df.sort_values("total_revenue", ascending=False).head(10)
        st.plotly_chart(
            plot_top_products(top10_rev, metric="total_revenue", title="Top 10 Products by Revenue", color=NAVY),
            width="stretch",
        )
    with col2:
        if profit_ok:
            top10_prof = prod_df.sort_values("total_profit", ascending=False).head(10)
            st.plotly_chart(
                plot_top_products(top10_prof, metric="total_profit", title="Top 10 Products by Profit", color=OLIVE),
                width="stretch",
            )
        else:
            st.info("Top 10 products by profit is unavailable because cost/profit values are missing in this dataset.")

    # Quantity sold & Lowest-performing products
    col3, col4 = st.columns(2)
    with col3:
        top10_qty = prod_df.sort_values("total_quantity", ascending=False).head(10)
        st.plotly_chart(
            plot_top_products(top10_qty, metric="total_quantity", title="Top 10 Products by Quantity Sold", color="#355C8A"),
            width="stretch",
        )
    with col4:
        bottom10_rev = prod_df.sort_values("total_revenue", ascending=True).head(10)
        st.plotly_chart(
            plot_top_products(
                bottom10_rev,
                metric="total_revenue",
                title="Lowest-Performing Products by Revenue",
                color="#7E8D9E",
                ascending_sort=False,
            ),
            width="stretch",
        )

    st.markdown("### Complete Product Breakdown & Revenue Contribution")
    display_df = prod_df.rename(
        columns={
            "product_name": "Product",
            "category": "Category",
            "total_revenue": "Revenue ($)",
            "total_profit": "Profit ($)",
            "profit_margin_pct": "Margin (%)",
            "total_quantity": "Units Sold",
            "total_orders": "Orders",
            "avg_selling_price": "Avg Price ($)",
            "revenue_share_pct": "Revenue Share (%)",
        }
    )
    if not profit_ok:
        display_df = display_df.drop(columns=["Profit ($)", "Margin (%)"], errors="ignore")

    st.dataframe(display_df, width="stretch", hide_index=True)
    render_footer()
