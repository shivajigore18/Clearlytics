"""Universal CSV and Excel file loading utilities for Clearlytics."""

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

COLUMN_SYNONYMS: dict[str, list[str]] = {
    "order_id": ["order_id", "order id", "transaction_id", "transaction id", "invoice_id", "invoice id", "order_no"],
    "order_date": ["order_date", "order date", "date", "purchase_date", "purchase date", "transaction_date"],
    "product_name": ["product_name", "product name", "product", "item", "item_name", "item name"],
    "category": ["category", "product_category", "product category", "cat", "department", "segment"],
    "quantity": ["quantity", "qty", "units", "units_sold", "units sold"],
    "unit_price": ["unit_price", "unit price", "price", "selling_price", "rate"],
    "revenue": ["revenue", "sales", "total_sales", "total sales", "amount", "total_amount"],
    "cost": ["cost", "total_cost", "total cost", "cogs", "expense"],
    "profit": ["profit", "net_profit", "net profit", "gross_profit"],
    "region": ["region", "location", "area", "zone", "territory", "state", "country"],
    "city": ["city", "town", "branch_city", "store_city"],
    "payment_method": ["payment_method", "payment method", "payment", "pay_mode", "payment_type"],
}

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
SAMPLE_CLEAN_PATH = DATA_DIR / "sample_retail_data.csv"
SAMPLE_RAW_PATH = DATA_DIR / "sample_retail_data_raw.csv"


def _format_file_size(num_bytes: int) -> str:
    """Format byte size into a readable string."""
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def _read_csv_bytes(raw_bytes: bytes) -> tuple[pd.DataFrame, str]:
    """Read CSV bytes gracefully across common encodings and delimiters."""
    encodings = ["utf-8-sig", "utf-8", "cp1252", "latin-1"]
    last_error: Exception | None = None

    for enc in encodings:
        try:
            text = raw_bytes.decode(enc)
            if not text.strip():
                raise ValueError("The uploaded CSV file contains no data.")
            df = pd.read_csv(io.StringIO(text))
            # Handle semicolon/tab-delimited CSVs saved by regional Excel exports
            if len(df.columns) == 1 and any(sep in str(df.columns[0]) for sep in [";", "\t", "|"]):
                df_auto = pd.read_csv(io.StringIO(text), sep=None, engine="python")
                if len(df_auto.columns) > 1:
                    df = df_auto
            return df, enc
        except UnicodeDecodeError as exc:
            last_error = exc
        except pd.errors.EmptyDataError as exc:
            raise ValueError("The uploaded CSV file is empty or has no readable columns.") from exc
        except Exception as exc:
            last_error = exc

    raise ValueError(f"Could not parse CSV file. Details: {last_error}")


def _read_excel_bytes(raw_bytes: bytes, ext: str) -> pd.DataFrame:
    """Read XLSX or XLS bytes, handling common Excel formatting quirks."""
    buf = io.BytesIO(raw_bytes)
    try:
        if ext == ".xlsx":
            df = pd.read_excel(buf, engine="openpyxl")
        elif ext == ".xls":
            try:
                df = pd.read_excel(buf, engine="xlrd")
            except Exception:
                # Some exported .xls files are actually XML/XLSX under the hood
                buf.seek(0)
                df = pd.read_excel(buf, engine="openpyxl")
        else:
            raise ValueError(f"Unsupported Excel extension '{ext}'.")
    except ImportError as exc:
        raise ValueError(f"Excel reader dependency missing for '{ext}': {exc}") from exc
    except Exception as exc:
        raise ValueError(f"Could not read Excel file ({ext}): {exc}") from exc

    if df.empty and len(df.columns) == 0:
        raise ValueError("The uploaded Excel sheet is empty.")
    return df


def load_dataset_with_metadata(
    file_obj: BinaryIO | Path | str,
    filename: str | None = None,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Load a CSV, XLSX, or XLS file and return (DataFrame, metadata)."""
    if isinstance(file_obj, (str, Path)):
        path = Path(file_obj)
        if not path.exists():
            raise FileNotFoundError(f"Dataset file not found: {path}")
        resolved_name = path.name
        ext = path.suffix.lower()
        raw_bytes = path.read_bytes()
    else:
        resolved_name = filename or getattr(file_obj, "name", "uploaded_dataset.csv")
        ext = Path(resolved_name).suffix.lower()
        raw_bytes = file_obj.read()
        if hasattr(file_obj, "seek"):
            file_obj.seek(0)

    if not raw_bytes:
        raise ValueError("The uploaded file is empty (0 bytes).")

    encoding = "N/A"
    if ext == ".csv":
        df, encoding = _read_csv_bytes(raw_bytes)
        file_format = "CSV"
    elif ext in {".xlsx", ".xls"}:
        df = _read_excel_bytes(raw_bytes, ext)
        file_format = ext.lstrip(".").upper()
    else:
        raise ValueError(f"Unsupported file format '{ext}'. Please upload a .csv, .xlsx, or .xls file.")

    # Preserve duplicate column awareness while keeping readable string headers
    df.columns = [str(c).strip() if str(c).strip() else f"Unnamed: {i}" for i, c in enumerate(df.columns)]

    metadata = {
        "filename": resolved_name,
        "file_format": file_format,
        "file_size_bytes": len(raw_bytes),
        "file_size_label": _format_file_size(len(raw_bytes)),
        "row_count": int(len(df)),
        "column_count": int(len(df.columns)),
        "encoding": encoding,
    }
    return df, metadata


def load_uploaded_file(file_obj: BinaryIO | Path | str, filename: str | None = None) -> pd.DataFrame:
    """Load a CSV, XLSX, or XLS file into a Pandas DataFrame."""
    df, _ = load_dataset_with_metadata(file_obj, filename=filename)
    return df


def load_sample_dataset(raw: bool = False) -> pd.DataFrame:
    """Load the bundled synthetic sample retail dataset (clean or raw demo)."""
    path = SAMPLE_RAW_PATH if raw else SAMPLE_CLEAN_PATH
    return load_uploaded_file(path)


def _normalize_col_name(col: Any) -> str:
    text = str(col).strip().lower()
    return text.replace("_", " ").replace("-", " ")


def suggest_column_mapping(columns: list[str]) -> dict[str, str | None]:
    """Suggest mappings from uploaded headers to standard retail columns."""
    normalized_lookup = {_normalize_col_name(col): col for col in columns}
    used_sources: set[str] = set()
    mapping: dict[str, str | None] = {}

    for std_col in STANDARD_COLUMNS:
        matched: str | None = None
        for syn in COLUMN_SYNONYMS.get(std_col, [std_col]):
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
    """Rename mapped columns to standard schema without mutating input."""
    if df.empty and len(df.columns) == 0:
        return df.copy()
    selected: dict[str, pd.Series] = {}
    for std_col in STANDARD_COLUMNS:
        source_col = mapping.get(std_col)
        if source_col and source_col in df.columns:
            selected[std_col] = df[source_col].copy()
    if not selected:
        return df.copy()
    return pd.DataFrame(selected, index=df.index)
