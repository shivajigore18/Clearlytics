"""Unit tests for data loading and data cleaning modules."""

import pandas as pd

from modules.data_cleaning import clean_retail_data
from modules.data_loader import apply_column_mapping, suggest_column_mapping


def test_column_mapping_synonyms():
    headers = ["Transaction ID", "Purchase Date", "Item", "Product Category", "Units", "Price", "Sales", "Location"]
    mapping = suggest_column_mapping(headers)
    assert mapping["order_id"] == "Transaction ID"
    assert mapping["order_date"] == "Purchase Date"
    assert mapping["product_name"] == "Item"
    assert mapping["category"] == "Product Category"
    assert mapping["quantity"] == "Units"
    assert mapping["unit_price"] == "Price"
    assert mapping["revenue"] == "Sales"
    assert mapping["region"] == "Location"


def test_derives_revenue_and_profit_when_components_exist():
    df = pd.DataFrame(
        [
            {
                "order_id": "O1",
                "order_date": "2025-01-10",
                "product_name": "Keyboard",
                "category": "Electronics",
                "quantity": 2,
                "unit_price": 50.0,
                "cost": 60.0,
            }
        ]
    )
    res = clean_retail_data(df)
    assert res.report["valid_rows"] == 1
    assert res.cleaned_df.loc[0, "revenue"] == 100.0
    assert res.cleaned_df.loc[0, "profit"] == 40.0
    assert res.report["profit_available"] is True


def test_does_not_invent_profit_when_cost_is_missing():
    df = pd.DataFrame(
        [
            {
                "order_id": "O1",
                "order_date": "2025-02-01",
                "product_name": "Lamp",
                "category": "Office",
                "quantity": 3,
                "unit_price": 25.0,
            }
        ]
    )
    res = clean_retail_data(df)
    assert res.report["valid_rows"] == 1
    assert res.cleaned_df.loc[0, "revenue"] == 75.0
    assert "profit" not in res.cleaned_df.columns or res.cleaned_df["profit"].isna().all()
    assert res.report["profit_available"] is False


def test_duplicate_missing_invalid_numeric_and_date_handling():
    df = pd.DataFrame(
        [
            # Valid
            {
                "order_id": "O1",
                "order_date": "2025-03-01",
                "product_name": "Mouse",
                "category": "Electronics",
                "quantity": "2",
                "unit_price": "20",
                "revenue": "40",
                "region": None,
            },
            # Exact duplicate of O1
            {
                "order_id": "O1",
                "order_date": "2025-03-01",
                "product_name": "Mouse",
                "category": "Electronics",
                "quantity": "2",
                "unit_price": "20",
                "revenue": "40",
                "region": None,
            },
            # Invalid quantity (<= 0)
            {
                "order_id": "O2",
                "order_date": "2025-03-02",
                "product_name": "Mouse",
                "category": "Electronics",
                "quantity": 0,
                "unit_price": 20,
                "revenue": 0,
                "region": "North",
            },
            # Invalid non-numeric quantity
            {
                "order_id": "O3",
                "order_date": "2025-03-03",
                "product_name": "Mouse",
                "category": "Electronics",
                "quantity": "abc",
                "unit_price": 20,
                "revenue": 20,
                "region": "North",
            },
            # Negative price
            {
                "order_id": "O4",
                "order_date": "2025-03-04",
                "product_name": "Mouse",
                "category": "Electronics",
                "quantity": 1,
                "unit_price": -10,
                "revenue": 10,
                "region": "North",
            },
            # Unparseable date
            {
                "order_id": "O5",
                "order_date": "not_a_date",
                "product_name": "Mouse",
                "category": "Electronics",
                "quantity": 1,
                "unit_price": 20,
                "revenue": 20,
                "region": "North",
            },
            # Missing category
            {
                "order_id": "O6",
                "order_date": "2025-03-05",
                "product_name": "Mouse",
                "category": "",
                "quantity": 1,
                "unit_price": 20,
                "revenue": 20,
                "region": "North",
            },
        ]
    )
    res = clean_retail_data(df)
    assert res.report["total_uploaded_rows"] == 7
    assert res.report["valid_rows"] == 1
    assert res.report["removed_rows"] == 6
    assert res.report["duplicate_rows"] == 1
    assert res.cleaned_df.loc[0, "region"] == "Unknown"
    assert "exclusion_reason" in res.excluded_df.columns
    assert len(res.excluded_df) == 6


def test_empty_dataset_cleaning():
    empty_df = pd.DataFrame()
    res = clean_retail_data(empty_df)
    assert res.cleaned_df.empty
    assert res.report["total_uploaded_rows"] == 0
    assert res.report["valid_rows"] == 0
    assert res.report["profit_available"] is False


def test_apply_column_mapping_renames_cleanly():
    raw = pd.DataFrame([{"Transaction ID": "T1", "Sales": 100}])
    mapped = apply_column_mapping(raw, {"order_id": "Transaction ID", "revenue": "Sales"})
    assert list(mapped.columns) == ["order_id", "revenue"]
    assert mapped.loc[0, "order_id"] == "T1"


def test_bundled_sample_datasets_and_excel_loading(tmp_path):
    from modules.data_loader import load_sample_dataset, load_uploaded_file

    clean_sample = load_sample_dataset(raw=False)
    clean_res = clean_retail_data(clean_sample)
    assert clean_res.report["total_uploaded_rows"] == 1500
    assert clean_res.report["valid_rows"] == 1500
    assert clean_res.report["removed_rows"] == 0
    assert clean_res.report["profit_available"] is True

    raw_sample = load_sample_dataset(raw=True)
    raw_res = clean_retail_data(raw_sample)
    assert raw_res.report["total_uploaded_rows"] == 468
    assert raw_res.report["removed_rows"] > 0
    assert raw_res.report["duplicate_rows"] > 0
    assert raw_res.report["valid_rows"] + raw_res.report["removed_rows"] == 468

    xlsx_path = tmp_path / "sample.xlsx"
    clean_sample.head(20).to_excel(xlsx_path, index=False, engine="openpyxl")
    loaded_xlsx = load_uploaded_file(xlsx_path)
    assert len(loaded_xlsx) == 20

