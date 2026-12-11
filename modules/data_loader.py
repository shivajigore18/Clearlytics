"""Data loading and column mapping utilities for RetailIQ."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any, BinaryIO

import pandas as pd

STANDARD_COLUMNS: list[str] = [
    "order_id",
    "order_date",
    "product_name",
    "category",
    "quantity",
    "unit_price",
    "revenue",
    "cost",
    "profit",
    "region",
    "city",
    "payment_method",
]

REQUIRED_LOGICAL_FIELDS: list[str] = [
    "order_id",
    "order_date",
    "product_name",
    "category",
    "quantity",
]

COLUMN_SYNONYMS: dict[str, list[str]] = {
    "order_id": [
        "order_id",
        "order id",
        "transaction_id",
        "transaction id",
        "invoice_id",
        "invoice id",
        "invoice no",
        "order_no",
        "order number",
        "txn_id",
    ],
    "order_date": [
        "order_date",
        "order date",
        "date",
        "purchase_date",
        "purchase date",
        "transaction_date",
        "transaction date",
        "invoice_date",
        "sale_date",
    ],
    "product_name": [
        "product_name",
        "product name",
        "product",
        "item",
        "item_name",
        "item name",
        "sku_name",
    ],
    "category": [
        "category",
        "product_category",
        "product category",
        "cat",
        "department",
        "segment",
    ],
    "quantity": [
        "quantity",
        "qty",
        "units",
        "units_sold",
        "units sold",
        "count",
        "item_quantity",
    ],
    "unit_price": [
        "unit_price",
        "unit price",
        "price",
        "selling_price",
        "selling price",
        "rate",
        "item_price",
    ],
    "revenue": [
        "revenue",
        "sales",
        "total_sales",
        "total sales",
        "amount",
        "total_amount",
        "total amount",
        "gross_sales",
        "net_sales",
        "total_price",
    ],
    "cost": [
        "cost",
        "total_cost",
        "total cost",
        "cogs",
        "purchase_cost",
        "expense",
    ],
    "profit": [
        "profit",
        "net_profit",
        "net profit",
        "gross_profit",
        "earnings",
    ],
    "region": [
        "region",
        "location",
        "area",
        "zone",
        "territory",
        "state",
        "country",
        "market",
    ],
    "city": [
        "city",
        "town",
        "branch_city",
        "store_city",
        "metro",
    ],
    "payment_method": [
        "payment_method",
        "payment method",
        "payment",
        "pay_mode",
        "payment_type",
        "payment type",
        "mode_of_payment",
    ],
}

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SAMPLE_CLEAN_PATH = DATA_DIR / "sample_retail_data.csv"
SAMPLE_RAW_PATH = DATA_DIR / "sample_retail_data_raw.csv"


def _normalize_col_name(col: Any) -> str:
    """Normalize a column header for synonym comparison."""
    text = str(col).strip().lower()
    return text.replace("_", " ").replace("-", " ")


def load_uploaded_file(file_obj: BinaryIO | Path | str, filename: str | None = None) -> pd.DataFrame:
    """Load a CSV or XLSX file into a Pandas DataFrame with clear validation errors."""
    if isinstance(file_obj, (str, Path)):
        path = Path(file_obj)
        if not path.exists():
            raise FileNotFoundError(f"Dataset file not found: {path}")
        ext = path.suffix.lower()
        if ext == ".csv":
            df = pd.read_csv(path)
        elif ext in {".xlsx", ".xls"}:
            df = pd.read_excel(path, engine="openpyxl")
        else:
            raise ValueError(f"Unsupported file format '{ext}'. Please upload a CSV or XLSX file.")
    else:
        name = filename or getattr(file_obj, "name", "uploaded.csv")
        ext = Path(name).suffix.lower()
        raw_bytes = file_obj.read()
        if not raw_bytes:
            raise ValueError("The uploaded file is empty.")
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)
        buffer = io.BytesIO(raw_bytes)
        if ext == ".csv":
            try:
                df = pd.read_csv(buffer, encoding="utf-8")
            except UnicodeDecodeError:
                buffer.seek(0)
                df = pd.read_csv(buffer, encoding="latin-1")
        elif ext in {".xlsx", ".xls"}:
            df = pd.read_excel(buffer, engine="openpyxl")
        else:
            raise ValueError(f"Unsupported file format '{ext}'. Please upload a CSV or XLSX file.")

    df.columns = [str(c).strip() for c in df.columns]
    return df


def load_sample_dataset(raw: bool = False) -> pd.DataFrame:
    """Load the bundled synthetic sample retail dataset (clean or raw demo)."""
    path = SAMPLE_RAW_PATH if raw else SAMPLE_CLEAN_PATH
    return load_uploaded_file(path)


def suggest_column_mapping(columns: list[str]) -> dict[str, str | None]:
    """Suggest mappings from uploaded column headers to RetailIQ standard fields."""
    normalized_lookup = {_normalize_col_name(col): col for col in columns}
    used_sources: set[str] = set()
    mapping: dict[str, str | None] = {}

    for std_col in STANDARD_COLUMNS:
        matched: str | None = None
        synonyms = COLUMN_SYNONYMS.get(std_col, [std_col])
        for syn in synonyms:
            norm_syn = _normalize_col_name(syn)
            if norm_syn in normalized_lookup:
                candidate = normalized_lookup[norm_syn]
                if candidate not in used_sources:
                    matched = candidate
                    used_sources.add(candidate)
                    break
        mapping[std_col] = matched

    return mapping


def apply_column_mapping(df: pd.DataFrame, mapping: dict[str, str | None]) -> pd.DataFrame:
    """Rename mapped columns to RetailIQ standard schema without mutating input."""
    if df.empty and len(df.columns) == 0:
        return df.copy()

    selected: dict[str, pd.Series] = {}
    for std_col in STANDARD_COLUMNS:
        source_col = mapping.get(std_col)
        if source_col and source_col in df.columns:
            selected[std_col] = df[source_col].copy()

    # If a user mapped nothing, fall back to any matching standard columns already present
    if not selected:
        return df.copy()

    mapped_df = pd.DataFrame(selected, index=df.index)
    return mapped_df
