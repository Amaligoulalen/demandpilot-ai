"""Preprocessing: from the normalized table to clean daily time series.

Also contains :func:`convert_m5`, which turns the official M5 files (downloaded
manually from Kaggle) into the normalized sales CSV used by the application.
"""

from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
import pandas as pd

from demandpilot.exceptions import DataValidationError, NotFoundError

logger = logging.getLogger(__name__)


# --------------------------------------------------------------------------- #
# Time series construction
# --------------------------------------------------------------------------- #
def _check_exists(df: pd.DataFrame, column: str, value: str | None) -> None:
    if value is not None and value not in set(df[column].unique()):
        label = "store" if column == "store_id" else "product"
        raise NotFoundError(f"Unknown {label}: '{value}'.")


def build_series(df: pd.DataFrame, store_id: str | None = None, product_id: str | None = None,
                 end_date: pd.Timestamp | None = None) -> pd.Series:
    """Build a daily sales series for a store/product selection.

    ``None`` means "all": sales are summed over the unselected dimension. The
    index is a complete daily range from the first observation to ``end_date``
    (default: last date of the whole dataset). Days with no record stay ``NaN``
    so that missing data is never silently confused with zero sales.
    """
    _check_exists(df, "store_id", store_id)
    _check_exists(df, "product_id", product_id)
    subset = df
    if store_id is not None:
        subset = subset[subset["store_id"] == store_id]
    if product_id is not None:
        subset = subset[subset["product_id"] == product_id]
    if subset.empty:
        raise NotFoundError(f"No sales found for store={store_id!r}, product={product_id!r}.")

    grouped = subset.groupby("date")["sales"].sum(min_count=1)
    last = end_date if end_date is not None else df["date"].max()
    index = pd.date_range(grouped.index.min(), max(last, grouped.index.max()), freq="D")
    series = grouped.reindex(index).astype(float)
    series.index.name = "date"
    series.name = f"{store_id or 'ALL'}|{product_id or 'ALL'}"
    return series


def count_missing(series: pd.Series) -> int:
    """Number of days without a usable value."""
    return int(series.isna().sum())


def fill_missing(series: pd.Series) -> pd.Series:
    """Linearly interpolate missing days (zeros are real observations and are kept)."""
    if not series.isna().any():
        return series
    return series.interpolate(method="linear", limit_direction="both")


def observed_days(series: pd.Series) -> int:
    """Number of days with a real observation (excludes missing days)."""
    return int(series.notna().sum())


def _mean_series(subset: pd.DataFrame, end_date: pd.Timestamp, name: str) -> pd.Series | None:
    if subset.empty:
        return None
    daily = subset.groupby("date")["sales"].mean()
    index = pd.date_range(daily.index.min(), max(end_date, daily.index.max()), freq="D")
    out = daily.reindex(index).astype(float)
    out.index.name = "date"
    out.name = name
    return out


def peer_average_series(df: pd.DataFrame, store_id: str, product_id: str) -> tuple[pd.Series, str] | None:
    """Fallback series for products with too little history.

    Returns ``(series, level)`` where the series is the average daily sales per
    product of (1) the same category in the same store, else (2) all other
    products of the same store; ``None`` if neither exists.
    """
    end = df["date"].max()
    in_store = df[(df["store_id"] == store_id) & (df["product_id"] != product_id)]
    if "category_id" in df.columns:
        own = df.loc[df["product_id"] == product_id, "category_id"]
        if not own.empty:
            same_cat = in_store[in_store["category_id"] == own.iloc[0]]
            series = _mean_series(same_cat, end, f"{store_id}|category-average")
            if series is not None:
                return series, "category average in the same store"
    series = _mean_series(in_store, end, f"{store_id}|store-average")
    if series is not None:
        return series, "store average"
    return None


# --------------------------------------------------------------------------- #
# M5 conversion
# --------------------------------------------------------------------------- #
M5_FILES = ("sales_train_evaluation.csv", "calendar.csv", "sell_prices.csv")


def convert_m5(raw_dir: str | Path, output_path: str | Path, stores: list[str] | None = None,
               n_items: int = 50, n_days: int = 730) -> pd.DataFrame:
    """Convert official M5 files into the normalized sales CSV.

    Args:
        raw_dir: folder holding ``sales_train_evaluation.csv``, ``calendar.csv``
            and ``sell_prices.csv`` (downloaded from Kaggle, kept out of Git).
        output_path: destination CSV (e.g. ``data/processed/sales_m5.csv``).
        stores: M5 store ids to keep (default: all).
        n_items: keep the ``n_items`` best-selling items over the period.
        n_days: keep only the last ``n_days`` days.

    Notes:
        * ``holiday`` = 1 when the M5 calendar lists an event that day.
        * M5 has no promotion flag. ``promotion`` is a *heuristic proxy*: 1 when
          the price is below 95% of the item's median price in that store.
    """
    raw = Path(raw_dir)
    missing = [f for f in M5_FILES if not (raw / f).is_file()]
    if missing:
        raise DataValidationError(f"M5 file(s) not found in {raw}: {', '.join(missing)}")

    header = pd.read_csv(raw / M5_FILES[0], nrows=0).columns.tolist()
    id_cols = ["item_id", "cat_id", "store_id"]
    day_cols = [c for c in header if c.startswith("d_")][-n_days:]
    parts = []
    for chunk in pd.read_csv(raw / M5_FILES[0], usecols=id_cols + day_cols, chunksize=5000):
        parts.append(chunk if stores is None else chunk[chunk["store_id"].isin(stores)])
    wide = pd.concat(parts, ignore_index=True)

    wide["_total"] = wide[day_cols].sum(axis=1)
    top_items = wide.groupby("item_id")["_total"].sum().nlargest(n_items).index
    wide = wide[wide["item_id"].isin(top_items)].drop(columns="_total")

    long = wide.melt(id_vars=id_cols, var_name="d", value_name="sales")
    calendar = pd.read_csv(raw / M5_FILES[1], usecols=["d", "date", "wm_yr_wk", "weekday", "event_name_1"])
    long = long.merge(calendar, on="d", how="left")
    prices = pd.read_csv(raw / M5_FILES[2])
    long = long.merge(prices, on=["store_id", "item_id", "wm_yr_wk"], how="left")

    median_price = long.groupby(["store_id", "item_id"])["sell_price"].transform("median")
    out = pd.DataFrame({
        "date": pd.to_datetime(long["date"]).dt.strftime("%Y-%m-%d"),
        "store_id": long["store_id"],
        "product_id": long["item_id"],
        "category_id": long["cat_id"],
        "sales": long["sales"].astype(int),
        "price": long["sell_price"],
        "promotion": (long["sell_price"] < 0.95 * median_price).astype(int),
        "holiday": long["event_name_1"].notna().astype(int),
        "weekday": long["weekday"],
    }).sort_values(["store_id", "product_id", "date"]).reset_index(drop=True)

    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(output_path, index=False)
    logger.info("Wrote %d normalized M5 rows to %s", len(out), output_path)
    return out


def weekday_names() -> list[str]:
    """Monday-first weekday labels."""
    return ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def safe_float(value: float | np.floating | None) -> float | None:
    """Convert numpy/NaN values into JSON-friendly floats (``None`` for NaN/inf)."""
    if value is None:
        return None
    value = float(value)
    return value if np.isfinite(value) else None
