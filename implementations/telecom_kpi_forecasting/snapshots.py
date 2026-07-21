"""Cutoff-safe views over canonical KPI history."""

from __future__ import annotations

import pandas as pd
from telecom_kpi_forecasting.contracts import ForecastRequest


def history_as_of(frame: pd.DataFrame, request: ForecastRequest) -> pd.DataFrame:
    """Return one series through the origin, never including future target rows."""
    key = request.key
    mask = (
        (frame["siteid"] == key.siteid)
        & (frame["sector"] == key.sector)
        & (frame["kpi"] == key.kpi)
        & (frame["timestamp_day"] <= request.origin)
    )
    history = frame.loc[mask].sort_values("timestamp_day").reset_index(drop=True)
    if history.empty:
        raise ValueError(f"No KPI history exists for {key} at or before {request.origin}.")
    if history.iloc[-1]["timestamp_day"] != request.origin:
        raise ValueError(f"Forecast origin {request.origin} is not an observed day for {key}.")
    return history
