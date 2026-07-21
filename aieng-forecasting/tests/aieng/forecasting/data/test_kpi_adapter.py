"""Tests for the local KPI CSV adapter."""

from pathlib import Path

import pandas as pd
import pytest
from aieng.forecasting.data.adapters.kpi import KPIAdapter


def _write_kpi_csv(path: Path) -> None:
    frame = pd.DataFrame(
        {
            "siteid": ["SAAS0001", "SAAS0001", "SAAS0001", "SAAS0001"],
            "sector": ["3", "3", "3", "4"],
            "kpi_name": ["LTE_DL_THPT", "LTE_DL_THPT", "LTE_DL_THPT", "LTE_DL_THPT"],
            "timestamp_hour": [
                "2025-01-01 02:00:00",
                "2025-01-01 00:00:00",
                "2025-01-01 01:00:00",
                "2025-01-01 03:00:00",
            ],
            "kpi_value": ["12.5", "10.0", "not-a-number", "99.0"],
        }
    )
    frame.to_csv(path, index=False)


def test_fetch_filters_one_series_and_returns_canonical_frame(tmp_path: Path) -> None:
    """The adapter returns one site/sector/KPI series in SeriesStore format."""
    csv_path = tmp_path / "kpi.csv"
    _write_kpi_csv(csv_path)

    result = KPIAdapter(
        csv_path,
        series_filter={"siteid": "SAAS0001", "sector": "3", "kpi_name": "LTE_DL_THPT"},
    ).fetch()

    assert result.columns.tolist() == ["timestamp", "value"]
    assert result["timestamp"].tolist() == [
        pd.Timestamp("2025-01-01 00:00:00"),
        pd.Timestamp("2025-01-01 02:00:00"),
    ]
    assert result["value"].tolist() == [10.0, 12.5]


def test_fetch_supports_additional_series_filter_columns(tmp_path: Path) -> None:
    """Additional identity columns can be supplied without changing the constructor."""
    csv_path = tmp_path / "kpi.csv"
    frame = pd.DataFrame(
        {
            "siteid": ["SAAS0001", "SAAS0001"],
            "sector": ["3", "3"],
            "band": ["LTE_B4", "LTE_B7"],
            "kpi_name": ["LTE_DL_THPT", "LTE_DL_THPT"],
            "timestamp_hour": ["2025-01-01 00:00:00", "2025-01-01 00:00:00"],
            "kpi_value": [10.0, 20.0],
        }
    )
    frame.to_csv(csv_path, index=False)

    result = KPIAdapter(
        csv_path,
        series_filter={"siteid": "SAAS0001", "sector": "3", "band": "LTE_B7", "kpi_name": "LTE_DL_THPT"},
    ).fetch()

    assert result["value"].tolist() == [20.0]


def test_fetch_raises_when_series_key_has_no_rows(tmp_path: Path) -> None:
    """A missing site/sector/KPI key should fail with a useful message."""
    csv_path = tmp_path / "kpi.csv"
    _write_kpi_csv(csv_path)

    adapter = KPIAdapter(
        csv_path,
        series_filter={"siteid": "SAAS0002", "sector": "3", "kpi_name": "LTE_DL_THPT"},
    )

    with pytest.raises(RuntimeError, match="No data found for series_filter=.*SAAS0002"):
        adapter.fetch()


def test_constructor_raises_when_csv_is_missing(tmp_path: Path) -> None:
    """Missing input files fail before fetch-time processing."""
    with pytest.raises(FileNotFoundError, match="CSV file not found"):
        KPIAdapter(
            tmp_path / "missing.csv",
            series_filter={"siteid": "SAAS0001", "sector": "3", "kpi_name": "LTE_DL_THPT"},
        )


def test_constructor_raises_when_series_filter_is_empty(tmp_path: Path) -> None:
    """A KPI adapter must identify one source series."""
    csv_path = tmp_path / "kpi.csv"
    _write_kpi_csv(csv_path)

    with pytest.raises(ValueError, match="series_filter must contain"):
        KPIAdapter(csv_path, series_filter={})
