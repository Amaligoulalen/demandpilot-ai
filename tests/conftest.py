"""Shared fixtures. Everything is deterministic and offline."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from demandpilot.data.loader import SalesRepository

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_SALES = PROJECT_ROOT / "data" / "sample" / "sales_sample.csv"
SAMPLE_INVENTORY = PROJECT_ROOT / "data" / "sample" / "inventory_sample.csv"
WEEK_PATTERN = [10, 12, 11, 13, 15, 20, 18]  # Monday..Sunday


def make_frame(values, store: str = "S1", product: str = "P1", category: str = "CAT",
               start: str = "2025-01-06") -> pd.DataFrame:
    """Build a normalized sales frame from a list of daily values."""
    dates = pd.date_range(start, periods=len(values), freq="D")
    return pd.DataFrame({"date": dates, "store_id": store, "product_id": product, "category_id": category,
                         "sales": values})


@pytest.fixture()
def weekly_series() -> pd.Series:
    """8 weeks of a perfect weekly pattern, starting on a Monday."""
    idx = pd.date_range("2025-01-06", periods=56, freq="D")
    return pd.Series(np.resize(WEEK_PATTERN, 56).astype(float), index=idx, name="weekly")


@pytest.fixture()
def weekly_frame() -> pd.DataFrame:
    return make_frame(np.resize(WEEK_PATTERN, 56).tolist())


@pytest.fixture(scope="session")
def sample_repo() -> SalesRepository:
    return SalesRepository.from_files(SAMPLE_SALES, SAMPLE_INVENTORY, "synthetic development sample")
