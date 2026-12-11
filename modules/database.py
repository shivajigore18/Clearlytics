"""SQLite persistence and parameterized analytical queries for Clearlytics."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

import pandas as pd

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "retailiq.db"

SALES_COLUMNS = [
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


def _get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    return conn


def init_database(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Create the Clearlytics schema and indexes if they do not exist."""
    with _get_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS sales (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id TEXT NOT NULL,
                order_date TEXT NOT NULL,
                product_name TEXT NOT NULL,
                category TEXT NOT NULL,
                quantity REAL NOT NULL,
                unit_price REAL,
                revenue REAL NOT NULL,
                cost REAL,
                profit REAL,
                region TEXT,
                city TEXT,
                payment_method TEXT
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS dataset_metadata (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                source_name TEXT NOT NULL,
                loaded_at TEXT NOT NULL,
                row_count INTEGER NOT NULL,
                profit_available INTEGER NOT NULL
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sales_order_date ON sales(order_date)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sales_category ON sales(category)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sales_region ON sales(region)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_sales_product ON sales(product_name)")


def replace_cleaned_dataset(
    df: pd.DataFrame,
    db_path: Path | str = DEFAULT_DB_PATH,
    source_name: str = "Uploaded Dataset",
) -> int:
    """Persist any cleaned DataFrame atomically into SQLite `cleaned_dataset` table."""
    init_database(db_path)
    with _get_connection(db_path) as conn:
        conn.execute("DROP TABLE IF EXISTS cleaned_dataset")
        if df is not None and not df.empty:
            store_df = df.copy()
            for col in store_df.columns:
                if pd.api.types.is_datetime64_any_dtype(store_df[col]):
                    store_df[col] = store_df[col].dt.strftime("%Y-%m-%d")
            store_df.to_sql("cleaned_dataset", conn, if_exists="replace", index=False)
            row_count = len(store_df)
        else:
            row_count = 0

        profit_flag = int(df is not None and "profit" in df.columns and df["profit"].notna().any())
        conn.execute(
            """
            INSERT INTO dataset_metadata (id, source_name, loaded_at, row_count, profit_available)
            VALUES (1, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                source_name = excluded.source_name,
                loaded_at = excluded.loaded_at,
                row_count = excluded.row_count,
                profit_available = excluded.profit_available
            """,
            (source_name, datetime.now(timezone.utc).isoformat(), row_count, profit_flag),
        )
    return row_count


def load_cleaned_dataset(db_path: Path | str = DEFAULT_DB_PATH) -> pd.DataFrame:
    """Load the active universal cleaned dataset from SQLite if present."""
    init_database(db_path)
    with _get_connection(db_path) as conn:
        exists = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='cleaned_dataset'"
        ).fetchone()
        if not exists:
            return pd.DataFrame()
        return pd.read_sql_query("SELECT * FROM cleaned_dataset", conn)


def clear_cleaned_dataset(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    """Clear stored universal and retail tables when starting a new upload session."""
    init_database(db_path)
    with _get_connection(db_path) as conn:
        conn.execute("DROP TABLE IF EXISTS cleaned_dataset")
        conn.execute("DELETE FROM sales")
        conn.execute("DELETE FROM dataset_metadata")


def replace_sales_data(
    df: pd.DataFrame,
    db_path: Path | str = DEFAULT_DB_PATH,
    source_name: str = "Uploaded Dataset",
    profit_available: bool = True,
) -> int:
    """Replace all records in the sales table with a validated retail dataset."""
    init_database(db_path)

    if df is None or df.empty:
        with _get_connection(db_path) as conn:
            conn.execute("DELETE FROM sales")
            conn.execute(
                """
                INSERT INTO dataset_metadata (id, source_name, loaded_at, row_count, profit_available)
                VALUES (1, ?, ?, 0, ?)
                ON CONFLICT(id) DO UPDATE SET
                    source_name = excluded.source_name,
                    loaded_at = excluded.loaded_at,
                    row_count = 0,
                    profit_available = excluded.profit_available
                """,
                (source_name, datetime.now(timezone.utc).isoformat(), int(profit_available)),
            )
        return 0

    prepared = df.copy()
    if "order_date" in prepared.columns:
        prepared["order_date"] = pd.to_datetime(prepared["order_date"]).dt.strftime("%Y-%m-%d")

    records: list[tuple[Any, ...]] = []
    for row in prepared.itertuples(index=False):
        row_dict = row._asdict()
        tuple_vals = []
        for col in SALES_COLUMNS:
            val = row_dict.get(col, None)
            if pd.isna(val):
                tuple_vals.append(None)
            elif col in {"quantity", "unit_price", "revenue", "cost", "profit"}:
                tuple_vals.append(float(val))
            else:
                tuple_vals.append(str(val))
        records.append(tuple(tuple_vals))

    placeholders = ", ".join("?" for _ in SALES_COLUMNS)
    col_list = ", ".join(SALES_COLUMNS)
    insert_sql = f"INSERT INTO sales ({col_list}) VALUES ({placeholders})"

    with _get_connection(db_path) as conn:
        conn.execute("DELETE FROM sales")
        conn.executemany(insert_sql, records)
        conn.execute(
            """
            INSERT INTO dataset_metadata (id, source_name, loaded_at, row_count, profit_available)
            VALUES (1, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                source_name = excluded.source_name,
                loaded_at = excluded.loaded_at,
                row_count = excluded.row_count,
                profit_available = excluded.profit_available
            """,
            (
                source_name,
                datetime.now(timezone.utc).isoformat(),
                len(records),
                int(profit_available),
            ),
        )
    return len(records)


def _build_where_clause(
    start_date: str | None = None,
    end_date: str | None = None,
    categories: Sequence[str] | None = None,
    regions: Sequence[str] | None = None,
) -> tuple[str, list[Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if start_date:
        clauses.append("order_date >= ?")
        params.append(str(start_date))
    if end_date:
        clauses.append("order_date <= ?")
        params.append(str(end_date))
    if categories:
        placeholders = ", ".join("?" for _ in categories)
        clauses.append(f"category IN ({placeholders})")
        params.extend(str(c) for c in categories)
    if regions:
        placeholders = ", ".join("?" for _ in regions)
        clauses.append(f"region IN ({placeholders})")
        params.extend(str(r) for r in regions)

    if not clauses:
        return "", params
    return " WHERE " + " AND ".join(clauses), params


def load_sales_from_db(
    db_path: Path | str = DEFAULT_DB_PATH,
    start_date: str | None = None,
    end_date: str | None = None,
    categories: Sequence[str] | None = None,
    regions: Sequence[str] | None = None,
) -> pd.DataFrame:
    """Fetch cleaned sales records from SQLite using parameterized filters."""
    init_database(db_path)
    where_sql, params = _build_where_clause(start_date, end_date, categories, regions)
    query = f"SELECT {', '.join(SALES_COLUMNS)} FROM sales{where_sql} ORDER BY order_date ASC"

    with _get_connection(db_path) as conn:
        df = pd.read_sql_query(query, conn, params=params)

    if not df.empty:
        df["order_date"] = pd.to_datetime(df["order_date"])
        for opt_col in ["unit_price", "cost", "profit", "region", "city", "payment_method"]:
            if opt_col in df.columns and df[opt_col].isna().all():
                df = df.drop(columns=[opt_col])
    return df


def query_revenue_by_category(
    db_path: Path | str = DEFAULT_DB_PATH,
    start_date: str | None = None,
    end_date: str | None = None,
    categories: Sequence[str] | None = None,
    regions: Sequence[str] | None = None,
) -> pd.DataFrame:
    init_database(db_path)
    where_sql, params = _build_where_clause(start_date, end_date, categories, regions)
    sql = f"""
        SELECT
            category,
            ROUND(COALESCE(SUM(revenue), 0), 2) AS total_revenue,
            ROUND(COALESCE(SUM(profit), 0), 2) AS total_profit,
            COUNT(profit) AS profit_rows,
            COALESCE(SUM(quantity), 0) AS total_quantity,
            COUNT(DISTINCT order_id) AS total_orders
        FROM sales
        {where_sql}
        GROUP BY category
        ORDER BY total_revenue DESC
    """
    with _get_connection(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def query_monthly_sales(
    db_path: Path | str = DEFAULT_DB_PATH,
    start_date: str | None = None,
    end_date: str | None = None,
    categories: Sequence[str] | None = None,
    regions: Sequence[str] | None = None,
) -> pd.DataFrame:
    init_database(db_path)
    where_sql, params = _build_where_clause(start_date, end_date, categories, regions)
    sql = f"""
        SELECT
            strftime('%Y-%m', order_date) AS year_month,
            ROUND(COALESCE(SUM(revenue), 0), 2) AS total_revenue,
            ROUND(COALESCE(SUM(profit), 0), 2) AS total_profit,
            COUNT(profit) AS profit_rows,
            COALESCE(SUM(quantity), 0) AS total_quantity,
            COUNT(DISTINCT order_id) AS total_orders
        FROM sales
        {where_sql}
        GROUP BY strftime('%Y-%m', order_date)
        ORDER BY year_month ASC
    """
    with _get_connection(db_path) as conn:
        return pd.read_sql_query(sql, conn, params=params)


def get_database_summary(db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any]:
    init_database(db_path)
    with _get_connection(db_path) as conn:
        stats = conn.execute(
            """
            SELECT
                COUNT(*) AS row_count,
                COUNT(DISTINCT order_id) AS unique_orders,
                COUNT(DISTINCT category) AS unique_categories,
                MIN(order_date) AS min_date,
                MAX(order_date) AS max_date
            FROM sales
            """
        ).fetchone()
        meta = conn.execute(
            "SELECT source_name, loaded_at, row_count, profit_available FROM dataset_metadata WHERE id = 1"
        ).fetchone()
        indexes = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'index' AND tbl_name = 'sales' AND name NOT LIKE 'sqlite_%'"
        ).fetchall()

    return {
        "db_path": str(Path(db_path).resolve()),
        "table_name": "sales",
        "row_count": int(stats["row_count"]) if stats else 0,
        "unique_orders": int(stats["unique_orders"]) if stats else 0,
        "unique_categories": int(stats["unique_categories"]) if stats else 0,
        "min_date": stats["min_date"] if stats else None,
        "max_date": stats["max_date"] if stats else None,
        "indexes": [row["name"] for row in indexes],
        "source_name": meta["source_name"] if meta else "None",
        "loaded_at": meta["loaded_at"] if meta else None,
        "profit_available": bool(meta["profit_available"]) if meta else False,
    }
