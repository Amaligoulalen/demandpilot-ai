"""First end-to-end analysis script (Week 1 milestone).

Loads the configured dataset, validates it, prints a sales summary, compares the
forecasting models on chronological validation and shows the next-days forecast.

Usage (from the project root, with the environment installed):
    python scripts/sales_analysis_demo.py --store CA_1 --product FOODS_1_001 --horizon 14
"""

from __future__ import annotations

import argparse

from demandpilot.analytics.sales_analysis import sales_summary
from demandpilot.config import get_settings
from demandpilot.data.loader import SalesRepository
from demandpilot.exceptions import DemandPilotError
from demandpilot.forecasting.forecast_service import ForecastService


def main() -> int:
    parser = argparse.ArgumentParser(description="DemandPilot AI - quick sales analysis and forecast.")
    parser.add_argument("--store", default="CA_1")
    parser.add_argument("--product", default="FOODS_1_001")
    parser.add_argument("--horizon", type=int, default=14)
    args = parser.parse_args()

    settings = get_settings()
    try:
        repo = SalesRepository.from_files(settings.sales_path, settings.inventory_path, settings.data_source_label)
        summary = sales_summary(repo.sales, args.store, args.product)
        result = ForecastService().forecast_pair(repo.sales, args.store, args.product, args.horizon)
    except DemandPilotError as exc:
        print(f"Error: {exc}")
        return 1

    print(f"Data source : {repo.source_label} ({len(repo.sales)} rows, {len(repo.stores)} stores, {len(repo.products)} products)")
    print(f"Selection   : store={args.store} product={args.product}")
    print(f"Period      : {summary['start_date']} -> {summary['end_date']}")
    print(f"Total sales : {summary['total_sales']:.0f} | mean/day {summary['avg_daily_sales']:.2f} | "
          f"min {summary['min_daily_sales']:.0f} | max {summary['max_daily_sales']:.0f} | missing days {summary['missing_days']}")
    print("\nModel comparison (chronological validation):")
    for row in result.model_comparison:
        if row["status"] == "ok":
            mark = "<- selected" if row["selected"] else ""
            print(f"  {row['model']:<22} MAE {row['mae']:.2f}  RMSE {row['rmse']:.2f}  WAPE {row['wape']:.1%} {mark}")
        else:
            print(f"  {row['model']:<22} skipped ({row['reason']})")
    print(f"\nForecast ({result.horizon} days, model: {result.selected_model}): {result.total_expected:.0f} units expected")
    for row in result.forecast.head(7).itertuples():
        print(f"  {row.date:%Y-%m-%d}  {row.prediction:.1f}")
    for warning in result.warnings:
        print(f"Note: {warning}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
