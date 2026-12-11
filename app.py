"""Clearlytics - Smart Data Cleaning & Analytics Platform."""

from __future__ import annotations

from pathlib import Path

import streamlit as st

from modules.database import init_database
from modules.ui_components import render_workflow_stepper
from pages import analytics_page, data_cleaning, home, reports

st.set_page_config(
    page_title="Clearlytics | Smart Data Cleaning & Analytics Platform",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="auto",
)

PAGE_ROUTES = {
    "Home": home.render,
    "Data Cleaning": data_cleaning.render,
    "Analytics": analytics_page.render,
    "Reports": reports.render,
}


def _load_styles() -> None:
    css_path = Path(__file__).resolve().parent / "assets" / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def _initialize_session() -> None:
    init_database()
    if "active_page" not in st.session_state or st.session_state["active_page"] not in PAGE_ROUTES:
        st.session_state["active_page"] = "Home"


def _render_sidebar() -> None:
    with st.sidebar:
        st.markdown(
            """
            <div class="riq-brand-box">
                <div class="riq-brand-title">Clearlytics</div>
                <div class="riq-brand-subtitle">Upload. Clean. Understand.</div>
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
        file_meta = st.session_state.get("file_metadata")
        approved = st.session_state.get("cleaning_approved", False)
        if file_meta:
            st.markdown("**Active Dataset**")
            st.caption(str(file_meta.get("filename", "Uploaded Dataset")))
            status_text = "Cleaned & Ready" if approved else "Pending Cleaning Approval"
            pill_cls = "riq-pill riq-pill-olive" if approved else "riq-pill"
            st.markdown(f'<span class="{pill_cls}">{status_text}</span>', unsafe_allow_html=True)
        else:
            st.markdown("**Active Dataset**")
            st.caption("No file uploaded yet")


def main() -> None:
    _load_styles()
    _initialize_session()
    _render_sidebar()

    active_page = st.session_state.get("active_page", "Home")
    has_upload = st.session_state.get("original_df") is not None
    cleaning_approved = st.session_state.get("cleaning_approved", False)

    render_workflow_stepper(has_upload=has_upload, cleaning_approved=cleaning_approved, active_page=active_page)
    renderer = PAGE_ROUTES.get(active_page, home.render)
    renderer()


if __name__ == "__main__":
    main()
