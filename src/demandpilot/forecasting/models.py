"""Statistical models and the registry of candidate forecasters."""

from __future__ import annotations

import warnings
from collections.abc import Callable

import numpy as np
import pandas as pd

from demandpilot.exceptions import ModelNotApplicableError
from demandpilot.forecasting.base import Forecaster
from demandpilot.forecasting.baselines import (
    MovingAverageForecaster,
    NaiveForecaster,
    SeasonalAverageForecaster,
    SeasonalNaiveForecaster,
)


class ExponentialSmoothingForecaster(Forecaster):
    """Holt-Winters exponential smoothing (damped additive trend, weekly seasonality)."""

    name = "exponential_smoothing"
    description = "Holt-Winters smoothing with damped trend and weekly seasonality (statsmodels)."

    def __init__(self, season: int = 7) -> None:
        self.season = season
        self._fitted = None

    @property
    def min_history(self) -> int:
        return 4 * self.season  # four weeks: enough for the seasonal states to be estimated

    def fit(self, y: pd.Series) -> ExponentialSmoothingForecaster:
        from statsmodels.tsa.holtwinters import ExponentialSmoothing

        self._check_history(y)
        values = y.to_numpy(dtype=float)
        if np.ptp(values) == 0:
            raise ModelNotApplicableError("Constant series: exponential smoothing is not informative.")
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                model = ExponentialSmoothing(values, trend="add", damped_trend=True, seasonal="add",
                                             seasonal_periods=self.season, initialization_method="estimated")
                self._fitted = model.fit(optimized=True)
        except (ValueError, np.linalg.LinAlgError, FloatingPointError) as exc:
            raise ModelNotApplicableError(f"Exponential smoothing failed to fit: {exc}") from exc
        return self

    def predict(self, horizon: int) -> np.ndarray:
        if self._fitted is None:
            raise ModelNotApplicableError("Model must be fitted before predicting.")
        forecast = np.asarray(self._fitted.forecast(horizon), dtype=float)
        if not np.isfinite(forecast).all():
            raise ModelNotApplicableError("Exponential smoothing produced non-finite values.")
        return np.clip(forecast, 0.0, None)


ModelFactory = Callable[[], Forecaster]


def default_candidates() -> list[ModelFactory]:
    """Candidate models, ordered from simplest to most complex.

    The order matters: when several models perform equally well, the service
    keeps the simplest one (see ``ForecastService.tolerance``).
    """
    return [
        NaiveForecaster,
        MovingAverageForecaster,
        SeasonalNaiveForecaster,
        SeasonalAverageForecaster,
        ExponentialSmoothingForecaster,
    ]
