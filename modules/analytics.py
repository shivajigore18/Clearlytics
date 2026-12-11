"""Business analytics, domain detection, and dynamic KPI calculation engine for Clearlytics."""

from __future__ import annotations

from typing import Any, Sequence

import numpy as np
import pandas as pd

from modules.profiler import detect_column_types

ADDITIVE_HINTS = ("revenue", "sales", "profit", "cost", "amount", "spend", "budget", "quantity", "qty", "units", "total", "income", "salary", "pay")
SALES_HINTS = ("revenue", "sales", "order", "product", "profit", "unit_price", "quantity", "sku", "invoice")
EMPLOYEE_HINTS = ("employee", "emp", "salary", "wage", "department", "dept", "experience", "tenure", "designation", "hire")
CUSTOMER_HINTS = ("customer", "client", "segment", "churn", "age", "gender", "loyalty", "membership", "lifetime")


def detect_dataset_domain(df: pd.DataFrame, col_types_df: pd.DataFrame | None = None) -> str:
    """Infer whether a dataset represents sales, customer, employee, or general data."""
    if df is None or df.empty or len(df.columns) == 0:
        return "general"

    cols_lower = " ".join(str(c).lower() for c in df.columns)
    sales_score = sum(1 for h in SALES_HINTS if h in cols_lower)
    emp_score = sum(1 for h in EMPLOYEE_HINTS if h in cols_lower)
    cust_score = sum(1 for h in CUSTOMER_HINTS if h in cols_lower)

    if sales_score >= 2 and sales_score >= emp_score and sales_score >= cust_score:
        return "sales"
    if emp_score >= 2 and emp_score >= cust_score:
        return "employee"
    if cust_score >= 2:
        return "customer"
    return "general"


NON_ADDITIVE_HINTS = (
    "unit_price", "unit price", "unit_cost", "unit cost", "price", "age", "rate",
    "pct", "percent", "margin", "score", "rating", "experience", "tenure", "year", "month", "day",
)
HEADLINE_CURRENCY_HINTS = ("revenue", "sales", "profit", "salary", "amount", "spend", "income", "total")


def _is_additive_metric(col_name: str, sem_type: str) -> bool:
    low = col_name.lower()
    if sem_type == "percentage" or any(w in low for w in NON_ADDITIVE_HINTS):
        return False
    if sem_type == "currency" or any(h in low for h in ADDITIVE_HINTS):
        return True
    return False


def _metric_sort_key(col_name: str, sem_type: str) -> tuple[int, int]:
    low = col_name.lower()
    sem_rank = {"currency": 0, "numeric": 1, "percentage": 2}.get(sem_type, 3)
    headline_rank = 0 if any(h in low for h in HEADLINE_CURRENCY_HINTS) else (2 if "price" in low else 1)
    return (sem_rank, headline_rank)


def _format_metric_value(val: float, sem_type: str) -> str:
    if sem_type == "currency":
        return f"${val:,.2f}"
    if sem_type == "percentage":
        return f"{val:.2f}%"
    if abs(val) >= 100 or val == int(val):
        return f"{val:,.2f}" if val % 1 != 0 else f"{int(val):,}"
    return f"{val:,.2f}"


def generate_dynamic_kpis(
    df: pd.DataFrame,
    col_types_df: pd.DataFrame | None = None,
    domain: str | None = None,
) -> list[dict[str, str]]:
    """Generate meaningful KPI cards tailored to the uploaded dataset's columns."""
    if df is None or df.empty:
        return [
            {"label": "Total Records", "value": "0", "sub": "No rows available", "variant": ""},
        ]

    if col_types_df is None:
        col_types_df = detect_column_types(df)

    total_rows = int(len(df))
    total_cells = int(df.shape[0] * df.shape[1])
    missing_cells = int(df.isna().sum().sum())
    completeness = round(((total_cells - missing_cells) / total_cells) * 100.0, 1) if total_cells > 0 else 100.0

    kpis: list[dict[str, str]] = [
        {"label": "Total Records", "value": f"{total_rows:,}", "sub": f"{df.shape[1]} active columns", "variant": ""},
        {"label": "Dataset Completeness", "value": f"{completeness:.1f}%", "sub": f"{missing_cells:,} missing cells", "variant": "sky"},
    ]

    # Pick meaningful non-ID numeric/currency columns
    num_cols = col_types_df[col_types_df["semantic_type"].isin(["currency", "numeric", "percentage"])].copy()
    # Prioritize currency columns first, then numeric, then percentage
    if not num_cols.empty:
        num_cols["_prio"] = [
            _metric_sort_key(r["column_name"], r["semantic_type"]) for _, r in num_cols.iterrows()
        ]
        num_cols = num_cols.sort_values(["_prio", "non_null_count"], ascending=[True, False])

        for _, row in num_cols.head(3).iterrows():
            col = row["column_name"]
            sem = row["semantic_type"]
            vals = pd.to_numeric(df[col], errors="coerce").dropna().to_numpy(dtype=float)
            if vals.size == 0:
                continue
            mean_v = float(np.mean(vals))
            min_v = float(np.min(vals))
            max_v = float(np.max(vals))
            if _is_additive_metric(col, sem):
                total_v = float(np.sum(vals))
                kpis.append(
                    {
                        "label": f"Total {col}",
                        "value": _format_metric_value(total_v, sem),
                        "sub": f"Avg: {_format_metric_value(mean_v, sem)}",
                        "variant": "" if len(kpis) % 2 == 0 else "sky",
                    }
                )
            else:
                kpis.append(
                    {
                        "label": f"Average {col}",
                        "value": _format_metric_value(mean_v, sem),
                        "sub": f"Range: {_format_metric_value(min_v, sem)} - {_format_metric_value(max_v, sem)}",
                        "variant": "" if len(kpis) % 2 == 0 else "sky",
                    }
                )

    # Add top categorical column summary if room remains
    cat_cols = col_types_df[col_types_df["semantic_type"] == "categorical"]
    if not cat_cols.empty and len(kpis) < 6:
        best_cat = cat_cols.sort_values("unique_count", ascending=True)
        # Prefer categorical column with 2-30 categories
        informative = best_cat[(best_cat["unique_count"] >= 2) & (best_cat["unique_count"] <= 30)]
        chosen = informative.iloc[0] if not informative.empty else best_cat.iloc[0]
        col = chosen["column_name"]
        top_val = df[col].dropna().astype(str).mode()
        top_str = f"Top: {top_val.iloc[0]}" if not top_val.empty else "Categorical field"
        kpis.append(
            {
                "label": f"Unique {col}",
                "value": f"{int(chosen['unique_count']):,}",
                "sub": top_str[:38],
                "variant": "sky",
            }
        )

    return kpis[:6]


def numeric_summary_table(df: pd.DataFrame, col_types_df: pd.DataFrame) -> pd.DataFrame:
    """Compute descriptive statistics for numeric, currency, and percentage columns."""
    num_cols = col_types_df[col_types_df["semantic_type"].isin(["currency", "numeric", "percentage"])]["column_name"].tolist()
    rows = []
    for col in num_cols:
        vals = pd.to_numeric(df[col], errors="coerce").dropna().to_numpy(dtype=float)
        if vals.size == 0:
            continue
        rows.append(
            {
                "Column": col,
                "Count": int(vals.size),
                "Mean": round(float(np.mean(vals)), 2),
                "Median": round(float(np.median(vals)), 2),
                "Std Dev": round(float(np.std(vals, ddof=1)) if vals.size > 1 else 0.0, 2),
                "Min": round(float(np.min(vals)), 2),
                "Max": round(float(np.max(vals)), 2),
            }
        )
    return pd.DataFrame(rows)


def has_profit_data(df: pd.DataFrame) -> bool:
    return df is not None and not df.empty and "profit" in df.columns and bool(df["profit"].notna().any())


def filter_dataframe(
    df: pd.DataFrame,
    start_date: Any = None,
    end_date: Any = None,
    categories: Sequence[str] | None = None,
    regions: Sequence[str] | None = None,
) -> pd.DataFrame:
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
    """Compute retail executive KPIs safely using NumPy and Pandas."""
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
    profit_val = f"{kpis['total_profit']:.2f}" if kpis.get("total_profit") is not None else "Unavailable"
    margin_val = f"{kpis['profit_margin']:.2f}%" if kpis.get("profit_margin") is not None else "Unavailable"
    return pd.DataFrame(
        [
            {"Metric": "Total Revenue", "Value": f"{kpis['total_revenue']:.2f}", "Formula": "Sum of valid revenue"},
            {"Metric": "Total Profit", "Value": profit_val, "Formula": "Sum of valid profit"},
            {"Metric": "Total Orders", "Value": str(kpis["total_orders"]), "Formula": "Count of unique order_id"},
            {"Metric": "Total Quantity Sold", "Value": str(kpis["total_quantity"]), "Formula": "Sum of quantity"},
            {"Metric": "Average Order Value", "Value": f"{kpis['average_order_value']:.2f}", "Formula": "Total Revenue / Total Orders"},
            {"Metric": "Profit Margin (%)", "Value": margin_val, "Formula": "(Total Profit / Total Revenue) * 100"},
        ]
    )


def monthly_performance(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "order_date" not in df.columns:
        return pd.DataFrame(columns=["year_month", "total_revenue", "total_profit", "total_orders", "total_quantity", "mom_revenue_pct"])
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
        monthly["profit_margin_pct"] = np.where(monthly["total_revenue"] > 0, np.round((monthly["total_profit"] / monthly["total_revenue"]) * 100.0, 2), 0.0)
    else:
        monthly["total_profit"] = np.nan
        monthly["profit_margin_pct"] = np.nan
    prev_rev = monthly["total_revenue"].shift(1)
    monthly["mom_revenue_pct"] = np.where((prev_rev.notna()) & (prev_rev > 0), np.round(((monthly["total_revenue"] - prev_rev) / prev_rev) * 100.0, 2), np.nan)
    return monthly.reset_index(drop=True)


def category_performance(df: pd.DataFrame) -> pd.DataFrame:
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
    cat_df["revenue_share_pct"] = np.where(total_rev > 0, np.round((cat_df["total_revenue"] / total_rev) * 100.0, 2), 0.0)
    cat_df["total_revenue"] = cat_df["total_revenue"].round(2)
    if profit_ok:
        cat_df["total_profit"] = cat_df["total_profit"].round(2)
        cat_df["profit_margin_pct"] = np.where(cat_df["total_revenue"] > 0, np.round((cat_df["total_profit"] / cat_df["total_revenue"]) * 100.0, 2), 0.0)
    else:
        cat_df["total_profit"] = np.nan
        cat_df["profit_margin_pct"] = np.nan
    return cat_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def product_performance(df: pd.DataFrame) -> pd.DataFrame:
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
    prod_df["revenue_share_pct"] = np.where(total_rev > 0, np.round((prod_df["total_revenue"] / total_rev) * 100.0, 2), 0.0)
    prod_df["avg_selling_price"] = np.where(prod_df["total_quantity"] > 0, np.round(prod_df["total_revenue"] / prod_df["total_quantity"], 2), 0.0)
    prod_df["total_revenue"] = prod_df["total_revenue"].round(2)
    if profit_ok:
        prod_df["total_profit"] = prod_df["total_profit"].round(2)
        prod_df["profit_margin_pct"] = np.where(prod_df["total_revenue"] > 0, np.round((prod_df["total_profit"] / prod_df["total_revenue"]) * 100.0, 2), 0.0)
    else:
        prod_df["total_profit"] = np.nan
        prod_df["profit_margin_pct"] = np.nan
    return prod_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def regional_performance(df: pd.DataFrame) -> pd.DataFrame:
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
    reg_df["revenue_share_pct"] = np.where(total_rev > 0, np.round((reg_df["total_revenue"] / total_rev) * 100.0, 2), 0.0)
    reg_df["total_revenue"] = reg_df["total_revenue"].round(2)
    if profit_ok:
        reg_df["total_profit"] = reg_df["total_profit"].round(2)
        reg_df["profit_margin_pct"] = np.where(reg_df["total_revenue"] > 0, np.round((reg_df["total_profit"] / reg_df["total_revenue"]) * 100.0, 2), 0.0)
    else:
        reg_df["total_profit"] = np.nan
        reg_df["profit_margin_pct"] = np.nan
    return reg_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def city_performance(df: pd.DataFrame) -> pd.DataFrame:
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
    city_df["revenue_share_pct"] = np.where(total_rev > 0, np.round((city_df["total_revenue"] / total_rev) * 100.0, 2), 0.0)
    city_df["total_revenue"] = city_df["total_revenue"].round(2)
    city_df["total_profit"] = city_df["total_profit"].round(2) if profit_ok else np.nan
    return city_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)


def payment_method_distribution(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty or "payment_method" not in df.columns or df["payment_method"].isna().all():
        return pd.DataFrame()
    pay_df = df.groupby("payment_method", as_index=False).agg(total_orders=("order_id", "nunique"), total_revenue=("revenue", "sum"))
    total_rev = float(pay_df["total_revenue"].sum())
    pay_df["revenue_share_pct"] = np.where(total_rev > 0, np.round((pay_df["total_revenue"] / total_rev) * 100.0, 2), 0.0)
    pay_df["total_revenue"] = pay_df["total_revenue"].round(2)
    return pay_df.sort_values("total_revenue", ascending=False).reset_index(drop=True)
