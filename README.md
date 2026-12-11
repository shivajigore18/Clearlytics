# RetailIQ – Smart Data Profiling, Cleaning & Analytics Platform

RetailIQ is an interactive, SQLite-backed data analytics platform built with Python, Streamlit, Pandas, NumPy, Plotly, and OpenPyXL. Upload any CSV or Excel (`.csv`, `.xlsx`, `.xls`) file, let RetailIQ automatically profile columns and detect data-quality issues, approve safe cleaning in one click, and explore tailored KPIs, visualizations, and downloadable reports.

---

## Key Features

- **Streamlined 4-Page Workflow:**
  1. **Home** – Upload CSV, XLSX, or XLS files, inspect file metadata, preview the first 10 rows, and review auto-detected semantic column types (`date`, `numeric`, `currency`, `percentage`, `categorical`, `identifier`, `text`).
  2. **Data Cleaning** – Plain-English data-quality diagnostics, a structured **"Recommended Data Cleaning Operations"** table, and a single **"Approve & Clean Dataset"** button that safely cleans data while preserving the original dataset untouched.
  3. **Analytics** – Automatically detects dataset structure (`sales`, `customer`, `employee`, or `general`) and generates meaningful KPIs, interactive Plotly charts, numeric summaries, and calculation-backed insights.
  4. **Reports** – Download the cleaned dataset as CSV or Excel (`.xlsx`), the data-quality report, the cleaning operation log, and the analytics summary.
- **Conservative, Transparent Cleaning:**
  - Automatically handles exact duplicate rows, empty rows/columns, duplicate column headers, leading/trailing whitespace, inconsistent capitalization, numeric values stored as text, valid date parsing, median imputation for missing numeric values, and `"Unknown"` fill for missing categories.
  - Never invents missing identifiers, never auto-deletes numeric outliers, and requires explicit user approval before dropping sparse (`>= 50%` missing) or constant columns.
- **Olive Green + Sky Blue SaaS UI:** Clean white cards, soft rounded corners, and a 6-step progress tracker.
- **Automatic SQLite Persistence:** Initializes `retailiq.db` at runtime and resets prior upload state automatically whenever a new dataset is uploaded.

## Technology Stack

- **Python 3**
- **Streamlit** (`>=1.50.0`)
- **Pandas** & **NumPy**
- **Plotly**
- **SQLite** (`sqlite3`)
- **OpenPyXL** & **xlrd** (`.xlsx` and `.xls` support)
- **Pytest**

## Folder Structure

```text
RetailIQ/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
│
├── .streamlit/
│   └── config.toml
│
├── assets/
│   └── style.css
│
├── data/
│   ├── sample_retail_data.csv
│   └── sample_retail_data_raw.csv
│
├── modules/
│   ├── __init__.py
│   ├── analytics.py
│   ├── data_cleaning.py
│   ├── data_loader.py
│   ├── database.py
│   ├── insights.py
│   ├── profiler.py
│   ├── report_builder.py
│   ├── ui_components.py
│   ├── visualizations.py
│   └── workflow_state.py
│
├── pages/
│   ├── __init__.py
│   ├── home.py
│   ├── data_cleaning.py
│   ├── analytics_page.py
│   └── reports.py
│
└── tests/
    ├── test_analytics.py
    ├── test_cleaning.py
    ├── test_database.py
    └── test_smart_workflow.py
```

## Installation & Running Locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

Run the test suite:

```bash
python -m pytest -v
```

## Streamlit Community Cloud Deployment

1. Push the repository to GitHub (`main` branch).
2. On [share.streamlit.io](https://share.streamlit.io), select the repository, branch `main`, and entrypoint `app.py`.
3. Under **Advanced settings...**, select **Python 3.12** and deploy. `retailiq.db` is created automatically at runtime.
