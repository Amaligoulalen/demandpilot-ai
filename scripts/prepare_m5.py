"""Convert the official M5 files (downloaded manually from Kaggle) to the normalized CSV.

Usage:
    python scripts/prepare_m5.py --raw-dir data/raw --output data/processed/sales_m5.csv \
        --stores CA_1 CA_2 TX_1 --n-items 30 --n-days 730

Then set DEMANDPILOT_SALES_PATH=data/processed/sales_m5.csv in your .env file.
The M5 data has no inventory information: also set DEMANDPILOT_INVENTORY_PATH= (empty).
"""

from __future__ import annotations

import argparse

from demandpilot.data.preprocessing import convert_m5
from demandpilot.data.validator import validate_sales_frame
from demandpilot.exceptions import DemandPilotError


def main() -> int:
    parser = argparse.ArgumentParser(description="Convert M5 files to the DemandPilot normalized CSV.")
    parser.add_argument("--raw-dir", default="data/raw")
    parser.add_argument("--output", default="data/processed/sales_m5.csv")
    parser.add_argument("--stores", nargs="*", default=None, help="M5 store ids, e.g. CA_1 TX_1 (default: all)")
    parser.add_argument("--n-items", type=int, default=30, help="keep the N best-selling items")
    parser.add_argument("--n-days", type=int, default=730, help="keep the last N days")
    args = parser.parse_args()
    try:
        frame = convert_m5(args.raw_dir, args.output, args.stores, args.n_items, args.n_days)
        validate_sales_frame(frame)
    except DemandPilotError as exc:
        print(f"Error: {exc}")
        return 1
    print(f"Wrote {len(frame)} rows ({frame['store_id'].nunique()} stores, {frame['product_id'].nunique()} items) to {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
