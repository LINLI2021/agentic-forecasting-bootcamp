"""Validation and normalization for canonical daily KPI history."""

from __future__ import annotations

from typing import Literal

import pandas as pd
from telecom_kpi_forecasting.contracts import KPI_HISTORY_COLUMNS


KEY_COLUMNS = ["siteid", "sector", "kpi", "timestamp_day"]


def canonicalize_kpi_history(
    frame: pd.DataFrame,
    *,
    duplicate_policy: Literal["error", "mean", "first"] = "error",
) -> pd.DataFrame:
    """Validate KPI history and return sorted daily aggregated rows.

    A native daily source can provide ``timestamp_day`` directly. If a source
    still arrives with hourly timestamps, the loader floors timestamps to day
    and aggregates values by site/sector/KPI/day using the requested duplicate
    policy.
    """
    frame = frame.rename(columns={"kpi_name": "kpi"})
    if "timestamp_day" not in frame.columns and "timestamp_hour" in frame.columns:
        frame = frame.rename(columns={"timestamp_hour": "timestamp_day"})

    missing = sorted(set(KPI_HISTORY_COLUMNS) - set(frame.columns))
    if missing:
        raise ValueError(f"KPI history is missing required columns: {missing}.")

    out = frame.loc[:, list(KPI_HISTORY_COLUMNS)].copy()
    out["siteid"] = out["siteid"].astype("string").str.strip()
    out["sector"] = out["sector"].astype("string").str.strip()
    out["kpi"] = out["kpi"].astype("string").str.strip()
    out["timestamp_day"] = pd.to_datetime(out["timestamp_day"], errors="coerce").dt.floor("D")
    out["kpi_value"] = pd.to_numeric(out["kpi_value"], errors="coerce")

    null_counts = out.isna().sum()
    bad = {name: int(count) for name, count in null_counts.items() if count}
    if bad:
        raise ValueError(f"KPI history contains null or invalid required values: {bad}.")

    duplicate_mask = out.duplicated(KEY_COLUMNS, keep=False)
    if duplicate_mask.any():
        duplicate_count = int(duplicate_mask.sum())
        if duplicate_policy == "error":
            raise ValueError(
                f"KPI history contains {duplicate_count} rows with duplicate series/day keys; "
                "choose duplicate_policy='mean' or 'first' only after reviewing aggregation semantics."
            )
        if duplicate_policy == "mean":
            out = out.groupby(KEY_COLUMNS, as_index=False, sort=False)["kpi_value"].mean()
        else:
            out = out.drop_duplicates(KEY_COLUMNS, keep="first")

    return out.sort_values(KEY_COLUMNS, kind="stable").reset_index(drop=True)
