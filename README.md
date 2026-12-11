# Clearlytics – Smart Data Cleaning & Analytics Platform

> **Upload. Clean. Understand.**

Clearlytics is an interactive, SQLite-backed data cleaning and analytics platform built with Python, Streamlit, Pandas, NumPy, Plotly, and OpenPyXL. Upload any CSV or Excel (`.csv`, `.xlsx`, `.xls`) file, let Clearlytics automatically profile columns and detect data-quality issues, approve safe cleaning in one click, and explore tailored KPIs, visualizations, and downloadable reports.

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
- **Automatic SQLite Persistence:** Initializes the local SQLite database at runtime and resets prior upload state automatically whenever a new dataset is uploaded.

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
Clearlytics/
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

## Screenshots

Add screenshots of your running Clearlytics instance under `assets/screenshots/`:

```markdown
![Clearlytics Home](assets/screenshots/clearlytics_home.png)
![Clearlytics Data Cleaning](assets/screenshots/clearlytics_cleaning.png)
![Clearlytics Analytics](assets/screenshots/clearlytics_analytics.png)
![Clearlytics Reports](assets/screenshots/clearlytics_reports.png)
```

## Streamlit Community Cloud Deployment

1. Push the repository (`https://github.com/shivajigore18/Clearlytics`) on the `main` branch.
2. On [share.streamlit.io](https://share.streamlit.io), select repository `shivajigore18/Clearlytics`, branch `main`, and entrypoint `app.py`.
3. Under **Advanced settings...**, select **Python 3.12** and deploy. The local SQLite database is created automatically at runtime.
