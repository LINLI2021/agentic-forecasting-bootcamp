
from collections.abc import Mapping
from aieng.forecasting.data import KPIAdapter, ForecastContext
from aieng.forecasting.data.models import SeriesMetadata
from aieng.forecasting.evaluation import  ForecastingTask, BacktestSpec

def build_series_id(series_filter: dict[str, object]) -> str:
    return "|".join(f"{key}={value}" for key, value in series_filter.items())

def build_series_metadata(
    series_filter: Mapping[str, object],
    *,
    description: str,
    source: str = "kpi_data.csv",
    units: str,
    frequency: str = "h",
    table_id: str | None = None,
) -> SeriesMetadata:
    return SeriesMetadata(
        series_id=build_series_id(series_filter),
        description=description,
        source=source,
        units=units,
        frequency=frequency,
        table_id=table_id,
    )

def build_kpi_adapter(
    file_path : str,
    series_filter: Mapping[str, object],
    timestamp: str = "timestamp_hour",
    value: str = "kpi_value"
) :
    return KPIAdapter(
        file_path=file_path,
        series_filter=series_filter,
        timestamp=timestamp,
        value=value
    )

def build_kpi_task(
    task_id: str,
    task_series_id: str,
    horizons: list[int],
    frequency: str,
    description: str,
    payload_type: str = "continuous",
    resolution_fn: str = "observed_value_at_resolution_timestamp"
    
        
):
    return ForecastingTask(
        task_id=task_id,
        target_series_id=task_series_id,
        horizons=horizons,
        frequency=frequency,
        description=description,
        payload_type=payload_type,
        resolution_fn=resolution_fn
    )


