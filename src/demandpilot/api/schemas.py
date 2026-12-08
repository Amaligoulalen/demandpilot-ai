"""Pydantic request and response schemas of the public API."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class RootResponse(BaseModel):
    name: str
    version: str
    docs_url: str
    data_source: str


class HealthResponse(BaseModel):
    status: str = Field(description="'ok' when the dataset is loaded, otherwise 'degraded'.")
    data_loaded: bool
    n_rows: int | None = None
    data_source: str
    llm_enabled: bool
    version: str


class TrendInfo(BaseModel):
    recent_avg: float | None = None
    previous_avg: float | None = None
    change_pct: float | None = None
    direction: str
    window_days: int


class SalesSummaryResponse(BaseModel):
    store_id: str | None
    product_id: str | None
    start_date: str
    end_date: str
    n_days: int
    n_observed_days: int
    total_sales: float | None
    avg_daily_sales: float | None
    min_daily_sales: float | None
    max_daily_sales: float | None
    zero_sales_days: int
    missing_days: int
    missing_sales_values: int
    n_products: int
    n_stores: int
    trend: TrendInfo
    linear_trend_per_day: float | None
    seasonality_strength: float | None
    weekday_profile: dict[str, float]
    calendar_effects: dict[str, float | None]
    price_elasticity: float | None = None


class ProductsResponse(BaseModel):
    count: int
    products: list[str]


class StoresResponse(BaseModel):
    count: int
    stores: list[str]


class HistoryPoint(BaseModel):
    date: str
    sales: float | None


class HistoryResponse(BaseModel):
    store_id: str | None
    product_id: str | None
    points: list[HistoryPoint]


class ForecastRequest(BaseModel):
    store_id: str | None = Field(None, description="Store id; omit for all stores.")
    product_id: str | None = Field(None, description="Product id; omit for all products.")
    horizon: int = Field(28, ge=1, description="Forecast horizon in days (max set by DEMANDPILOT_MAX_HORIZON).")


class ForecastPoint(BaseModel):
    date: str
    prediction: float


class BacktestPoint(BaseModel):
    date: str
    actual: float
    predicted: float
    fold: int


class ModelComparisonRow(BaseModel):
    model: str
    description: str
    status: str
    reason: str | None = None
    n_folds: int
    selected: bool
    mae: float | None = None
    rmse: float | None = None
    wape: float | None = None
    mape: float | None = None


class ForecastResponse(BaseModel):
    store_id: str | None
    product_id: str | None
    horizon: int
    selected_model: str
    forecast: list[ForecastPoint]
    total_expected_demand: float
    metrics: dict[str, float | None]
    model_comparison: list[ModelComparisonRow]
    backtest: list[BacktestPoint]
    history_start: str
    history_end: str
    n_observations: int
    n_missing_filled: int
    selection_rule: str
    warnings: list[str]
    fallback: dict | None = None
    uncertainty: None = None
    uncertainty_note: str


class MetricsResponse(BaseModel):
    store_id: str | None
    product_id: str | None
    horizon: int
    selected_model: str
    selection_rule: str
    metrics: dict[str, float | None]
    model_comparison: list[ModelComparisonRow]
    backtest: list[BacktestPoint]
    explanations: dict[str, str]
    warnings: list[str]
    fallback: dict | None = None


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500)
    store_id: str | None = None
    product_id: str | None = None
    horizon: int | None = Field(None, ge=1)


class ChatResponse(BaseModel):
    answer: str
    intent: str
    source: str = Field(description="'deterministic' or 'llm' (LLM wording of the deterministic answer).")
    tools_used: list[dict]
    entities: dict
    data: dict
