"""Rule-based business insight generation from validated RetailIQ calculations."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from modules.analytics import (
    calculate_kpis,
    category_performance,
    has_profit_data,
    monthly_performance,
    product_performance,
    regional_performance,
)


def generate_business_insights(
    df: pd.DataFrame,
    cleaning_report: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Generate deterministic, calculation-backed insights from the current dataset."""
    insights: list[dict[str, str]] = []

    if df is None or df.empty:
        return [
            {
                "category": "Dataset Availability",
                "title": "No Valid Transactions Available",
                "detail": "Insights cannot be generated because the current filtered dataset has 0 valid rows.",
                "severity": "warning",
            }
        ]

    kpis = calculate_kpis(df)
    cat_df = category_performance(df)
    prod_df = product_performance(df)
    month_df = monthly_performance(df)
    reg_df = regional_performance(df)
    profit_ok = has_profit_data(df)

    # 1. Top category by revenue
    if not cat_df.empty:
        top_cat = cat_df.iloc[0]
        insights.append(
            {
                "category": "Category Leadership",
                "title": f"Top Revenue Category: {top_cat['category']}",
                "detail": (
                    f"{top_cat['category']} generated ${top_cat['total_revenue']:,.2f} "
                    f"({top_cat['revenue_share_pct']:.1f}% of total revenue) across {int(top_cat['total_orders']):,} orders."
                ),
                "severity": "positive",
            }
        )

    # 2. Top product by revenue
    if not prod_df.empty:
        top_prod = prod_df.iloc[0]
        insights.append(
            {
                "category": "Product Performance",
                "title": f"Top Selling Product: {top_prod['product_name']}",
                "detail": (
                    f"{top_prod['product_name']} ({top_prod['category']}) led all products with "
                    f"${top_prod['total_revenue']:,.2f} in revenue ({top_prod['revenue_share_pct']:.1f}% share) "
                    f"and {int(top_prod['total_quantity']):,} units sold."
                ),
                "severity": "positive",
            }
        )

    # 3. Peak revenue month & MoM change
    if not month_df.empty:
        peak_row = month_df.loc[month_df["total_revenue"].idxmax()]
        insights.append(
            {
                "category": "Seasonality",
                "title": f"Peak Revenue Month: {peak_row['year_month']}",
                "detail": (
                    f"{peak_row['year_month']} recorded the highest monthly revenue at "
                    f"${peak_row['total_revenue']:,.2f} across {int(peak_row['total_orders']):,} orders."
                ),
                "severity": "info",
            }
        )

        if len(month_df) >= 2:
            latest = month_df.iloc[-1]
            previous = month_df.iloc[-2]
            delta = float(latest["total_revenue"] - previous["total_revenue"])
            pct = latest["mom_revenue_pct"]
            if pd.notna(pct):
                direction = "increased" if delta > 0 else ("decreased" if delta < 0 else "remained unchanged")
                severity = "positive" if delta > 0 else ("warning" if delta < 0 else "info")
                insights.append(
                    {
                        "category": "Month-over-Month Trend",
                        "title": f"Latest MoM Revenue {direction.title()} ({latest['year_month']})",
                        "detail": (
                            f"Monthly revenue {direction} by {abs(pct):.1f}% "
                            f"(${abs(delta):,.2f}) from {previous['year_month']} (${previous['total_revenue']:,.2f}) "
                            f"to {latest['year_month']} (${latest['total_revenue']:,.2f})."
                        ),
                        "severity": severity,
                    }
                )
        else:
            insights.append(
                {
                    "category": "Month-over-Month Trend",
                    "title": "Month-over-Month Comparison Unavailable",
                    "detail": "At least two distinct months of valid data are required to compute a month-over-month trend.",
                    "severity": "info",
                }
            )

    # 4. High-revenue, low-margin product check
    if profit_ok and len(prod_df) >= 3:
        rev_median = float(np.median(prod_df["total_revenue"]))
        margin_median = float(np.median(prod_df["profit_margin_pct"]))
        portfolio_margin = kpis["profit_margin"] if kpis["profit_margin"] is not None else margin_median

        candidates = prod_df[
            (prod_df["total_revenue"] >= rev_median) & (prod_df["profit_margin_pct"] < portfolio_margin - 4.0)
        ].sort_values("profit_margin_pct", ascending=True)

        if not candidates.empty:
            flagged = candidates.iloc[0]
            insights.append(
                {
                    "category": "Margin Optimization",
                    "title": f"High-Revenue, Lower-Margin Product: {flagged['product_name']}",
                    "detail": (
                        f"{flagged['product_name']} produced ${flagged['total_revenue']:,.2f} in revenue "
                        f"(above the product median of ${rev_median:,.2f}) but realized a {flagged['profit_margin_pct']:.1f}% "
                        f"profit margin compared to the overall margin of {portfolio_margin:.1f}%."
                    ),
                    "severity": "warning",
                }
            )
    elif not profit_ok:
        insights.append(
            {
                "category": "Profitability Coverage",
                "title": "Margin Insights Unavailable",
                "detail": "Profit margin insights cannot be calculated because the active dataset does not include cost or profit values.",
                "severity": "warning",
            }
        )

    # 5. Regional performance spread
    if not reg_df.empty and len(reg_df) >= 2:
        top_reg = reg_df.iloc[0]
        low_reg = reg_df.iloc[-1]
        mean_reg_rev = float(np.mean(reg_df["total_revenue"]))
        ratio = (float(low_reg["total_revenue"]) / mean_reg_rev) * 100.0 if mean_reg_rev > 0 else 0.0
        severity = "warning" if ratio < 65.0 else "info"
        insights.append(
            {
                "category": "Regional Distribution",
                "title": f"Regional Spread: {top_reg['region']} Leads, {low_reg['region']} Trails",
                "detail": (
                    f"{top_reg['region']} contributed ${top_reg['total_revenue']:,.2f} ({top_reg['revenue_share_pct']:.1f}% share), "
                    f"whereas {low_reg['region']} recorded ${low_reg['total_revenue']:,.2f} ({low_reg['revenue_share_pct']:.1f}% share, "
                    f"{ratio:.1f}% of the regional average)."
                ),
                "severity": severity,
            }
        )
    elif reg_df.empty:
        insights.append(
            {
                "category": "Regional Distribution",
                "title": "Regional Insights Unavailable",
                "detail": "No region column is present in the active dataset, so geographic performance comparisons were skipped.",
                "severity": "info",
            }
        )

    # 6. Data quality audit insight
    if cleaning_report:
        removed = int(cleaning_report.get("removed_rows", 0))
        total = int(cleaning_report.get("total_uploaded_rows", 0))
        dups = int(cleaning_report.get("duplicate_rows", 0))
        missing_cols = cleaning_report.get("missing_by_column", {})
        if removed > 0 or missing_cols:
            missing_summary = (
                ", ".join(f"{col} ({cnt})" for col, cnt in missing_cols.items()) if missing_cols else "none"
            )
            insights.append(
                {
                    "category": "Data Quality Audit",
                    "title": f"{removed} of {total} Row(s) Excluded During Cleaning",
                    "detail": (
                        f"Detected {dups} duplicate row(s). Missing values found before cleaning: {missing_summary}."
                    ),
                    "severity": "warning" if removed > 0 else "info",
                }
            )
        else:
            insights.append(
                {
                    "category": "Data Quality Audit",
                    "title": "Dataset Passed All Validation Checks",
                    "detail": f"All {total:,} records passed missing-value, date-parsing, duplicate, and numeric validity checks.",
                    "severity": "positive",
                }
            )

    return insights


def insights_to_dataframe(insights: list[dict[str, str]]) -> pd.DataFrame:
    """Convert structured insights to a DataFrame for CSV export."""
    return pd.DataFrame(insights, columns=["category", "title", "detail", "severity"])


def insights_to_text(insights: list[dict[str, str]], kpis: dict[str, Any], dataset_name: str) -> str:
    """Format KPIs and rule-based insights into a plain-text analytical report."""
    lines = [
        "RetailIQ - Executive Business Intelligence Report",
        "=" * 52,
        f"Dataset Source: {dataset_name}",
        "",
        "Key Performance Indicators",
        "-" * 26,
        f"Total Revenue       : ${kpis['total_revenue']:,.2f}",
        f"Total Profit        : {'$' + format(kpis['total_profit'], ',.2f') if kpis.get('total_profit') is not None else 'Unavailable'}",
        f"Total Orders        : {kpis['total_orders']:,}",
        f"Total Quantity Sold : {kpis['total_quantity']:,}",
        f"Average Order Value : ${kpis['average_order_value']:,.2f}",
        f"Profit Margin       : {format(kpis['profit_margin'], '.2f') + '%' if kpis.get('profit_margin') is not None else 'Unavailable'}",
        "",
        "Rule-Based Business Insights",
        "-" * 28,
    ]
    for idx, item in enumerate(insights, start=1):
        lines.append(f"{idx}. [{item['category']}] {item['title']}")
        lines.append(f"   {item['detail']}")
        lines.append("")
    return "\n".join(lines)
