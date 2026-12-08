# DemandPilot AI

AI-assisted **demand forecasting** for retail planning: analyse historical sales, forecast demand per store and product,
measure forecast quality, flag items needing attention and ask an assistant that answers **only from calculated results**.

> University project (4 weeks, team of two). It supports decisions; it never places purchase or production orders.
> **Data notice:** the bundled dataset is **synthetic** (see [data/README.md](data/README.md)). The real M5 dataset is not included.

## Problem statement

Production, purchasing and inventory decisions are often based on past sales viewed in spreadsheets and on intuition, which leads to
overstock, shortages, waste and poor planning. DemandPilot AI analyses sales history, forecasts demand, evaluates how reliable
the forecast is and explains it in business language.

## Objectives

1. Analyse historical sales (totals, averages, extremes, missing values, trends, weekly pattern).
2. Forecast demand for a selected store and product over a configurable horizon (1-90 days).
3. Compare simple models and select one on **chronological validation**, not on complexity.
4. Measure quality with MAE, RMSE and WAPE (MAPE only on days with sales).
5. Surface demand changes and *estimated* stock risks, clearly separated from confirmed shortages.
6. Provide an assistant whose answers use real computed values; it works without any LLM API key.

## Main features

| Feature | Where | Status |
|---|---|---|
| F1 Sales analysis (summary, history, top products/stores, trends) | API `/sales/*`, page *Ventes* | Implemented |
| F2 Forecasting: naive, moving average, seasonal naive, seasonal average, Holt-Winters exponential smoothing; model selection by validation; short-history handling; new-product fallback | `src/demandpilot/forecasting`, `POST /forecasts`, page *Prévisions* | Implemented |
| F3 Evaluation: MAE, RMSE, WAPE, MAPE, rolling-origin validation, actual vs predicted, error analysis | `GET /forecasts/metrics`, page *Fiabilité* | Implemented |
| F4 Insights: demand increase/decline, estimated stock risk, attention list | `/insights/*` | Implemented (heuristics, not probabilistic) |
| F5 Assistant with tool functions and deterministic answers | `POST /agent/chat`, page *Assistant* | Implemented; optional Google Gemini wording falls back to deterministic answers |

## Architecture

```mermaid
flowchart LR
    user["Business user"]
    ui["Streamlit frontend"]
    api["FastAPI backend"]
    subgraph lib["demandpilot Python library"]
        data["Data processing: loader, validator, preprocessing"]
        fc["Forecasting engine: baselines + exponential smoothing"]
        ev["Evaluation engine: MAE, RMSE, WAPE, chronological validation"]
        ins["Insights: demand changes, estimated stock risk"]
        ag["Assistant: tool functions + answer templates"]
    end
    ds[("CSV datasets: synthetic sample or converted M5")]
    llm["Optional LLM provider"]
    user --> ui
    ui -->|"HTTP JSON"| api
    api --> data
    api --> fc
    api --> ins
    api --> ag
    data --> ds
    fc --> ev
    ag --> fc
    ag --> ins
    ag -.->|"optional wording only"| llm
```

The frontend only talks to the API. Routes contain no business logic: they call the library. More detail in [docs/architecture.md](docs/architecture.md).

## Tech stack

Python 3.11+, pandas, NumPy, statsmodels (Holt-Winters), FastAPI + Pydantic, Streamlit + Plotly, httpx, Google GenAI SDK (Gemini wording), pytest, Docker / Docker Compose, GitHub Actions.

Not used yet (deliberately): **SQLite** (data is read from CSV; nothing needs persistence in the MVP) and **scikit-learn**
(no ML regressor is implemented; the `Forecaster` interface makes adding one a single class). They can be added when a task needs them.

## Dataset

Default: synthetic sample in `data/sample/` (3 stores, 7 products, 365 days, zero-sales days, promotions, holidays).
Real data: M5 Forecasting - Accuracy (Kaggle, login required). Step-by-step conversion in [data/README.md](data/README.md).

## Installation (Windows PowerShell)

```powershell
git clone https://github.com/<owner>/demandpilot-ai.git
cd demandpilot-ai
powershell -ExecutionPolicy Bypass -File scripts\setup_project.ps1     # venv + dependencies + checks
```

Manual alternative:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1        # if blocked: Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
pip install -r requirements.txt   # also installs the project in editable mode
```

macOS / Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`.

## Running locally

```powershell
# Terminal 1 - API (docs at http://127.0.0.1:8000/docs)
uvicorn demandpilot.api.main:app --reload

# Terminal 2 - frontend (http://localhost:8501)
streamlit run frontend/app.py
```

Or both at once: `powershell -File scripts\run_app.ps1`.
Quick command-line check without any server: `python scripts/sales_analysis_demo.py --store CA_1 --product FOODS_1_001 --horizon 14`.

Configuration is read from environment variables / `.env` (copy `.env.example`). No key is required. To enable optional Gemini wording, add a `GEMINI_API_KEY` from Google AI Studio to `.env`; the assistant sends its question, calculated facts, and deterministic draft to Gemini for rewording. If the API is unavailable or returns ungrounded numbers, the deterministic draft is kept.

For a reproducible multi-series comparison on the normalized M5 extract, run `python scripts/evaluate_m5.py --sales data/processed/sales_m5.csv`. By default it backtests the five highest-volume products in each store and writes per-series and model-summary CSV reports to `reports/`. The feature-based price scenario on the Forecasts page is an observational association, not a causal estimate; planned promotion and event effects are also historical scenario adjustments, not model inputs.

See [the M5 backtest protocol and results](docs/evaluation-m5.md) for the measured multi-series comparison and its limits.

## Running with Docker

```powershell
docker compose up --build        # API on :8000, frontend on :8501
```

> The Docker setup has not been executed in the environment where this repository was generated (no Docker available). Verify it on your machine (task T22).

## API documentation

Interactive docs: `http://127.0.0.1:8000/docs`. Errors always use `{"error": {"code": "...", "message": "..."}}`; stack traces are never returned.

| Method | Path | Purpose |
|---|---|---|
| GET | `/` | API identity and data source label |
| GET | `/health` | Status, number of rows, data source (synthetic or not), LLM enabled |
| GET | `/sales/summary?store_id&product_id` | Totals, mean, min, max, missing days, trend, weekday profile |
| GET | `/sales/products?store_id` | Product ids |
| GET | `/sales/stores` | Store ids |
| GET | `/sales/history?store_id&product_id&start&end` | Daily history (missing days are `null`) |
| GET | `/sales/top-products`, `/sales/top-stores` | Rankings |
| GET | `/insights/demand-changes`, `/insights/inventory-risks` | Trends and estimated stock risks |
| POST | `/forecasts` | `{store_id, product_id, horizon}` -> forecast, selected model, metrics, comparison, backtest, warnings |
| GET | `/forecasts/metrics?store_id&product_id&horizon` | MAE/RMSE/WAPE, model comparison, actual vs predicted |
| POST | `/agent/chat` | `{message, store_id?, product_id?}` -> answer, intent, tools used |

Omit `store_id` / `product_id` to aggregate over all stores / products.

## Testing

```powershell
pytest
```

105 tests, offline and deterministic (no external API): data loading/validation, missing values, aggregation, naive / moving average /
seasonal models, horizon, metrics (including WAPE with zero total sales), insufficient history, fallback, API health and forecast endpoints,
assistant intents and LLM safety guard. CI runs them on every push and pull request (`.github/workflows/tests.yml`).

## How two people collaborate on GitHub

1. `main` is always working and protected: no direct pushes, pull request required, CI must pass.
2. One feature branch per task, named after the module: `feature/data-pipeline`, `feature/forecasting`, `feature/api`, `feature/dashboard`, `feature/agent`, `docs/week1`, `fix/<short-name>`.
3. Open a pull request using the template, link the issue (`Closes #n`), ask your teammate for review, then **squash and merge**.
4. Keep PRs small (1-2 days of work). Pull `main` before starting a task: `git switch main; git pull; git switch -c feature/<name>`.
5. Modules are separated so you rarely edit the same file: forecasting (`forecasting/`, `analytics/`) vs API/frontend (`api/`, `frontend/`) vs assistant (`agent/`).

Full guide, proposed issues (with usernames) and how to create them manually: [docs/github-workflow.md](docs/github-workflow.md).

## Team

| Student | GitHub |
|---|---|
| Amal Igoulalen | [@Amaligoulalen](https://github.com/Amaligoulalen) |
| Siham Bouharfe | [@Siham-Bouharfe](https://github.com/Siham-Bouharfe) |

## Project roadmap

Week 1 documentation, dataset and first analysis; week 2 forecasting, evaluation, API; week 3 Streamlit, assistant, Docker; week 4 tests,
evaluation on real data, documentation, deployment, presentation. Details: [docs/project-roadmap.md](docs/project-roadmap.md) and
[docs/semaine1/4-pipeline.md](docs/semaine1/4-pipeline.md).

## Screenshots

Placeholders until screenshots are taken (save them in `docs/semaine1/img/`):

| Ventes | Prévisions |
|---|---|
| _screenshot to add: `img/overview.png`_ | _screenshot to add: `img/forecasts.png`_ |
| **Fiabilité** | **Assistant** |
| _screenshot to add: `img/performance.png`_ | _screenshot to add: `img/assistant.png`_ |

## Known limitations

* The Forecasts page shows a **rough empirical error range** based on the 80th percentile of absolute chronological backtest errors. It is not a calibrated prediction interval and does not guarantee coverage.
* Baseline models do not use future promotions, prices or events as inputs; historical calendar effects are also shown descriptively.
* The Forecasts page supports optional promotion and holiday/event what-if scenarios using their historical average uplift. These adjustments are transparent heuristics applied after the baseline model, not causal estimates or model inputs.
* Stock risk = estimate from the last 14 days of demand and an optional stock snapshot; it is not a stock-out probability.
* Synthetic data by default; accuracy numbers on it are not representative of real retail data.
* Gemini only rewords assistant answers; it does not calculate demand forecasts. Its API call and Docker setup need to be verified in the local environment.
