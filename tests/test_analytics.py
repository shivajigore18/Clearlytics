"""Unit tests for Clearlytics business analytics, KPIs, and insights."""

import pandas as pd
import pytest

from modules.analytics import (
    calculate_kpis,
    category_performance,
    city_performance,
    payment_method_distribution,
    product_performance,
    regional_performance,
)
from modules.insights import generate_business_insights


def test_kpis_calculation_with_multi_line_order():
    df = pd.DataFrame(
        [
            {
                "order_id": "ORD-1",
                "order_date": "2025-01-05",
                "product_name": "Item A",
                "category": "Cat 1",
                "quantity": 2,
                "revenue": 200.0,
                "profit": 50.0,
            },
            {
                "order_id": "ORD-1",
                "order_date": "2025-01-05",
                "product_name": "Item B",
                "category": "Cat 2",
                "quantity": 1,
                "revenue": 100.0,
                "profit": 40.0,
            },
            {
                "order_id": "ORD-2",
                "order_date": "2025-02-10",
                "product_name": "Item A",
                "category": "Cat 1",
                "quantity": 3,
                "revenue": 300.0,
                "profit": 90.0,
            },
        ]
    )
    kpis = calculate_kpis(df)
    assert kpis["total_revenue"] == 600.0
    assert kpis["total_profit"] == 180.0
    assert kpis["total_orders"] == 2
    assert kpis["total_quantity"] == 6
    assert kpis["average_order_value"] == 300.0
    assert kpis["profit_margin"] == 30.0
    assert kpis["profit_available"] is True


def test_kpis_empty_dataset_handles_zero_division():
    empty_df = pd.DataFrame(columns=["order_id", "order_date", "product_name", "category", "quantity", "revenue"])
    kpis = calculate_kpis(empty_df)
    assert kpis["total_revenue"] == 0.0
    assert kpis["total_profit"] is None
    assert kpis["total_orders"] == 0
    assert kpis["total_quantity"] == 0
    assert kpis["average_order_value"] == 0.0
    assert kpis["profit_margin"] is None
    assert kpis["profit_available"] is False


def test_missing_optional_columns_do_not_crash():
    df = pd.DataFrame(
        [
            {
                "order_id": "ORD-1",
                "order_date": "2025-04-01",
                "product_name": "Notebook",
                "category": "Office",
                "quantity": 5,
                "revenue": 125.0,
            }
        ]
    )
    kpis = calculate_kpis(df)
    assert kpis["profit_available"] is False
    assert kpis["total_profit"] is None
    assert regional_performance(df).empty
    assert city_performance(df).empty
    assert payment_method_distribution(df).empty

    cat_df = category_performance(df)
    assert len(cat_df) == 1
    assert cat_df.loc[0, "revenue_share_pct"] == 100.0

    prod_df = product_performance(df)
    assert len(prod_df) == 1
    assert prod_df.loc[0, "avg_selling_price"] == 25.0

    insights = generate_business_insights(df)
    assert any("Unavailable" in item["title"] for item in insights)


def test_category_aggregation_shares():
    df = pd.DataFrame(
        [
            {"order_id": "1", "order_date": "2025-01-01", "product_name": "A", "category": "Tech", "quantity": 1, "revenue": 75.0, "profit": 25.0},
            {"order_id": "2", "order_date": "2025-01-02", "product_name": "B", "category": "Home", "quantity": 1, "revenue": 25.0, "profit": 5.0},
        ]
    )
    cat_df = category_performance(df)
    assert cat_df.loc[0, "category"] == "Tech"
    assert cat_df.loc[0, "revenue_share_pct"] == pytest.approx(75.0)
    assert cat_df.loc[1, "revenue_share_pct"] == pytest.approx(25.0)
