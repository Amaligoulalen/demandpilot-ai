"""Sales exploration endpoints (F1)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Query

from demandpilot.analytics import sales_analysis as sa
from demandpilot.api import schemas
from demandpilot.api.dependencies import get_repo
from demandpilot.data.loader import SalesRepository
from demandpilot.data.preprocessing import safe_float
from demandpilot.exceptions import NotFoundError

router = APIRouter(prefix="/sales", tags=["sales"])
Repo = Annotated[SalesRepository, Depends(get_repo)]


@router.get("/summary", response_model=schemas.SalesSummaryResponse)
def summary(repo: Repo, store_id: str | None = None, product_id: str | None = None) -> dict:
    """Totals, averages, extremes, missing values and trend for a selection."""
    return sa.sales_summary(repo.sales, store_id, product_id)


@router.get("/products", response_model=schemas.ProductsResponse)
def products(repo: Repo, store_id: str | None = None) -> dict:
    """Product identifiers (optionally those sold in one store)."""
    if store_id is not None and store_id not in repo.stores:
        raise NotFoundError(f"Unknown store: '{store_id}'.")
    items = repo.products_for_store(store_id) if store_id else repo.products
    return {"count": len(items), "products": items}


@router.get("/stores", response_model=schemas.StoresResponse)
def stores(repo: Repo) -> dict:
    """Store identifiers."""
    return {"count": len(repo.stores), "stores": repo.stores}


@router.get("/history", response_model=schemas.HistoryResponse)
def history(repo: Repo, store_id: str | None = None, product_id: str | None = None,
            start: str | None = Query(None, description="YYYY-MM-DD"),
            end: str | None = Query(None, description="YYYY-MM-DD")) -> dict:
    """Daily sales history (missing days are returned as null)."""
    frame = sa.sales_history(repo.sales, store_id, product_id, start, end)
    points = [{"date": d.strftime("%Y-%m-%d"), "sales": safe_float(v)}
              for d, v in zip(frame["date"], frame["sales"], strict=True)]
    return {"store_id": store_id, "product_id": product_id, "points": points}


@router.get("/top-products")
def top_products(repo: Repo, store_id: str | None = None, n: int = Query(5, ge=1, le=50),
                 window_days: int | None = Query(None, ge=1)) -> dict:
    """Best-selling products."""
    return {"items": sa.top_products(repo.sales, store_id, n, window_days)}


@router.get("/top-stores")
def top_stores(repo: Repo, product_id: str | None = None, n: int = Query(5, ge=1, le=50)) -> dict:
    """Stores ranked by total sales."""
    return {"items": sa.top_stores(repo.sales, product_id, n)}
