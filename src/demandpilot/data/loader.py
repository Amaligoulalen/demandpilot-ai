"""Loading of the normalized sales data (and the optional inventory snapshot).

The rest of the application only depends on :class:`SalesRepository`. Swapping
the sample for a real M5 extract only requires pointing
``DEMANDPILOT_SALES_PATH`` to another normalized CSV (see ``data/README.md``).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import pandas as pd

from demandpilot.config import get_settings
from demandpilot.data.validator import ValidationReport, validate_sales_frame
from demandpilot.exceptions import DataValidationError

logger = logging.getLogger(__name__)

INVENTORY_COLUMNS = ["store_id", "product_id", "current_stock"]


def load_sales(path: str | Path) -> tuple[pd.DataFrame, ValidationReport]:
    """Read and validate a normalized sales CSV.

    Returns a DataFrame sorted by (store, product, date) with ``date`` as
    ``datetime64`` and identifiers as strings, plus the validation report.
    """
    csv_path = Path(path)
    if not csv_path.is_file():
        raise DataValidationError(f"Sales file not found: {csv_path}")
    try:
        df = pd.read_csv(csv_path)
    except (pd.errors.ParserError, pd.errors.EmptyDataError, UnicodeDecodeError) as exc:
        raise DataValidationError(f"Could not parse '{csv_path.name}' as CSV: {exc}") from exc

    report = validate_sales_frame(df)
    df["date"] = pd.to_datetime(df["date"])
    df["sales"] = pd.to_numeric(df["sales"])
    for col in ("store_id", "product_id", "category_id"):
        if col in df.columns:
            df[col] = df[col].astype(str)
    df = df.sort_values(["store_id", "product_id", "date"]).reset_index(drop=True)
    logger.info("Loaded %d sales rows from %s", len(df), csv_path.name)
    return df, report


def load_inventory(path: str | Path | None) -> pd.DataFrame | None:
    """Read the optional inventory snapshot; return ``None`` if unavailable."""
    if path is None or not Path(path).is_file():
        return None
    df = pd.read_csv(path)
    missing = [c for c in INVENTORY_COLUMNS if c not in df.columns]
    if missing:
        raise DataValidationError(f"Inventory file is missing column(s): {', '.join(missing)}.")
    df["current_stock"] = pd.to_numeric(df["current_stock"], errors="coerce")
    if df["current_stock"].isna().any() or (df["current_stock"] < 0).any():
        raise DataValidationError("Inventory 'current_stock' must be numeric and >= 0.")
    df["store_id"] = df["store_id"].astype(str)
    df["product_id"] = df["product_id"].astype(str)
    return df[INVENTORY_COLUMNS]


@dataclass(frozen=True, eq=False)  # identity-based hash: instances are used as cache keys
class SalesRepository:
    """Immutable bundle of the loaded data shared by API, scripts and tests."""

    sales: pd.DataFrame
    inventory: pd.DataFrame | None
    report: ValidationReport
    source_label: str

    @classmethod
    def from_files(cls, sales_path: str | Path, inventory_path: str | Path | None = None,
                   source_label: str = "user-provided dataset") -> SalesRepository:
        sales, report = load_sales(sales_path)
        return cls(sales, load_inventory(inventory_path), report, source_label)

    @classmethod
    def from_frame(cls, sales: pd.DataFrame, inventory: pd.DataFrame | None = None,
                   source_label: str = "in-memory data") -> SalesRepository:
        """Build a repository from a DataFrame (used by tests)."""
        report = validate_sales_frame(sales)
        sales = sales.copy()
        sales["date"] = pd.to_datetime(sales["date"])
        sales = sales.sort_values(["store_id", "product_id", "date"]).reset_index(drop=True)
        return cls(sales, inventory, report, source_label)

    @property
    def stores(self) -> list[str]:
        return sorted(self.sales["store_id"].unique().tolist())

    @property
    def products(self) -> list[str]:
        return sorted(self.sales["product_id"].unique().tolist())

    def products_for_store(self, store_id: str) -> list[str]:
        subset = self.sales.loc[self.sales["store_id"] == store_id, "product_id"]
        return sorted(subset.unique().tolist())


@lru_cache(maxsize=1)
def get_repository() -> SalesRepository:
    """Load the configured dataset once per process."""
    settings = get_settings()
    return SalesRepository.from_files(settings.sales_path, settings.inventory_path,
                                      settings.data_source_label)
