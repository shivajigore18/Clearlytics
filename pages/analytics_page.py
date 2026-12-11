"""Analytics page: Adaptive KPIs, interactive Plotly charts, and data-supported insights."""

from __future__ import annotations

import streamlit as st

from modules.analytics import detect_dataset_domain, generate_dynamic_kpis, numeric_summary_table
from modules.insights import generate_auto_insights
from modules.profiler import detect_column_types
from modules.ui_components import (
    render_dynamic_kpi_grid,
    render_footer,
    render_insight_cards,
    render_page_header,
)
from modules.visualizations import generate_auto_charts


def _navigate_to(page_name: str) -> None:
    st.session_state["active_page"] = page_name


def render() -> None:
    """Render automatic analytics, charts, and insights for the approved cleaned dataset."""
    file_meta = st.session_state.get("file_metadata") or {}
    cleaned_df = st.session_state.get("cleaned_df")
    cleaning_approved = st.session_state.get("cleaning_approved", False)

    render_page_header(
        "Automatic Analytics & Insights",
        "Dynamic KPIs, interactive Plotly visualizations, and calculation-backed observations tailored to your dataset.",
        badge_text=f"Source: {file_meta.get('filename', 'None')}",
    )

    if st.session_state.get("original_df") is None:
        st.info("Upload a dataset on the Home page to unlock automatic analytics.")
        st.button("Go to Home", type="primary", on_click=_navigate_to, args=("Home",))
        render_footer()
        return

    if not cleaning_approved or cleaned_df is None:
        st.warning("Cleaning approval is pending. Review recommended operations and click 'Approve & Clean Dataset' to unlock Analytics.")
        st.button("Go to Data Cleaning", type="primary", on_click=_navigate_to, args=("Data Cleaning",))
        render_footer()
        return

    if cleaned_df.empty:
        st.warning("The cleaned dataset contains 0 rows, so analytics cannot be generated.")
        render_footer()
        return

    col_types_df = detect_column_types(cleaned_df)
    domain = detect_dataset_domain(cleaned_df, col_types_df)
    kpis = generate_dynamic_kpis(cleaned_df, col_types_df, domain=domain)
    before_stats = (st.session_state.get("original_profile") or {}).get("summary")
    after_stats = st.session_state.get("after_stats")
    insights = generate_auto_insights(cleaned_df, col_types_df, domain=domain, before_stats=before_stats, after_stats=after_stats)
    charts = generate_auto_charts(cleaned_df, col_types_df, domain=domain)

    # Cache for Reports page
    st.session_state["detected_domain"] = domain
    st.session_state["auto_kpis"] = kpis
    st.session_state["auto_insights"] = insights

    domain_labels = {
        "sales": "Sales & Retail Dataset",
        "customer": "Customer Behavior Dataset",
        "employee": "Employee & HR Dataset",
        "general": "General Tabular Dataset",
    }
    st.markdown(f'<span class="riq-pill riq-pill-olive">Detected Structure: {domain_labels.get(domain, "Tabular Dataset")}</span>', unsafe_allow_html=True)
    st.write("")

    # Interactive categorical quick-filter if a clean categorical column exists
    cat_cols = col_types_df[
        (col_types_df["semantic_type"] == "categorical")
        & (col_types_df["unique_count"] >= 2)
        & (col_types_df["unique_count"] <= 25)
    ]["column_name"].tolist()

    work_df = cleaned_df
    if cat_cols:
        filter_col = cat_cols[0]
        options = sorted(cleaned_df[filter_col].dropna().astype(str).unique().tolist())
        with st.expander(f"Filter Analytics by {filter_col}", expanded=False):
            chosen = st.multiselect(f"Select {filter_col}", options=options, default=options, key=f"ana_filter_{filter_col}")
            if chosen:
                work_df = cleaned_df[cleaned_df[filter_col].astype(str).isin(chosen)].reset_index(drop=True)
            else:
                work_df = cleaned_df.iloc[0:0]

        if work_df.empty:
            st.info("No rows match the selected filter.")
            render_footer()
            return
        if len(work_df) != len(cleaned_df):
            kpis = generate_dynamic_kpis(work_df, col_types_df, domain=domain)
            insights = generate_auto_insights(work_df, col_types_df, domain=domain)
            charts = generate_auto_charts(work_df, col_types_df, domain=domain)

    st.markdown("### Key Metrics")
    render_dynamic_kpi_grid(kpis)

    st.markdown("### Data-Supported Insights")
    render_insight_cards(insights)

    if charts:
        st.markdown("### Interactive Visualizations")
        for idx in range(0, len(charts), 2):
            cols = st.columns(2)
            for offset in range(2):
                if idx + offset < len(charts):
                    chart_item = charts[idx + offset]
                    with cols[offset]:
                        st.plotly_chart(chart_item["figure"], width="stretch")
                        st.caption(chart_item["description"])
    else:
        st.info("No numeric or categorical chartable columns were found in this dataset.")

    num_stats = numeric_summary_table(work_df, col_types_df)
    if not num_stats.empty:
        st.markdown("### Numeric Summary Statistics")
        st.dataframe(num_stats, width="stretch", hide_index=True)

    render_footer()
