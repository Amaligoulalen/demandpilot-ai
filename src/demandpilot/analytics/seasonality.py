"""Trend, weekly seasonality and calendar effects on a daily series."""

from __future__ import annotations

import numpy as np
import pandas as pd

from demandpilot.data.preprocessing import build_series, safe_float, weekday_names

TREND_THRESHOLD = 0.10  # +/-10% between two consecutive windows counts as a real change


def classify_change(change_pct: float | None, threshold: float = TREND_THRESHOLD) -> str:
    """Map a relative change to 'increasing' / 'declining' / 'stable' / 'unknown'."""
    if change_pct is None:
        return "unknown"
    if change_pct >= threshold:
        return "increasing"
    if change_pct <= -threshold:
        return "declining"
    return "stable"


def window_change(series: pd.Series, window: int = 28) -> dict:
    """Compare the average of the last ``window`` days with the ``window`` days before."""
    clean = series.dropna()
    if len(clean) < 2 * window:
        return {"recent_avg": safe_float(clean.iloc[-window:].mean()) if len(clean) else None,
                "previous_avg": None, "change_pct": None, "direction": "unknown", "window_days": window}
    recent = float(clean.iloc[-window:].mean())
    previous = float(clean.iloc[-2 * window:-window].mean())
    change = None if previous == 0 else (recent - previous) / previous
    return {"recent_avg": recent, "previous_avg": previous, "change_pct": safe_float(change),
            "direction": classify_change(change), "window_days": window}


def weekday_profile(series: pd.Series) -> dict[str, float]:
    """Average sales per weekday relative to the overall average (1.0 = average day)."""
    clean = series.dropna()
    overall = clean.mean()
    if clean.empty or overall == 0:
        return {}
    by_day = clean.groupby(clean.index.day_of_week).mean() / overall
    names = weekday_names()
    return {names[int(i)]: round(float(v), 3) for i, v in by_day.items()}


def seasonality_strength(series: pd.Series, period: int = 7) -> float | None:
    """Autocorrelation at the seasonal lag (0 = none, 1 = perfectly repeating cycle)."""
    clean = series.dropna().to_numpy(dtype=float)
    if len(clean) < 3 * period or np.std(clean) == 0:
        return None
    detrended = clean - pd.Series(clean).rolling(period, center=True, min_periods=1).mean().to_numpy()
    if np.std(detrended) == 0:
        return None
    x, y = detrended[:-period], detrended[period:]
    if np.std(x) == 0 or np.std(y) == 0:
        return None
    return safe_float(np.corrcoef(x, y)[0, 1])


def linear_trend_per_day(series: pd.Series) -> float | None:
    """Slope of a least-squares line over the whole series (units per day)."""
    clean = series.dropna()
    if len(clean) < 14:
        return None
    return safe_float(np.polyfit(np.arange(len(clean)), clean.to_numpy(dtype=float), 1)[0])


def historical_price_elasticity(df: pd.DataFrame, store_id: str | None, product_id: str | None) -> float | None:
    """Estimate descriptive log-sales/log-price association for a product/store.

    This observational slope is not causal. It is returned only when there are
    at least 30 positive-sales observations and meaningful price variation.
    """
    if "price" not in df.columns:
        return None
    subset = df
    if store_id is not None:
        subset = subset[subset["store_id"] == store_id]
    if product_id is not None:
        subset = subset[subset["product_id"] == product_id]
    sample = subset.loc[(subset["price"] > 0) & (subset["sales"] > 0), ["price", "sales"]].dropna()
    if len(sample) < 30 or sample["price"].nunique() < 3:
        return None
    slope = float(np.polyfit(np.log(sample["price"]), np.log(sample["sales"]), 1)[0])
    return safe_float(float(np.clip(slope, -5.0, 5.0)))


def calendar_effects(df: pd.DataFrame, store_id: str | None, product_id: str | None) -> dict:
    """Average uplift of promotion and holiday days versus ordinary days (``None`` if unavailable)."""
    build_series(df, store_id, product_id)  # raises NotFoundError for unknown ids
    subset = df
    if store_id is not None:
        subset = subset[subset["store_id"] == store_id]
    if product_id is not None:
        subset = subset[subset["product_id"] == product_id]
    effects: dict[str, float | None] = {}
    for flag in ("promotion", "holiday"):
        if flag not in subset.columns or subset[flag].nunique() < 2:
            effects[f"{flag}_uplift"] = None
            continue
        on = subset.loc[subset[flag] == 1, "sales"].mean()
        off = subset.loc[subset[flag] == 0, "sales"].mean()
        effects[f"{flag}_uplift"] = None if not off else safe_float(on / off - 1)
    return effects
