"""Telecom KPI forecasting interfaces for the KPI-history-only phase."""

from telecom_kpi_forecasting.contracts import (
    ForecastRequest,
    ForecastResult,
    HistoryKey,
    KpiHistorySource,
    Predictor,
)
from telecom_kpi_forecasting.ingest import load_kpi_history
from telecom_kpi_forecasting.methods import LastValuePredictor, SeasonalNaivePredictor
from telecom_kpi_forecasting.pipeline import run_history_forecast


__all__ = [
    "ForecastRequest",
    "ForecastResult",
    "HistoryKey",
    "KpiHistorySource",
    "LastValuePredictor",
    "Predictor",
    "SeasonalNaivePredictor",
    "load_kpi_history",
    "run_history_forecast",
]
