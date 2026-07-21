"""Contract tests for the telecom KPI-history-only vertical slice."""

from __future__ import annotations

import pandas as pd
import pytest
from telecom_kpi_forecasting.comparison import compare_predictors
from telecom_kpi_forecasting.contracts import FORECAST_COLUMNS, ForecastRequest, HistoryKey
from telecom_kpi_forecasting.methods import LastValuePredictor, SeasonalNaivePredictor
from telecom_kpi_forecasting.pipeline import run_history_forecast
from telecom_kpi_forecasting.validation import canonicalize_kpi_history


def _history(periods: int = 35) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "siteid": "SITE1",
            "sector": "1",
            "kpi": "DL_THPT",
            "timestamp_day": pd.date_range("2025-01-01", periods=periods, freq="D"),
            "kpi_value": [float(index % 7) for index in range(periods)],
        }
    )


def test_canonicalize_rejects_duplicate_days_by_default() -> None:
    frame = pd.concat([_history(1), _history(1)], ignore_index=True)
    with pytest.raises(ValueError, match="duplicate"):
        canonicalize_kpi_history(frame)


def test_snapshot_excludes_rows_after_forecast_origin() -> None:
    frame = canonicalize_kpi_history(_history())
    request = ForecastRequest(HistoryKey("SITE1", "1", "DL_THPT"), pd.Timestamp("2025-01-14"))
    result = run_history_forecast(frame, request, SeasonalNaivePredictor())
    assert result.history["timestamp_day"].max() == request.origin
    assert (result.predictions["target_timestamp"] > request.origin).all()


def test_seasonal_naive_emits_common_7_step_contract() -> None:
    frame = canonicalize_kpi_history(_history())
    request = ForecastRequest(HistoryKey("SITE1", "1", "DL_THPT"), pd.Timestamp("2025-01-14"))
    result = run_history_forecast(frame, request, SeasonalNaivePredictor())
    assert tuple(result.predictions.columns) == FORECAST_COLUMNS
    assert result.predictions["lead_day"].tolist() == list(range(1, 8))
    assert result.predictions["prediction"].tolist() == [float(index) for index in range(7)]


def test_last_value_repeats_latest_observation() -> None:
    frame = canonicalize_kpi_history(_history())
    request = ForecastRequest(HistoryKey("SITE1", "1", "DL_THPT"), pd.Timestamp("2025-01-14"), horizon=3)
    result = run_history_forecast(frame, request, LastValuePredictor())
    assert result.predictions["prediction"].tolist() == [6.0, 6.0, 6.0]


def test_comparison_scores_both_methods_on_identical_rows() -> None:
    frame = canonicalize_kpi_history(_history(35))
    key = HistoryKey("SITE1", "1", "DL_THPT")
    forecasts, scores = compare_predictors(
        frame,
        [key],
        [LastValuePredictor(), SeasonalNaivePredictor()],
        number_of_origins=3,
    )
    assert set(scores["method"]) == {"last_value", "seasonal_naive_7d"}
    assert scores["forecast_rows"].tolist() == [21, 21]
    assert len(forecasts) == 42
    assert scores.loc[scores["method"] == "seasonal_naive_7d", "mae"].item() == 0.0
