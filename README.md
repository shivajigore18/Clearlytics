# RetailIQ – Retail Business Intelligence Platform

RetailIQ is an interactive, SQLite-backed retail analytics platform built with Python, Streamlit, Pandas, NumPy, and Plotly. It transforms raw CSV and Excel retail transaction logs into validated datasets, executive KPIs, multi-dimensional visualizations, and calculation-backed business insights.

---

## Project Overview

Retail teams and analysts frequently receive messy transaction exports with inconsistent headers, missing fields, duplicate orders, and unparsed dates. RetailIQ provides a clean, transparent pipeline that ingests retail sales files, maps custom column schemas, runs auditable data validation, persists validated records in SQLite, and surfaces live KPIs across products, categories, and regions.

## Problem Statement

Spreadsheet-based retail reporting is error-prone, manual, and breaks easily when column names vary or invalid records slip into calculations. RetailIQ solves this by combining deterministic data cleaning, relational SQL persistence, and interactive visual analytics in a single lightweight application with zero paid APIs or external infrastructure.

## Features

- **Professional SaaS Interface:** Clean corporate palette (`#FFFFFF`, `#EAF2FC`, `#142D4E`, `#78845B`, `#F5F7FA`), subtle transitions, and responsive layouts.
- **Data Upload & Column Mapping:** Supports `.csv` and `.xlsx` files plus bundled synthetic datasets (clean & intentionally messy demo files), with auto-suggested and manual column mapping.
- **Transparent Data Cleaning:** Detects duplicates, parses dates, validates quantities/prices/revenue, derives missing `revenue` or `profit` only when source components exist, never fabricates profit when `cost` is absent, and logs every excluded row with an explicit reason.
- **Executive Dashboard:** Dynamic KPI cards (Total Revenue, Total Profit, Total Orders, Total Quantity Sold, Average Order Value, Profit Margin) and interactive Plotly charts with live Date, Category, and Region filters.
- **Product, Category & Regional Analysis:** Deep-dive views for top/bottom SKUs, category contribution shares, regional comparisons, and city-level breakdowns.
- **Rule-Based Business Insights:** Deterministic findings generated strictly from active dataset metrics (never fabricated via LLMs).
- **SQLite Integration (`retailiq.db`):** Atomic replace-dataset workflow, indexed `sales` table, and parameterized SQL analytical queries.
- **Report Exports:** One-click downloads for cleaned datasets (CSV), filtered datasets (CSV), KPI summaries (CSV), and business insights (TXT & CSV).

## Technology Stack

- **Language:** Python 3
- **Web Framework:** Streamlit
- **Data Processing:** Pandas, NumPy
- **Visualization:** Plotly Express & Plotly Graph Objects
- **Database:** SQLite (`sqlite3`)
- **Excel Support:** OpenPyXL
- **Testing:** Pytest

## Folder Structure

```text
RetailIQ/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── retailiq.db
│
├── .streamlit/
│   └── config.toml
│
├── data/
│   ├── sample_retail_data.csv
│   └── sample_retail_data_raw.csv
│
├── modules/
│   ├── __init__.py
│   ├── data_loader.py
│   ├── data_cleaning.py
│   ├── database.py
│   ├── analytics.py
│   ├── visualizations.py
│   ├── insights.py
│   └── ui_components.py
│
├── pages/
│   ├── __init__.py
│   ├── home.py
│   ├── dashboard.py
│   ├── data_quality.py
│   ├── product_analysis.py
│   ├── category_analysis.py
│   ├── regional_analysis.py
│   ├── business_insights.py
│   └── reports.py
│
├── tests/
│   ├── test_cleaning.py
│   ├── test_analytics.py
│   └── test_database.py
│
└── assets/
    └── style.css
```

## Installation Instructions

1. Clone or open the `RetailIQ` project directory.
2. (Recommended) Create and activate a virtual environment.
3. Install dependencies:

```bash
pip install -r requirements.txt
```

## How to Run the Project

Launch the Streamlit application:

```bash
streamlit run app.py
```

Run the automated test suite:

```bash
pytest -v
```

## Dataset Description

RetailIQ bundles two reproducible synthetic datasets generated with a fixed random seed (`42`):

- `data/sample_retail_data.csv` (1,500 rows): Clean synthetic retail transactions spanning 2025 across 5 categories, 25 products, 5 regions, 20 cities, and 5 payment methods.
- `data/sample_retail_data_raw.csv` (468 rows): Synthetic demo dataset containing intentional quality issues (exact duplicates, missing `product_name`/`category`/`order_id`, non-positive/non-numeric quantities, negative prices/revenue, invalid dates, and derivable missing `revenue`/`profit` values).

All bundled data is explicitly labeled as **synthetic/demo data**.

## Data Cleaning Methodology

1. **Duplicate Detection:** Flags exact duplicate records (`duplicated(keep="first")`) for removal.
2. **Text & Identifier Validation:** Excludes rows missing `order_id`, `product_name`, or `category`.
3. **Date Standardization:** Parses `order_date` safely and excludes unparseable dates.
4. **Numeric Coercion & Bounds:** Converts numeric fields (`quantity`, `unit_price`, `revenue`, `cost`, `profit`), excluding `quantity <= 0` and negative `unit_price`, `revenue`, or `cost`.
5. **Safe Derivation:** Computes missing `revenue = quantity * unit_price` and missing `profit = revenue - cost` when component fields are valid. If `cost` and `profit` are both absent, profit is marked **Unavailable** rather than invented.
6. **Auditability:** Every excluded row is preserved in `excluded_df` with an `exclusion_reason` column and displayed in the Data-Quality Report.

## KPI Formulas

- **Total Revenue** = $\sum \text{valid revenue}$
- **Total Profit** = $\sum \text{valid profit}$ (if available)
- **Total Orders** = count of unique `order_id`
- **Total Quantity Sold** = $\sum \text{quantity}$
- **Average Order Value** = $\frac{\text{Total Revenue}}{\text{Total Orders}}$ (safely returns `0.0` when `Total Orders == 0`)
- **Profit Margin (%)** = $\frac{\text{Total Profit}}{\text{Total Revenue}} \times 100$ (safely handled when revenue is `0` or profit is unavailable)

## SQL Implementation

RetailIQ creates `retailiq.db` with a `sales` table, a `dataset_metadata` table, and four query indexes (`idx_sales_order_date`, `idx_sales_category`, `idx_sales_region`, `idx_sales_product`). All inserts and analytical queries (`query_revenue_by_category`, `query_monthly_sales`, `load_sales_from_db`) use parameterized SQL statements (`?` placeholders) and an atomic replace-current-dataset workflow (`DELETE FROM sales` followed by `executemany`) so old and new uploads never mix.

## Screenshots

Add screenshots of your running application to an `assets/screenshots/` folder and link them here:

```markdown
![Home Overview](assets/screenshots/home.png)
![Executive Dashboard](assets/screenshots/dashboard.png)
![Data Quality Report](assets/screenshots/data_quality.png)
```

## Limitations

- Single-user local SQLite persistence (`retailiq.db` stores one active dataset at a time).
- Assumes transaction-level tabular data where dates can be parsed by Pandas.
- Currency formatting defaults to USD (`$`) display symbols.

## Future Improvements

- Multi-currency symbol selection based on dataset metadata.
- Cohort retention and customer segmentation (RFM) modules when `customer_id` is mapped.
- Saved dataset snapshots for period-over-period comparison across uploads.
