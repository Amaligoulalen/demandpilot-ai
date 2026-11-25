"""Dataset loading, validation, missing values and aggregation."""

from __future__ import annotations

import pandas as pd
import pytest

from demandpilot.config import SAMPLE_DIR, Settings
from demandpilot.data.loader import SalesRepository, load_inventory, load_sales
from demandpilot.data.preprocessing import (
    build_series,
    convert_m5,
    count_missing,
    fill_missing,
    peer_average_series,
)
from demandpilot.data.validator import validate_sales_frame
from demandpilot.exceptions import DataValidationError, NotFoundError

from .conftest import SAMPLE_SALES, make_frame


def test_sample_loads_with_expected_structure():
    df, report = load_sales(SAMPLE_SALES)
    assert {"date", "store_id", "product_id", "sales", "price", "promotion", "holiday", "weekday"} <= set(df.columns)
    assert df["store_id"].nunique() >= 2 and df["product_id"].nunique() >= 5
    assert df["date"].nunique() >= 300
    assert (df["sales"] == 0).any(), "the sample must contain zero-sales days"
    assert report.n_rows == len(df) and not report.missing_values


def test_sample_is_small_enough_for_git():
    assert SAMPLE_SALES.stat().st_size < 1_000_000


def test_missing_file_gives_clear_error(tmp_path):
    with pytest.raises(DataValidationError, match="not found"):
        load_sales(tmp_path / "nope.csv")


@pytest.mark.parametrize("mutation, message", [
    (lambda d: d.drop(columns=["sales"]), "Missing required column"),
    (lambda d: d.assign(sales=-1), "Negative sales"),
    (lambda d: d.assign(sales="abc"), "non-numeric"),
    (lambda d: d.assign(date="not-a-date"), "unparseable date"),
    (lambda d: pd.concat([d, d.iloc[[0]]]), "Duplicate"),
    (lambda d: d.iloc[0:0], "empty"),
])
def test_invalid_data_is_rejected(mutation, message):
    with pytest.raises(DataValidationError, match=message):
        validate_sales_frame(mutation(make_frame([5, 6, 7])))


def test_missing_sales_are_reported_and_interpolated():
    frame = make_frame([10.0, None, 14.0, 16.0])
    report = validate_sales_frame(frame)
    assert report.missing_values == {"sales": 1}
    series = build_series(frame, "S1", "P1")
    assert count_missing(series) == 1
    assert fill_missing(series).tolist() == [10.0, 12.0, 14.0, 16.0]


def test_missing_calendar_days_stay_nan_not_zero():
    frame = make_frame([5, 6, 7, 8]).drop(index=2)
    series = build_series(frame, "S1", "P1")
    assert len(series) == 4 and series.isna().sum() == 1


def test_zero_sales_are_preserved_by_interpolation():
    series = build_series(make_frame([5, 0, 7]), "S1", "P1")
    assert fill_missing(series).tolist() == [5, 0, 7]


def test_sales_aggregation_sums_over_stores_and_products():
    frame = pd.concat([make_frame([1, 2, 3], store="A", product="X"), make_frame([10, 20, 30], store="B", product="X"),
                       make_frame([100, 200, 300], store="A", product="Y")], ignore_index=True)
    assert build_series(frame, None, "X").tolist() == [11, 22, 33]
    assert build_series(frame, "A", None).tolist() == [101, 202, 303]
    assert build_series(frame).tolist() == [111, 222, 333]


def test_unknown_store_or_product_raises_not_found():
    frame = make_frame([1, 2, 3])
    with pytest.raises(NotFoundError, match="store"):
        build_series(frame, "ZZ", None)
    with pytest.raises(NotFoundError, match="product"):
        build_series(frame, None, "ZZ")


def test_peer_average_prefers_same_category():
    frame = pd.concat([make_frame([10] * 5, product="A", category="FOOD"), make_frame([20] * 5, product="B", category="FOOD"),
                       make_frame([99] * 5, product="C", category="TOYS")], ignore_index=True)
    series, level = peer_average_series(frame, "S1", "A")
    assert "category" in level and series.tolist() == [20.0] * 5


def test_repository_lists_stores_and_products(sample_repo):
    assert sample_repo.stores == sorted(sample_repo.stores) and "CA_1" in sample_repo.stores
    assert set(sample_repo.products_for_store("CA_1")) <= set(sample_repo.products)


def test_inventory_validation(tmp_path):
    bad = tmp_path / "inv.csv"
    bad.write_text("store_id,product_id,current_stock\nA,X,-3\n")
    with pytest.raises(DataValidationError):
        load_inventory(bad)
    assert load_inventory(tmp_path / "missing.csv") is None


def test_sample_data_is_labelled_synthetic():
    settings = Settings(SAMPLE_DIR / "sales_sample.csv", None, "INFO", 90, 28, "", "m")
    assert settings.uses_sample_data and "synthetic" in settings.data_source_label
    other = Settings(SAMPLE_DIR.parent / "processed" / "x.csv", None, "INFO", 90, 28, "", "m")
    assert not other.uses_sample_data


def test_from_frame_builds_repository(weekly_frame):
    repo = SalesRepository.from_frame(weekly_frame)
    assert repo.stores == ["S1"] and repo.products == ["P1"]


def test_convert_m5_on_tiny_m5_formatted_files(tmp_path):
    """The converter is checked on a tiny hand-made file that mimics the official M5 layout."""
    days = [f"d_{i}" for i in range(1, 5)]
    wide = pd.DataFrame({"id": ["a_CA_1_evaluation", "b_CA_1_evaluation"], "item_id": ["FOODS_1_001", "FOODS_1_002"],
                         "dept_id": ["FOODS_1"] * 2, "cat_id": ["FOODS"] * 2, "state_id": ["CA"] * 2,
                         "store_id": ["CA_1"] * 2, **{d: [i + 1, 0] for i, d in enumerate(days)}})
    wide.to_csv(tmp_path / "sales_train_evaluation.csv", index=False)
    pd.DataFrame({"d": days, "date": pd.date_range("2016-01-01", periods=4).strftime("%Y-%m-%d"),
                  "wm_yr_wk": [11548] * 4, "weekday": ["Friday", "Saturday", "Sunday", "Monday"],
                  "event_name_1": [None, None, "Easter", None]}).to_csv(tmp_path / "calendar.csv", index=False)
    pd.DataFrame({"store_id": ["CA_1"] * 2, "item_id": ["FOODS_1_001", "FOODS_1_002"], "wm_yr_wk": [11548] * 2,
                  "sell_price": [2.0, 3.0]}).to_csv(tmp_path / "sell_prices.csv", index=False)
    out = convert_m5(tmp_path, tmp_path / "out.csv", stores=["CA_1"], n_items=2, n_days=4)
    assert len(out) == 8 and out["holiday"].sum() == 2
    reloaded, _ = load_sales(tmp_path / "out.csv")
    assert set(reloaded["product_id"]) == {"FOODS_1_001", "FOODS_1_002"}


def test_convert_m5_reports_missing_files(tmp_path):
    with pytest.raises(DataValidationError, match="not found"):
        convert_m5(tmp_path, tmp_path / "out.csv")
