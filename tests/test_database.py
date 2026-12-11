"""Unit tests for Clearlytics SQLite persistence and parameterized queries."""

import pandas as pd

from modules.database import (
    get_database_summary,
    load_sales_from_db,
    query_monthly_sales,
    query_revenue_by_category,
    replace_sales_data,
)


def test_database_insert_replace_and_query(tmp_path):
    db_file = tmp_path / "test_retailiq.db"

    df_first = pd.DataFrame(
        [
            {
                "order_id": "ORD-1",
                "order_date": pd.Timestamp("2025-01-15"),
                "product_name": "Desk Lamp",
                "category": "Office Supplies",
                "quantity": 2,
                "unit_price": 40.0,
                "revenue": 80.0,
                "cost": 35.0,
                "profit": 45.0,
                "region": "North",
                "city": "New Delhi",
                "payment_method": "UPI",
            },
            {
                "order_id": "ORD-2",
                "order_date": pd.Timestamp("2025-02-20"),
                "product_name": "Headphones",
                "category": "Electronics",
                "quantity": 1,
                "unit_price": 150.0,
                "revenue": 150.0,
                "cost": 90.0,
                "profit": 60.0,
                "region": "West",
                "city": "Mumbai",
                "payment_method": "Credit Card",
            },
        ]
    )

    inserted = replace_sales_data(df_first, db_path=db_file, source_name="Batch 1", profit_available=True)
    assert inserted == 2

    loaded = load_sales_from_db(db_path=db_file)
    assert len(loaded) == 2

    cat_sql = query_revenue_by_category(db_path=db_file)
    assert len(cat_sql) == 2
    assert cat_sql.loc[0, "category"] == "Electronics"
    assert cat_sql.loc[0, "total_revenue"] == 150.0

    month_sql = query_monthly_sales(db_path=db_file)
    assert len(month_sql) == 2
    assert list(month_sql["year_month"]) == ["2025-01", "2025-02"]

    # Parameterized filtering + injection safety check
    filtered = load_sales_from_db(
        db_path=db_file,
        categories=["Office Supplies", "'; DROP TABLE sales; --"],
    )
    assert len(filtered) == 1
    assert filtered.loc[0, "order_id"] == "ORD-1"

    # Replace-current-dataset check: ensure old records are completely cleared
    df_second = df_first.iloc[[1]].copy()
    replace_sales_data(df_second, db_path=db_file, source_name="Batch 2", profit_available=True)
    summary = get_database_summary(db_path=db_file)
    assert summary["row_count"] == 1
    assert summary["source_name"] == "Batch 2"
    assert "idx_sales_category" in summary["indexes"]
