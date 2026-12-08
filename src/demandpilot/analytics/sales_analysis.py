"""Descriptive sales analysis (F1): summaries, history and rankings."""

from __future__ import annotations

import pandas as pd

from demandpilot.analytics.seasonality import (
    calendar_effects,
    historical_price_elasticity,
    linear_trend_per_day,
    seasonality_strength,
    weekday_profile,
    window_change,
)
from demandpilot.data.preprocessing import build_series, count_missing, safe_float
from demandpilot.exceptions import InvalidRequestError


def sales_summary(df: pd.DataFrame, store_id: str | None = None, product_id: str | None = None) -> dict:
    """Key statistics for a selection (``None`` = all stores / all products)."""
    series = build_series(df, store_id, product_id)
    observed = series.dropna()
    subset = df
    if store_id is not None:
        subset = subset[subset["store_id"] == store_id]
    if product_id is not None:
        subset = subset[subset["product_id"] == product_id]
    missing_in_rows = int(subset["sales"].isna().sum())
    return {
        "store_id": store_id, "product_id": product_id,
        "start_date": series.index[0].strftime("%Y-%m-%d"), "end_date": series.index[-1].strftime("%Y-%m-%d"),
        "n_days": int(len(series)), "n_observed_days": int(len(observed)),
        "total_sales": safe_float(observed.sum()),
        "avg_daily_sales": safe_float(observed.mean()),
        "min_daily_sales": safe_float(observed.min()),
        "max_daily_sales": safe_float(observed.max()),
        "zero_sales_days": int((observed == 0).sum()),
        "missing_days": count_missing(series),
        "missing_sales_values": missing_in_rows,
        "n_products": int(subset["product_id"].nunique()), "n_stores": int(subset["store_id"].nunique()),
        "trend": window_change(series),
        "linear_trend_per_day": linear_trend_per_day(series),
        "seasonality_strength": seasonality_strength(series),
        "weekday_profile": weekday_profile(series),
        "calendar_effects": calendar_effects(df, store_id, product_id),
        "price_elasticity": historical_price_elasticity(df, store_id, product_id),
    }


def sales_history(df: pd.DataFrame, store_id: str | None = None, product_id: str | None = None,
                  start: str | None = None, end: str | None = None) -> pd.DataFrame:
    """Daily history with columns ``date`` and ``sales`` (NaN kept for missing days)."""
    series = build_series(df, store_id, product_id)
    try:
        if start:
            series = series[series.index >= pd.Timestamp(start)]
        if end:
            series = series[series.index <= pd.Timestamp(end)]
    except ValueError as exc:
        raise InvalidRequestError("Dates must use the format YYYY-MM-DD.") from exc
    return series.rename("sales").reset_index()


def _ranking(df: pd.DataFrame, by: str, store_id: str | None, product_id: str | None,
             n: int, window_days: int | None) -> list[dict]:
    subset = df
    if store_id is not None:
        subset = subset[subset["store_id"] == store_id]
    if product_id is not None:
        subset = subset[subset["product_id"] == product_id]
    if window_days:
        subset = subset[subset["date"] > subset["date"].max() - pd.Timedelta(days=window_days)]
    grouped = subset.groupby(by).agg(total_sales=("sales", "sum"), n_days=("date", "nunique"))
    grouped["avg_daily_sales"] = grouped["total_sales"] / grouped["n_days"]
    grouped = grouped.sort_values("total_sales", ascending=False).head(n)
    return [{by: idx, "total_sales": float(r.total_sales), "avg_daily_sales": round(float(r.avg_daily_sales), 3)}
            for idx, r in grouped.iterrows()]


def top_products(df: pd.DataFrame, store_id: str | None = None, n: int = 5,
                 window_days: int | None = None) -> list[dict]:
    """Best-selling products (optionally for one store and/or the last ``window_days``)."""
    if store_id is not None:
        build_series(df, store_id, None)
    return _ranking(df, "product_id", store_id, None, n, window_days)


def top_stores(df: pd.DataFrame, product_id: str | None = None, n: int = 5,
               window_days: int | None = None) -> list[dict]:
    """Stores ranked by total sales (optionally for one product)."""
    if product_id is not None:
        build_series(df, None, product_id)
    return _ranking(df, "store_id", None, product_id, n, window_days)
