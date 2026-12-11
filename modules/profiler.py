"""Automatic dataset profiling, semantic type detection, and quality diagnostics."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

CURRENCY_HINTS = (
    "price", "revenue", "sales", "cost", "profit", "salary", "wage",
    "income", "amount", "spend", "budget", "fee", "total", "value", "pay",
)
PERCENTAGE_HINTS = ("pct", "percent", "percentage", "rate", "margin", "discount", "ratio")
DATE_HINTS = ("date", "time", "timestamp", "created", "updated", "dob", "birth", "joined", "order_date")
ID_HINTS = ("_id", "id_", "identifier", "uuid", "sku", "code", "invoice", "txn", "order_no")
NON_NEGATIVE_HINTS = ("quantity", "qty", "units", "age", "price", "unit_price", "cost", "salary", "revenue", "sales", "tenure")

DATE_PATTERN = re.compile(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}|^\d{1,2}[-/]\d{1,2}[-/]\d{2,4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{2,4}")
CURRENCY_PATTERN = re.compile(r"[$€£₹]")


def is_blank_series(series: pd.Series) -> pd.Series:
    """Return True where values are NaN, None, or whitespace-only strings."""
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_datetime64_any_dtype(series):
        return series.isna()
    text = series.astype(str).str.strip()
    return series.isna() | (text == "") | (text.str.lower().isin({"nan", "none", "null", "nat"}))


def _strip_numeric_formatting(series: pd.Series) -> pd.Series:
    """Strip common currency, comma, percentage, and whitespace formatting for numeric parsing."""
    cleaned = series.astype(str).str.strip()
    cleaned = cleaned.str.replace(r"[$€£₹,\s%]", "", regex=True)
    return pd.to_numeric(cleaned, errors="coerce")


def _parse_confident_dates(series: pd.Series) -> pd.Series:
    """Parse values that look like explicit dates rather than plain numbers."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    if pd.api.types.is_numeric_dtype(series) or pd.api.types.is_bool_dtype(series):
        return pd.Series(pd.NaT, index=series.index)
    text = series.astype(str).str.strip()
    looks_like_date = text.str.contains(DATE_PATTERN, na=False)
    result = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if looks_like_date.any():
        parsed = pd.to_datetime(text.loc[looks_like_date], errors="coerce", format="mixed")
        result.loc[looks_like_date] = parsed
    return result


def _is_id_column_name(col_name: str) -> bool:
    low = re.sub(r"[\s\-]+", "_", col_name.lower().strip())
    return low == "id" or low.endswith("_id") or low.startswith("id_") or any(h in low for h in ID_HINTS)


def detect_column_types(df: pd.DataFrame) -> pd.DataFrame:
    """Classify each column into semantic types and summarize column statistics."""
    rows: list[dict[str, Any]] = []
    if df is None or len(df.columns) == 0:
        return pd.DataFrame(
            columns=[
                "column_name", "pandas_dtype", "semantic_type",
                "non_null_count", "missing_count", "missing_pct",
                "unique_count", "sample_values",
            ]
        )

    total_rows = len(df)
    for col in df.columns:
        series = df.loc[:, col]
        # Handle duplicate column names defensively if df.loc returns a DataFrame
        if isinstance(series, pd.DataFrame):
            series = series.iloc[:, 0]

        blank_mask = is_blank_series(series)
        missing_count = int(blank_mask.sum())
        non_null_count = int(total_rows - missing_count)
        missing_pct = round((missing_count / total_rows) * 100.0, 2) if total_rows > 0 else 0.0
        non_null = series.loc[~blank_mask]
        unique_count = int(non_null.nunique())
        samples = ", ".join(str(v) for v in non_null.head(3).tolist()) if non_null_count > 0 else "-"

        low_name = str(col).lower().strip()
        semantic_type = "text"

        if non_null_count == 0:
            semantic_type = "empty"
        elif pd.api.types.is_datetime64_any_dtype(series):
            semantic_type = "date"
        elif _is_id_column_name(low_name) and (
            pd.api.types.is_integer_dtype(series)
            or pd.api.types.is_object_dtype(series)
            or pd.api.types.is_string_dtype(series)
        ):
            semantic_type = "identifier"
        elif pd.api.types.is_bool_dtype(series):
            semantic_type = "categorical"
        elif pd.api.types.is_numeric_dtype(series):
            if any(h in low_name for h in PERCENTAGE_HINTS):
                semantic_type = "percentage"
            elif any(h in low_name for h in CURRENCY_HINTS):
                semantic_type = "currency"
            elif (
                pd.api.types.is_integer_dtype(series)
                and total_rows >= 10
                and unique_count == non_null_count
                and _is_id_column_name(low_name)
            ):
                semantic_type = "identifier"
            else:
                semantic_type = "numeric"
        else:
            # Object / string column classification
            str_vals = non_null.astype(str).str.strip()
            parsed_dates = _parse_confident_dates(non_null)
            date_ratio = float(parsed_dates.notna().sum() / non_null_count)

            has_currency_sym = bool(str_vals.str.contains(CURRENCY_PATTERN, na=False).mean() >= 0.5)
            has_pct_sym = bool(str_vals.str.endswith("%", na=False).mean() >= 0.5)
            parsed_nums = _strip_numeric_formatting(non_null)
            num_ratio = float(parsed_nums.notna().sum() / non_null_count)

            if date_ratio >= 0.7 or (any(h in low_name for h in DATE_HINTS) and date_ratio >= 0.35):
                semantic_type = "date"
            elif has_pct_sym or (num_ratio >= 0.75 and any(h in low_name for h in PERCENTAGE_HINTS)):
                semantic_type = "percentage"
            elif has_currency_sym or (num_ratio >= 0.75 and any(h in low_name for h in CURRENCY_HINTS)):
                semantic_type = "currency"
            elif num_ratio >= 0.75:
                semantic_type = "numeric"
            elif unique_count <= 50 or (non_null_count > 0 and (unique_count / non_null_count) <= 0.35):
                semantic_type = "categorical"
            elif _is_id_column_name(low_name):
                semantic_type = "identifier"
            else:
                semantic_type = "text"

        rows.append(
            {
                "column_name": str(col),
                "pandas_dtype": str(series.dtype),
                "semantic_type": semantic_type,
                "non_null_count": non_null_count,
                "missing_count": missing_count,
                "missing_pct": missing_pct,
                "unique_count": unique_count,
                "sample_values": samples[:60],
            }
        )

    return pd.DataFrame(rows)


def profile_dataset(df: pd.DataFrame) -> dict[str, Any]:
    """Inspect any DataFrame for quality issues and generate plain-English recommendations."""
    if df is None or (df.empty and len(df.columns) == 0):
        return {
            "summary": {
                "total_rows": 0,
                "total_columns": 0,
                "missing_cells": 0,
                "duplicate_rows": 0,
                "issues_count": 0,
                "completeness_pct": 0.0,
            },
            "column_types": detect_column_types(pd.DataFrame()),
            "recommendations": [],
            "safe_count": 0,
            "optional_count": 0,
            "advisory_count": 0,
        }

    total_rows = int(len(df))
    total_cols = int(len(df.columns))
    recommendations: list[dict[str, Any]] = []

    # Check duplicate column names first
    col_series = pd.Series(df.columns.astype(str))
    dup_col_mask = col_series.duplicated(keep="first")
    if dup_col_mask.any():
        dup_names = col_series[dup_col_mask].unique().tolist()
        recommendations.append(
            {
                "id": "dup_columns",
                "issue": "Duplicate column names",
                "column": ", ".join(dup_names),
                "affected_count": int(dup_col_mask.sum()),
                "affected_label": f"{int(dup_col_mask.sum())} column(s)",
                "recommended_action": "Rename duplicate columns with numeric suffixes",
                "expected_impact": "Prevents column collisions during analysis",
                "category": "safe",
                "default_approved": True,
            }
        )

    # Work on a uniquely named copy for per-column inspection
    inspect_df = df.copy()
    if dup_col_mask.any():
        seen: dict[str, int] = {}
        new_cols = []
        for c in inspect_df.columns.astype(str):
            if c in seen:
                seen[c] += 1
                new_cols.append(f"{c}_{seen[c]}")
            else:
                seen[c] = 0
                new_cols.append(c)
        inspect_df.columns = new_cols

    col_types_df = detect_column_types(inspect_df)
    type_map = dict(zip(col_types_df["column_name"], col_types_df["semantic_type"]))

    # Overall missing cells & completeness
    missing_cells = 0
    for col in inspect_df.columns:
        missing_cells += int(is_blank_series(inspect_df[col]).sum())
    total_cells = total_rows * total_cols
    completeness_pct = round(((total_cells - missing_cells) / total_cells) * 100.0, 2) if total_cells > 0 else 100.0

    # 1. Empty rows (100% blank)
    if total_rows > 0 and total_cols > 0:
        row_blank_counts = pd.DataFrame({c: is_blank_series(inspect_df[c]) for c in inspect_df.columns}).sum(axis=1)
        empty_row_count = int((row_blank_counts == total_cols).sum())
        if empty_row_count > 0:
            recommendations.append(
                {
                    "id": "empty_rows",
                    "issue": "Completely empty rows",
                    "column": "All columns",
                    "affected_count": empty_row_count,
                    "affected_label": f"{empty_row_count:,} row(s)",
                    "recommended_action": "Remove empty rows",
                    "expected_impact": "Eliminates blank records from metrics",
                    "category": "safe",
                    "default_approved": True,
                }
            )

    # 2. Duplicate rows
    duplicate_rows = int(inspect_df.duplicated(keep="first").sum()) if total_rows > 0 else 0
    if duplicate_rows > 0:
        recommendations.append(
            {
                "id": "duplicate_rows",
                "issue": "Duplicate rows",
                "column": "All columns",
                "affected_count": duplicate_rows,
                "affected_label": f"{duplicate_rows:,} row(s)",
                "recommended_action": "Remove exact duplicate rows",
                "expected_impact": "Prevents double-counting in totals and averages",
                "category": "safe",
                "default_approved": True,
            }
        )

    # 3. Column-by-column diagnostics
    for _, col_info in col_types_df.iterrows():
        col = col_info["column_name"]
        sem_type = col_info["semantic_type"]
        missing_count = int(col_info["missing_count"])
        missing_pct = float(col_info["missing_pct"])
        unique_count = int(col_info["unique_count"])
        series = inspect_df[col]
        blank_mask = is_blank_series(series)
        non_null = series.loc[~blank_mask]

        # Empty column (100% missing)
        if sem_type == "empty":
            recommendations.append(
                {
                    "id": f"empty_col::{col}",
                    "issue": "Empty column",
                    "column": col,
                    "affected_count": total_rows,
                    "affected_label": "100%",
                    "recommended_action": "Remove empty column",
                    "expected_impact": "Removes unused placeholder column",
                    "category": "safe",
                    "default_approved": True,
                }
            )
            continue

        # Excessive missingness (>= 50%, < 100%) -> requires explicit approval
        if missing_pct >= 50.0:
            recommendations.append(
                {
                    "id": f"high_missing::{col}",
                    "issue": "Excessive missing values",
                    "column": col,
                    "affected_count": missing_count,
                    "affected_label": f"{missing_count:,} ({missing_pct:.0f}%)",
                    "recommended_action": "Review & optionally remove column",
                    "expected_impact": "Drops sparse column (>50% empty) if approved",
                    "category": "optional_destructive",
                    "default_approved": False,
                }
            )

        # Constant-value column (only 1 distinct non-null value, if dataset has >= 2 rows)
        if total_rows >= 2 and unique_count == 1 and missing_count == 0:
            recommendations.append(
                {
                    "id": f"constant_col::{col}",
                    "issue": "Constant-value column",
                    "column": col,
                    "affected_count": total_rows,
                    "affected_label": f"1 unique value",
                    "recommended_action": "Review & optionally remove column",
                    "expected_impact": "Removes uninformative constant column if approved",
                    "category": "optional_destructive",
                    "default_approved": False,
                }
            )

        # Text checks: whitespace, inconsistent capitalization, numeric stored as text, date issues, mixed format
        if pd.api.types.is_object_dtype(series) or pd.api.types.is_string_dtype(series):
            str_vals = non_null.astype(str)
            ws_count = int((str_vals != str_vals.str.strip()).sum())
            if ws_count > 0:
                recommendations.append(
                    {
                        "id": f"whitespace::{col}",
                        "issue": "Extra leading or trailing spaces",
                        "column": col,
                        "affected_count": ws_count,
                        "affected_label": f"{ws_count:,}",
                        "recommended_action": "Trim whitespace",
                        "expected_impact": "Prevents split categories due to spacing",
                        "category": "safe",
                        "default_approved": True,
                    }
                )

            if sem_type == "categorical":
                trimmed = str_vals.str.strip()
                lower_groups = trimmed.groupby(trimmed.str.lower()).nunique()
                inconsistent_keys = lower_groups[lower_groups > 1].index
                if len(inconsistent_keys) > 0:
                    affected_case = int(trimmed.str.lower().isin(inconsistent_keys).sum())
                    recommendations.append(
                        {
                            "id": f"case::{col}",
                            "issue": "Inconsistent capitalization",
                            "column": col,
                            "affected_count": affected_case,
                            "affected_label": f"{affected_case:,}",
                            "recommended_action": "Standardize text capitalization",
                            "expected_impact": "Merges variants like 'sales' and 'Sales'",
                            "category": "safe",
                            "default_approved": True,
                        }
                    )

            if sem_type in {"numeric", "currency", "percentage"}:
                parsed_nums = _strip_numeric_formatting(non_null)
                invalid_num_count = int(parsed_nums.isna().sum())
                recommendations.append(
                    {
                        "id": f"num_text::{col}",
                        "issue": "Numeric values stored as text",
                        "column": col,
                        "affected_count": len(non_null),
                        "affected_label": f"{len(non_null):,}" + (f" ({invalid_num_count} invalid)" if invalid_num_count else ""),
                        "recommended_action": "Convert reliable numbers to numeric type",
                        "expected_impact": "Enables averages, totals, and charts",
                        "category": "safe",
                        "default_approved": True,
                    }
                )

            if sem_type == "date":
                parsed_dates = _parse_confident_dates(non_null)
                invalid_dates = int(parsed_dates.isna().sum())
                recommendations.append(
                    {
                        "id": f"date_parse::{col}",
                        "issue": "Dates stored as text / invalid dates" if invalid_dates > 0 else "Dates stored as text",
                        "column": col,
                        "affected_count": invalid_dates if invalid_dates > 0 else len(non_null),
                        "affected_label": f"{invalid_dates:,} invalid" if invalid_dates > 0 else f"{len(non_null):,} text dates",
                        "recommended_action": "Convert valid dates safely",
                        "expected_impact": "Enables time-series trend analysis",
                        "category": "safe",
                        "default_approved": True,
                    }
                )

            if sem_type in {"categorical", "text"} and len(non_null) > 0:
                parsed_nums = _strip_numeric_formatting(non_null)
                num_ratio = float(parsed_nums.notna().sum() / len(non_null))
                if 0.15 <= num_ratio < 0.75:
                    mixed_cnt = int(parsed_nums.notna().sum())
                    recommendations.append(
                        {
                            "id": f"mixed::{col}",
                            "issue": "Mixed numeric and text formats",
                            "column": col,
                            "affected_count": mixed_cnt,
                            "affected_label": f"{mixed_cnt:,} numeric in text",
                            "recommended_action": "Review mixed values (kept as text)",
                            "expected_impact": "Avoids corrupting text codes or notes",
                            "category": "advisory",
                            "default_approved": False,
                        }
                    )

        # Missing value handling (< 50% missing)
        if 0 < missing_count and missing_pct < 50.0:
            if sem_type == "identifier":
                recommendations.append(
                    {
                        "id": f"missing_id::{col}",
                        "issue": "Missing identifier values",
                        "column": col,
                        "affected_count": missing_count,
                        "affected_label": f"{missing_count:,}",
                        "recommended_action": "Flag affected rows (do not invent IDs)",
                        "expected_impact": "Preserves audit integrity of IDs",
                        "category": "advisory",
                        "default_approved": False,
                    }
                )
            elif sem_type in {"numeric", "currency", "percentage"}:
                recommendations.append(
                    {
                        "id": f"missing_num::{col}",
                        "issue": "Missing numeric values",
                        "column": col,
                        "affected_count": missing_count,
                        "affected_label": f"{missing_count:,}",
                        "recommended_action": "Fill with column median",
                        "expected_impact": "Retains rows without skewing averages",
                        "category": "safe",
                        "default_approved": True,
                    }
                )
            elif sem_type in {"categorical", "text"}:
                recommendations.append(
                    {
                        "id": f"missing_cat::{col}",
                        "issue": "Missing categorical/text values",
                        "column": col,
                        "affected_count": missing_count,
                        "affected_label": f"{missing_count:,}",
                        "recommended_action": "Fill with 'Unknown'",
                        "expected_impact": "Groups missing entries transparently",
                        "category": "safe",
                        "default_approved": True,
                    }
                )
            elif sem_type == "date":
                recommendations.append(
                    {
                        "id": f"missing_date::{col}",
                        "issue": "Missing date values",
                        "column": col,
                        "affected_count": missing_count,
                        "affected_label": f"{missing_count:,}",
                        "recommended_action": "Flag missing dates (no date guessing)",
                        "expected_impact": "Excluded safely from time-series charts",
                        "category": "advisory",
                        "default_approved": False,
                    }
                )

        # Numeric outliers & suspicious negatives (report only, never auto-modify)
        if sem_type in {"numeric", "currency", "percentage"}:
            num_vals = (
                series if pd.api.types.is_numeric_dtype(series) else _strip_numeric_formatting(non_null)
            ).dropna()
            if len(num_vals) >= 8:
                q1, q3 = np.percentile(num_vals, [25, 75])
                iqr = q3 - q1
                if iqr > 0:
                    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
                    outlier_count = int(((num_vals < lower) | (num_vals > upper)).sum())
                    if outlier_count > 0:
                        recommendations.append(
                            {
                                "id": f"outliers::{col}",
                                "issue": "Potential numeric outliers",
                                "column": col,
                                "affected_count": outlier_count,
                                "affected_label": f"{outlier_count:,}",
                                "recommended_action": "Report only (not deleted automatically)",
                                "expected_impact": "Preserves real high-value records for review",
                                "category": "advisory",
                                "default_approved": False,
                            }
                        )

            low_col = col.lower().strip()
            if any(h in low_col for h in NON_NEGATIVE_HINTS):
                neg_count = int((num_vals < 0).sum())
                if neg_count > 0:
                    recommendations.append(
                        {
                            "id": f"suspicious_neg::{col}",
                            "issue": "Suspicious negative values",
                            "column": col,
                            "affected_count": neg_count,
                            "affected_label": f"{neg_count:,}",
                            "recommended_action": "Flag suspicious records for review",
                            "expected_impact": "Alerts analyst without silent deletion",
                            "category": "advisory",
                            "default_approved": False,
                        }
                    )

    safe_count = sum(1 for r in recommendations if r["category"] == "safe")
    optional_count = sum(1 for r in recommendations if r["category"] == "optional_destructive")
    advisory_count = sum(1 for r in recommendations if r["category"] == "advisory")

    return {
        "summary": {
            "total_rows": total_rows,
            "total_columns": total_cols,
            "missing_cells": missing_cells,
            "duplicate_rows": duplicate_rows,
            "issues_count": len(recommendations),
            "completeness_pct": completeness_pct,
        },
        "column_types": col_types_df,
        "recommendations": recommendations,
        "safe_count": safe_count,
        "optional_count": optional_count,
        "advisory_count": advisory_count,
    }
