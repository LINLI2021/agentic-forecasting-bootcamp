"""Stable contracts shared by telecom ingestion, methods, and evaluation."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

import pandas as pd


KPI_HISTORY_COLUMNS: tuple[str, ...] = ("siteid", "sector", "kpi", "timestamp_day", "kpi_value")
DEFAULT_KPI_CSV = Path(__file__).resolve().parent / "donnee" / "kpi.csv"
FORECAST_COLUMNS: tuple[str, ...] = (
    "siteid",
    "sector",
    "kpi",
    "forecast_origin",
    "target_timestamp",
    "lead_day",
    "prediction",
    "method",
)


@dataclass(frozen=True)
class KpiHistorySource:
    """Location and normalization policy for KPI-history data."""

    path: Path = DEFAULT_KPI_CSV
    worksheet: str = "daily_kpi_history"
    duplicate_policy: Literal["error", "mean", "first"] = "error"


@dataclass(frozen=True)
class HistoryKey:
    """One independently forecast KPI time series."""

    siteid: str
    sector: str
    kpi: str


@dataclass(frozen=True)
class ForecastRequest:
    """A cutoff-safe request for one daily KPI trajectory."""

    key: HistoryKey
    origin: pd.Timestamp
    horizon: int = 7


@dataclass(frozen=True)
class ForecastResult:
    """Canonical point-forecast records plus the history used to create them."""

    request: ForecastRequest
    predictions: pd.DataFrame
    history: pd.DataFrame


class Predictor(Protocol):
    """Interface every KPI-history-only forecasting method must implement."""

    @property
    def name(self) -> str:
        """Return the stable method identifier written to forecast records."""

    @property
    def minimum_history(self) -> int:
        """Return the minimum number of daily observations required."""

    def predict(self, history: pd.DataFrame, request: ForecastRequest) -> pd.DataFrame:
        """Return rows matching ``FORECAST_COLUMNS`` for the request."""
