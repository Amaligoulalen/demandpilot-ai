"""Generate the SYNTHETIC development sample used by DemandPilot AI.

IMPORTANT: the output is artificial. It is NOT real M5 data and must never be
presented as such. It exists only so that the project runs without Kaggle
credentials. See ``data/README.md`` to replace it with a real M5 extract.

Usage:
    python scripts/generate_synthetic_sample.py

The generator is deterministic (fixed seed): running it twice gives the same files.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
START, END = "2025-01-01", "2025-12-31"
STORES = ["CA_1", "CA_2", "TX_1"]
STORE_FACTOR = {"CA_1": 1.00, "CA_2": 0.75, "TX_1": 1.25}

# product_id: (base daily demand, base price, trend over the period, weekend boost)
PRODUCTS = {
    "FOODS_1_001": (14.0, 2.50, 0.45, 0.30),   # strongly growing
    "FOODS_1_002": (9.0, 3.20, 0.00, 0.25),    # stable
    "FOODS_2_001": (11.0, 4.10, -0.40, 0.20),  # declining
    "HOUSEHOLD_1_001": (5.0, 7.90, 0.10, 0.10),
    "HOUSEHOLD_1_002": (3.0, 11.50, 0.00, 0.05),
    "HOBBIES_1_001": (1.2, 15.00, 0.00, 0.40),  # slow mover: many natural zero days
}
# A product launched recently: only a few days of history (tests the fallback).
NEW_PRODUCT = ("FOODS_1_099", "CA_1", 12)

HOLIDAYS = pd.to_datetime(
    ["2025-01-01", "2025-01-20", "2025-02-17", "2025-05-26", "2025-06-19",
     "2025-07-04", "2025-09-01", "2025-11-27", "2025-12-25"]
)


def _category(product_id: str) -> str:
    return product_id.split("_")[0]


def _simulate(rng: np.random.Generator, dates: pd.DatetimeIndex, store: str,
              base: float, price0: float, trend: float, weekend: float) -> pd.DataFrame:
    n = len(dates)
    t = np.linspace(0, 1, n)
    wd = dates.day_of_week.to_numpy()
    weekday_mult = np.where(wd >= 5, 1 + weekend, 1.0) * np.where(wd == 0, 0.92, 1.0)
    yearly = 1 + 0.08 * np.sin(2 * np.pi * (dates.dayofyear.to_numpy() - 80) / 365.25)

    # Promotions: short blocks covering roughly 8% of days.
    promo = np.zeros(n, dtype=int)
    n_blocks = 7 if n > 60 else 1
    for start in rng.choice(max(n - 7, 1), size=n_blocks, replace=False):
        promo[start: start + int(rng.integers(3, 7))] = 1
    holiday = dates.isin(HOLIDAYS).astype(int)

    price = np.round(price0 * (1 + rng.normal(0, 0.01, n)) * np.where(promo == 1, 0.85, 1.0), 2)
    mean = (base * STORE_FACTOR[store] * (1 + trend * (t - 0.5)) * weekday_mult * yearly
            * np.where(promo == 1, 1.35, 1.0) * np.where(holiday == 1, 1.15, 1.0))
    sales = rng.poisson(np.clip(mean, 0.05, None))
    # Occasional zero days (e.g. unrecorded closures or stock-outs), ~1.5%.
    sales = np.where(rng.random(n) < 0.015, 0, sales)

    return pd.DataFrame({"date": dates, "store_id": store, "sales": sales.astype(int),
                         "price": price, "promotion": promo, "holiday": holiday})


def build_sales() -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    dates = pd.date_range(START, END, freq="D")
    frames = []
    for product, (base, price0, trend, weekend) in PRODUCTS.items():
        for store in STORES:
            frame = _simulate(rng, dates, store, base, price0, trend, weekend)
            frame["product_id"] = product
            frames.append(frame)

    new_id, new_store, n_days = NEW_PRODUCT
    new_dates = dates[-n_days:]
    frame = _simulate(rng, new_dates, new_store, 6.0, 2.90, 0.0, 0.2)
    frame["product_id"] = new_id
    frames.append(frame)

    df = pd.concat(frames, ignore_index=True)
    df["category_id"] = df["product_id"].map(_category)
    df["weekday"] = df["date"].dt.day_name()
    df["date"] = df["date"].dt.strftime("%Y-%m-%d")
    cols = ["date", "store_id", "product_id", "category_id", "sales", "price",
            "promotion", "holiday", "weekday"]
    return df[cols].sort_values(["store_id", "product_id", "date"]).reset_index(drop=True)


def build_inventory(sales: pd.DataFrame) -> pd.DataFrame:
    """Synthetic 'current stock' snapshot expressed as days of cover."""
    cover_cycle = [2, 5, 9, 14, 21, 30]
    recent = sales.sort_values("date").groupby(["store_id", "product_id"]).tail(28)
    avg = recent.groupby(["store_id", "product_id"])["sales"].mean().reset_index()
    avg = avg.sort_values(["store_id", "product_id"]).reset_index(drop=True)
    avg["current_stock"] = [
        int(round(m * cover_cycle[i % len(cover_cycle)])) for i, m in enumerate(avg["sales"])
    ]
    avg.loc[avg.index == 7, "current_stock"] = 0  # one reported stock-out
    return avg[["store_id", "product_id", "current_stock"]]


def main() -> None:
    out = Path(__file__).resolve().parents[1] / "data" / "sample"
    out.mkdir(parents=True, exist_ok=True)
    sales = build_sales()
    sales.to_csv(out / "sales_sample.csv", index=False)
    build_inventory(sales).to_csv(out / "inventory_sample.csv", index=False)
    print(f"[synthetic] wrote {len(sales)} rows to {out / 'sales_sample.csv'}")


if __name__ == "__main__":
    main()
