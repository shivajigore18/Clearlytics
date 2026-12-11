"""Data cleaning execution engine for both general datasets and retail schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable

import numpy as np
import pandas as pd

from modules.profiler import (
    _parse_confident_dates,
    _strip_numeric_formatting,
    detect_column_types,
    is_blank_series,
    profile_dataset,
)


@dataclass
class CleaningResult:
    """Container for retail-schema cleaning results and audit logs."""

    cleaned_df: pd.DataFrame
    excluded_df: pd.DataFrame
    report: dict[str, Any] = field(default_factory=dict)


@dataclass
class SmartCleaningResult:
    """Container for one-click universal dataset cleaning results."""

    cleaned_df: pd.DataFrame
    before_stats: dict[str, Any]
    after_stats: dict[str, Any]
    after_profile: dict[str, Any]
    cleaning_log: list[dict[str, Any]] = field(default_factory=list)
    flagged_summary: list[dict[str, Any]] = field(default_factory=list)


def _is_blank_series(series: pd.Series) -> pd.Series:
    return is_blank_series(series)


def execute_approved_cleaning(
    df: pd.DataFrame,
    profile: dict[str, Any],
    approved_optional_ids: Iterable[str] | None = None,
    approved_safe_ids: Iterable[str] | None = None,
) -> SmartCleaningResult:
    """Execute approved safe and optional cleaning operations without mutating `df`."""
    if df is None or (df.empty and len(df.columns) == 0):
        empty_summary = profile.get(
            "summary",
            {
                "total_rows": 0,
                "total_columns": 0,
                "missing_cells": 0,
                "duplicate_rows": 0,
                "issues_count": 0,
                "completeness_pct": 0.0,
            },
        )
        return SmartCleaningResult(
            cleaned_df=pd.DataFrame(),
            before_stats=empty_summary,
            after_stats=empty_summary,
            after_profile=profile,
            cleaning_log=[],
            flagged_summary=[],
        )

    cleaned = df.copy()
    recs = profile.get("recommendations", [])
    safe_ids = (
        {r["id"] for r in recs if r["category"] == "safe"}
        if approved_safe_ids is None
        else set(approved_safe_ids)
    )
    opt_ids = set(approved_optional_ids or [])
    approved_ids = safe_ids | opt_ids

    cleaning_log: list[dict[str, Any]] = []
    flagged_summary: list[dict[str, Any]] = []
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    def _log(op: str, col: str, count: int, action: str, status: str = "Applied") -> None:
        cleaning_log.append(
            {
                "timestamp": now_str,
                "operation": op,
                "column": col,
                "affected_count": int(count),
                "action": action,
                "status": status,
            }
        )

    # 1. Duplicate column names
    if "dup_columns" in approved_ids and pd.Series(cleaned.columns.astype(str)).duplicated().any():
        seen: dict[str, int] = {}
        new_cols = []
        renamed_count = 0
        for c in cleaned.columns.astype(str):
            if c in seen:
                seen[c] += 1
                new_cols.append(f"{c}_{seen[c]}")
                renamed_count += 1
            else:
                seen[c] = 0
                new_cols.append(c)
        cleaned.columns = new_cols
        _log("Duplicate column names", "Headers", renamed_count, "Added unique suffixes to duplicate headers")

    # 2. Drop 100% empty columns (safe) & optional high-missingness/constant columns
    cols_to_drop: list[str] = []
    for rec in recs:
        rid = rec["id"]
        col = rec["column"]
        if col not in cleaned.columns:
            continue
        if rid.startswith("empty_col::") and rid in approved_ids:
            cols_to_drop.append(col)
            _log("Empty column", col, rec["affected_count"], "Removed 100% empty column")
        elif rid.startswith("high_missing::") and rid in approved_ids:
            cols_to_drop.append(col)
            _log("Excessive missing values", col, rec["affected_count"], "Removed sparse column (>50% missing)")
        elif rid.startswith("constant_col::") and rid in approved_ids:
            cols_to_drop.append(col)
            _log("Constant-value column", col, rec["affected_count"], "Removed constant column")

    if cols_to_drop:
        cleaned = cleaned.drop(columns=list(dict.fromkeys(cols_to_drop)), errors="ignore")

    # 3. Drop 100% empty rows
    if "empty_rows" in approved_ids and not cleaned.empty and len(cleaned.columns) > 0:
        row_blanks = pd.DataFrame({c: is_blank_series(cleaned[c]) for c in cleaned.columns}).sum(axis=1)
        empty_row_mask = row_blanks == len(cleaned.columns)
        dropped_empty_rows = int(empty_row_mask.sum())
        if dropped_empty_rows > 0:
            cleaned = cleaned.loc[~empty_row_mask].reset_index(drop=True)
            _log("Completely empty rows", "All columns", dropped_empty_rows, "Removed 100% blank rows")

    # 4. Whitespace trimming & capitalization standardization (before duplicate removal so hidden dupes match!)
    col_types_df = detect_column_types(cleaned)
    type_map = dict(zip(col_types_df["column_name"], col_types_df["semantic_type"]))

    for col in cleaned.columns:
        if pd.api.types.is_object_dtype(cleaned[col]) or pd.api.types.is_string_dtype(cleaned[col]):
            blank_mask = is_blank_series(cleaned[col])
            if f"whitespace::{col}" in approved_ids:
                non_blank = cleaned.loc[~blank_mask, col].astype(str)
                stripped = non_blank.str.strip()
                changed = int((non_blank != stripped).sum())
                if changed > 0:
                    cleaned.loc[~blank_mask, col] = stripped
                    _log("Extra whitespace", col, changed, "Trimmed leading and trailing spaces")

            if f"case::{col}" in approved_ids:
                non_blank = cleaned.loc[~blank_mask, col].astype(str).str.strip()
                # Pick most frequent existing capitalization per lowercase group
                canonical_map: dict[str, str] = {}
                for low_key, grp in non_blank.groupby(non_blank.str.lower()):
                    counts = grp.value_counts()
                    canonical_map[str(low_key)] = str(counts.index[0]) if not counts.empty else str(low_key).title()
                mapped = non_blank.str.lower().map(canonical_map)
                changed_case = int((non_blank != mapped).sum())
                if changed_case > 0:
                    cleaned.loc[~blank_mask, col] = mapped
                    _log("Inconsistent capitalization", col, changed_case, "Standardized category casing")

    # 5. Remove exact duplicate rows
    if "duplicate_rows" in approved_ids and not cleaned.empty:
        dup_mask = cleaned.duplicated(keep="first")
        dup_count = int(dup_mask.sum())
        if dup_count > 0:
            cleaned = cleaned.loc[~dup_mask].reset_index(drop=True)
            _log("Duplicate rows", "All columns", dup_count, "Removed exact duplicate rows")

    # 6. Numeric-stored-as-text & reliable date conversions
    for col in list(cleaned.columns):
        if f"num_text::{col}" in approved_ids:
            blank_mask = is_blank_series(cleaned[col])
            converted = pd.Series(np.nan, index=cleaned.index, dtype="float64")
            if (~blank_mask).any():
                converted.loc[~blank_mask] = _strip_numeric_formatting(cleaned.loc[~blank_mask, col])
            unparsed = int((~blank_mask & converted.isna()).sum())
            cleaned[col] = converted
            _log(
                "Numeric conversion",
                col,
                int((~blank_mask).sum()),
                f"Converted text values to numeric ({unparsed} unparseable set to missing)" if unparsed else "Converted text values to numeric",
            )

        if f"date_parse::{col}" in approved_ids:
            blank_mask = is_blank_series(cleaned[col])
            converted_dt = pd.Series(pd.NaT, index=cleaned.index, dtype="datetime64[ns]")
            if (~blank_mask).any():
                converted_dt.loc[~blank_mask] = _parse_confident_dates(cleaned.loc[~blank_mask, col])
            unparsed_dt = int((~blank_mask & converted_dt.isna()).sum())
            cleaned[col] = converted_dt
            _log(
                "Date conversion",
                col,
                int(converted_dt.notna().sum()),
                f"Parsed valid dates ({unparsed_dt} invalid kept as missing)" if unparsed_dt else "Converted valid date strings",
            )

    # 7. Missing value imputation (safe defaults only: median for numeric, 'Unknown' for categorical/text)
    for col in list(cleaned.columns):
        sem_type = type_map.get(col, "text")
        blank_mask = is_blank_series(cleaned[col])
        miss_count = int(blank_mask.sum())
        if miss_count == 0:
            continue

        if f"missing_num::{col}" in approved_ids and pd.api.types.is_numeric_dtype(cleaned[col]):
            valid_vals = cleaned.loc[~blank_mask, col].dropna()
            if not valid_vals.empty:
                median_val = float(np.median(valid_vals.to_numpy(dtype=float)))
                # Preserve integer-like precision if original valid values are whole numbers
                if pd.api.types.is_integer_dtype(cleaned[col]) or (valid_vals % 1 == 0).all():
                    median_fill: Any = round(median_val, 2)
                else:
                    median_fill = round(median_val, 4)
                cleaned.loc[blank_mask, col] = median_fill
                _log("Missing numeric values", col, miss_count, f"Imputed missing cells with median ({median_fill})")

        elif f"missing_cat::{col}" in approved_ids and sem_type in {"categorical", "text"}:
            cleaned.loc[blank_mask, col] = "Unknown"
            _log("Missing categorical values", col, miss_count, "Filled missing cells with 'Unknown'")

    # 8. Collect advisory / flagged items (never deleted or fabricated)
    for rec in recs:
        if rec["category"] == "advisory":
            flagged_summary.append(
                {
                    "issue": rec["issue"],
                    "column": rec["column"],
                    "affected": rec["affected_label"],
                    "handling": rec["recommended_action"],
                }
            )
            _log(rec["issue"], rec["column"], rec["affected_count"], rec["recommended_action"], status="Flagged Only")

    after_profile = profile_dataset(cleaned)
    return SmartCleaningResult(
        cleaned_df=cleaned,
        before_stats=profile["summary"],
        after_stats=after_profile["summary"],
        after_profile=after_profile,
        cleaning_log=cleaning_log,
        flagged_summary=flagged_summary,
    )


def clean_retail_data(df: pd.DataFrame) -> CleaningResult:
    """Validate, clean, and enrich a mapped retail DataFrame (legacy retail workflow)."""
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

    missing_by_column: dict[str, int] = {}
    for col in raw_df.columns:
        missing_count = int(_is_blank_series(raw_df[col]).sum())
        if missing_count > 0:
            missing_by_column[col] = missing_count

    working = raw_df.copy()
    exclusion_reasons = pd.Series("", index=working.index, dtype="object")

    def _flag_rows(mask: pd.Series, reason: str) -> None:
        unflagged = exclusion_reasons == ""
        target = mask & unflagged
        if target.any():
            exclusion_reasons.loc[target] = reason

    dup_mask = working.duplicated(keep="first")
    duplicate_rows = int(dup_mask.sum())
    if duplicate_rows > 0:
        _flag_rows(dup_mask, "Duplicate record")
        operations.append(f"Flagged {duplicate_rows} exact duplicate row(s) for removal.")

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

    for num_col in ["quantity", "unit_price", "revenue", "cost", "profit"]:
        if num_col in working.columns:
            working[num_col] = pd.to_numeric(working[num_col], errors="coerce")

    if "quantity" in working.columns:
        invalid_qty = working["quantity"].isna() | (working["quantity"] <= 0)
        if invalid_qty.any():
            _flag_rows(invalid_qty, "Invalid or non-positive quantity")
            operations.append(f"Excluded {int(invalid_qty.sum())} row(s) with non-numeric or <= 0 quantity.")
    else:
        _flag_rows(pd.Series(True, index=working.index), "Missing required quantity column")
        operations.append("Marked all rows invalid: quantity column is missing.")

    if "unit_price" in working.columns:
        neg_price = working["unit_price"].notna() & (working["unit_price"] < 0)
        if neg_price.any():
            _flag_rows(neg_price, "Negative unit_price")
            operations.append(f"Excluded {int(neg_price.sum())} row(s) with negative unit_price.")

    if "revenue" not in working.columns:
        if "quantity" in working.columns and "unit_price" in working.columns:
            working["revenue"] = np.round(working["quantity"] * working["unit_price"], 2)
            operations.append("Calculated missing revenue column as quantity * unit_price.")
        else:
            working["revenue"] = np.nan
            _flag_rows(pd.Series(True, index=working.index), "Missing revenue and unit_price columns")
            operations.append("Cannot compute revenue: both revenue and unit_price columns are missing.")
    elif "quantity" in working.columns and "unit_price" in working.columns:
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
            operations.append(f"Calculated missing revenue from quantity * unit_price for {int(derivable_rev.sum())} row(s).")

    neg_or_missing_rev = working["revenue"].isna() | (working["revenue"] < 0)
    if neg_or_missing_rev.any():
        _flag_rows(neg_or_missing_rev, "Negative or missing revenue")
        operations.append(f"Excluded {int(neg_or_missing_rev.sum())} row(s) with negative or missing revenue.")

    if "unit_price" not in working.columns and "revenue" in working.columns and "quantity" in working.columns:
        valid_div = (working["quantity"] > 0) & working["revenue"].notna()
        working["unit_price"] = np.where(valid_div, np.round(working["revenue"] / working["quantity"], 2), np.nan)
        operations.append("Derived unit_price from revenue / quantity.")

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
                operations.append(f"Calculated missing profit as revenue - cost for {int(derivable_profit.sum())} row(s).")
        if working["profit"].notna().any():
            profit_available = True
            profit_message = "Profit values validated from dataset."
        else:
            profit_message = "Profit column is empty and cost is missing; profit values were not invented."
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

    for opt_col in ["region", "city", "payment_method"]:
        if opt_col in working.columns:
            blank_opt = _is_blank_series(working[opt_col])
            working[opt_col] = working[opt_col].astype(str).str.strip()
            if blank_opt.any():
                working.loc[blank_opt, opt_col] = "Unknown"
                operations.append(f"Standardized {int(blank_opt.sum())} missing '{opt_col}' value(s) as 'Unknown'.")

    valid_mask = exclusion_reasons == ""
    cleaned_df = working.loc[valid_mask].copy().reset_index(drop=True)
    excluded_df = raw_df.loc[~valid_mask].copy()
    excluded_df["exclusion_reason"] = exclusion_reasons.loc[~valid_mask]
    excluded_df = excluded_df.reset_index(drop=True)

    if not cleaned_df.empty and "order_date" in cleaned_df.columns:
        cleaned_df = cleaned_df.sort_values("order_date", kind="mergesort").reset_index(drop=True)

    issue_breakdown = excluded_df["exclusion_reason"].value_counts().to_dict() if not excluded_df.empty else {}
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
        "region_available": "region" in cleaned_df.columns and not cleaned_df["region"].isna().all(),
        "city_available": "city" in cleaned_df.columns and not cleaned_df["city"].isna().all(),
        "payment_method_available": "payment_method" in cleaned_df.columns and not cleaned_df["payment_method"].isna().all(),
        "issue_breakdown": issue_breakdown,
    }
    return CleaningResult(cleaned_df=cleaned_df, excluded_df=excluded_df, report=report)
