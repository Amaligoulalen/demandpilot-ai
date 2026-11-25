"""Simple, transparent baseline forecasters (always evaluated first)."""

from __future__ import annotations

import numpy as np
import pandas as pd

from demandpilot.forecasting.base import Forecaster


class NaiveForecaster(Forecaster):
    """Repeat the last observed value."""

    name = "naive"
    description = "Repeats the last observed daily sales value."

    def __init__(self) -> None:
        self._last = 0.0

    @property
    def min_history(self) -> int:
        return 1

    def fit(self, y: pd.Series) -> NaiveForecaster:
        self._check_history(y)
        self._last = float(y.iloc[-1])
        return self

    def predict(self, horizon: int) -> np.ndarray:
        return np.full(horizon, max(self._last, 0.0))


class MovingAverageForecaster(Forecaster):
    """Average of the last ``window`` days, repeated over the horizon."""

    name = "moving_average"

    def __init__(self, window: int = 7) -> None:
        if window < 1:
            raise ValueError("window must be >= 1")
        self.window = window
        self.description = f"Average of the last {window} days."
        self._level = 0.0

    @property
    def min_history(self) -> int:
        return self.window

    def fit(self, y: pd.Series) -> MovingAverageForecaster:
        self._check_history(y)
        self._level = float(y.iloc[-self.window:].mean())
        return self

    def predict(self, horizon: int) -> np.ndarray:
        return np.full(horizon, max(self._level, 0.0))


class SeasonalNaiveForecaster(Forecaster):
    """Repeat the last full season (e.g. same weekday of last week)."""

    name = "seasonal_naive"

    def __init__(self, season: int = 7) -> None:
        self.season = season
        self.description = f"Repeats the last {season}-day cycle (same weekday as last week)."
        self._pattern = np.zeros(season)

    @property
    def min_history(self) -> int:
        return 2 * self.season  # at least two full cycles, otherwise no pattern is observable

    def fit(self, y: pd.Series) -> SeasonalNaiveForecaster:
        self._check_history(y)
        self._pattern = y.iloc[-self.season:].to_numpy(dtype=float)
        return self

    def predict(self, horizon: int) -> np.ndarray:
        return np.clip(np.resize(self._pattern, horizon), 0.0, None)


class SeasonalAverageForecaster(Forecaster):
    """Average of the same weekday over the last ``n_seasons`` weeks (less noisy than seasonal naive)."""

    name = "seasonal_average"

    def __init__(self, season: int = 7, n_seasons: int = 4) -> None:
        self.season = season
        self.n_seasons = n_seasons
        self.description = f"Average of the same weekday over the last {n_seasons} weeks."
        self._pattern = np.zeros(season)

    @property
    def min_history(self) -> int:
        return 2 * self.season

    def fit(self, y: pd.Series) -> SeasonalAverageForecaster:
        self._check_history(y)
        usable = (min(len(y) // self.season, self.n_seasons)) * self.season
        recent = y.iloc[-usable:].to_numpy(dtype=float)
        # `usable` is a multiple of the season, so column 0 is the day right after the training data.
        self._pattern = recent.reshape(-1, self.season).mean(axis=0)
        return self

    def predict(self, horizon: int) -> np.ndarray:
        return np.clip(np.resize(self._pattern, horizon), 0.0, None)
