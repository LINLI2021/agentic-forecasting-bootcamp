# aieng-forecasting

The core library for Agentic Forecasting.

This package provides the stable infrastructure used across all reference implementations:

- Data adapters, series storage, and cutoff-scoped forecast contexts.
- Forecasting task and prediction payload models.
- Backtesting, evaluation, scoring, and artifact helpers.
- Reusable reference predictors under `aieng.forecasting.methods`.
- Notebook-friendly helper plots, including recent-origin continuous forecast
  trajectory fans under `aieng.forecasting.helpers`.
- Langfuse / OpenTelemetry tracing bootstrap in `aieng.forecasting.langfuse_tracing`.

Current data adapters cover StatCan tables, FRED series, local KPI CSV files,
and daily yfinance market series.

## Install

Base install:

```bash
pip install aieng-forecasting
```

Optional capability extras:

```bash
pip install "aieng-forecasting[numerical]"
pip install "aieng-forecasting[llm]"
pip install "aieng-forecasting[agentic]"
```

Current extras:

- `numerical` — Darts-based numerical predictors and related model dependencies
- `llm` — LiteLLM-based LLM-process predictors; Langfuse tracing via `langfuse_otel`
- `agentic` — Google ADK runner (`AdkTextRunner`), generic agent factory (`build_adk_agent`), Track 1 predictor wrapper (`AgentPredictor`), structured agent output schemas, E2B code interpreter, and Langfuse / OpenInference tracing

Agentic HTTP calls can use a corporate outbound proxy by setting
`WEB_PROXY_URL`. `build_adk_agent` maps it to the standard HTTP(S) proxy
variables automatically; set `WEB_PROXY_MODE=false` to disable it or `auto` to
apply it only when the proxy hostname resolves. See
[`planning-docs/vector-llm-proxy.md`](../planning-docs/vector-llm-proxy.md#required-environment-variables).

> **E2B setup:** the `agentic` extra requires a one-time sandbox image build.
> See [Build the E2B sandbox image](../README.md#build-the-e2b-sandbox-image-agentic-implementations-only) in the root README.

Use-case notebooks and task-specific configuration live in `../implementations`.

For the reusable method catalog, see [`aieng/forecasting/methods/README.md`](aieng/forecasting/methods/README.md). For architecture principles and extension ideas, see `../planning-docs/roadmap.md`.
