# Architecture

## Layers

| Layer | Package / folder | Responsibility | Depends on |
|---|---|---|---|
| Presentation | `frontend/` (Streamlit) | Pages, charts, user input. No calculation. | API over HTTP only |
| API | `src/demandpilot/api/` | Validation of requests (Pydantic), error mapping, routing. No business logic. | Library |
| Data | `src/demandpilot/data/` | Load CSV, validate schema, build daily series, M5 conversion | pandas |
| Forecasting | `src/demandpilot/forecasting/` | Models behind one interface, validation, model selection | Data layer, statsmodels |
| Analytics | `src/demandpilot/analytics/` | Summaries, trends, seasonality, demand changes, stock-risk heuristics | Data layer |
| Agent | `src/demandpilot/agent/` | Tool functions, intent routing, answer templates, optional LLM wording | Forecasting, analytics |
| Config / utils | `config.py`, `exceptions.py`, `utils/` | Settings from environment, domain errors, logging | - |

Dependencies point downwards only: the forecasting engine knows nothing about FastAPI or Streamlit.

## Forecasting pipeline

1. `forecast_pair` builds the daily series of a store/product selection (`None` = aggregate over all).
2. If fewer than `min_history_days` (default 28) observed days exist, the **fallback** runs: average product of the same category in the
   same store, else of the store; scaled to the product's own recent level when at least 3 days overlap; otherwise a clear
   `insufficient_history` error. The result carries a `LIMITED HISTORY` warning and a `fallback` object.
3. Missing days are interpolated linearly and reported (`n_missing_filled`).
4. Every candidate model is evaluated by **rolling-origin validation** (up to 3 consecutive windows, each trained only on the past).
   Models that lack history are *skipped with a reason*, never crash the request.
5. Selection: lowest pooled validation WAPE; MAE if WAPE is undefined. A more complex model must beat the simplest near-best one by
   more than a tolerance (2%) to be chosen.
6. The selected model is refitted on all history and predicts the horizon. Predictions are clipped at 0.
7. The result contains forecast, metrics, comparison table, backtest (actual vs predicted), warnings. `uncertainty` is always `null`.

## Adding a model

Subclass `Forecaster` (`forecasting/base.py`): set `name`, implement `min_history`, `fit(y)`, `predict(horizon)`, then add the class to
`default_candidates()` in `forecasting/models.py` (ordered simplest to most complex). Nothing else changes: API, frontend and tests pick it up.
Add a unit test in `tests/test_forecasting.py`. Good next candidates: Croston/SBA for intermittent demand, a gradient-boosting regressor
using promotion/holiday/price features (this is when to add scikit-learn).

## Assistant design

`AgentTools` exposes `get_sales_summary`, `get_forecast`, `get_forecast_metrics`, `get_top_products`, `get_top_stores`,
`get_demand_changes`, `get_inventory_risks`. `ExplanationService` detects the intent and entities, calls tools, and writes the answer
from templates using the returned numbers. Unknown product/store ids are refused, never guessed.
If `ANTHROPIC_API_KEY` is set and the `anthropic` package is installed, the LLM may only *rephrase* the deterministic answer; the
rewrite is discarded if it contains a number absent from the computed facts. Replace the provider by implementing `LLMProvider.complete`.

## Error handling

Domain exceptions (`exceptions.py`) map to HTTP status: not found 404, invalid request 400/422, insufficient history 422, data problem 503.
Unexpected exceptions are logged server-side and return a generic 500 message.
