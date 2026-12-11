"""Data cleaning, validation, and data-quality reporting for RetailIQ."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


@dataclass
class CleaningResult:
    """Container for cleaned data, excluded rows, and transparency report."""

    cleaned_df: pd.DataFrame
    excluded_df: pd.DataFrame
    report: dict[str, Any] = field(default_factory=dict)


def _is_blank_series(series: pd.Series) -> pd.Series:
    """Return True where values are NaN, None, or whitespace-only strings."""
    return series.isna() | (series.astype(str).str.strip() == "") | (series.astype(str).str.strip().str.lower() == "nan")


def clean_retail_data(df: pd.DataFrame) -> CleaningResult:
    """Validate, clean, and enrich a mapped retail DataFrame.

    Every excluded row is retained in `excluded_df` with an explicit
    `exclusion_reason` so no records are silently dropped.
    """
    if df is None or df.empty:
        empty_clean = pd.DataFrame(
            columns=["order_id", "order_date", "product_name", "category", "quantity", "revenue"]
        )
        empty_excl = pd.DataFrame(columns=["exclusion_reason"])
        return CleaningResult(
            cleaned_df=empty_clean,
            excluded_df=empty_excl,
            report={
                "total_uploaded_rows": 0,
                "valid_rows": 0,
                "removed_rows": 0,
                "duplicate_rows": 0,
                "missing_by_column": {},
                "operations_performed": ["Dataset is empty; no rows to clean."],
                "profit_available": False,
                "profit_message": "No data loaded to evaluate profit.",
                "cost_available": False,
                "region_available": False,
                "city_available": False,
                "payment_method_available": False,
                "issue_breakdown": {},
            },
        )

    raw_df = df.copy()
    total_uploaded = len(raw_df)
    operations: list[str] = []

    # 1. Record missing values before cleaning
    missing_by_column: dict[str, int] = {}
    for col in raw_df.columns:
        missing_count = int(_is_blank_series(raw_df[col]).sum())
        if missing_count > 0:
            missing_by_column[col] = missing_count

    working = raw_df.copy()
    exclusion_reasons = pd.Series("", index=working.index, dtype="object")

    def _flag_rows(mask: pd.Series, reason: str) -> None:
        """Assign exclusion reason to rows not yet flagged."""
        unflagged = exclusion_reasons == ""
        target = mask & unflagged
        if target.any():
            exclusion_reasons.loc[target] = reason

    # 2. Duplicate record detection (exact duplicates)
    dup_mask = working.duplicated(keep="first")
    duplicate_rows = int(dup_mask.sum())
    if duplicate_rows > 0:
        _flag_rows(dup_mask, "Duplicate record")
        operations.append(f"Flagged {duplicate_rows} exact duplicate row(s) for removal.")

    # 3. Required text fields: order_id, product_name, category
    if "order_id" in working.columns:
        missing_order_id = _is_blank_series(working["order_id"])
        if missing_order_id.any():
            _flag_rows(missing_order_id, "Missing order_id")
            operations.append(f"Excluded {int(missing_order_id.sum())} row(s) with missing order_id.")
        working["order_id"] = working["order_id"].astype(str).str.strip()
    else:
        working["order_id"] = [f"AUTO-{i + 1}" for i in range(len(working))]
        operations.append("Generated sequential order_id values because no order_id column was mapped.")

    if "product_name" in working.columns:
        missing_prod = _is_blank_series(working["product_name"])
        if missing_prod.any():
            _flag_rows(missing_prod, "Missing product_name")
            operations.append(f"Excluded {int(missing_prod.sum())} row(s) with missing product_name.")
        working["product_name"] = working["product_name"].astype(str).str.strip()
    else:
        _flag_rows(pd.Series(True, index=working.index), "Missing required product_name column")
        operations.append("Marked all rows invalid: product_name column is missing.")

    if "category" in working.columns:
        missing_cat = _is_blank_series(working["category"])
        if missing_cat.any():
            _flag_rows(missing_cat, "Missing category")
            operations.append(f"Excluded {int(missing_cat.sum())} row(s) with missing category.")
        working["category"] = working["category"].astype(str).str.strip()
    else:
        _flag_rows(pd.Series(True, index=working.index), "Missing required category column")
        operations.append("Marked all rows invalid: category column is missing.")

    # 4. Date parsing
    if "order_date" in working.columns:
        parsed_dates = pd.to_datetime(working["order_date"], errors="coerce", format="mixed")
        invalid_dates = parsed_dates.isna()
        if invalid_dates.any():
            _flag_rows(invalid_dates, "Invalid or unparseable order_date")
            operations.append(f"Parsed order_date; excluded {int(invalid_dates.sum())} row(s) with invalid dates.")
        else:
            operations.append("Parsed and standardized all order_date values.")
        working["order_date"] = parsed_dates
    else:
        _flag_rows(pd.Series(True, index=working.index), "Missing required order_date column")
        operations.append("Marked all rows invalid: order_date column is missing.")

    # 5. Numeric conversions
    for num_col in ["quantity", "unit_price", "revenue", "cost", "profit"]:
        if num_col in working.columns:
            working[num_col] = pd.to_numeric(working[num_col], errors="coerce")

    # 6. Quantity validation (> 0)
    if "quantity" in working.columns:
        invalid_qty = working["quantity"].isna() | (working["quantity"] <= 0)
        if invalid_qty.any():
            _flag_rows(invalid_qty, "Invalid or non-positive quantity")
            operations.append(f"Excluded {int(invalid_qty.sum())} row(s) with non-numeric or <= 0 quantity.")
    else:
        _flag_rows(pd.Series(True, index=working.index), "Missing required quantity column")
        operations.append("Marked all rows invalid: quantity column is missing.")

    # 7. Negative unit_price check
    if "unit_price" in working.columns:
        neg_price = working["unit_price"].notna() & (working["unit_price"] < 0)
        if neg_price.any():
            _flag_rows(neg_price, "Negative unit_price")
            operations.append(f"Excluded {int(neg_price.sum())} row(s) with negative unit_price.")

    # 8. Revenue derivation or validation
    if "revenue" not in working.columns:
        if "quantity" in working.columns and "unit_price" in working.columns:
            working["revenue"] = np.round(working["quantity"] * working["unit_price"], 2)
            operations.append("Calculated missing revenue column as quantity * unit_price.")
        else:
            working["revenue"] = np.nan
            _flag_rows(pd.Series(True, index=working.index), "Missing revenue and unit_price columns")
            operations.append("Cannot compute revenue: both revenue and unit_price columns are missing.")
    else:
        # Derive individual missing revenue cells if quantity & unit_price are valid
        if "quantity" in working.columns and "unit_price" in working.columns:
            derivable_rev = (
                working["revenue"].isna()
                & working["quantity"].notna()
                & (working["quantity"] > 0)
                & working["unit_price"].notna()
                & (working["unit_price"] >= 0)
            )
            if derivable_rev.any():
                working.loc[derivable_rev, "revenue"] = np.round(
                    working.loc[derivable_rev, "quantity"] * working.loc[derivable_rev, "unit_price"], 2
                )
                operations.append(
                    f"Calculated missing revenue from quantity * unit_price for {int(derivable_rev.sum())} row(s)."
                )

    neg_or_missing_rev = working["revenue"].isna() | (working["revenue"] < 0)
    if neg_or_missing_rev.any():
        _flag_rows(neg_or_missing_rev, "Negative or missing revenue")
        operations.append(f"Excluded {int(neg_or_missing_rev.sum())} row(s) with negative or missing revenue.")

    # Derive unit_price if absent but valid revenue & quantity exist
    if "unit_price" not in working.columns and "revenue" in working.columns and "quantity" in working.columns:
        valid_div = (working["quantity"] > 0) & working["revenue"].notna()
        working["unit_price"] = np.where(valid_div, np.round(working["revenue"] / working["quantity"], 2), np.nan)
        operations.append("Derived unit_price from revenue / quantity.")

    # 9. Cost and profit checks (never invent profit if cost is missing)
    cost_available = "cost" in working.columns and working["cost"].notna().any()
    if cost_available:
        neg_cost = working["cost"].notna() & (working["cost"] < 0)
        if neg_cost.any():
            _flag_rows(neg_cost, "Negative cost")
            operations.append(f"Excluded {int(neg_cost.sum())} row(s) with negative cost.")

    profit_available = False
    profit_message = "Profit analysis unavailable: neither cost nor profit data was provided."

    if "profit" in working.columns:
        if cost_available:
            derivable_profit = working["profit"].isna() & working["revenue"].notna() & working["cost"].notna()
            if derivable_profit.any():
                working.loc[derivable_profit, "profit"] = np.round(
                    working.loc[derivable_profit, "revenue"] - working.loc[derivable_profit, "cost"], 2
                )
                operations.append(
                    f"Calculated missing profit as revenue - cost for {int(derivable_profit.sum())} row(s)."
                )
        if working["profit"].notna().any():
            profit_available = True
            profit_message = "Profit values validated from dataset."
        else:
            profit_message = "Profit column is empty and cost is missing; profit values were not invented."
            operations.append("Profit column contains no valid values and cost is missing; profit analysis marked unavailable.")
    elif cost_available:
        working["profit"] = np.where(
            working["revenue"].notna() & working["cost"].notna(),
            np.round(working["revenue"] - working["cost"], 2),
            np.nan,
        )
        profit_available = working["profit"].notna().any()
        profit_message = "Profit calculated dynamically as revenue - cost."
        operations.append("Calculated profit column from revenue - cost.")
    else:
        operations.append("Cost column is missing; profit was not fabricated and profit analysis is disabled.")

    # 10. Optional descriptive columns: fill missing values in valid rows with "Unknown"
    for opt_col in ["region", "city", "payment_method"]:
        if opt_col in working.columns:
            blank_opt = _is_blank_series(working[opt_col])
            working[opt_col] = working[opt_col].astype(str).str.strip()
            if blank_opt.any():
                working.loc[blank_opt, opt_col] = "Unknown"
                operations.append(f"Standardized {int(blank_opt.sum())} missing '{opt_col}' value(s) as 'Unknown'.")

    # Split valid vs excluded
    valid_mask = exclusion_reasons == ""
    cleaned_df = working.loc[valid_mask].copy().reset_index(drop=True)

    excluded_df = raw_df.loc[~valid_mask].copy()
    excluded_df["exclusion_reason"] = exclusion_reasons.loc[~valid_mask]
    excluded_df = excluded_df.reset_index(drop=True)

    # Sort cleaned data chronologically if non-empty
    if not cleaned_df.empty and "order_date" in cleaned_df.columns:
        cleaned_df = cleaned_df.sort_values("order_date", kind="mergesort").reset_index(drop=True)

    issue_breakdown = (
        excluded_df["exclusion_reason"].value_counts().to_dict() if not excluded_df.empty else {}
    )

    region_available = "region" in cleaned_df.columns and not cleaned_df["region"].isna().all()
    city_available = "city" in cleaned_df.columns and not cleaned_df["city"].isna().all()
    payment_available = "payment_method" in cleaned_df.columns and not cleaned_df["payment_method"].isna().all()

    if profit_available and not cleaned_df.empty:
        profit_available = bool(cleaned_df["profit"].notna().any())

    report = {
        "total_uploaded_rows": total_uploaded,
        "valid_rows": int(len(cleaned_df)),
        "removed_rows": int(len(excluded_df)),
        "duplicate_rows": duplicate_rows,
        "missing_by_column": missing_by_column,
        "operations_performed": operations,
        "profit_available": profit_available,
        "profit_message": profit_message,
        "cost_available": bool(cost_available),
        "region_available": region_available,
        "city_available": city_available,
        "payment_method_available": payment_available,
        "issue_breakdown": issue_breakdown,
    }

    return CleaningResult(cleaned_df=cleaned_df, excluded_df=excluded_df, report=report)
