"""Metrics and chronological validation."""

from __future__ import annotations

import numpy as np
import pytest

from demandpilot.exceptions import InvalidRequestError
from demandpilot.forecasting.baselines import NaiveForecaster, SeasonalNaiveForecaster
from demandpilot.forecasting.evaluator import (
    chronological_split,
    compute_metrics,
    evaluate_model,
    mae,
    mape,
    rmse,
    rolling_origin_splits,
    wape,
)


def test_metrics_known_values():
    actual, pred = [10, 20, 30], [12, 18, 33]
    assert mae(actual, pred) == pytest.approx((2 + 2 + 3) / 3)
    assert rmse(actual, pred) == pytest.approx(np.sqrt((4 + 4 + 9) / 3))
    assert wape(actual, pred) == pytest.approx(7 / 60)


def test_perfect_forecast_has_zero_error():
    m = compute_metrics([5, 6, 7], [5, 6, 7])
    assert m["mae"] == 0 and m["rmse"] == 0 and m["wape"] == 0


def test_wape_is_undefined_not_infinite_when_total_actual_is_zero():
    assert wape([0, 0, 0], [1, 2, 3]) is None
    assert wape([0, 0, 0], [0, 0, 0]) is None
    assert compute_metrics([0, 0], [1, 1])["mae"] == 1  # other metrics still work


def test_mape_ignores_zero_actuals():
    assert mape([0, 10, 20], [5, 12, 18]) == pytest.approx((0.2 + 0.1) / 2)
    assert mape([0, 0], [1, 1]) is None


@pytest.mark.parametrize("a, p", [([1, 2], [1]), ([], []), ([[1, 2]], [[1, 2]])])
def test_metrics_reject_bad_shapes(a, p):
    with pytest.raises(InvalidRequestError):
        mae(a, p)


def test_chronological_split_keeps_order(weekly_series):
    train, test = chronological_split(weekly_series, 7)
    assert len(train) == 49 and len(test) == 7
    assert train.index.max() < test.index.min()
    with pytest.raises(InvalidRequestError):
        chronological_split(weekly_series, 0)


def test_rolling_origin_splits_are_chronological_and_non_overlapping():
    splits = rolling_origin_splits(n=60, horizon=7, n_folds=3, min_train=14)
    assert splits == [(39, 46), (46, 53), (53, 60)]
    for (train_end, test_end), (next_train_end, _) in zip(splits, splits[1:], strict=False):
        assert train_end < test_end <= next_train_end  # a test window never overlaps later training data


def test_rolling_origin_respects_min_train():
    assert rolling_origin_splits(n=25, horizon=7, n_folds=3, min_train=14) == [(18, 25)]
    assert rolling_origin_splits(n=20, horizon=7, n_folds=3, min_train=14) == []


def test_evaluate_model_on_perfect_pattern(weekly_series):
    result = evaluate_model(SeasonalNaiveForecaster, weekly_series, horizon=7)
    assert result.status == "ok" and result.metrics["wape"] == pytest.approx(0)
    assert result.backtest["date"].is_monotonic_increasing
    assert result.backtest["date"].min() > weekly_series.index[13]


def test_evaluate_model_skips_instead_of_crashing_on_short_series(weekly_series):
    result = evaluate_model(SeasonalNaiveForecaster, weekly_series.iloc[:10], horizon=7)
    assert result.status == "skipped" and "Not enough history" in result.reason
    assert evaluate_model(NaiveForecaster, weekly_series.iloc[:20], horizon=3).status == "ok"
