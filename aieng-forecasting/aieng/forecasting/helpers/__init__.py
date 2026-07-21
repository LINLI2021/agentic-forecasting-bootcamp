"""Reusable helper functions for forecasting notebooks and examples."""

from importlib import import_module
from typing import Any

from aieng.forecasting.helpers.forecast_trajectory_plots import (
    DEFAULT_TRAJECTORY_PALETTE,
    plot_recent_forecast_trajectories,
)


_KPI_EXPORTS = {"build_kpi_adapter", "build_series_id", "build_series_metadata"}


def __getattr__(name: str) -> Any:
    if name in _KPI_EXPORTS:
        kpi = import_module("aieng.forecasting.helpers.kpi")
        return getattr(kpi, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "DEFAULT_TRAJECTORY_PALETTE",
    "build_kpi_adapter",
    "build_series_id",
    "build_series_metadata",
    "plot_recent_forecast_trajectories",
]
