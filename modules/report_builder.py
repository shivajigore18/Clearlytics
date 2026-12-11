"""Report generation utilities for CSV, Excel, data quality, cleaning log, and analytics summaries."""

from __future__ import annotations

import io
from typing import Any

import pandas as pd


def dataframe_to_csv_bytes(df: pd.DataFrame) -> bytes:
    """Serialize any DataFrame to UTF-8 CSV bytes."""
    return df.to_csv(index=False).encode("utf-8")


def dataframe_to_excel_bytes(df: pd.DataFrame, sheet_name: str = "Cleaned_Data") -> bytes:
    """Serialize any DataFrame to Excel (.xlsx) bytes using OpenPyXL."""
    export_df = df.copy()
    for col in export_df.columns:
        if pd.api.types.is_datetime64_any_dtype(export_df[col]):
            # Excel does not support timezone-aware datetimes; strip tz if present
            if getattr(export_df[col].dt, "tz", None) is not None:
                export_df[col] = export_df[col].dt.tz_localize(None)
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        export_df.to_excel(writer, index=False, sheet_name=sheet_name[:31])
    buf.seek(0)
    return buf.getvalue()


def build_data_quality_report_text(
    file_meta: dict[str, Any],
    before_profile: dict[str, Any],
    after_stats: dict[str, Any] | None = None,
) -> str:
    """Build a readable data-quality report comparing original and cleaned statistics."""
    before = before_profile.get("summary", {})
    lines = [
        "Clearlytics - Data Quality Report",
        "=" * 48,
        f"Source File      : {file_meta.get('filename', 'Dataset')}",
        f"Format / Size    : {file_meta.get('file_format', 'N/A')} ({file_meta.get('file_size_label', 'N/A')})",
        "",
        "Original Dataset Statistics",
        "-" * 28,
        f"Total Rows       : {before.get('total_rows', 0):,}",
        f"Total Columns    : {before.get('total_columns', 0):,}",
        f"Missing Cells    : {before.get('missing_cells', 0):,}",
        f"Duplicate Rows   : {before.get('duplicate_rows', 0):,}",
        f"Completeness (%) : {before.get('completeness_pct', 0.0):.2f}%",
        f"Issues Detected  : {before.get('issues_count', 0)}",
        "",
    ]

    if after_stats:
        lines.extend(
            [
                "Cleaned Dataset Statistics",
                "-" * 27,
                f"Total Rows       : {after_stats.get('total_rows', 0):,}",
                f"Total Columns    : {after_stats.get('total_columns', 0):,}",
                f"Missing Cells    : {after_stats.get('missing_cells', 0):,}",
                f"Duplicate Rows   : {after_stats.get('duplicate_rows', 0):,}",
                f"Completeness (%) : {after_stats.get('completeness_pct', 0.0):.2f}%",
                "",
            ]
        )

    recs = before_profile.get("recommendations", [])
    lines.append("Detected Issues & Recommendations")
    lines.append("-" * 33)
    if not recs:
        lines.append("No data-quality issues were detected.")
    else:
        for idx, rec in enumerate(recs, start=1):
            lines.append(
                f"{idx}. {rec['issue']} | Column: {rec['column']} | Detected: {rec['affected_label']} | Action: {rec['recommended_action']}"
            )
    return "\n".join(lines)


def build_analytics_summary_text(
    file_meta: dict[str, Any],
    before_stats: dict[str, Any],
    after_stats: dict[str, Any],
    domain: str,
    kpis: list[dict[str, str]],
    insights: list[dict[str, str]],
) -> str:
    """Build a downloadable plain-text analytics summary report."""
    lines = [
        "Clearlytics - Analytics Summary Report",
        "=" * 48,
        f"Source File      : {file_meta.get('filename', 'Dataset')}",
        f"Detected Domain  : {domain.title()}",
        "",
        "Before vs. After Cleaning",
        "-" * 26,
        f"Rows             : {before_stats.get('total_rows', 0):,} -> {after_stats.get('total_rows', 0):,}",
        f"Columns          : {before_stats.get('total_columns', 0):,} -> {after_stats.get('total_columns', 0):,}",
        f"Missing Cells    : {before_stats.get('missing_cells', 0):,} -> {after_stats.get('missing_cells', 0):,}",
        f"Completeness (%) : {before_stats.get('completeness_pct', 0.0):.2f}% -> {after_stats.get('completeness_pct', 0.0):.2f}%",
        "",
        "Key Performance Indicators",
        "-" * 26,
    ]
    for item in kpis:
        lines.append(f"- {item['label']}: {item['value']} ({item['sub']})")

    lines.extend(["", "Data-Supported Insights", "-" * 23])
    for idx, ins in enumerate(insights, start=1):
        lines.append(f"{idx}. [{ins['category']}] {ins['title']}")
        lines.append(f"   {ins['detail']}")
    return "\n".join(lines)
