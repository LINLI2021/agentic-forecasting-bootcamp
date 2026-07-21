"""Command-line smoke runner for the KPI-history-only vertical slice."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd
from telecom_kpi_forecasting import (
    ForecastRequest,
    HistoryKey,
    KpiHistorySource,
    SeasonalNaivePredictor,
    load_kpi_history,
    run_history_forecast,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source",
        nargs="?",
        type=Path,
        default=KpiHistorySource().path,
        help="KPI-history CSV (default: telecom donnee/kpi.csv)",
    )
    parser.add_argument("--siteid", required=True)
    parser.add_argument("--sector", required=True)
    parser.add_argument("--kpi", required=True)
    parser.add_argument("--origin", required=True, help="Observed forecast-origin day")
    parser.add_argument("--horizon", type=int, default=7)
    parser.add_argument("--duplicate-policy", choices=("error", "mean", "first"), default="error")
    args = parser.parse_args()

    source = KpiHistorySource(args.source, duplicate_policy=args.duplicate_policy)
    frame = load_kpi_history(source)
    request = ForecastRequest(
        key=HistoryKey(args.siteid, args.sector, args.kpi),
        origin=pd.Timestamp(args.origin),
        horizon=args.horizon,
    )
    result = run_history_forecast(frame, request, SeasonalNaivePredictor())
    print(result.predictions.to_string(index=False))


if __name__ == "__main__":
    main()
