"""Tests for reusable forecast trajectory plotting helpers."""

from __future__ import annotations

from datetime import datetime
from unittest.mock import MagicMock

import matplotlib.pyplot as plt
import pandas as pd
from aieng.forecasting.data.models import SeriesMetadata
from aieng.forecasting.data.service import DataService
from aieng.forecasting.evaluation.backtest import BacktestResult, BacktestSpec
from aieng.forecasting.evaluation.prediction import ContinuousForecast, Prediction
from aieng.forecasting.evaluation.task import ForecastingTask
from aieng.forecasting.helpers import plot_recent_forecast_trajectories


def _make_prediction(as_of: datetime, forecast_date: datetime, point: float) -> Prediction:
    return Prediction(
        predictor_id="auto_arima",
        task_id="test_task",
        issued_at=as_of,
        as_of=as_of,
        forecast_date=forecast_date,
        payload=ContinuousForecast(
            point_forecast=point,
            quantiles={
                0.05: point - 4.0,
                0.20: point - 2.0,
                0.50: point,
                0.80: point + 2.0,
                0.95: point + 4.0,
            },
        ),
    )


def _make_result() -> BacktestResult:
    task = ForecastingTask(
        task_id="test_task",
        target_series_id="test_series",
        horizons=[6, 7],
        frequency="MS",
        description="Synthetic monthly trajectory task.",
    )
    spec = BacktestSpec(
        task=task,
        start=datetime(2023, 7, 1),
        end=datetime(2024, 7, 1),
        origin_dates=[datetime(2023, 7, 1), datetime(2024, 7, 1)],
    )
    predictions = [
        _make_prediction(datetime(2023, 7, 1), datetime(2024, 1, 1), 110.0),
        _make_prediction(datetime(2023, 7, 1), datetime(2024, 2, 1), 111.0),
        _make_prediction(datetime(2024, 7, 1), datetime(2025, 1, 1), 120.0),
        _make_prediction(datetime(2024, 7, 1), datetime(2025, 2, 1), 121.0),
    ]
    return BacktestResult(
        spec=spec,
        predictor_id="auto_arima",
        predictions=predictions,
        scores=[1.0, 1.1, 1.2, 1.3],
        mean_score=1.15,
        ran_at=datetime(2024, 8, 1),
    )


def _make_service() -> DataService:
    values = list(range(100, 138))
    df = pd.DataFrame(
        {
            "timestamp": pd.date_range("2022-01-01", periods=len(values), freq="MS"),
            "value": values,
        }
    )
    adapter = MagicMock()
    adapter.fetch.return_value = df
    service = DataService()
    service.register(
        "test_series",
        adapter,
        SeriesMetadata(
            series_id="test_series",
            description="Synthetic CPI",
            source="test",
            units="Index",
            frequency="MS",
        ),
    )
    return service


def test_plot_recent_forecast_trajectories_smoke() -> None:
    """The helper returns one axis per recent origin and labels forecast lines."""
    fig, axes = plot_recent_forecast_trajectories(
        {"auto_arima": {"test_task": _make_result()}},
        task_id="test_task",
        series_id="test_series",
        data_service=_make_service(),
        n_recent=2,
        series_label="Synthetic CPI",
        y_label="CPI (2002=100)",
        labels={"auto_arima": "AutoARIMA"},
    )

    try:
        assert len(axes) == 2
        assert axes[0].get_ylabel() == "CPI (2002=100)"
        assert "Synthetic CPI" in fig._suptitle.get_text()
        assert any(line.get_label() == "AutoARIMA" for line in axes[0].lines)
    finally:
        plt.close(fig)
