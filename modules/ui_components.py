"""Shared UI components for the Olive Green & Sky Blue Clearlytics interface."""

from __future__ import annotations

from html import escape
from typing import Any

import pandas as pd
import streamlit as st


def render_page_header(title: str, subtitle: str, badge_text: str | None = None) -> None:
    badge_html = (
        f'<span class="riq-pill" style="margin-bottom: 0.5rem;">{escape(badge_text)}</span>'
        if badge_text
        else ""
    )
    st.markdown(
        f"""
        <div class="riq-page-header">
            {badge_html}
            <h2>{escape(title)}</h2>
            <p>{escape(subtitle)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_workflow_stepper(has_upload: bool, cleaning_approved: bool, active_page: str) -> None:
    """Render the 6-step user workflow progress bar."""
    steps = [
        ("1. Upload File", "done" if has_upload else ("active" if active_page == "Home" else "")),
        ("2. Auto-Profile", "done" if has_upload else ""),
        ("3. Review Actions", "done" if cleaning_approved else ("active" if has_upload and active_page == "Data Cleaning" else "")),
        ("4. Approve Cleaning", "done" if cleaning_approved else ("active" if has_upload and not cleaning_approved else "")),
        ("5. Clean Preview", "done" if cleaning_approved else ""),
        ("6. Analytics & Reports", "active" if cleaning_approved and active_page in {"Analytics", "Reports"} else ("done" if cleaning_approved else "")),
    ]
    pills_html = "".join(
        f'<span class="riq-step {state}">{escape(label)}</span>' for label, state in steps
    )
    st.markdown(f'<div class="riq-stepper">{pills_html}</div>', unsafe_allow_html=True)


def render_dynamic_kpi_grid(kpis: list[dict[str, str]]) -> None:
    """Render adaptive KPI cards in a clean responsive grid."""
    if not kpis:
        return
    cols = st.columns(3)
    for idx, card in enumerate(kpis):
        variant = card.get("variant", "")
        with cols[idx % 3]:
            st.markdown(
                f"""
                <div class="riq-kpi-card {escape(variant)}">
                    <div class="riq-kpi-label">{escape(card['label'])}</div>
                    <div class="riq-kpi-value">{escape(card['value'])}</div>
                    <div class="riq-kpi-sub">{escape(card['sub'])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )


def render_insight_cards(insights: list[dict[str, str]]) -> None:
    for item in insights:
        sev = item.get("severity", "info")
        css_class = "riq-insight-box warning" if sev == "warning" else ("riq-insight-box sky" if sev == "info" else "riq-insight-box")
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
    st.markdown(
        """
        <div class="riq-footer">
            <span><strong>Clearlytics</strong> &mdash; Smart Data Cleaning &amp; Analytics Platform</span>
            <span>Upload. Clean. Understand. &bull; Python &bull; Streamlit &bull; Pandas &bull; NumPy &bull; Plotly &bull; SQLite</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
