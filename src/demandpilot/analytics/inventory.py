"""Transparent demand-change and stock-risk heuristics (F4).

Nothing here is a probabilistic model. Stock risks are *estimates* derived from
recent average demand and, when provided, a current stock snapshot. A
"confirmed" status only exists when the stock file itself reports zero stock.
"""

from __future__ import annotations

import pandas as pd

from demandpilot.analytics.seasonality import window_change
from demandpilot.data.preprocessing import build_series
from demandpilot.exceptions import InvalidRequestError

RECENT_DAYS = 14          # window used for the "expected daily demand" estimate
OVERSTOCK_COVER_DAYS = 45

SEVERITY = {"out_of_stock_reported": 0, "estimated_risk_high": 1, "estimated_risk_watch": 2,
            "monitor_demand_change": 3, "possible_overstock": 4, "ok": 5, "no_stock_data": 6}


def demand_changes(df: pd.DataFrame, store_id: str | None = None, window: int = 28) -> list[dict]:
    """Recent vs previous window average per product, sorted by relative change."""
    if window < 7:
        raise InvalidRequestError("The comparison window must be at least 7 days.")
    if store_id is not None:
        build_series(df, store_id, None)
    rows = []
    for product in sorted(df["product_id"].unique()):
        series = build_series(df, store_id, product)
        change = window_change(series, window)
        rows.append({"product_id": product, **change})
    rows.sort(key=lambda r: (r["change_pct"] is None, -(r["change_pct"] or 0)))
    return rows


def inventory_risks(df: pd.DataFrame, inventory: pd.DataFrame | None, store_id: str | None = None,
                    horizon: int = 14, lead_time_days: int = 7) -> list[dict]:
    """Estimate stock risk per store/product.

    Expected daily demand = average of the last 14 days (a simple estimate, not
    the output of the forecasting engine). ``days_of_cover`` = stock / expected demand.
    """
    if horizon < 1 or lead_time_days < 1:
        raise InvalidRequestError("horizon and lead_time_days must be >= 1.")
    stock_lookup = {}
    if inventory is not None:
        stock_lookup = {(r.store_id, r.product_id): float(r.current_stock) for r in inventory.itertuples()}

    stores = [store_id] if store_id else sorted(df["store_id"].unique())
    results = []
    for store in stores:
        for product in sorted(df.loc[df["store_id"] == store, "product_id"].unique()):
            series = build_series(df, store, product)
            recent = series.dropna().iloc[-RECENT_DAYS:]
            expected = float(recent.mean()) if len(recent) else 0.0
            change = window_change(series, 28)
            results.append(_assess(store, product, expected, change, stock_lookup.get((store, product)),
                                   horizon, lead_time_days))
    results.sort(key=lambda r: (SEVERITY[r["status"]], r["days_of_cover"] if r["days_of_cover"] is not None else 1e9))
    return results


def _assess(store: str, product: str, expected: float, change: dict, stock: float | None,
            horizon: int, lead_time: int) -> dict:
    item = {"store_id": store, "product_id": product, "expected_daily_demand": round(expected, 2),
            "demand_direction": change["direction"], "demand_change_pct": change["change_pct"],
            "current_stock": stock, "days_of_cover": None, "projected_shortfall_units": None,
            "stock_data_available": stock is not None, "risk_type": "none"}
    if stock is None:
        item["status"] = "monitor_demand_change" if change["direction"] in ("increasing", "declining") else "no_stock_data"
        item["risk_type"] = "not_assessable"
        item["note"] = ("No stock data: stock risk cannot be assessed. Flagged only because recent demand is "
                        f"{change['direction']}." if item["status"] == "monitor_demand_change"
                        else "No stock data: stock risk cannot be assessed.")
        return item
    if expected > 0 and stock <= 0:
        item.update(status="out_of_stock_reported", risk_type="confirmed", days_of_cover=0.0,
                    projected_shortfall_units=round(expected * horizon, 1),
                    note="The stock snapshot reports zero units while demand is ongoing.")
        return item
    cover = stock / expected if expected > 0 else None
    shortfall = max(0.0, expected * horizon - stock)
    item.update(days_of_cover=None if cover is None else round(cover, 1),
                projected_shortfall_units=round(shortfall, 1))
    if cover is not None and cover < lead_time:
        item.update(status="estimated_risk_high", risk_type="estimated",
                    note=f"Estimated cover of {cover:.1f} days is below the {lead_time}-day replenishment lead time.")
    elif cover is not None and cover < 2 * lead_time:
        item.update(status="estimated_risk_watch", risk_type="estimated",
                    note=f"Estimated cover of {cover:.1f} days is under twice the {lead_time}-day lead time.")
    elif cover is not None and cover > OVERSTOCK_COVER_DAYS and change["direction"] != "increasing":
        item.update(status="possible_overstock", risk_type="estimated",
                    note=f"Estimated cover of {cover:.0f} days is high relative to recent demand.")
    else:
        item.update(status="ok", note="Estimated stock cover looks adequate.")
    return item


def attention_list(df: pd.DataFrame, inventory: pd.DataFrame | None, store_id: str | None = None,
                   horizon: int = 14) -> list[dict]:
    """Products requiring attention: stock risks first, then notable demand changes."""
    risks = inventory_risks(df, inventory, store_id, horizon)
    flagged = [r for r in risks if r["status"] in ("out_of_stock_reported", "estimated_risk_high",
                                                  "estimated_risk_watch", "monitor_demand_change")]
    return flagged

