"""Interactive Plotly visualizations styled in Olive Green & Sky Blue."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

OLIVE = "#708238"
DARK_OLIVE = "#556B2F"
SKY_BLUE = "#87CEEB"
SKY_ACCENT = "#3F8CB5"
LIGHT_SKY = "#EAF7FC"
WHITE = "#FFFFFF"
TEXT_COLOR = "#263238"
MUTED_GREY = "#6B7280"
GRID_COLOR = "#E5ECE8"

PALETTE = [OLIVE, SKY_ACCENT, DARK_OLIVE, SKY_BLUE, "#95A85A", "#5BA7CC", "#B8C78D"]


def _apply_base_layout(fig: go.Figure, title: str, height: int = 365) -> go.Figure:
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=TEXT_COLOR, family="Inter, sans-serif"), x=0.01),
        paper_bgcolor=WHITE,
        plot_bgcolor=WHITE,
        font=dict(color=TEXT_COLOR, family="Inter, sans-serif", size=12),
        height=height,
        margin=dict(l=24, r=20, t=48, b=30),
        hoverlabel=dict(bgcolor=DARK_OLIVE, font_color=WHITE, font_size=12),
        xaxis=dict(showgrid=False, linecolor=GRID_COLOR, tickfont=dict(color=MUTED_GREY)),
        yaxis=dict(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR, tickfont=dict(color=MUTED_GREY)),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    return fig


def generate_auto_charts(
    df: pd.DataFrame,
    col_types_df: pd.DataFrame,
    domain: str,
) -> list[dict[str, Any]]:
    """Automatically select and build relevant Plotly charts for any cleaned dataset."""
    charts: list[dict[str, Any]] = []
    if df is None or df.empty or col_types_df.empty:
        return charts

    date_cols = col_types_df[col_types_df["semantic_type"] == "date"]["column_name"].tolist()
    currency_cols = col_types_df[col_types_df["semantic_type"] == "currency"]["column_name"].tolist()
    numeric_cols = col_types_df[col_types_df["semantic_type"].isin(["currency", "numeric", "percentage"])]["column_name"].tolist()
    cat_df = col_types_df[(col_types_df["semantic_type"] == "categorical") & (col_types_df["unique_count"] >= 2)]
    cat_cols = cat_df.sort_values("unique_count", ascending=True)["column_name"].tolist()

    headline_priority = ("revenue", "sales", "profit", "salary", "amount", "spend", "income")
    currency_cols_sorted = sorted(
        currency_cols,
        key=lambda c: (0 if any(h in c.lower() for h in headline_priority) else (2 if "price" in c.lower() else 1)),
    )
    primary_metric = currency_cols_sorted[0] if currency_cols_sorted else (numeric_cols[0] if numeric_cols else None)

    # 1. Time-series trend if date column + numeric metric exist
    if date_cols and primary_metric:
        date_col = date_cols[0]
        ts = df[[date_col, primary_metric]].copy()
        ts[date_col] = pd.to_datetime(ts[date_col], errors="coerce")
        ts[primary_metric] = pd.to_numeric(ts[primary_metric], errors="coerce")
        ts = ts.dropna()
        if ts[date_col].nunique() >= 2:
            span_days = (ts[date_col].max() - ts[date_col].min()).days
            agg_fn = "sum" if primary_metric in currency_cols or "qty" in primary_metric.lower() or "quantity" in primary_metric.lower() else "mean"
            if span_days > 45:
                ts["period"] = ts[date_col].dt.to_period("M").astype(str)
                period_label = "Monthly"
            else:
                ts["period"] = ts[date_col].dt.strftime("%Y-%m-%d")
                period_label = "Daily"
            grouped = ts.groupby("period", as_index=False)[primary_metric].agg(agg_fn).sort_values("period")
            fig = go.Figure(
                go.Scatter(
                    x=grouped["period"],
                    y=grouped[primary_metric],
                    mode="lines+markers",
                    line=dict(color=OLIVE, width=3),
                    marker=dict(size=7, color=DARK_OLIVE),
                    fill="tozeroy",
                    fillcolor="rgba(135, 206, 235, 0.25)",
                    hovertemplate="%{x}<br>" + f"{primary_metric}: " + "%{y:,.2f}<extra></extra>",
                )
            )
            _apply_base_layout(fig, f"{period_label} {primary_metric} Trend")
            charts.append(
                {
                    "title": f"{period_label} {primary_metric} Trend",
                    "description": f"Aggregated ({agg_fn}) {primary_metric} across {len(grouped)} time periods.",
                    "figure": fig,
                }
            )

    # 2. Categorical vs Numeric breakdown (e.g., Sales by Category, Salary by Department, Spend by Segment)
    if cat_cols and primary_metric:
        cat_col = cat_cols[0]
        use_sum = primary_metric in currency_cols and domain == "sales"
        agg_op = "sum" if use_sum else "mean"
        agg_title = "Total" if use_sum else "Average"
        sub = df[[cat_col, primary_metric]].copy()
        sub[primary_metric] = pd.to_numeric(sub[primary_metric], errors="coerce")
        sub = sub.dropna()
        if not sub.empty:
            grouped = (
                sub.groupby(cat_col, as_index=False)[primary_metric]
                .agg(agg_op)
                .sort_values(primary_metric, ascending=False)
                .head(12)
            )
            fig = px.bar(
                grouped,
                x=cat_col,
                y=primary_metric,
                color_discrete_sequence=[OLIVE],
            )
            _apply_base_layout(fig, f"{agg_title} {primary_metric} by {cat_col}")
            charts.append(
                {
                    "title": f"{agg_title} {primary_metric} by {cat_col}",
                    "description": f"Compares {agg_title.lower()} {primary_metric} across top {cat_col} groups.",
                    "figure": fig,
                }
            )

    # 3. Categorical Share / Distribution (second category or primary category count)
    share_cat = cat_cols[1] if len(cat_cols) > 1 else (cat_cols[0] if cat_cols else None)
    if share_cat:
        counts = df[share_cat].astype(str).value_counts().head(10).reset_index()
        counts.columns = [share_cat, "count"]
        if len(counts) <= 6:
            fig = px.pie(counts, names=share_cat, values="count", hole=0.5, color_discrete_sequence=PALETTE)
            fig.update_traces(textposition="inside", textinfo="percent+label")
            _apply_base_layout(fig, f"{share_cat} Distribution")
            fig.update_layout(showlegend=False)
        else:
            counts = counts.sort_values("count", ascending=True)
            fig = px.bar(counts, x="count", y=share_cat, orientation="h", color_discrete_sequence=[SKY_ACCENT])
            _apply_base_layout(fig, f"Top {share_cat} Groups (Record Count)")
            fig.update_yaxes(title=None)
        charts.append(
            {
                "title": f"{share_cat} Distribution",
                "description": f"Record breakdown across {share_cat} values.",
                "figure": fig,
            }
        )

    # 4. Numeric Distributions (up to 2 histograms)
    for num_col in numeric_cols[:2]:
        vals = pd.to_numeric(df[num_col], errors="coerce").dropna()
        if vals.nunique() >= 4:
            fig = px.histogram(
                vals,
                x=num_col,
                nbins=min(25, max(8, int(np.sqrt(len(vals))))),
                color_discrete_sequence=[SKY_ACCENT],
            )
            fig.update_traces(marker_line_color=WHITE, marker_line_width=1)
            _apply_base_layout(fig, f"{num_col} Distribution")
            fig.update_layout(showlegend=False)
            charts.append(
                {
                    "title": f"{num_col} Distribution",
                    "description": f"Frequency distribution across {len(vals):,} valid observations.",
                    "figure": fig,
                }
            )

    # 5. Correlation Heatmap when >= 2 numeric columns exist
    if len(numeric_cols) >= 2 and len(df) >= 5:
        corr_df = df[numeric_cols[:8]].apply(pd.to_numeric, errors="coerce")
        # Drop constant columns before correlation
        valid_cols = [c for c in corr_df.columns if corr_df[c].nunique(dropna=True) > 1]
        if len(valid_cols) >= 2:
            corr = corr_df[valid_cols].corr().round(2)
            fig = go.Figure(
                data=go.Heatmap(
                    z=corr.values,
                    x=corr.columns.tolist(),
                    y=corr.index.tolist(),
                    colorscale=[[0.0, SKY_ACCENT], [0.5, WHITE], [1.0, OLIVE]],
                    zmin=-1,
                    zmax=1,
                    text=corr.values,
                    texttemplate="%{text:.2f}",
                    hovertemplate="%{x} vs %{y}: %{z:.2f}<extra></extra>",
                )
            )
            _apply_base_layout(fig, "Numeric Correlation Matrix", height=390)
            charts.append(
                {
                    "title": "Numeric Correlation Matrix",
                    "description": "Pearson correlation coefficients between numeric columns (-1 to +1).",
                    "figure": fig,
                }
            )

    # 6. Missing-value overview if any missing values remain
    miss_counts = df.isna().sum()
    miss_counts = miss_counts[miss_counts > 0].sort_values(ascending=False)
    if not miss_counts.empty:
        miss_df = miss_counts.reset_index()
        miss_df.columns = ["Column", "Missing Values"]
        fig = px.bar(miss_df, x="Column", y="Missing Values", color_discrete_sequence=["#C27A2C"])
        _apply_base_layout(fig, "Remaining Missing Values by Column")
        charts.append(
            {
                "title": "Remaining Missing Values",
                "description": "Columns that still retain flagged missing values (e.g., identifiers or dates).",
                "figure": fig,
            }
        )

    return charts


# Backward-compatible retail plot helpers
def plot_monthly_revenue_trend(monthly_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["total_revenue"],
            mode="lines+markers",
            line=dict(color=OLIVE, width=3),
            fill="tozeroy",
            fillcolor="rgba(135, 206, 235, 0.25)",
        )
    )
    return _apply_base_layout(fig, "Monthly Revenue Trend")


def plot_monthly_profit_trend(monthly_df: pd.DataFrame) -> go.Figure:
    fig = go.Figure(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["total_profit"],
            mode="lines+markers",
            line=dict(color=SKY_ACCENT, width=3),
            fill="tozeroy",
            fillcolor="rgba(112, 130, 56, 0.14)",
        )
    )
    return _apply_base_layout(fig, "Monthly Profit Trend")


def plot_category_bar(cat_df: pd.DataFrame, metric: str = "total_revenue", title: str = "Revenue by Category") -> go.Figure:
    fig = px.bar(cat_df, x="category", y=metric, color_discrete_sequence=[OLIVE])
    return _apply_base_layout(fig, title)


def plot_category_share(cat_df: pd.DataFrame) -> go.Figure:
    fig = px.pie(cat_df, names="category", values="total_revenue", hole=0.5, color_discrete_sequence=PALETTE)
    return _apply_base_layout(fig, "Category Revenue Share")


def plot_top_products(prod_df: pd.DataFrame, metric: str = "total_revenue", title: str = "Top 10 Products", color: str = OLIVE, ascending_sort: bool = True) -> go.Figure:
    fig = px.bar(prod_df.sort_values(metric, ascending=ascending_sort), x=metric, y="product_name", orientation="h", color_discrete_sequence=[color])
    return _apply_base_layout(fig, title, height=400)


def plot_regional_performance(reg_df: pd.DataFrame, metric: str = "total_revenue", title: str = "Revenue by Region") -> go.Figure:
    fig = px.bar(reg_df, x="region", y=metric, color_discrete_sequence=[SKY_ACCENT])
    return _apply_base_layout(fig, title)


def plot_city_performance(city_df: pd.DataFrame, top_n: int = 12) -> go.Figure:
    subset = city_df.head(top_n).sort_values("total_revenue", ascending=True)
    fig = px.bar(subset, x="total_revenue", y="city", orientation="h", color_discrete_sequence=[OLIVE])
    return _apply_base_layout(fig, f"Top {len(subset)} Cities", height=390)


def plot_payment_distribution(pay_df: pd.DataFrame) -> go.Figure:
    fig = px.pie(pay_df, names="payment_method", values="total_revenue", hole=0.5, color_discrete_sequence=PALETTE)
    return _apply_base_layout(fig, "Payment Method Distribution")
