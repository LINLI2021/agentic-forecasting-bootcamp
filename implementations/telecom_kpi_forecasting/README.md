# Telecom KPI forecasting

This folder contains the Phase 1 skeleton for **daily aggregated KPI-history-only**
forecasting. The prediction comparison uses [`donnee/kpi.csv`](donnee/kpi.csv)
as its canonical source. Change events, antenna
configuration, topology, alarms, incidents, and text context are deferred until
their contracts are approved.

For a reuse-first tour of the shared framework and a concrete recommendation on
what to import, subclass, adapt, or retire, see the
[`Telecom code reuse and inheritance guide`](docs/telecom-code-reuse-and-inheritance-guide.html).
For the pre-bootcamp project-management view, meeting agenda, owner model, and
three-week readiness checklist before the Aug. 3-5 build dates, see the
[`Telecom bootcamp preparation meeting plan`](docs/telecom-bootcamp-prep-meeting-plan.html).

## Current forecast contract

- Input series key: `siteid`, `sector`, `kpi`.
- Input time/value fields: `timestamp_day`, `kpi_value`.
- Forecast origin: an observed daily timestamp; predictors receive no rows after it.
- Output: the next 7 daily point predictions, one row per `lead_day`.
- Compared methods: last value and weekly seasonal naive (`season_length=7`).
- First metrics: MAE and RMSE when future actuals are available.

The common output fields are `siteid`, `sector`, `kpi`, `forecast_origin`,
`target_timestamp`, `lead_day`, `prediction`, and `method`. New classic, ML,
LLMP, and agentic methods should implement the `Predictor` protocol and return
that same record shape.

## Layout

```text
telecom_kpi_forecasting/
├── contracts.py       # source, request, predictor, and forecast-result interfaces
├── ingest.py          # CSV-first KPI-history loader
├── validation.py      # five-column typing, keys, duplicates, daily timestamps
├── snapshots.py       # cutoff-safe single-series history view
├── methods.py         # last-value and seasonal-naive implementations
├── comparison.py      # common rolling-origin comparison
├── pipeline.py        # thin snapshot -> predictor vertical slice
├── evaluation.py      # exact-alignment MAE/RMSE scorer
├── 01_kpi_baseline_comparison.ipynb
├── specs/             # Phase 1 configuration example
├── docs/              # planning and use-case documents
└── donnee/            # supplied local source data
```

Tests live in `implementations/tests/telecom_kpi_forecasting/`.

## Class and function relationship to reference code

The table below inventories every class and module-level function in the current
telecom package. **Actual inheritance** means a base class appears in the Python
class declaration. **Protocol implementation** means the class has the required
members but does not subclass the protocol. **Pattern reference** means the code
uses the same architectural idea while remaining telecom-specific.

The telecom predictors currently do **not** inherit the repository's production
[`aieng.forecasting.evaluation.Predictor`](../../aieng-forecasting/aieng/forecasting/evaluation/predictor.py).
That core interface accepts `ForecastingTask` and `ForecastContext` and returns
probabilistic `Prediction` objects. The initial telecom interface accepts a
pandas history frame and returns point-forecast rows. Moving telecom predictors
onto the core interface is a later integration step, not an inheritance
relationship that exists today.

| Telecom symbol | Kind | Actual inheritance or call relationship | Closest reference code | Relationship and difference |
|---|---|---|---|---|
| `KpiHistorySource` | Frozen dataclass | No project base class; generated dataclass methods only | S&P 500 adapter configuration in [`sp500_forecasting/data.py`](../sp500_forecasting/data.py) | Pattern reference. Holds the source path, optional Excel worksheet compatibility, and duplicate policy; it is not a `BaseAdapter`. |
| `HistoryKey` | Frozen dataclass | No project base class | Target/series identifiers used by `ForecastingTask` in [`evaluation/task.py`](../../aieng-forecasting/aieng/forecasting/evaluation/task.py) | Pattern reference. Telecom uses the compound `siteid` + `sector` + `kpi` key rather than one registered series ID. |
| `ForecastRequest` | Frozen dataclass | No project base class | `ForecastingTask` plus `ForecastContext.as_of` in the core evaluation framework | Pattern reference. Combines one telecom series key, forecast origin, and horizon in a small Phase 1 contract. |
| `ForecastResult` | Frozen dataclass | No project base class | `BacktestResult` in [`evaluation/backtest.py`](../../aieng-forecasting/aieng/forecasting/evaluation/backtest.py) | Pattern reference. Carries pandas predictions and the exact cutoff history, not core probabilistic `Prediction` records or aggregate scores. |
| `Predictor` | Protocol class | **Actually inherits `typing.Protocol`** | Core abstract [`Predictor`](../../aieng-forecasting/aieng/forecasting/evaluation/predictor.py) | Local structural interface with `name`, `minimum_history`, and `predict(history, request)`. It does not inherit the core ABC. |
| `Predictor.name` | Protocol property | Required structurally by telecom predictors | Core `Predictor.predictor_id` | Same stable-identifier purpose, different property name. |
| `Predictor.minimum_history` | Protocol property | Required structurally by telecom predictors | Minimum-history checks inside Darts predictors under [`methods/numerical/`](../../aieng-forecasting/aieng/forecasting/methods/numerical/) | Telecom exposes the requirement directly through its local protocol. |
| `Predictor.predict` | Protocol method | Required structurally by telecom predictors | Core `Predictor.predict(task, context)` | Same orchestration seam, but telecom returns a DataFrame of point forecasts rather than `list[Prediction]`. |
| `LastValuePredictor` | Frozen dataclass | **Structurally implements telecom `Predictor`; no declared base class** | Core [`LastValuePredictor`](../../aieng-forecasting/aieng/forecasting/methods/baselines/naive.py) | Algorithm reference: both repeat the last observation. The core version subclasses the core ABC and emits quantiles; telecom emits the common point-forecast table. |
| `LastValuePredictor.name`, `.minimum_history`, `.predict()` | Properties/method | Called through the local `Predictor` contract | Core naive predictor's `predictor_id` and `predict()` | Telecom-specific implementation of the local interface. |
| `SeasonalNaivePredictor` | Frozen dataclass | **Structurally implements telecom `Predictor`; no declared base class** | Darts/classical numerical method patterns in [`methods/numerical/`](../../aieng-forecasting/aieng/forecasting/methods/numerical/) | Pattern reference. Repeats the last weekly cycle directly in pandas across the requested horizon; it does not subclass a Darts model or core predictor. |
| `SeasonalNaivePredictor.name`, `.minimum_history`, `.predict()` | Properties/method | Called through the local `Predictor` contract | Same numerical predictor interface family | Produces the same telecom forecast columns as last value so comparison code remains method-agnostic. |
| `_build_forecast_frame()` | Private function | Called by both telecom predictor classes | Construction of flat prediction rows in Food Price [`analysis.py`](../food_price_forecasting/analysis.py) | Pattern reference. Centralizes the telecom point-forecast schema and avoids method-specific output shapes. |
| `load_kpi_history()` | Function | Calls `canonicalize_kpi_history()` | Data builders/adapters in Food Price and S&P 500 `data.py` modules | Pattern reference. CSV-first local ingestion; it does not register a core `DataService`. |
| `canonicalize_kpi_history()` | Function | Called by `load_kpi_history()` | Leak-safe transformation and validation helpers in [`sp500_forecasting/data.py`](../sp500_forecasting/data.py) | Pattern reference. Enforces the five-column telecom schema, types, daily timestamps, and explicit duplicate policy. |
| `history_as_of()` | Function | Called by `run_history_forecast()` | Cutoff filtering supplied by core `ForecastContext` | Semantic equivalent, not inheritance. It filters one telecom series through the requested origin and rejects an unobserved origin. |
| `run_history_forecast()` | Function | Calls `history_as_of()`, then the protocol's `predict()` | Core `run_eval_loop()`/`backtest()` orchestration in [`evaluation/backtest.py`](../../aieng-forecasting/aieng/forecasting/evaluation/backtest.py) | Thin telecom orchestration seam. It does not use the core `DataService`, task specs, or probabilistic evaluator yet. |
| `daily_comparison_origins()` | Function | Called by `compare_predictors()` | Core `_compute_origins()` and `BacktestSpec.origins()` in [`evaluation/backtest.py`](../../aieng-forecasting/aieng/forecasting/evaluation/backtest.py) | Adapted pattern. Selects latest complete, daily-spaced origins directly from each KPI's observed CSV timestamps. |
| `compare_predictors()` | Function | Calls `daily_comparison_origins()`, `run_history_forecast()`, and `score_point_forecast()` | Core `backtest()` plus S&P 500 [`build_leaderboard()`](../sp500_forecasting/leaderboard.py) | Adapted comparison pipeline. Guarantees identical origins for both telecom baselines and returns forecast and score DataFrames. |
| `score_point_forecast()` | Function | Called by `compare_predictors()` | Core scoring functions in [`evaluation/backtest.py`](../../aieng-forecasting/aieng/forecasting/evaluation/backtest.py) and use-case analysis helpers | Pattern reference. Computes point MAE/RMSE; it does not yet compute the core probabilistic CRPS. |
| `main()` | CLI function | Calls `load_kpi_history()` and `run_history_forecast()` | Runnable scripts/notebook entry points across the reference implementations | Telecom-only command-line smoke entry point; no inheritance. |

In short, the current implementation **reuses repository architecture concepts**
(cutoff-safe context, predictor interchangeability, rolling origins, common
outputs, and scoring), but the only literal class inheritance is
`telecom_kpi_forecasting.contracts.Predictor(Protocol)`. The predictor classes
implement that protocol by structure.

## Run the comparison notebook

Open `01_kpi_baseline_comparison.ipynb` with the repository `.venv` kernel. It:

1. loads and validates `donnee/kpi.csv`;
2. selects 14 identical, non-overlapping weekly origins for every KPI;
3. generates 7-day daily last-value and seasonal-naive forecasts;
4. reports MAE and RMSE separately by KPI; and
5. plots both methods against one actual 7-day daily KPI path.

## Run one smoke forecast

From the repository root:

```powershell
uv run python -m telecom_kpi_forecasting `
  --siteid SAAS0001 --sector 3 --kpi LTE_DL_THPT `
  --origin "2025-11-29 23:00" --duplicate-policy mean
```

The duplicate policy is explicit. The supplied CSV contains two local
`2025-11-02 01:00` rows per KPI at the fall daylight-saving transition but does
not include a timezone or UTC offset. The smoke spec uses `mean` temporarily so
the vertical slice runs; production ingestion should preserve both instants
after the source supplies unambiguous timezone/offset data.

Run focused tests with:

```powershell
uv run pytest implementations/tests/telecom_kpi_forecasting -q
```

## Deferred inputs

ML-ready CSV header templates for the Excel workbook worksheets live under
[`donnee/ml_covariate_templates/`](donnee/ml_covariate_templates/). They define
the proposed feature columns for future event-conditioned LightGBM/Darts
training data, including lagged KPI features, antenna configuration deltas,
topology features, alarm flags, and data-dictionary metadata.

No current prediction-comparison code reads these workbook worksheets:

- `change_event`
- `antenna_config_before_after`
- `topology_neighbors`
- `alarms_incidents`

They will be introduced later through separate typed interfaces and explicit
with/without-covariate comparisons. Until then, this implementation supports
ordinary daily rolling-origin KPI forecasting, not event-conditioned or causal claims.
