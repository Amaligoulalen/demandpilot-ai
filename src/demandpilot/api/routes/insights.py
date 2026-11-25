"""Business insights: demand changes and estimated stock risks (F4)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from demandpilot.analytics import inventory as inv
from demandpilot.api.dependencies import get_repo
from demandpilot.data.loader import SalesRepository

router = APIRouter(prefix="/insights", tags=["insights"])
Repo = Annotated[SalesRepository, Depends(get_repo)]


@router.get("/demand-changes")
def demand_changes(repo: Repo, store_id: str | None = None, window: int = Query(28, ge=7, le=90)) -> dict:
    """Recent versus previous period average per product."""
    return {"window_days": window, "items": inv.demand_changes(repo.sales, store_id, window)}


@router.get("/inventory-risks")
def inventory_risks(repo: Repo, store_id: str | None = None, horizon: int = Query(14, ge=1, le=90),
                    lead_time_days: int = Query(7, ge=1, le=60)) -> dict:
    """Estimated stock risks. Without stock data, risk cannot be assessed (flagged explicitly)."""
    items = inv.inventory_risks(repo.sales, repo.inventory, store_id, horizon, lead_time_days)
    return {"stock_data_available": repo.inventory is not None, "horizon": horizon,
            "lead_time_days": lead_time_days, "items": items,
            "disclaimer": "Risks are estimates from recent average demand; they are not stock-out probabilities."}
