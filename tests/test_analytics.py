"""Sales analysis, trends and inventory heuristics."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from demandpilot.analytics import inventory as inv
from demandpilot.analytics import sales_analysis as sa
from demandpilot.analytics.seasonality import classify_change, weekday_profile, window_change
from demandpilot.data.preprocessing import build_series
from demandpilot.exceptions import InvalidRequestError

from .conftest import make_frame


def test_sales_summary_values():
    frame = make_frame([0, 10, 20, 30])
    s = sa.sales_summary(frame, "S1", "P1")
    assert s["total_sales"] == 60 and s["avg_daily_sales"] == 15
    assert s["min_daily_sales"] == 0 and s["max_daily_sales"] == 30
    assert s["zero_sales_days"] == 1 and s["missing_days"] == 0


def test_sales_summary_counts_missing_values():
    s = sa.sales_summary(make_frame([5.0, None, 7.0]), "S1", "P1")
    assert s["missing_days"] == 1 and s["missing_sales_values"] == 1 and s["total_sales"] == 12


def test_history_filters_by_date(weekly_frame):
    out = sa.sales_history(weekly_frame, "S1", "P1", start="2025-02-01")
    assert out["date"].min() >= pd.Timestamp("2025-02-01")
    with pytest.raises(InvalidRequestError):
        sa.sales_history(weekly_frame, "S1", "P1", start="garbage")


def test_rankings_are_sorted():
    frame = pd.concat([make_frame([1] * 5, product="A"), make_frame([9] * 5, product="B"),
                       make_frame([5] * 5, store="S2", product="A")], ignore_index=True)
    assert [r["product_id"] for r in sa.top_products(frame)] == ["B", "A"]
    assert sa.top_stores(frame)[0]["store_id"] == "S1"


def test_classify_change_and_window_change():
    assert classify_change(0.2) == "increasing" and classify_change(-0.2) == "declining"
    assert classify_change(0.02) == "stable" and classify_change(None) == "unknown"
    series = build_series(make_frame([10] * 28 + [15] * 28), "S1", "P1")
    wc = window_change(series, 28)
    assert wc["change_pct"] == pytest.approx(0.5) and wc["direction"] == "increasing"
    assert window_change(series.iloc[:20], 28)["direction"] == "unknown"


def test_weekday_profile_identifies_weekend_peak(weekly_series):
    profile = weekday_profile(weekly_series)
    assert max(profile, key=profile.get) == "Saturday" and profile["Saturday"] > 1


def _risk_frame():
    return pd.concat([make_frame([10] * 60, product="A"), make_frame([10] * 60, product="B"),
                      make_frame([10] * 60, product="C"), make_frame([10] * 60, product="D")], ignore_index=True)


def test_inventory_statuses_with_stock_data():
    stock = pd.DataFrame({"store_id": "S1", "product_id": ["A", "B", "C", "D"], "current_stock": [0, 30, 150, 900]})
    by_product = {r["product_id"]: r for r in inv.inventory_risks(_risk_frame(), stock, lead_time_days=7)}
    assert by_product["A"]["status"] == "out_of_stock_reported" and by_product["A"]["risk_type"] == "confirmed"
    assert by_product["B"]["status"] == "estimated_risk_high" and by_product["B"]["risk_type"] == "estimated"
    assert by_product["C"]["status"] == "ok" and by_product["C"]["days_of_cover"] == pytest.approx(15.0)
    assert by_product["D"]["status"] == "possible_overstock"
    assert by_product["B"]["projected_shortfall_units"] == pytest.approx(10 * 14 - 30)


def test_estimated_risk_is_never_labelled_confirmed():
    stock = pd.DataFrame({"store_id": "S1", "product_id": ["A"], "current_stock": [5]})
    item = inv.inventory_risks(_risk_frame(), stock)[0]
    assert item["risk_type"] == "estimated"


def test_without_stock_data_risk_is_not_assessable():
    items = inv.inventory_risks(_risk_frame(), None)
    assert all(i["status"] == "no_stock_data" and i["risk_type"] == "not_assessable"
               and not i["stock_data_available"] for i in items)


def test_rising_demand_without_stock_data_is_flagged_as_monitor_only():
    frame = make_frame([10] * 28 + [20] * 28)
    item = inv.inventory_risks(frame, None)[0]
    assert item["status"] == "monitor_demand_change" and "cannot be assessed" in item["note"]


def test_demand_changes_sorted_and_validated():
    frame = pd.concat([make_frame([10] * 28 + [20] * 28, product="UP"), make_frame([10] * 56, product="FLAT"),
                       make_frame([20] * 28 + [10] * 28, product="DOWN"), make_frame([5] * 10, product="NEW")],
                      ignore_index=True)
    rows = inv.demand_changes(frame)
    assert [r["product_id"] for r in rows][:3] == ["UP", "FLAT", "DOWN"] and rows[-1]["direction"] == "unknown"
    with pytest.raises(InvalidRequestError):
        inv.demand_changes(frame, window=3)
    assert np.isclose(rows[0]["change_pct"], 1.0)
