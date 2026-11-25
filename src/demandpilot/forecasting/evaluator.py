"""Forecast accuracy metrics and chronological validation (no random splits)."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from demandpilot.exceptions import DemandPilotError, InvalidRequestError
from demandpilot.forecasting.base import Forecaster

logger = logging.getLogger(__name__)

METRIC_EXPLANATIONS = {
    "mae": "Mean Absolute Error: the average gap, in units sold per day, between forecast and actual sales. Lower is better.",
    "rmse": "Root Mean Squared Error: like MAE but large misses weigh more, so it highlights days with big surprises.",
    "wape": "Weighted Absolute Percentage Error: total absolute error divided by total actual sales (0.20 = 20% off). Robust to zero-sales days.",
    "mape": "Mean Absolute Percentage Error: average percentage miss, computed only on days with sales above zero.",
}


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def _as_arrays(actual: object, predicted: object) -> tuple[np.ndarray, np.ndarray]:
    a = np.asarray(actual, dtype=float)
    p = np.asarray(predicted, dtype=float)
    if a.shape != p.shape or a.ndim != 1:
        raise InvalidRequestError("Actual and predicted values must be 1-D arrays of the same length.")
    if a.size == 0:
        raise InvalidRequestError("Cannot compute metrics on empty arrays.")
    return a, p


def mae(actual: object, predicted: object) -> float:
    """Mean absolute error."""
    a, p = _as_arrays(actual, predicted)
    return float(np.mean(np.abs(a - p)))


def rmse(actual: object, predicted: object) -> float:
    """Root mean squared error."""
    a, p = _as_arrays(actual, predicted)
    return float(np.sqrt(np.mean((a - p) ** 2)))


def wape(actual: object, predicted: object) -> float | None:
    """Weighted absolute percentage error: sum|a-p| / sum(a).

    Returns ``None`` (undefined) when total actual sales are zero, instead of
    dividing by zero or returning a misleading number.
    """
    a, p = _as_arrays(actual, predicted)
    total = float(np.sum(np.abs(a)))
    if total == 0.0:
        return None
    return float(np.sum(np.abs(a - p)) / total)


def mape(actual: object, predicted: object) -> float | None:
    """MAPE restricted to days with actual sales > 0 (``None`` if there are none)."""
    a, p = _as_arrays(actual, predicted)
    mask = a > 0
    if not mask.any():
        return None
    return float(np.mean(np.abs((a[mask] - p[mask]) / a[mask])))


def compute_metrics(actual: object, predicted: object) -> dict[str, float | None]:
    """All metrics in one dict."""
    return {"mae": mae(actual, predicted), "rmse": rmse(actual, predicted),
            "wape": wape(actual, predicted), "mape": mape(actual, predicted)}


# --------------------------------------------------------------------------- #
# Chronological validation
# --------------------------------------------------------------------------- #
def chronological_split(y: pd.Series, test_size: int) -> tuple[pd.Series, pd.Series]:
    """Split a series into past (train) and most recent ``test_size`` days (test)."""
    if test_size < 1 or test_size >= len(y):
        raise InvalidRequestError(f"test_size must be between 1 and {len(y) - 1}.")
    return y.iloc[:-test_size], y.iloc[-test_size:]


def rolling_origin_splits(n: int, horizon: int, n_folds: int, min_train: int) -> list[tuple[int, int]]:
    """Return ``(train_end, test_end)`` index pairs, oldest first.

    Each fold trains on ``y[:train_end]`` and tests on ``y[train_end:test_end]``.
    Test windows are consecutive and never overlap the training data.
    """
    splits = []
    for k in range(n_folds):
        test_end = n - k * horizon
        train_end = test_end - horizon
        if train_end < min_train:
            break
        splits.append((train_end, test_end))
    return splits[::-1]


@dataclass
class ModelEvaluation:
    """Validation outcome of one candidate model."""

    model: str
    description: str
    status: str  # "ok" or "skipped"
    reason: str | None = None
    metrics: dict[str, float | None] = field(default_factory=dict)
    n_folds: int = 0
    backtest: pd.DataFrame | None = None  # columns: date, actual, predicted, fold


def evaluate_model(factory: Callable[[], Forecaster], y: pd.Series, horizon: int,
                   n_folds: int = 3, min_train: int = 14) -> ModelEvaluation:
    """Rolling-origin evaluation of one model; never raises for a model-specific failure."""
    probe = factory()
    splits = [(te, tt) for te, tt in rolling_origin_splits(len(y), horizon, n_folds, max(min_train, probe.min_history))]
    if not splits:
        return ModelEvaluation(probe.name, probe.description, "skipped",
                               f"Not enough history to validate: needs {max(min_train, probe.min_history) + horizon} days, has {len(y)}.")
    frames = []
    try:
        for fold, (train_end, test_end) in enumerate(splits, start=1):
            model = factory().fit(y.iloc[:train_end])
            test = y.iloc[train_end:test_end]
            pred = model.predict(len(test))
            frames.append(pd.DataFrame({"date": test.index, "actual": test.to_numpy(),
                                        "predicted": pred, "fold": fold}))
    except DemandPilotError as exc:
        logger.info("Model %s skipped: %s", probe.name, exc)
        return ModelEvaluation(probe.name, probe.description, "skipped", str(exc))
    backtest = pd.concat(frames, ignore_index=True)
    metrics = compute_metrics(backtest["actual"], backtest["predicted"])
    return ModelEvaluation(probe.name, probe.description, "ok", None, metrics, len(splits), backtest)
