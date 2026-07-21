"""Matplotlib helpers for plotting recent continuous forecast trajectories."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timezone

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from aieng.forecasting.data.service import DataService
from aieng.forecasting.evaluation.backtest import BacktestResult
from aieng.forecasting.evaluation.prediction import ContinuousForecast
from matplotlib.axes import Axes
from matplotlib.figure import Figure


DEFAULT_TRAJECTORY_PALETTE: list[str] = ["#7f7f7f", "#1f77b4", "#2ca02c", "#d62728", "#9467bd"]
"""Default colours for forecast trajectory plots."""


def _resolve_colors(predictors: Sequence[str], colors: dict[str, str] | None) -> dict[str, str]:
    resolved: dict[str, str] = dict(colors or {})
    next_idx = 0
    for predictor_id in predictors:
        if predictor_id in resolved:
            continue
        resolved[predictor_id] = DEFAULT_TRAJECTORY_PALETTE[next_idx % len(DEFAULT_TRAJECTORY_PALETTE)]
        next_idx += 1
    return resolved


def _resolve_labels(predictors: Sequence[str], labels: dict[str, str] | None) -> dict[str, str]:
    return {predictor_id: (labels or {}).get(predictor_id, predictor_id) for predictor_id in predictors}


def _recent_origins(result: BacktestResult, n_recent: int) -> list[datetime]:
    if n_recent < 1:
        raise ValueError(f"n_recent must be at least 1, got {n_recent}.")
    origins = sorted({prediction.as_of for prediction in result.predictions})
    if not origins:
        raise ValueError("Cannot plot forecast trajectories because the sample result has no predictions.")
    return origins[-n_recent:]


def _prediction_quantiles(prediction: object, quantile: float) -> float:
    payload = getattr(prediction, "payload", None)
    if not isinstance(payload, ContinuousForecast):
        raise TypeError(
            f"plot_recent_forecast_trajectories only supports continuous forecasts; got {type(payload).__name__}."
        )
    try:
        return float(payload.quantiles[quantile])
    except KeyError as exc:
        raise ValueError(
            f"Prediction from '{getattr(prediction, 'predictor_id', '<unknown>')}' is missing "
            f"required quantile {quantile:g}."
        ) from exc


def _months_between(start: pd.Timestamp, end: pd.Timestamp) -> int:
    return (end.year - start.year) * 12 + (end.month - start.month)


def plot_recent_forecast_trajectories(
    results_by_predictor: dict[str, dict[str, BacktestResult]],
    *,
    task_id: str,
    series_id: str,
    data_service: DataService,
    n_recent: int = 3,
    history_months: int = 24,
    title: str | None = None,
    series_label: str | None = None,
    y_label: str = "Value",
    colors: dict[str, str] | None = None,
    labels: dict[str, str] | None = None,
    quantile_bands: Sequence[tuple[float, float, float]] = ((0.05, 0.95, 0.12), (0.20, 0.80, 0.22)),
    forecast_year_label: str = "forecast Y+1",
) -> tuple[Figure, list[Axes]]:
    """Draw observed history, future actuals, and forecast fan trajectories.

    The input shape matches cached multi-backtest results:
    ``predictor_id -> {task_id -> BacktestResult}``. Each subplot is anchored
    on one recent forecast origin.
    """
    if not results_by_predictor:
        raise ValueError("results_by_predictor must contain at least one predictor.")
    missing_task = [
        predictor_id for predictor_id, task_results in results_by_predictor.items() if task_id not in task_results
    ]
    if missing_task:
        raise ValueError(f"task_id {task_id!r} is missing for predictor(s): {', '.join(missing_task)}")
    if history_months < 1:
        raise ValueError(f"history_months must be at least 1, got {history_months}.")

    predictor_ids = list(results_by_predictor.keys())
    color_map = _resolve_colors(predictor_ids, colors)
    label_map = _resolve_labels(predictor_ids, labels)
    sample_result = results_by_predictor[predictor_ids[0]][task_id]
    recent_origins = _recent_origins(sample_result, n_recent)

    fig, axes_obj = plt.subplots(len(recent_origins), 1, figsize=(13, 3.8 * len(recent_origins)), sharex=False)
    axes: list[Axes] = [axes_obj] if len(recent_origins) == 1 else list(axes_obj)

    as_of = datetime.now(tz=timezone.utc).replace(tzinfo=None)
    actual_df = data_service.get_series(series_id, as_of=as_of).copy()
    actual_df["timestamp"] = pd.to_datetime(actual_df["timestamp"])

    for ax, origin in zip(axes, recent_origins, strict=True):
        origin_ts = pd.Timestamp(origin)
        hist_start = origin_ts - pd.DateOffset(months=history_months)
        hist = actual_df[(actual_df["timestamp"] >= hist_start) & (actual_df["timestamp"] <= origin_ts)]
        ax.plot(hist["timestamp"], hist["value"], color="k", linewidth=1.8, label="Observed", zorder=5)

        max_horizon = 0
        for task_results in results_by_predictor.values():
            for prediction in task_results[task_id].predictions:
                if prediction.as_of == origin:
                    max_horizon = max(max_horizon, _months_between(origin_ts, pd.Timestamp(prediction.forecast_date)))

        traj_end = origin_ts + pd.DateOffset(months=max_horizon + 1)
        fut_actual = actual_df[(actual_df["timestamp"] > origin_ts) & (actual_df["timestamp"] <= traj_end)]
        ax.plot(
            fut_actual["timestamp"],
            fut_actual["value"],
            color="k",
            linewidth=1.8,
            linestyle="--",
            alpha=0.6,
            zorder=4,
        )

        for predictor_id, task_results in results_by_predictor.items():
            preds = sorted(
                (prediction for prediction in task_results[task_id].predictions if prediction.as_of == origin),
                key=lambda prediction: prediction.forecast_date,
            )
            if not preds:
                continue
            dates = np.array([pd.Timestamp(prediction.forecast_date) for prediction in preds])
            medians = np.array([float(prediction.payload.point_forecast) for prediction in preds], dtype=float)
            color = color_map[predictor_id]

            for low_q, high_q, alpha in quantile_bands:
                lows = np.array([_prediction_quantiles(prediction, low_q) for prediction in preds], dtype=float)
                highs = np.array([_prediction_quantiles(prediction, high_q) for prediction in preds], dtype=float)
                ax.fill_between(dates, lows, highs, alpha=alpha, color=color)
            ax.plot(dates, medians, color=color, linewidth=1.6, label=label_map[predictor_id])

        ax.axvline(origin_ts, color="navy", linewidth=1.2, linestyle=":", alpha=0.7)
        ax.set_title(f"Origin: {origin_ts.date()}  (-> {forecast_year_label} = {origin_ts.year + 1})", fontsize=10)
        ax.set_ylabel(y_label, fontsize=9)
        ax.grid(axis="y", alpha=0.3)
        ax.legend(fontsize=8, loc="upper left")

    resolved_label = series_label or series_id
    resolved_title = (
        title or f"{resolved_label} ({series_id}) - forecast trajectories, {len(recent_origins)} most recent origins"
    )
    fig.suptitle(resolved_title, fontsize=11, y=1.01)
    fig.tight_layout()
    return fig, axes


__all__ = ["DEFAULT_TRAJECTORY_PALETTE", "plot_recent_forecast_trajectories"]
