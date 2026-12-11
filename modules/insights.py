"""Automatic calculation-backed insights generation for Clearlytics."""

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
from modules.profiler import detect_column_types


def generate_auto_insights(
    df: pd.DataFrame,
    col_types_df: pd.DataFrame | None = None,
    domain: str = "general",
    before_stats: dict[str, Any] | None = None,
    after_stats: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Generate clear, calculation-supported observations for any cleaned dataset."""
    if df is None or df.empty:
        return [
            {
                "category": "Dataset",
                "title": "No Valid Records",
                "detail": "Insights cannot be calculated because the dataset contains 0 rows.",
                "severity": "warning",
            }
        ]

    if col_types_df is None:
        col_types_df = detect_column_types(df)

    insights: list[dict[str, str]] = []

    # 1. Data quality & completeness observation
    total_cells = int(df.shape[0] * df.shape[1])
    missing_cells = int(df.isna().sum().sum())
    miss_pct = round((missing_cells / total_cells) * 100.0, 2) if total_cells > 0 else 0.0
    if before_stats and after_stats:
        insights.append(
            {
                "category": "Data Quality",
                "title": f"Dataset Completeness Improved to {after_stats['completeness_pct']:.1f}%",
                "detail": (
                    f"After cleaning, missing cells dropped from {before_stats['missing_cells']:,} to "
                    f"{after_stats['missing_cells']:,} across {after_stats['total_rows']:,} validated rows."
                ),
                "severity": "positive",
            }
        )
    else:
        insights.append(
            {
                "category": "Data Quality",
                "title": f"Dataset Contains {miss_pct:.1f}% Missing Values",
                "detail": f"Evaluated {len(df):,} rows and {df.shape[1]} columns ({missing_cells:,} missing cells).",
                "severity": "info" if miss_pct < 5 else "warning",
            }
        )

    # 2. Highest average numeric column
    num_cols = col_types_df[col_types_df["semantic_type"].isin(["currency", "numeric"])]["column_name"].tolist()
    if num_cols:
        means = {}
        for col in num_cols:
            vals = pd.to_numeric(df[col], errors="coerce").dropna()
            if not vals.empty:
                means[col] = float(vals.mean())
        if means:
            top_num_col = max(means, key=means.get)
            insights.append(
                {
                    "category": "Numeric Metric",
                    "title": f"Highest Average Value: {top_num_col}",
                    "detail": f"The highest average value is found in the {top_num_col} column ({means[top_num_col]:,.2f}).",
                    "severity": "info",
                }
            )

    # 3. Dominant category share
    cat_cols = col_types_df[
        (col_types_df["semantic_type"] == "categorical") & (col_types_df["unique_count"] >= 2)
    ]["column_name"].tolist()
    if cat_cols:
        cat_col = cat_cols[0]
        vc = df[cat_col].dropna().astype(str).value_counts()
        if not vc.empty:
            top_cat = vc.index[0]
            share_pct = (vc.iloc[0] / len(df)) * 100.0
            insights.append(
                {
                    "category": "Category Share",
                    "title": f"Leading {cat_col}: {top_cat}",
                    "detail": f"'{top_cat}' represents the largest share of {cat_col} ({share_pct:.1f}% of all records).",
                    "severity": "positive",
                }
            )

    # 4. Time-series change if valid date + numeric column exist
    date_cols = col_types_df[col_types_df["semantic_type"] == "date"]["column_name"].tolist()
    currency_cols = col_types_df[col_types_df["semantic_type"] == "currency"]["column_name"].tolist()
    headline_priority = ("revenue", "sales", "profit", "salary", "amount", "spend", "income")
    currency_cols_sorted = sorted(
        currency_cols,
        key=lambda c: (0 if any(h in c.lower() for h in headline_priority) else (2 if "price" in c.lower() else 1)),
    )
    metric_col = currency_cols_sorted[0] if currency_cols_sorted else (num_cols[0] if num_cols else None)
    if date_cols and metric_col:
        ts = df[[date_cols[0], metric_col]].copy()
        ts[date_cols[0]] = pd.to_datetime(ts[date_cols[0]], errors="coerce")
        ts[metric_col] = pd.to_numeric(ts[metric_col], errors="coerce")
        ts = ts.dropna()
        if ts[date_cols[0]].nunique() >= 2:
            ts["month"] = ts[date_cols[0]].dt.to_period("M").astype(str)
            monthly = ts.groupby("month")[metric_col].sum().sort_index()
            if len(monthly) >= 2:
                prev_m, curr_m = monthly.index[-2], monthly.index[-1]
                prev_v, curr_v = float(monthly.iloc[-2]), float(monthly.iloc[-1])
                if prev_v != 0:
                    pct_change = ((curr_v - prev_v) / abs(prev_v)) * 100.0
                    direction = "increased" if curr_v > prev_v else ("decreased" if curr_v < prev_v else "remained unchanged")
                    insights.append(
                        {
                            "category": "Trend",
                            "title": f"Recent {metric_col} {direction.title()}",
                            "detail": (
                                f"{metric_col} {direction} by {abs(pct_change):.1f}% in {curr_m} ({curr_v:,.2f}) "
                                f"compared with {prev_m} ({prev_v:,.2f})."
                            ),
                            "severity": "positive" if curr_v >= prev_v else "warning",
                        }
                    )

    # 5. Correlation observation (explicitly avoids causation claims)
    if len(num_cols) >= 2 and len(df) >= 8:
        corr_df = df[num_cols[:8]].apply(pd.to_numeric, errors="coerce")
        valid_cols = [c for c in corr_df.columns if corr_df[c].nunique(dropna=True) > 1]
        if len(valid_cols) >= 2:
            corr_matrix = corr_df[valid_cols].corr()
            best_pair = None
            best_r = 0.0
            for i in range(len(valid_cols)):
                for j in range(i + 1, len(valid_cols)):
                    r_val = corr_matrix.iloc[i, j]
                    if pd.notna(r_val) and abs(r_val) > abs(best_r):
                        best_r = float(r_val)
                        best_pair = (valid_cols[i], valid_cols[j])
            if best_pair and abs(best_r) >= 0.5:
                rel = "positive" if best_r > 0 else "negative"
                insights.append(
                    {
                        "category": "Correlation",
                        "title": f"Notable {rel.title()} Correlation ({best_r:.2f})",
                        "detail": (
                            f"{best_pair[0]} and {best_pair[1]} show a {rel} linear correlation (r = {best_r:.2f}). "
                            "Correlation indicates statistical association, not causation."
                        ),
                        "severity": "info",
                    }
                )

    return insights


def generate_business_insights(
    df: pd.DataFrame,
    cleaning_report: dict[str, Any] | None = None,
) -> list[dict[str, str]]:
    """Generate deterministic retail-specific insights (backward compatible)."""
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

    if not cat_df.empty:
        top_cat = cat_df.iloc[0]
        insights.append(
            {
                "category": "Category Leadership",
                "title": f"Top Revenue Category: {top_cat['category']}",
                "detail": f"{top_cat['category']} generated ${top_cat['total_revenue']:,.2f} ({top_cat['revenue_share_pct']:.1f}% of total revenue).",
                "severity": "positive",
            }
        )
    if not prod_df.empty:
        top_prod = prod_df.iloc[0]
        insights.append(
            {
                "category": "Product Performance",
                "title": f"Top Selling Product: {top_prod['product_name']}",
                "detail": f"{top_prod['product_name']} led with ${top_prod['total_revenue']:,.2f} in revenue.",
                "severity": "positive",
            }
        )
    if not month_df.empty and len(month_df) >= 2:
        latest = month_df.iloc[-1]
        previous = month_df.iloc[-2]
        delta = float(latest["total_revenue"] - previous["total_revenue"])
        pct = latest["mom_revenue_pct"]
        if pd.notna(pct):
            direction = "increased" if delta > 0 else ("decreased" if delta < 0 else "remained unchanged")
            insights.append(
                {
                    "category": "Month-over-Month Trend",
                    "title": f"Latest MoM Revenue {direction.title()} ({latest['year_month']})",
                    "detail": f"Monthly revenue {direction} by {abs(pct):.1f}% (${abs(delta):,.2f}).",
                    "severity": "positive" if delta > 0 else "warning",
                }
            )
    if not profit_ok:
        insights.append(
            {
                "category": "Profitability Coverage",
                "title": "Margin Insights Unavailable",
                "detail": "Profit margin insights cannot be calculated because cost or profit values are missing.",
                "severity": "warning",
            }
        )
    if reg_df.empty:
        insights.append(
            {
                "category": "Regional Distribution",
                "title": "Regional Insights Unavailable",
                "detail": "No region column is present in the active dataset.",
                "severity": "info",
            }
        )
    return insights


def insights_to_dataframe(insights: list[dict[str, str]]) -> pd.DataFrame:
    return pd.DataFrame(insights, columns=["category", "title", "detail", "severity"])


def insights_to_text(insights: list[dict[str, str]], kpis: dict[str, Any], dataset_name: str) -> str:
    lines = [
        "Clearlytics - Analytical Summary Report",
        "=" * 48,
        f"Dataset Source: {dataset_name}",
        "",
        "Key Observations",
        "-" * 18,
    ]
    for idx, item in enumerate(insights, start=1):
        lines.append(f"{idx}. [{item['category']}] {item['title']}")
        lines.append(f"   {item['detail']}")
        lines.append("")
    return "\n".join(lines)
