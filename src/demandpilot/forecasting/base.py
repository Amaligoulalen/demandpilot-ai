"""Common interface implemented by every forecasting model."""

from __future__ import annotations

from abc import ABC, abstractmethod

import numpy as np
import pandas as pd


class Forecaster(ABC):
    """Contract shared by all models: ``fit`` on the past, ``predict`` the future.

    To add a model: subclass this class, set ``name``/``description``, implement
    ``min_history``, ``fit`` and ``predict``, then register it in
    ``models.default_candidates``.
    """

    name: str = "base"
    description: str = ""

    @property
    @abstractmethod
    def min_history(self) -> int:
        """Minimum number of daily observations required to fit the model."""

    @abstractmethod
    def fit(self, y: pd.Series) -> Forecaster:
        """Fit on a chronologically ordered daily series. Must not look ahead."""

    @abstractmethod
    def predict(self, horizon: int) -> np.ndarray:
        """Return ``horizon`` non-negative predictions following the training series."""

    def _check_history(self, y: pd.Series) -> None:
        from demandpilot.exceptions import InsufficientHistoryError

        if len(y) < self.min_history:
            raise InsufficientHistoryError(
                f"{self.name} needs at least {self.min_history} observations, got {len(y)}."
            )
