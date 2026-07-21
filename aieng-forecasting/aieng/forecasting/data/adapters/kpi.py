"""Local KPI CSV adapter for the SeriesStore."""

from collections.abc import Mapping
from pathlib import Path

import pandas as pd
from aieng.forecasting.data.adapters.base import BaseAdapter


class KPIAdapter(BaseAdapter):
    """Adapter for loading KPI data from a CSV file.

    Each KPI adapter instance represents one KPI series. ``series_filter``
    selects that series from a KPI table, while ``timestamp`` and ``value``
    identify the source columns to normalize into the canonical format expected
    by the SeriesStore.

    The returned DataFrame contains:

    - ``timestamp`` (datetime): observation time / reference period.
    - ``value`` (float): the observed quantity.

    Parameters
    ----------
    file_path : str or Path
        Path to the CSV file containing the KPI data.
    series_filter : Mapping[str, object]
        Column-value pairs that identify one KPI series, e.g.
        ``{"siteid": "SAAS0001", "sector": "3", "kpi_name": "LTE_DL_THPT"}``.
    timestamp : str
        Source timestamp column. Defaults to ``"timestamp_hour"``.
    value : str
        Source value column. Defaults to ``"kpi_value"``.
    """

    def __init__(
        self,
        file_path: str | Path,
        series_filter: Mapping[str, object],
        *,
        timestamp: str = "timestamp_hour",
        value: str = "kpi_value",
    ) -> None:
        if not series_filter:
            raise ValueError("series_filter must contain at least one column-value pair.")

        self._file_path = Path(file_path)
        self._series_filter = dict(series_filter)
        self._timestamp = timestamp
        self._value = value

        if not self._file_path.exists():
            raise FileNotFoundError(f"CSV file not found: {self._file_path}")

    @property
    def series_filter(self) -> dict[str, object]:
        """Return the column-value pairs that identify this KPI series."""
        return dict(self._series_filter)

    def fetch(self) -> pd.DataFrame:
        """Fetch the KPI series from the CSV file and return it in canonical format.

        Returns
        -------
        pd.DataFrame
            DataFrame with columns ``timestamp`` (datetime64) and ``value``
            (float64). Rows are sorted ascending by ``timestamp``.

        Raises
        ------
        RuntimeError
            If the fetch fails (e.g., file read error, missing data, etc.).
        """
        try:
            raw = pd.read_csv(self._file_path)

            required_columns = set(self._series_filter) | {self._timestamp, self._value}
            missing = sorted(required_columns - set(raw.columns))
            if missing:
                raise ValueError(f"KPI CSV is missing required columns: {missing}")

            filtered = raw.copy()
            for column, expected in self._series_filter.items():
                filtered = filtered[filtered[column].astype("string").str.strip() == str(expected).strip()]

            if filtered.empty:
                raise ValueError(f"No data found for series_filter={self._series_filter}")

            result = pd.DataFrame(
                {
                    "timestamp": pd.to_datetime(filtered[self._timestamp], errors="coerce"),
                    "value": pd.to_numeric(filtered[self._value], errors="coerce"),
                }
            )

            result = result.dropna(subset=["timestamp", "value"]).sort_values("timestamp").reset_index(drop=True)
            if result.empty:
                raise ValueError(f"No valid timestamp/value rows found for series_filter={self._series_filter}")
            return result

        except Exception as exc:
            raise RuntimeError(f"Failed to fetch KPI data from {self._file_path}: {exc}") from exc
