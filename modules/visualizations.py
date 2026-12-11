"""Interactive Plotly visualizations styled with the RetailIQ color palette."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

NAVY = "#142D4E"
OLIVE = "#78845B"
PALE_BLUE = "#EAF2FC"
WHITE = "#FFFFFF"
GRID_COLOR = "#E6ECF3"
PALETTE = ["#142D4E", "#78845B", "#355C8A", "#98A47B", "#5B80AC", "#B7C1A1"]


def _apply_base_layout(fig: go.Figure, title: str, height: int = 370) -> go.Figure:
    """Apply consistent SaaS BI layout styling to any Plotly figure."""
    fig.update_layout(
        title=dict(text=title, font=dict(size=15, color=NAVY, family="Inter, sans-serif"), x=0.01),
        paper_bgcolor=WHITE,
        plot_bgcolor=WHITE,
        font=dict(color=NAVY, family="Inter, sans-serif", size=12),
        height=height,
        margin=dict(l=24, r=20, t=48, b=28),
        hoverlabel=dict(bgcolor=NAVY, font_color=WHITE, font_size=12),
        xaxis=dict(showgrid=False, linecolor=GRID_COLOR, tickfont=dict(color="#4E6078")),
        yaxis=dict(gridcolor=GRID_COLOR, zerolinecolor=GRID_COLOR, tickfont=dict(color="#4E6078")),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1.0),
    )
    return fig


def plot_monthly_revenue_trend(monthly_df: pd.DataFrame) -> go.Figure:
    """Line + area chart of monthly revenue."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["total_revenue"],
            mode="lines+markers",
            name="Revenue",
            line=dict(color=NAVY, width=3),
            marker=dict(size=7, color=NAVY),
            fill="tozeroy",
            fillcolor="rgba(234, 242, 252, 0.85)",
            hovertemplate="Month: %{x}<br>Revenue: $%{y:,.2f}<extra></extra>",
        )
    )
    _apply_base_layout(fig, "Monthly Revenue Trend")
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    return fig


def plot_monthly_profit_trend(monthly_df: pd.DataFrame) -> go.Figure:
    """Line + area chart of monthly profit."""
    fig = go.Figure()
    fig.add_trace(
        go.Scatter(
            x=monthly_df["year_month"],
            y=monthly_df["total_profit"],
            mode="lines+markers",
            name="Profit",
            line=dict(color=OLIVE, width=3),
            marker=dict(size=7, color=OLIVE),
            fill="tozeroy",
            fillcolor="rgba(120, 132, 91, 0.16)",
            hovertemplate="Month: %{x}<br>Profit: $%{y:,.2f}<extra></extra>",
        )
    )
    _apply_base_layout(fig, "Monthly Profit Trend")
    fig.update_yaxes(tickprefix="$", separatethousands=True)
    return fig


def plot_category_bar(cat_df: pd.DataFrame, metric: str = "total_revenue", title: str = "Revenue by Category") -> go.Figure:
    """Vertical bar chart comparing categories for a selected metric."""
    color = NAVY if metric != "total_profit" else OLIVE
    is_currency = metric in {"total_revenue", "total_profit"}
    hover_fmt = "$%{y:,.2f}" if is_currency else "%{y:,.0f}"

    fig = px.bar(
        cat_df,
        x="category",
        y=metric,
        color_discrete_sequence=[color],
        labels={"category": "Category", metric: title},
    )
    fig.update_traces(hovertemplate=f"Category: %{{x}}<br>{title}: {hover_fmt}<extra></extra>")
    _apply_base_layout(fig, title)
    if is_currency:
        fig.update_yaxes(tickprefix="$", separatethousands=True)
    return fig


def plot_category_share(cat_df: pd.DataFrame) -> go.Figure:
    """Donut chart showing category contribution to total revenue."""
    fig = px.pie(
        cat_df,
        names="category",
        values="total_revenue",
        hole=0.52,
        color_discrete_sequence=PALETTE,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent+label",
        hovertemplate="Category: %{label}<br>Revenue: $%{value:,.2f}<br>Share: %{percent}<extra></extra>",
    )
    _apply_base_layout(fig, "Category Revenue Share")
    fig.update_layout(showlegend=False)
    return fig


def plot_top_products(
    prod_df: pd.DataFrame,
    metric: str = "total_revenue",
    title: str = "Top 10 Products by Revenue",
    color: str = NAVY,
    ascending_sort: bool = True,
) -> go.Figure:
    """Horizontal bar chart of products for revenue, profit, or quantity."""
    plot_df = prod_df.sort_values(metric, ascending=ascending_sort)
    is_currency = metric in {"total_revenue", "total_profit"}
    hover_fmt = "$%{x:,.2f}" if is_currency else "%{x:,.0f}"

    fig = px.bar(
        plot_df,
        x=metric,
        y="product_name",
        orientation="h",
        color_discrete_sequence=[color],
    )
    fig.update_traces(hovertemplate=f"Product: %{{y}}<br>Value: {hover_fmt}<extra></extra>")
    _apply_base_layout(fig, title, height=400)
    fig.update_yaxes(title=None)
    fig.update_xaxes(title=None)
    if is_currency:
        fig.update_xaxes(tickprefix="$", separatethousands=True)
    return fig


def plot_regional_performance(
    reg_df: pd.DataFrame,
    metric: str = "total_revenue",
    title: str = "Revenue by Region",
) -> go.Figure:
    """Bar chart comparing regions by revenue, profit, or orders."""
    color = OLIVE if metric == "total_profit" else NAVY
    is_currency = metric in {"total_revenue", "total_profit"}
    hover_fmt = "$%{y:,.2f}" if is_currency else "%{y:,.0f}"

    fig = px.bar(
        reg_df,
        x="region",
        y=metric,
        color_discrete_sequence=[color],
    )
    fig.update_traces(hovertemplate=f"Region: %{{x}}<br>{title}: {hover_fmt}<extra></extra>")
    _apply_base_layout(fig, title)
    if is_currency:
        fig.update_yaxes(tickprefix="$", separatethousands=True)
    return fig


def plot_city_performance(city_df: pd.DataFrame, top_n: int = 12) -> go.Figure:
    """Horizontal bar chart of top cities by revenue."""
    subset = city_df.head(top_n).sort_values("total_revenue", ascending=True)
    fig = px.bar(
        subset,
        x="total_revenue",
        y="city",
        orientation="h",
        color_discrete_sequence=["#355C8A"],
    )
    fig.update_traces(hovertemplate="City: %{y}<br>Revenue: $%{x:,.2f}<extra></extra>")
    _apply_base_layout(fig, f"Top {len(subset)} Cities by Revenue", height=390)
    fig.update_yaxes(title=None)
    fig.update_xaxes(title=None, tickprefix="$", separatethousands=True)
    return fig


def plot_payment_distribution(pay_df: pd.DataFrame) -> go.Figure:
    """Donut chart showing payment method distribution by revenue."""
    fig = px.pie(
        pay_df,
        names="payment_method",
        values="total_revenue",
        hole=0.50,
        color_discrete_sequence=PALETTE,
    )
    fig.update_traces(
        textposition="inside",
        textinfo="percent+label",
        hovertemplate="Method: %{label}<br>Revenue: $%{value:,.2f}<br>Share: %{percent}<extra></extra>",
    )
    _apply_base_layout(fig, "Payment Method Distribution")
    fig.update_layout(showlegend=False)
    return fig
