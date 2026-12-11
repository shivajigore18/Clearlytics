"""Home / Overview landing page for RetailIQ."""

from __future__ import annotations

import streamlit as st

from modules.ui_components import render_footer


def _navigate_to(page_name: str) -> None:
    """Update active page in a button callback before sidebar widgets mount."""
    st.session_state["active_page"] = page_name


def render() -> None:
    """Render the RetailIQ landing page with CTA navigation to the dashboard."""
    st.markdown(
        """
        <div class="riq-hero">
            <span class="riq-hero-eyebrow">Retail Business Intelligence Platform</span>
            <h1>Turn Retail Data Into Smarter Business Decisions.</h1>
            <p>
                Analyze sales, understand product performance and discover business opportunities with RetailIQ.
                Upload CSV or Excel transaction logs, run transparent data validation, persist records in SQLite,
                and explore dynamic executive KPIs in seconds.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    cta_col1, cta_col2, _ = st.columns([1.4, 1.5, 3.0])
    with cta_col1:
        st.button(
            "Start Analyzing",
            type="primary",
            width="stretch",
            key="home_start_btn",
            on_click=_navigate_to,
            args=("Executive Dashboard",),
        )
    with cta_col2:
        st.button(
            "Upload & Clean Data",
            width="stretch",
            key="home_upload_btn",
            on_click=_navigate_to,
            args=("Data Upload & Cleaning",),
        )

    st.markdown("### Platform Capabilities")
    feat_cols = st.columns(4)
    features = [
        (
            "Automated Data Cleaning",
            "Detects duplicates, parses dates, validates quantities and prices, derives missing revenue or profit safely, and logs every excluded row.",
        ),
        (
            "Dynamic Executive KPIs",
            "Computes Total Revenue, Total Profit, Total Orders, Units Sold, Average Order Value, and Profit Margin directly from active data.",
        ),
        (
            "SQLite Integration",
            "Replaces active dataset cleanly inside retailiq.db with indexed tables and parameterized SQL analytical queries.",
        ),
        (
            "Rule-Based Insights",
            "Generates verifiable business findings on category leaders, month-over-month changes, margin risks, and regional gaps.",
        ),
    ]
    for col, (title, body) in zip(feat_cols, features):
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

    st.markdown("### How RetailIQ Works")
    step_cols = st.columns(3)
    steps = [
        (
            "1",
            "Ingest & Map Columns",
            "Load the bundled synthetic retail dataset or upload your own CSV/XLSX file and map alternative column headers to the RetailIQ schema.",
        ),
        (
            "2",
            "Validate & Persist in SQLite",
            "Inspect missing values, duplicates, and invalid numbers in the Data Quality Report before committing clean rows to retailiq.db.",
        ),
        (
            "3",
            "Explore & Export Reports",
            "Slice revenue, profit, product, category, and regional trends interactively, then download cleaned data, KPI tables, and insights.",
        ),
    ]
    for col, (num, title, body) in zip(step_cols, steps):
        with col:
            st.markdown(
                f"""
                <div class="riq-card">
                    <div class="riq-step-num">{num}</div>
                    <div class="riq-card-title">{title}</div>
                    <p class="riq-card-body">{body}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("### Technology Stack")
    st.markdown(
        """
        <div class="riq-card">
            <span class="riq-tech-tag">Python 3</span>
            <span class="riq-tech-tag">Streamlit</span>
            <span class="riq-tech-tag">Pandas</span>
            <span class="riq-tech-tag">NumPy</span>
            <span class="riq-tech-tag">Plotly Express &amp; Graph Objects</span>
            <span class="riq-tech-tag">SQLite (sqlite3)</span>
            <span class="riq-tech-tag">OpenPyXL</span>
            <span class="riq-tech-tag">Pytest</span>
            <p class="riq-card-body" style="margin-top: 0.75rem;">
                Built with zero paid APIs, zero external database servers, and transparent deterministic formulas
                designed for practical retail analytics.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    render_footer()
