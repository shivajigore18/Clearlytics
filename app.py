"""RetailIQ - Retail Business Intelligence Platform entry point."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.data_cleaning import clean_retail_data
from modules.data_loader import load_sample_dataset
from modules.database import get_database_summary, init_database, load_sales_from_db, replace_sales_data
from pages import (
    business_insights,
    category_analysis,
    dashboard,
    data_quality,
    home,
    product_analysis,
    regional_analysis,
    reports,
)

st.set_page_config(
    page_title="RetailIQ | Retail Business Intelligence",
    layout="wide",
    initial_sidebar_state="expanded",
)

PAGE_ROUTES = {
    "Home / Overview": home.render,
    "Executive Dashboard": dashboard.render,
    "Data Upload & Cleaning": data_quality.render,
    "Product Performance": product_analysis.render,
    "Category Analysis": category_analysis.render,
    "Regional Analysis": regional_analysis.render,
    "Business Insights": business_insights.render,
    "Reports & Downloads": reports.render,
}


def _load_styles() -> None:
    """Inject custom CSS design system."""
    css_path = Path(__file__).resolve().parent / "assets" / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _initialize_session_data() -> None:
    """Ensure SQLite and session state have a valid starting dataset."""
    if "active_page" not in st.session_state:
        st.session_state["active_page"] = "Home / Overview"

    if "active_df" in st.session_state:
        return

    init_database()
    db_info = get_database_summary()

    if db_info["row_count"] > 0:
        loaded = load_sales_from_db()
        st.session_state["active_df"] = loaded
        st.session_state["raw_df"] = loaded
        st.session_state["excluded_df"] = None
        st.session_state["cleaning_report"] = {
            "total_uploaded_rows": len(loaded),
            "valid_rows": len(loaded),
            "removed_rows": 0,
            "duplicate_rows": 0,
            "missing_by_column": {},
            "operations_performed": ["Loaded validated records from SQLite (retailiq.db)."],
            "profit_available": db_info["profit_available"],
            "profit_message": (
                "Profit values loaded from SQLite."
                if db_info["profit_available"]
                else "Profit analysis unavailable for current dataset."
            ),
            "cost_available": "cost" in loaded.columns,
            "region_available": "region" in loaded.columns,
            "city_available": "city" in loaded.columns,
            "payment_method_available": "payment_method" in loaded.columns,
            "issue_breakdown": {},
        }
        st.session_state["dataset_source"] = db_info["source_name"]
    else:
        sample_df = load_sample_dataset(raw=False)
        result = clean_retail_data(sample_df)
        source_name = "Sample Retail Dataset (Synthetic - Clean)"
        replace_sales_data(
            result.cleaned_df,
            source_name=source_name,
            profit_available=result.report["profit_available"],
        )
        st.session_state["raw_df"] = sample_df
        st.session_state["active_df"] = result.cleaned_df
        st.session_state["excluded_df"] = result.excluded_df
        st.session_state["cleaning_report"] = result.report
        st.session_state["dataset_source"] = source_name


def _render_sidebar() -> None:
    """Render sidebar navigation and active dataset summary."""
    with st.sidebar:
        st.markdown(
            """
            <div class="riq-brand-box">
                <div class="riq-brand-title">RetailIQ</div>
                <div class="riq-brand-subtitle">Retail Business Intelligence</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.radio(
            "Navigation",
            options=list(PAGE_ROUTES.keys()),
            key="active_page",
            label_visibility="collapsed",
        )

        st.divider()
        active_df = st.session_state.get("active_df")
        source = st.session_state.get("dataset_source", "None")
        row_count = len(active_df) if active_df is not None else 0
        report = st.session_state.get("cleaning_report", {})
        profit_ok = report.get("profit_available", False)

        st.markdown("**Active Dataset**")
        st.caption(source)
        st.markdown(
            f'<span class="riq-status-pill">{row_count:,} valid rows</span> '
            f'<span class="riq-status-pill riq-status-pill-olive">{"Profit Ready" if profit_ok else "No Profit Data"}</span>',
            unsafe_allow_html=True,
        )


def main() -> None:
    """Run the RetailIQ Streamlit application."""
    _load_styles()
    _initialize_session_data()
    _render_sidebar()

    current_page = st.session_state.get("active_page", "Home / Overview")
    renderer = PAGE_ROUTES.get(current_page, home.render)
    renderer()


if __name__ == "__main__":
    main()
