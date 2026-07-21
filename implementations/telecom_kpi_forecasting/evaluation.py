"""Small evaluator for canonical point-forecast records."""

from __future__ import annotations

import numpy as np
import pandas as pd


def score_point_forecast(predictions: pd.DataFrame, actual_history: pd.DataFrame) -> dict[str, float]:
    """Return MAE and RMSE after an exact key/timestamp match to actual KPI history."""
    keys = ["siteid", "sector", "kpi"]
    actual = actual_history.rename(columns={"timestamp_day": "target_timestamp", "kpi_value": "actual"})
    scored = predictions.merge(actual, on=[*keys, "target_timestamp"], how="left", validate="many_to_one")
    if scored["actual"].isna().any():
        missing = int(scored["actual"].isna().sum())
        raise ValueError(f"Cannot score forecast: {missing} target days have no actual KPI value.")
    error = scored["prediction"] - scored["actual"]
    return {"mae": float(error.abs().mean()), "rmse": float(np.sqrt((error**2).mean()))}
