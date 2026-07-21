"""Thin end-to-end vertical slice for KPI-history-only forecasting."""

from __future__ import annotations

import pandas as pd
from telecom_kpi_forecasting.contracts import ForecastRequest, ForecastResult, Predictor
from telecom_kpi_forecasting.snapshots import history_as_of


def run_history_forecast(
    history_frame: pd.DataFrame,
    request: ForecastRequest,
    predictor: Predictor,
) -> ForecastResult:
    """Build the cutoff-safe snapshot and execute a contract-compatible predictor."""
    history = history_as_of(history_frame, request)
    predictions = predictor.predict(history, request)
    return ForecastResult(request=request, predictions=predictions, history=history)
