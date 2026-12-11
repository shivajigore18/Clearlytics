"""Shared Streamlit UI components and filter controls for RetailIQ."""

from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd
import streamlit as st

from modules.analytics import filter_dataframe


def render_page_header(title: str, subtitle: str, badge_text: str | None = None) -> None:
    """Render a consistent page header banner."""
    badge_html = (
        f'<span class="riq-status-pill" style="margin-bottom: 0.55rem;">{escape(badge_text)}</span>'
        if badge_text
        else ""
    )
    st.markdown(
        f"""
        <div class="riq-page-header riq-animate">
            {badge_html}
            <h2>{escape(title)}</h2>
            <p>{escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_row(kpis: dict[str, Any]) -> None:
    """Render the six executive KPI cards in a responsive grid."""
    profit_str = f"${kpis['total_profit']:,.2f}" if kpis.get("total_profit") is not None else "Unavailable"
    profit_sub = "Net profit on valid rows" if kpis.get("profit_available") else "Cost/profit columns missing"

    margin_str = f"{kpis['profit_margin']:.2f}%" if kpis.get("profit_margin") is not None else "Unavailable"
    margin_sub = "Profit / Revenue x 100" if kpis.get("profit_available") else "Requires valid profit data"

    cards = [
        ("Total Revenue", f"${kpis['total_revenue']:,.2f}", "Sum of valid sales revenue", ""),
        ("Total Profit", profit_str, profit_sub, "olive"),
        ("Total Orders", f"{kpis['total_orders']:,}", "Unique order IDs", ""),
        ("Total Quantity Sold", f"{kpis['total_quantity']:,}", "Total units sold", "olive"),
        ("Average Order Value", f"${kpis['average_order_value']:,.2f}", "Revenue / Total Orders", ""),
        ("Profit Margin", margin_str, margin_sub, "olive"),
    ]

    cols = st.columns(3)
    for idx, (label, value, sub, variant) in enumerate(cards):
        with cols[idx % 3]:
            st.markdown(
                f"""
                <div class="riq-kpi-card {variant}" style="margin-bottom: 0.85rem;">
                    <div class="riq-kpi-label">{escape(label)}</div>
                    <div class="riq-kpi-value">{escape(value)}</div>
                    <div class="riq-kpi-sub">{escape(sub)}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_filters(
    df: pd.DataFrame,
    key_prefix: str,
    allow_date: bool = True,
    allow_category: bool = True,
    allow_region: bool = True,
) -> pd.DataFrame:
    """Render interactive filters and return the filtered DataFrame."""
    if df is None or df.empty:
        return pd.DataFrame() if df is None else df.copy()

    dates = pd.to_datetime(df["order_date"], errors="coerce").dropna()
    min_date = dates.min().date() if not dates.empty else None
    max_date = dates.max().date() if not dates.empty else None

    categories = sorted(df["category"].dropna().unique().tolist()) if "category" in df.columns else []
    has_region = "region" in df.columns and not df["region"].isna().all()
    regions = sorted(df["region"].dropna().unique().tolist()) if has_region else []

    with st.expander("Filter Dataset", expanded=True):
        cols = st.columns(3)
        start_date, end_date = min_date, max_date
        selected_categories = categories
        selected_regions = regions if has_region else None

        if allow_date and min_date and max_date:
            with cols[0]:
                date_val = st.date_input(
                    "Order Date Range",
                    value=(min_date, max_date),
                    min_value=min_date,
                    max_value=max_date,
                    key=f"{key_prefix}_dates",
                )
                if isinstance(date_val, tuple) and len(date_val) == 2:
                    start_date, end_date = date_val
                elif isinstance(date_val, tuple) and len(date_val) == 1:
                    start_date = end_date = date_val[0]
                else:
                    start_date = end_date = date_val

        if allow_category and categories:
            with cols[1]:
                selected_categories = st.multiselect(
                    "Categories",
                    options=categories,
                    default=categories,
                    key=f"{key_prefix}_categories",
                )

        if allow_region:
            with cols[2]:
                if has_region:
                    selected_regions = st.multiselect(
                        "Regions",
                        options=regions,
                        default=regions,
                        key=f"{key_prefix}_regions",
                    )
                else:
                    st.info("No region column in active dataset.")

    return filter_dataframe(
        df,
        start_date=start_date,
        end_date=end_date,
        categories=selected_categories if allow_category else None,
        regions=selected_regions if (allow_region and has_region) else None,
    )


def render_insight_cards(insights: list[dict[str, str]]) -> None:
    """Render rule-based insights as clean styled cards."""
    for item in insights:
        css_class = "riq-insight-box warning" if item.get("severity") == "warning" else "riq-insight-box"
        st.markdown(
            f"""
            <div class="{css_class}">
                <div class="riq-insight-title">{escape(item['category'])} &mdash; {escape(item['title'])}</div>
                <div class="riq-insight-text">{escape(item['detail'])}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )


def render_footer() -> None:
    """Render a consistent application footer."""
    st.markdown(
        """
        <div class="riq-footer">
            <span><strong>RetailIQ</strong> &mdash; Retail Business Intelligence Platform</span>
            <span>Built with Python, Streamlit, Pandas, NumPy, Plotly &amp; SQLite</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
