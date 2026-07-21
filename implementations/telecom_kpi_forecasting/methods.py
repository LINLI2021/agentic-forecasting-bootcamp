"""KPI-history-only predictor implementations."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from telecom_kpi_forecasting.contracts import FORECAST_COLUMNS, ForecastRequest


def _build_forecast_frame(
    request: ForecastRequest,
    predictions: list[float],
    method: str,
) -> pd.DataFrame:
    """Build the common point-forecast record shape."""
    targets = pd.date_range(request.origin + pd.Timedelta(days=1), periods=request.horizon, freq="D")
    key = request.key
    out = pd.DataFrame(
        {
            "siteid": key.siteid,
            "sector": key.sector,
            "kpi": key.kpi,
            "forecast_origin": request.origin,
            "target_timestamp": targets,
            "lead_day": range(1, request.horizon + 1),
            "prediction": predictions,
            "method": method,
        }
    )
    return out.loc[:, list(FORECAST_COLUMNS)]


@dataclass(frozen=True)
class LastValuePredictor:
    """Repeat the most recent observed KPI value for every lead day."""

    @property
    def name(self) -> str:
        return "last_value"

    @property
    def minimum_history(self) -> int:
        return 1

    def predict(self, history: pd.DataFrame, request: ForecastRequest) -> pd.DataFrame:
        if request.horizon < 1:
            raise ValueError("Forecast horizon must be at least 1 day.")
        if history.empty:
            raise ValueError("last_value requires at least one history row.")
        if history.iloc[-1]["timestamp_day"] != request.origin:
            raise ValueError("History must end exactly at the forecast origin.")
        value = float(history.iloc[-1]["kpi_value"])
        return _build_forecast_frame(request, [value] * request.horizon, self.name)


@dataclass(frozen=True)
class SeasonalNaivePredictor:
    """Repeat observations from the previous weekly cycle."""

    season_length: int = 7

    @property
    def name(self) -> str:
        return f"seasonal_naive_{self.season_length}d"

    @property
    def minimum_history(self) -> int:
        return self.season_length

    def predict(self, history: pd.DataFrame, request: ForecastRequest) -> pd.DataFrame:
        if request.horizon < 1:
            raise ValueError("Forecast horizon must be at least 1 day.")
        if len(history) < self.minimum_history:
            raise ValueError(f"{self.name} requires at least {self.minimum_history} history rows; got {len(history)}.")
        if history.iloc[-1]["timestamp_day"] != request.origin:
            raise ValueError("History must end exactly at the forecast origin.")

        seasonal_values = history["kpi_value"].iloc[-self.season_length :].to_numpy()
        predictions = [float(seasonal_values[index % self.season_length]) for index in range(request.horizon)]
        return _build_forecast_frame(request, predictions, self.name)
