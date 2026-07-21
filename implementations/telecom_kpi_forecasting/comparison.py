"""Rolling-origin comparison for KPI-history-only predictors."""

from __future__ import annotations

from collections.abc import Sequence

import pandas as pd
from telecom_kpi_forecasting.contracts import ForecastRequest, HistoryKey, Predictor
from telecom_kpi_forecasting.evaluation import score_point_forecast
from telecom_kpi_forecasting.pipeline import run_history_forecast


def daily_comparison_origins(
    history: pd.DataFrame,
    key: HistoryKey,
    *,
    horizon: int = 7,
    number_of_origins: int = 14,
) -> list[pd.Timestamp]:
    """Choose the latest complete daily origins for one KPI series."""
    if horizon < 1 or number_of_origins < 1:
        raise ValueError("horizon and number_of_origins must both be positive.")
    mask = (
        (history["siteid"] == key.siteid)
        & (history["sector"] == key.sector)
        & (history["kpi"] == key.kpi)
    )
    timestamps = pd.DatetimeIndex(history.loc[mask, "timestamp_day"].sort_values().unique())
    if timestamps.empty:
        raise ValueError(f"No KPI history exists for {key}.")
    available = set(timestamps)
    candidates: list[pd.Timestamp] = []
    for origin in reversed(timestamps):
        targets = pd.date_range(origin + pd.Timedelta(days=1), periods=horizon, freq="D")
        if all(timestamp in available for timestamp in targets) and (
            not candidates or candidates[-1] - origin >= pd.Timedelta(days=horizon)
        ):
            candidates.append(pd.Timestamp(origin))
        if len(candidates) == number_of_origins:
            break
    if len(candidates) < number_of_origins:
        raise ValueError(f"Only {len(candidates)} complete origins are available; requested {number_of_origins}.")
    return sorted(candidates)


def compare_predictors(
    history: pd.DataFrame,
    keys: Sequence[HistoryKey],
    predictors: Sequence[Predictor],
    *,
    horizon: int = 7,
    number_of_origins: int = 14,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run identical rolling origins and return forecasts plus per-KPI scores."""
    forecast_frames: list[pd.DataFrame] = []
    score_rows: list[dict[str, str | float | int]] = []
    for key in keys:
        origins = daily_comparison_origins(
            history,
            key,
            horizon=horizon,
            number_of_origins=number_of_origins,
        )
        for predictor in predictors:
            method_frames: list[pd.DataFrame] = []
            for origin in origins:
                request = ForecastRequest(key=key, origin=origin, horizon=horizon)
                result = run_history_forecast(history, request, predictor)
                method_frames.append(result.predictions)
            predictions = pd.concat(method_frames, ignore_index=True)
            metrics = score_point_forecast(predictions, history)
            forecast_frames.append(predictions)
            score_rows.append(
                {
                    "siteid": key.siteid,
                    "sector": key.sector,
                    "kpi": key.kpi,
                    "method": predictor.name,
                    "origins": len(origins),
                    "forecast_rows": len(predictions),
                    **metrics,
                }
            )
    forecasts = pd.concat(forecast_frames, ignore_index=True)
    scores = pd.DataFrame(score_rows).sort_values(["kpi", "mae", "method"]).reset_index(drop=True)
    scores["mae_winner"] = scores.groupby(["siteid", "sector", "kpi"])["mae"].transform("min") == scores["mae"]
    return forecasts, scores
