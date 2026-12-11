"""Workflow state helpers ensuring clean resets between dataset uploads."""

from __future__ import annotations

from pathlib import Path
from typing import Any, MutableMapping

import pandas as pd

from modules.data_cleaning import execute_approved_cleaning
from modules.database import DEFAULT_DB_PATH, clear_cleaned_dataset, replace_cleaned_dataset
from modules.profiler import profile_dataset


def register_uploaded_dataset(
    state: MutableMapping[str, Any],
    df: pd.DataFrame,
    metadata: dict[str, Any],
    db_path: Path | str = DEFAULT_DB_PATH,
    reset_db: bool = True,
) -> dict[str, Any]:
    """Store a newly uploaded dataset, profile it, and reset all prior cleaning/analytics state."""
    if reset_db:
        clear_cleaned_dataset(db_path=db_path)

    profile = profile_dataset(df)

    state["original_df"] = df
    state["file_metadata"] = metadata
    state["original_profile"] = profile

    # Reset previous cleaning & analytics state
    state["cleaning_approved"] = False
    state["cleaned_df"] = None
    state["cleaning_result"] = None
    state["cleaning_log"] = []
    state["flagged_summary"] = []
    state["after_profile"] = None
    state["after_stats"] = None
    state["detected_domain"] = None
    state["auto_kpis"] = None
    state["auto_insights"] = None
    return profile


def approve_and_clean_current_dataset(
    state: MutableMapping[str, Any],
    approved_optional_ids: list[str] | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> Any:
    """Execute approved cleaning operations, persist to SQLite, and unlock analytics."""
    original_df = state.get("original_df")
    original_profile = state.get("original_profile")
    file_meta = state.get("file_metadata") or {}

    if original_df is None or original_profile is None:
        raise ValueError("No dataset is currently loaded for cleaning.")

    result = execute_approved_cleaning(
        original_df,
        original_profile,
        approved_optional_ids=approved_optional_ids or [],
    )
    replace_cleaned_dataset(
        result.cleaned_df,
        db_path=db_path,
        source_name=str(file_meta.get("filename", "Uploaded Dataset")),
    )

    state["cleaning_approved"] = True
    state["cleaned_df"] = result.cleaned_df
    state["cleaning_result"] = result
    state["cleaning_log"] = result.cleaning_log
    state["flagged_summary"] = result.flagged_summary
    state["after_profile"] = result.after_profile
    state["after_stats"] = result.after_stats
    return result
