"""Validation of the normalized sales table.

Normalized schema (one row per date x store x product):

    date, store_id, product_id, sales, price, promotion, holiday, weekday

``category_id`` is an optional extra column used by the new-product fallback.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import pandas as pd

from demandpilot.exceptions import DataValidationError

REQUIRED_COLUMNS = ["date", "store_id", "product_id", "sales"]
OPTIONAL_COLUMNS = ["category_id", "price", "promotion", "holiday", "weekday"]
KEY_COLUMNS = ["date", "store_id", "product_id"]


@dataclass
class ValidationReport:
    """Result of a validation run."""

    n_rows: int
    missing_values: dict[str, int] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


def validate_sales_frame(df: pd.DataFrame) -> ValidationReport:
    """Validate a normalized sales DataFrame.

    Raises:
        DataValidationError: if a required column is absent, a date is
            unparseable, sales are negative/non-numeric, or the key
            (date, store_id, product_id) is duplicated.

    Missing ``sales`` values are allowed (they are reported, then handled in
    preprocessing); every other problem is rejected explicitly.
    """
    if df is None or df.empty:
        raise DataValidationError("The sales dataset is empty.")

    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        raise DataValidationError(f"Missing required column(s): {', '.join(missing_cols)}.")

    dates = pd.to_datetime(df["date"], errors="coerce", format="mixed")
    if dates.isna().any():
        raise DataValidationError(f"{int(dates.isna().sum())} row(s) have an unparseable date.")

    sales = pd.to_numeric(df["sales"], errors="coerce")
    non_numeric = sales.isna() & df["sales"].notna()
    if non_numeric.any():
        raise DataValidationError(f"{int(non_numeric.sum())} row(s) have a non-numeric 'sales' value.")
    if (sales.dropna() < 0).any():
        raise DataValidationError("Negative sales values found; sales must be >= 0.")

    for col in ("store_id", "product_id"):
        if df[col].isna().any():
            raise DataValidationError(f"Column '{col}' contains missing identifiers.")

    if df.assign(date=dates).duplicated(subset=KEY_COLUMNS).any():
        raise DataValidationError("Duplicate rows found for the same (date, store_id, product_id).")

    report = ValidationReport(n_rows=len(df))
    report.missing_values = {c: int(n) for c, n in df.isna().sum().items() if n > 0}
    if report.missing_values.get("sales"):
        report.warnings.append(f"{report.missing_values['sales']} missing sales value(s) will be interpolated.")
    return report
