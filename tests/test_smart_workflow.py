"""Comprehensive tests for universal file loading, profiling, one-click cleaning, and analytics."""

import io

import pandas as pd
import pytest

from modules.analytics import detect_dataset_domain, generate_dynamic_kpis
from modules.data_cleaning import execute_approved_cleaning
from modules.data_loader import load_dataset_with_metadata
from modules.database import load_cleaned_dataset
from modules.insights import generate_auto_insights
from modules.profiler import detect_column_types, profile_dataset
from modules.report_builder import (
    build_analytics_summary_text,
    build_data_quality_report_text,
    dataframe_to_csv_bytes,
    dataframe_to_excel_bytes,
)
from modules.visualizations import generate_auto_charts
from modules.workflow_state import approve_and_clean_current_dataset, register_uploaded_dataset


def test_csv_and_excel_upload_with_metadata(tmp_path):
    df = pd.DataFrame(
        {
            "Employee ID": ["E01", "E02", "E03"],
            "Department": ["Engineering", "Sales", "Engineering"],
            "Salary": [95000, 72000, 105000],
            "Hire Date": ["2023-01-15", "2024-03-01", "2022-11-10"],
        }
    )

    csv_path = tmp_path / "employees.csv"
    df.to_csv(csv_path, index=False)
    loaded_csv, meta_csv = load_dataset_with_metadata(csv_path)
    assert meta_csv["file_format"] == "CSV"
    assert meta_csv["row_count"] == 3
    assert meta_csv["column_count"] == 4

    xlsx_path = tmp_path / "employees.xlsx"
    df.to_excel(xlsx_path, index=False, engine="openpyxl")
    loaded_xlsx, meta_xlsx = load_dataset_with_metadata(xlsx_path)
    assert meta_xlsx["file_format"] == "XLSX"
    assert len(loaded_xlsx) == 3

    # Also test BytesIO upload with semicolon CSV encoding
    semi_bytes = io.BytesIO("Name;Score\nAlice;90\nBob;85\n".encode("cp1252"))
    loaded_semi, meta_semi = load_dataset_with_metadata(semi_bytes, filename="scores.csv")
    assert list(loaded_semi.columns) == ["Name", "Score"]
    assert meta_semi["row_count"] == 2


def test_invalid_files_and_unsupported_formats(tmp_path):
    bad_ext = tmp_path / "notes.txt"
    bad_ext.write_text("hello world", encoding="utf-8")
    with pytest.raises(ValueError, match="Unsupported file format"):
        load_dataset_with_metadata(bad_ext)

    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        load_dataset_with_metadata(empty_csv)


def test_profiling_detects_issues_and_safe_one_click_cleaning():
    raw_df = pd.DataFrame(
        {
            "Customer ID": ["C1", "C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", None],
            "Customer Name": [" Alice ", " Alice ", "Bob", "charlie", "Dana", "Evan", "Fay", "Gus", "Hana", "Ian"],
            "Segment": ["Retail", "Retail", "retail", "VIP", "VIP", None, "Retail", "Retail", "VIP", "VIP"],
            "Spend": ["$100.00", "$100.00", "$200.00", "$150.00", None, "$180.00", "$120.00", "$130.00", "$140.00", "$5,000.00"],
            "Signup Date": ["2025-01-01", "2025-01-01", "2025-01-05", "bad_date", "2025-01-08", "2025-01-09", "2025-01-10", "2025-01-11", "2025-01-12", "2025-01-13"],
            "Empty Col": [None] * 10,
            "Constant Col": ["Active"] * 10,
        }
    )
    original_snapshot = raw_df.copy()

    profile = profile_dataset(raw_df)
    rec_issues = {r["issue"] for r in profile["recommendations"]}
    assert "Duplicate rows" in rec_issues
    assert "Empty column" in rec_issues
    assert "Constant-value column" in rec_issues
    assert "Extra leading or trailing spaces" in rec_issues
    assert "Inconsistent capitalization" in rec_issues
    assert "Numeric values stored as text" in rec_issues
    assert "Missing identifier values" in rec_issues
    assert "Potential numeric outliers" in rec_issues

    # Execute safe one-click cleaning (do NOT approve optional constant column removal)
    result = execute_approved_cleaning(raw_df, profile)

    # Original DataFrame must remain untouched
    assert raw_df.equals(original_snapshot)

    cleaned = result.cleaned_df
    assert "Empty Col" not in cleaned.columns
    assert "Constant Col" in cleaned.columns  # required explicit approval!
    assert len(cleaned) == 9  # 1 exact duplicate removed
    assert cleaned.loc[0, "Customer Name"] == "Alice"
    assert set(cleaned["Segment"].unique()).issubset({"Retail", "VIP", "Unknown"})
    assert pd.api.types.is_numeric_dtype(cleaned["Spend"])
    assert cleaned["Spend"].isna().sum() == 0  # median imputed
    assert cleaned["Spend"].max() == 5000.0  # outlier NOT deleted
    assert cleaned["Customer ID"].isna().sum() == 1  # missing ID NOT invented
    assert len(result.cleaning_log) > 0


def test_clean_dataset_with_no_issues():
    df = pd.DataFrame(
        {
            "Employee ID": ["E1", "E2", "E3", "E4"],
            "Department": ["Data", "Product", "Data", "Finance"],
            "Salary": [80000, 92000, 84000, 88000],
            "Experience": [2, 5, 3, 4],
        }
    )
    profile = profile_dataset(df)
    assert profile["summary"]["issues_count"] == 0

    result = execute_approved_cleaning(df, profile)
    assert result.cleaned_df.equals(df)
    assert result.after_stats["completeness_pct"] == 100.0


def test_different_domain_datasets_analytics_charts_and_reports():
    # Employee dataset (completely non-retail columns)
    emp_df = pd.DataFrame(
        {
            "emp_id": [101, 102, 103, 104, 105, 106, 107, 108],
            "department": ["AI", "AI", "Data", "Data", "Ops", "Ops", "AI", "Data"],
            "salary": [110000, 118000, 95000, 99000, 72000, 76000, 125000, 102000],
            "experience_years": [4, 5, 3, 4, 2, 3, 6, 5],
            "hire_date": pd.date_range("2024-01-01", periods=8, freq="ME"),
        }
    )
    col_types = detect_column_types(emp_df)
    domain = detect_dataset_domain(emp_df, col_types)
    assert domain == "employee"

    kpis = generate_dynamic_kpis(emp_df, col_types, domain=domain)
    assert any("Total Records" == k["label"] for k in kpis)
    assert any("salary" in k["label"].lower() for k in kpis)

    charts = generate_auto_charts(emp_df, col_types, domain=domain)
    assert len(charts) >= 3

    insights = generate_auto_insights(emp_df, col_types, domain=domain)
    assert len(insights) >= 3

    # Customer dataset
    cust_df = pd.DataFrame(
        {
            "customer_id": ["C1", "C2", "C3", "C4", "C5", "C6"],
            "segment": ["Gold", "Silver", "Gold", "Bronze", "Silver", "Gold"],
            "age": [29, 34, 41, 25, 37, 45],
            "annual_spend": [1400, 820, 1650, 410, 900, 1800],
        }
    )
    cust_types = detect_column_types(cust_df)
    assert detect_dataset_domain(cust_df, cust_types) == "customer"

    # Export bytes smoke check
    csv_bytes = dataframe_to_csv_bytes(emp_df)
    xlsx_bytes = dataframe_to_excel_bytes(emp_df)
    assert len(csv_bytes) > 50
    assert len(xlsx_bytes) > 500

    profile = profile_dataset(emp_df)
    q_txt = build_data_quality_report_text({"filename": "emp.csv", "file_format": "CSV", "file_size_label": "1 KB"}, profile, profile["summary"])
    a_txt = build_analytics_summary_text({"filename": "emp.csv"}, profile["summary"], profile["summary"], domain, kpis, insights)
    assert "Clearlytics" in q_txt
    assert "Clearlytics" in a_txt
    assert "emp.csv" in q_txt
    assert "Employee" in a_txt


def test_uploading_second_dataset_resets_previous_state(tmp_path):
    db_file = tmp_path / "workflow.db"
    state: dict = {}

    df1 = pd.DataFrame({"A": [1, 1, 2], "B": ["x", "x", "y"]})
    register_uploaded_dataset(state, df1, {"filename": "first.csv"}, db_path=db_file)
    assert state["cleaning_approved"] is False

    approve_and_clean_current_dataset(state, db_path=db_file)
    assert state["cleaning_approved"] is True
    assert len(state["cleaned_df"]) == 2
    assert len(load_cleaned_dataset(db_path=db_file)) == 2

    # Upload second completely different dataset
    df2 = pd.DataFrame({"Department": ["HR", "IT", "Finance"], "Headcount": [12, 30, 15]})
    register_uploaded_dataset(state, df2, {"filename": "second.csv"}, db_path=db_file)

    assert state["cleaning_approved"] is False
    assert state["cleaned_df"] is None
    assert state["cleaning_log"] == []
    assert state["auto_kpis"] is None
    assert state["file_metadata"]["filename"] == "second.csv"
    assert load_cleaned_dataset(db_path=db_file).empty
