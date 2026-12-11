"""Business analytics and KPI calculation engine for RetailIQ."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd


def has_profit_data(df: pd.DataFrame) -> bool:
    """Return True if the DataFrame contains at least one valid profit value."""
    return df is not None and not df.empty and "profit" in df.columns and bool(df["profit"].notna().any())


def filter_dataframe(
    df: pd.DataFrame,
    start_date: Any = None,
    end_date: Any = None,
    categories: Sequence[str] | None = None,
    regions: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Filter a retail DataFrame by date range, categories, and regions."""
    if df is None or df.empty:
        return pd.DataFrame() if df is None else df.copy()

    filtered = df.copy()
    if "order_date" in filtered.columns:
        filtered["order_date"] = pd.to_datetime(filtered["order_date"], errors="coerce")
        if start_date is not None:
            filtered = filtered[filtered["order_date"] >= pd.Timestamp(start_date)]
        if end_date is not None:
            filtered = filtered[filtered["order_date"] <= pd.Timestamp(end_date)]

    if categories is not None and "category" in filtered.columns:
        filtered = filtered[filtered["category"].isin(list(categories))]

    if regions is not None and "region" in filtered.columns:
        filtered = filtered[filtered["region"].isin(list(regions))]

    return filtered.reset_index(drop=True)


def calculate_kpis(df: pd.DataFrame) -> dict[str, Any]:
    """Compute core executive KPIs safely using NumPy and Pandas."""
    if df is None or df.empty:
        return {
            "total_revenue": 0.0,
            "total_profit": None,
            "total_orders": 0,
            "total_quantity": 0,
            "average_order_value": 0.0,
            "profit_margin": None,
            "profit_available": False,
        }

    valid_rev = pd.to_numeric(df["revenue"], errors="coerce").dropna().to_numpy(dtype=float)
    total_revenue = float(np.sum(valid_rev)) if valid_rev.size > 0 else 0.0

    valid_qty = pd.to_numeric(df["quantity"], errors="coerce").dropna().to_numpy(dtype=float)
    total_quantity = int(round(float(np.sum(valid_qty)))) if valid_qty.size > 0 else 0

    total_orders = int(df["order_id"].nunique()) if "order_id" in df.columns else int(len(df))
    average_order_value = float(total_revenue / total_orders) if total_orders > 0 else 0.0

    profit_available = has_profit_data(df)
    if profit_available:
        valid_profit = pd.to_numeric(df["profit"], errors="coerce").dropna().to_numpy(dtype=float)
        total_profit = float(np.sum(valid_profit)) if valid_profit.size > 0 else 0.0
        profit_margin = float((total_profit / total_revenue) * 100.0) if total_revenue > 0 else 0.0
    else:
        total_profit = None
        profit_margin = None

    return {
        "total_revenue": round(total_revenue, 2),
        "total_profit": round(total_profit, 2) if total_profit is not None else None,
        "total_orders": total_orders,
        "total_quantity": total_quantity,
        "average_order_value": round(average_order_value, 2),
        "profit_margin": round(profit_margin, 2) if profit_margin is not None else None,
        "profit_available": profit_available,
    }


def kpis_to_dataframe(kpis: dict[str, Any]) -> pd.DataFrame:
    """Convert a KPI summary dictionary into an exportable DataFrame."""
    profit_val = f"{kpis['total_profit']:.2f}" if kpis.get("total_profit") is not None else "Unavailable"
    margin_val = f"{kpis['profit_margin']:.2f}%" if kpis.get("profit_margin") is not None else "Unavailable"
    rows = [
        {"Metric": "Total Revenue", "Value": f"{kpis['total_revenue']:.2f}", "Formula": "Sum of valid revenue"},
        {"Metric": "Total Profit", "Value": profit_val, "Formula": "Sum of valid profit"},
        {"Metric": "Total Orders", "Value": str(kpis["total_orders"]), "Formula": "Count of unique order_id"},
        {"Metric": "Total Quantity Sold", "Value": str(kpis["total_quantity"]), "Formula": "Sum of quantity"},
        {
            "Metric": "Average Order Value",
            "Value": f"{kpis['average_order_value']:.2f}",
            "Formula": "Total Revenue / Total Orders",
        },
        {
            "Metric": "Profit Margin (%)",
            "Value": margin_val,
            "Formula": "(Total Profit / Total Revenue) * 100",
        },
    ]
    return pd.DataFrame(rows)


def monthly_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate monthly revenue, profit, orders, quantity, and MoM revenue growth."""
    if df is None or df.empty or "order_date" not in df.columns:
        return pd.DataFrame(
            columns=["year_month", "total_revenue", "total_profit", "total_orders", "total_quantity", "mom_revenue_pct"]
        )

    work = df.copy()
    work["order_date"] = pd.to_datetime(work["order_date"], errors="coerce")
    work = work.dropna(subset=["order_date"])
    if work.empty:
        return pd.DataFrame()

    work["year_month"] = work["order_date"].dt.to_period("M").astype(str)
    profit_ok = has_profit_data(work)

    agg_spec: dict[str, tuple[str, str]] = {
        "total_revenue": ("revenue", "sum"),
        "total_orders": ("order_id", "nunique"),
        "total_quantity": ("quantity", "sum"),
    }
    if profit_ok:
        agg_spec["total_profit"] = ("profit", "sum")

    monthly = work.groupby("year_month", as_index=False).agg(**agg_spec).sort_values("year_month")
    monthly["total_revenue"] = monthly["total_revenue"].round(2)
    if profit_ok:
        monthly["total_profit"] = monthly["total_profit"].round(2)
        monthly["profit_margin_pct"] = np.where(
            monthly["total_revenue"] > 0,
            np.round((monthly["total_profit"] / monthly["total_revenue"]) * 100.0, 2),
            0.0,
        )
    else:
        monthly["total_profit"] = np.nan
        monthly["profit_margin_pct"] = np.nan

    prev_rev = monthly["total_revenue"].shift(1)
    monthly["mom_revenue_pct"] = np.where(
        (prev_rev.notna()) & (prev_rev > 0),
        np.round(((monthly["total_revenue"] - prev_rev) / prev_rev) * 100.0, 2),
        np.nan,
    )
    return monthly.reset_index(drop=True)


def category_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate revenue, profit, quantity, orders, and share by category."""
    if df is None or df.empty or "category" not in df.columns:
        return pd.DataFrame()

    profit_ok = has_profit_data(df)
    agg_spec: dict[str, tuple[str, str]] = {
        "total_revenue": ("revenue", "sum"),
        "total_quantity": ("quantity", "sum"),
        "total_orders": ("order_id", "nunique"),
    }
    if profit_ok:
        agg_spec["total_profit"] = ("profit", "sum")

    cat_df = df.groupby("category", as_index=False).agg(**agg_spec)
    total_rev = float(cat_df["total_revenue"].sum())
    cat_df["revenue_share_pct"] = np.where(
        total_rev > 0,
        np.round((cat_df["total_revenue"] / total_rev) * 100.0, 2),
        0.0,
    )
    cat_df["total_revenue"] = cat_df["total_revenue"].round(2)

    if profit_ok:
        cat_df["total_profit"] = cat_df["total_profit"].round(2)
        cat_df["profit_margin_pct"] = np.where(
            cat_df["total_revenue"] > 0,
            np.round((cat_df["total_profit"] / cat_df["total_revenue"]) * 100.0, 2),
            0.0,
        )
    else:
        cat_df["total_profit"] = np.nan
        cat_df["profit_margin_pct"] = np.nan

    return cat_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def product_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate product-level metrics including revenue share and margin."""
    if df is None or df.empty or "product_name" not in df.columns:
        return pd.DataFrame()

    profit_ok = has_profit_data(df)
    agg_spec: dict[str, tuple[str, str]] = {
        "category": ("category", lambda s: s.mode().iloc[0] if not s.mode().empty else s.iloc[0]),
        "total_revenue": ("revenue", "sum"),
        "total_quantity": ("quantity", "sum"),
        "total_orders": ("order_id", "nunique"),
    }
    if profit_ok:
        agg_spec["total_profit"] = ("profit", "sum")

    prod_df = df.groupby("product_name", as_index=False).agg(**agg_spec)
    total_rev = float(prod_df["total_revenue"].sum())
    prod_df["revenue_share_pct"] = np.where(
        total_rev > 0,
        np.round((prod_df["total_revenue"] / total_rev) * 100.0, 2),
        0.0,
    )
    prod_df["avg_selling_price"] = np.where(
        prod_df["total_quantity"] > 0,
        np.round(prod_df["total_revenue"] / prod_df["total_quantity"], 2),
        0.0,
    )
    prod_df["total_revenue"] = prod_df["total_revenue"].round(2)

    if profit_ok:
        prod_df["total_profit"] = prod_df["total_profit"].round(2)
        prod_df["profit_margin_pct"] = np.where(
            prod_df["total_revenue"] > 0,
            np.round((prod_df["total_profit"] / prod_df["total_revenue"]) * 100.0, 2),
            0.0,
        )
    else:
        prod_df["total_profit"] = np.nan
        prod_df["profit_margin_pct"] = np.nan

    return prod_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def regional_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate metrics by region when the region column exists."""
    if df is None or df.empty or "region" not in df.columns or df["region"].isna().all():
        return pd.DataFrame()

    profit_ok = has_profit_data(df)
    agg_spec: dict[str, tuple[str, str]] = {
        "total_revenue": ("revenue", "sum"),
        "total_orders": ("order_id", "nunique"),
        "total_quantity": ("quantity", "sum"),
    }
    if profit_ok:
        agg_spec["total_profit"] = ("profit", "sum")

    reg_df = df.groupby("region", as_index=False).agg(**agg_spec)
    total_rev = float(reg_df["total_revenue"].sum())
    reg_df["revenue_share_pct"] = np.where(
        total_rev > 0,
        np.round((reg_df["total_revenue"] / total_rev) * 100.0, 2),
        0.0,
    )
    reg_df["total_revenue"] = reg_df["total_revenue"].round(2)
    if profit_ok:
        reg_df["total_profit"] = reg_df["total_profit"].round(2)
        reg_df["profit_margin_pct"] = np.where(
            reg_df["total_revenue"] > 0,
            np.round((reg_df["total_profit"] / reg_df["total_revenue"]) * 100.0, 2),
            0.0,
        )
    else:
        reg_df["total_profit"] = np.nan
        reg_df["profit_margin_pct"] = np.nan

    return reg_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def city_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate metrics by city when the city column exists."""
    if df is None or df.empty or "city" not in df.columns or df["city"].isna().all():
        return pd.DataFrame()

    profit_ok = has_profit_data(df)
    group_cols = ["city", "region"] if "region" in df.columns else ["city"]
    agg_spec: dict[str, tuple[str, str]] = {
        "total_revenue": ("revenue", "sum"),
        "total_orders": ("order_id", "nunique"),
        "total_quantity": ("quantity", "sum"),
    }
    if profit_ok:
        agg_spec["total_profit"] = ("profit", "sum")

    city_df = df.groupby(group_cols, as_index=False).agg(**agg_spec)
    total_rev = float(city_df["total_revenue"].sum())
    city_df["revenue_share_pct"] = np.where(
        total_rev > 0,
        np.round((city_df["total_revenue"] / total_rev) * 100.0, 2),
        0.0,
    )
    city_df["total_revenue"] = city_df["total_revenue"].round(2)
    if profit_ok:
        city_df["total_profit"] = city_df["total_profit"].round(2)
    else:
        city_df["total_profit"] = np.nan

    return city_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def payment_method_distribution(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate order count and revenue by payment method if column exists."""
    if df is None or df.empty or "payment_method" not in df.columns or df["payment_method"].isna().all():
        return pd.DataFrame()

    pay_df = df.groupby("payment_method", as_index=False).agg(
        total_orders=("order_id", "nunique"),
        total_revenue=("revenue", "sum"),
    )
    total_rev = float(pay_df["total_revenue"].sum())
    pay_df["revenue_share_pct"] = np.where(
        total_rev > 0,
        np.round((pay_df["total_revenue"] / total_rev) * 100.0, 2),
        0.0,
    )
    pay_df["total_revenue"] = pay_df["total_revenue"].round(2)
    return pay_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)
