"""Forecast and evaluation endpoints (F2, F3). No calculation lives here."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from demandpilot.api import schemas
from demandpilot.api.dependencies import get_provider
from demandpilot.forecasting.evaluator import METRIC_EXPLANATIONS
from demandpilot.forecasting.forecast_service import ForecastProvider

router = APIRouter(prefix="/forecasts", tags=["forecasts"])
Provider = Annotated[ForecastProvider, Depends(get_provider)]


@router.post("", response_model=schemas.ForecastResponse)
def create_forecast(request: schemas.ForecastRequest, provider: Provider) -> dict:
    """Forecast future demand; the model is selected by chronological validation."""
    return provider.get(request.store_id, request.product_id, request.horizon).to_dict()


@router.get("/metrics", response_model=schemas.MetricsResponse)
def forecast_metrics(provider: Provider, store_id: str | None = None, product_id: str | None = None,
                     horizon: int = Query(28, ge=1)) -> dict:
    """Validation metrics (MAE, RMSE, WAPE), model comparison and actual-vs-predicted backtest."""
    full = provider.get(store_id, product_id, horizon).to_dict()
    keys = ("store_id", "product_id", "horizon", "selected_model", "selection_rule", "metrics",
            "model_comparison", "backtest", "warnings", "fallback")
    return {**{k: full[k] for k in keys}, "explanations": METRIC_EXPLANATIONS}
