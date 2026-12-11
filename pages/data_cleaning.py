"""Data Cleaning page: Automatic quality diagnostics and one-click cleaning approval."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from modules.report_builder import dataframe_to_csv_bytes, dataframe_to_excel_bytes
from modules.ui_components import render_footer, render_page_header
from modules.workflow_state import approve_and_clean_current_dataset


def _navigate_to(page_name: str) -> None:
    st.session_state["active_page"] = page_name


def render() -> None:
    """Render data profiling summary, recommended operations, and one-click approval."""
    original_df = st.session_state.get("original_df")
    profile = st.session_state.get("original_profile")
    file_meta = st.session_state.get("file_metadata") or {}

    render_page_header(
        "Data Cleaning & Quality Review",
        "Inspect detected data-quality issues in plain language and approve safe cleaning with a single click.",
        badge_text=f"Active File: {file_meta.get('filename', 'None')}",
    )

    if original_df is None or profile is None:
        st.info("No dataset is currently uploaded. Start on the Home page to upload a CSV or Excel file.")
        st.button("Go to Home", type="primary", on_click=_navigate_to, args=("Home",))
        render_footer()
        return

    summary = profile["summary"]
    st.markdown("### Data-Quality Summary")
    s1, s2, s3, s4, s5, s6 = st.columns(6)
    s1.metric("Total Rows", f"{summary['total_rows']:,}")
    s2.metric("Total Columns", f"{summary['total_columns']:,}")
    s3.metric("Missing Cells", f"{summary['missing_cells']:,}")
    s4.metric("Duplicate Rows", f"{summary['duplicate_rows']:,}")
    s5.metric("Quality Issues", f"{summary['issues_count']:,}")
    s6.metric("Completeness", f"{summary['completeness_pct']:.1f}%")

    recs = profile.get("recommendations", [])
    safe_recs = [r for r in recs if r["category"] == "safe"]
    optional_recs = [r for r in recs if r["category"] == "optional_destructive"]
    advisory_recs = [r for r in recs if r["category"] == "advisory"]

    st.markdown("### Recommended Data Cleaning Operations")
    if not recs:
        st.success("No data-quality issues were detected! Your dataset is already clean and ready for analysis.")
    else:
        if safe_recs:
            st.markdown("#### Safe Automatic Operations (Included in One-Click Approval)")
            safe_table = pd.DataFrame(
                [
                    {
                        "Issue": r["issue"],
                        "Column": r["column"],
                        "Detected": r["affected_label"],
                        "Recommended action": r["recommended_action"],
                        "Expected impact": r["expected_impact"],
                    }
                    for r in safe_recs
                ]
            )
            st.dataframe(safe_table, width="stretch", hide_index=True)

        if advisory_recs:
            st.markdown("#### Flagged Observations (Reported Only — Not Auto-Deleted or Fabricated)")
            adv_table = pd.DataFrame(
                [
                    {
                        "Issue": r["issue"],
                        "Column": r["column"],
                        "Detected": r["affected_label"],
                        "Handling": r["recommended_action"],
                        "Reason": r["expected_impact"],
                    }
                    for r in advisory_recs
                ]
            )
            st.dataframe(adv_table, width="stretch", hide_index=True)

    approved_optional_ids: list[str] = []
    if optional_recs:
        st.markdown("#### Optional Structural Removals (Require Explicit Approval)")
        st.caption("These operations drop entire columns and are unchecked by default to avoid unintended data loss.")
        for rec in optional_recs:
            checked = st.checkbox(
                f"{rec['issue']} in '{rec['column']}' ({rec['affected_label']}) — {rec['recommended_action']}",
                value=False,
                key=f"opt_approve_{rec['id']}",
            )
            if checked:
                approved_optional_ids.append(rec["id"])

    # Prominent One-Click Approval Button
    btn_label = "Approve & Clean Dataset" if recs else "Confirm & Unlock Analytics"
    if st.button(btn_label, type="primary", width="stretch", key="approve_clean_btn"):
        with st.spinner("Applying approved cleaning operations and updating SQLite..."):
            approve_and_clean_current_dataset(
                st.session_state,
                approved_optional_ids=approved_optional_ids,
            )
        st.success("Dataset cleaned successfully with Clearlytics! Analytics and Reports are now unlocked.")

    # Post-cleaning results
    if st.session_state.get("cleaning_approved"):
        cleaned_df = st.session_state.get("cleaned_df")
        before_stats = summary
        after_stats = st.session_state.get("after_stats") or {}
        cleaning_log = st.session_state.get("cleaning_log") or []

        st.markdown("### Before vs. After Cleaning Results")
        c1, c2, c3, c4 = st.columns(4)
        c1.metric(
            "Rows",
            f"{after_stats.get('total_rows', 0):,}",
            delta=f"{after_stats.get('total_rows', 0) - before_stats['total_rows']:+,}",
        )
        c2.metric(
            "Columns",
            f"{after_stats.get('total_columns', 0):,}",
            delta=f"{after_stats.get('total_columns', 0) - before_stats['total_columns']:+,}",
        )
        c3.metric(
            "Missing Cells",
            f"{after_stats.get('missing_cells', 0):,}",
            delta=f"{after_stats.get('missing_cells', 0) - before_stats['missing_cells']:+,}",
            delta_color="inverse",
        )
        c4.metric(
            "Completeness",
            f"{after_stats.get('completeness_pct', 0.0):.1f}%",
            delta=f"{after_stats.get('completeness_pct', 0.0) - before_stats['completeness_pct']:+.1f}%",
        )

        # Navigation & quick download bar
        nav1, nav2, dl1, dl2 = st.columns(4)
        with nav1:
            st.button("Explore Analytics", type="primary", width="stretch", on_click=_navigate_to, args=("Analytics",))
        with nav2:
            st.button("Open Reports", width="stretch", on_click=_navigate_to, args=("Reports",))
        with dl1:
            st.download_button(
                "Download CSV",
                data=dataframe_to_csv_bytes(cleaned_df),
                file_name="clearlytics_cleaned_dataset.csv",
                mime="text/csv",
                width="stretch",
            )
        with dl2:
            st.download_button(
                "Download Excel",
                data=dataframe_to_excel_bytes(cleaned_df),
                file_name="clearlytics_cleaned_dataset.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                width="stretch",
            )

        tab_clean, tab_orig, tab_log = st.tabs(["Cleaned Dataset Preview", "Original Dataset (Preserved)", "Cleaning Operation Log"])
        with tab_clean:
            st.dataframe(cleaned_df.head(100), width="stretch", hide_index=True)
        with tab_orig:
            st.dataframe(original_df.head(100), width="stretch", hide_index=True)
        with tab_log:
            if cleaning_log:
                st.dataframe(pd.DataFrame(cleaning_log), width="stretch", hide_index=True)
            else:
                st.info("No modifications were needed; original records were preserved as-is.")

    render_footer()
