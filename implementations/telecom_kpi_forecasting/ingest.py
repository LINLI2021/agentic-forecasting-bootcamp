"""Input adapters restricted to KPI-history data."""

from __future__ import annotations

from pathlib import Path

import pandas as pd
from telecom_kpi_forecasting.contracts import KpiHistorySource
from telecom_kpi_forecasting.validation import canonicalize_kpi_history


def load_kpi_history(source: KpiHistorySource | Path | str | None = None) -> pd.DataFrame:
    """Load canonical KPI history, defaulting to ``donnee/kpi.csv``.

    CSV is the prediction-comparison source. Excel remains supported only as an
    explicit compatibility path and requests exactly ``source.worksheet``.
    """
    if source is None:
        config = KpiHistorySource()
    elif isinstance(source, KpiHistorySource):
        config = source
    else:
        config = KpiHistorySource(Path(source))
    path = Path(config.path)
    if not path.exists():
        raise FileNotFoundError(f"KPI history source does not exist: {path}")

    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm", ".xls"}:
        frame = pd.read_excel(path, sheet_name=config.worksheet)
    elif suffix == ".csv":
        frame = pd.read_csv(path)
    else:
        raise ValueError(f"Unsupported KPI history source {path}; expected Excel or CSV.")
    return canonicalize_kpi_history(frame, duplicate_policy=config.duplicate_policy)
