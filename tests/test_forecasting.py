"""Forecasting models and the selection service."""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from demandpilot.exceptions import InsufficientHistoryError, InvalidRequestError
from demandpilot.forecasting.baselines import (
    MovingAverageForecaster,
    NaiveForecaster,
    SeasonalAverageForecaster,
    SeasonalNaiveForecaster,
)
from demandpilot.forecasting.forecast_service import ForecastProvider, ForecastService
from demandpilot.forecasting.models import ExponentialSmoothingForecaster

from .conftest import WEEK_PATTERN, make_frame


def test_naive_repeats_last_value(weekly_series):
    pred = NaiveForecaster().fit(weekly_series).predict(5)
    assert pred.tolist() == [weekly_series.iloc[-1]] * 5


def test_moving_average_uses_last_window(weekly_series):
    pred = MovingAverageForecaster(window=7).fit(weekly_series).predict(3)
    assert pred.tolist() == [pytest.approx(np.mean(WEEK_PATTERN))] * 3


def test_moving_average_needs_enough_history():
    with pytest.raises(InsufficientHistoryError):
        MovingAverageForecaster(window=7).fit(pd.Series([1.0, 2.0, 3.0]))


def test_seasonal_naive_continues_the_weekly_pattern(weekly_series):
    # The series ends on a Sunday, so the forecast must start on Monday.
    pred = SeasonalNaiveForecaster().fit(weekly_series).predict(10)
    assert pred.tolist() == (WEEK_PATTERN + WEEK_PATTERN)[:10]


def test_seasonal_average_continues_the_weekly_pattern(weekly_series):
    pred = SeasonalAverageForecaster().fit(weekly_series.iloc[:-2]).predict(7)  # ends on Friday
    expected = np.roll(WEEK_PATTERN, -5)  # next day is Saturday
    assert pred.tolist() == pytest.approx(expected.tolist())


def test_seasonal_models_refuse_short_series():
    short = pd.Series(np.arange(10.0))
    for model in (SeasonalNaiveForecaster(), SeasonalAverageForecaster(), ExponentialSmoothingForecaster()):
        with pytest.raises(InsufficientHistoryError):
            model.fit(short)


def test_exponential_smoothing_returns_non_negative_finite_values(weekly_series):
    noisy = weekly_series + np.random.default_rng(0).normal(0, 1, len(weekly_series))
    pred = ExponentialSmoothingForecaster().fit(noisy.clip(lower=0)).predict(14)
    assert len(pred) == 14 and np.isfinite(pred).all() and (pred >= 0).all()


def test_forecast_horizon_and_future_dates(weekly_series):
    result = ForecastService().forecast_series(weekly_series, horizon=10)
    assert len(result.forecast) == 10
    assert result.forecast["date"].iloc[0] == weekly_series.index[-1] + pd.Timedelta(days=1)
    assert result.forecast["date"].is_monotonic_increasing and (result.forecast["prediction"] >= 0).all()


@pytest.mark.parametrize("horizon", [0, -3, 91])
def test_invalid_horizon_is_rejected(weekly_series, horizon):
    with pytest.raises(InvalidRequestError, match="horizon"):
        ForecastService().forecast_series(weekly_series, horizon=horizon)


def test_selects_seasonal_model_on_seasonal_data_and_baseline_on_flat_data(weekly_series):
    seasonal = ForecastService().forecast_series(weekly_series, 7)
    assert seasonal.selected_model == "seasonal_naive"  # perfect fit, simplest of the equal models
    flat = pd.Series(8.0, index=weekly_series.index)
    result = ForecastService().forecast_series(flat, 7)
    assert result.selected_model == "naive" and result.forecast["prediction"].tolist() == [8.0] * 7


def test_complex_model_is_not_chosen_for_a_negligible_gain(weekly_series):
    service = ForecastService(tolerance=0.5)  # very tolerant: the simplest decent model must win
    assert service.forecast_series(weekly_series, 7).selected_model in {"naive", "moving_average", "seasonal_naive"}


def test_model_selection_is_validation_based_not_future_based(weekly_series):
    result = ForecastService().forecast_series(weekly_series, 7)
    assert result.backtest["date"].max() <= weekly_series.index[-1]
    assert result.forecast["date"].min() > weekly_series.index[-1]


def test_short_series_is_handled_gracefully():
    short = pd.Series(np.arange(10.0), index=pd.date_range("2025-01-01", periods=10))
    with pytest.raises(InsufficientHistoryError, match="at least"):
        ForecastService().forecast_series(short, 7)


def test_moderate_history_skips_complex_models_without_crashing():
    idx = pd.date_range("2025-01-01", periods=30)
    y = pd.Series(np.resize(WEEK_PATTERN, 30).astype(float), index=idx)
    result = ForecastService().forecast_series(y, 7)
    skipped = [c["model"] for c in result.model_comparison if c["status"] == "skipped"]
    assert "exponential_smoothing" in skipped and result.selected_model != "exponential_smoothing"
    assert any("skipped" in w for w in result.warnings)


def test_all_zero_series_does_not_crash(weekly_series):
    zeros = weekly_series * 0
    result = ForecastService().forecast_series(zeros, 7)
    assert result.metrics["wape"] is None and result.forecast["prediction"].sum() == 0
    assert any("no sales" in w for w in result.warnings)


def test_missing_days_are_filled_and_reported(weekly_series):
    gappy = weekly_series.copy()
    gappy.iloc[[10, 11]] = np.nan
    result = ForecastService().forecast_series(gappy, 7)
    assert result.n_missing_filled == 2 and any("interpolation" in w for w in result.warnings)


def test_result_is_json_serializable(weekly_series):
    payload = ForecastService().forecast_series(weekly_series, 7).to_dict()
    assert json.loads(json.dumps(payload))["uncertainty"] is None  # no fake confidence interval


def test_new_product_uses_peer_fallback_with_explicit_warning():
    peers = make_frame(np.resize(WEEK_PATTERN, 60).tolist(), product="OLD", category="FOOD")
    new = make_frame([9, 11, 10, 12, 14], product="NEW", category="FOOD", start="2025-03-06")
    frame = pd.concat([peers, new], ignore_index=True)
    result = ForecastService().forecast_pair(frame, "S1", "NEW", 7)
    assert result.fallback and "category" in result.fallback["strategy"]
    assert result.warnings[0].startswith("LIMITED HISTORY")


def test_new_product_without_any_peer_returns_clear_error():
    new = make_frame([9, 11, 10], product="NEW")
    with pytest.raises(InsufficientHistoryError, match="No forecast was produced"):
        ForecastService().forecast_pair(new, "S1", "NEW", 7)


def test_all_store_selection_with_short_history_has_no_fallback():
    with pytest.raises(InsufficientHistoryError):
        ForecastService().forecast_pair(make_frame([1, 2, 3]), None, None, 7)


def test_provider_caches_results(weekly_frame):
    provider = ForecastProvider(weekly_frame)
    assert provider.get("S1", "P1", 7) is provider.get("S1", "P1", 7)
