"""Compare candidate forecast methods across a reproducible M5 series sample.

Usage (from the project root, with the API environment or Docker image):
    python scripts/evaluate_m5.py --sales data/processed/sales_m5.csv
"""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from demandpilot.config import get_settings
from demandpilot.data.loader import load_sales
from demandpilot.forecasting.forecast_service import ForecastService


def evaluate(sales_path: Path, horizon: int, series_per_store: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Backtest the most-sold products per store and summarize candidate models."""
    frame, _ = load_sales(sales_path)
    service = ForecastService()
    rows: list[dict] = []
    for store_id, store_frame in frame.groupby("store_id", sort=True):
        products = (store_frame.groupby("product_id")["sales"].sum()
                    .sort_values(ascending=False).head(series_per_store).index)
        for product_id in products:
            series_frame = store_frame[store_frame["product_id"] == product_id]
            try:
                result = service.forecast_series(
                    series_frame.set_index("date")["sales"].sort_index(),
                    horizon=horizon, store_id=str(store_id), product_id=str(product_id),
                )
            except Exception as exc:  # keep the batch useful when one series is not evaluable
                rows.append({"store_id": store_id, "product_id": product_id, "model": "all",
                             "status": "error", "reason": str(exc), "selected": False})
                continue
            for model in result.model_comparison:
                rows.append({"store_id": store_id, "product_id": product_id,
                             "model": model["model"], "status": model["status"],
                             "reason": model.get("reason"), "selected": model["selected"],
                             "n_folds": model["n_folds"], "mae": model.get("mae"),
                             "rmse": model.get("rmse"), "wape": model.get("wape"),
                             "mape": model.get("mape")})

    detail = pd.DataFrame(rows)
    valid = detail[detail["status"] == "ok"]
    summary = (valid.groupby("model", as_index=False)
               .agg(series_evaluated=("n_folds", "count"),
                    median_mae=("mae", "median"), median_wape=("wape", "median"),
                    median_rmse=("rmse", "median"), selected_count=("selected", "sum"))
               .sort_values("median_wape", na_position="last"))
    return detail, summary


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate forecast methods on multiple M5 product/store series.")
    parser.add_argument("--sales", type=Path, default=get_settings().sales_path,
                        help="Normalized sales CSV (defaults to DEMANDPILOT_SALES_PATH).")
    parser.add_argument("--horizon", type=int, default=28)
    parser.add_argument("--series-per-store", type=int, default=5,
                        help="Evaluate the N highest-volume products in each store (default: 5).")
    parser.add_argument("--output-dir", type=Path, default=Path("reports"))
    args = parser.parse_args()
    if args.horizon < 1 or args.series_per_store < 1:
        parser.error("--horizon and --series-per-store must be positive integers.")

    detail, summary = evaluate(args.sales, args.horizon, args.series_per_store)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    detail_path = args.output_dir / "forecast_backtest_by_series.csv"
    summary_path = args.output_dir / "forecast_backtest_summary.csv"
    detail.to_csv(detail_path, index=False)
    summary.to_csv(summary_path, index=False)
    n_series = detail.loc[detail.status.eq("ok"), ["store_id", "product_id"]].drop_duplicates().shape[0]
    print(f"Series evaluated: {n_series}")
    print(summary.to_string(index=False))
    print(f"Details: {detail_path}\nSummary: {summary_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
