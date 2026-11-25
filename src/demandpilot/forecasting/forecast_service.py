"""Forecasting orchestration: validate -> evaluate candidates -> select -> forecast."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from demandpilot.config import get_settings
from demandpilot.data.preprocessing import (
    build_series,
    count_missing,
    fill_missing,
    observed_days,
    peer_average_series,
)
from demandpilot.exceptions import InsufficientHistoryError, InvalidRequestError
from demandpilot.forecasting.evaluator import ModelEvaluation, evaluate_model
from demandpilot.forecasting.models import ModelFactory, default_candidates

logger = logging.getLogger(__name__)

UNCERTAINTY_NOTE = ("No prediction intervals are provided: no validated uncertainty method is implemented. "
                    "Use the validation errors as an indication of typical accuracy.")


@dataclass
class ForecastResult:
    """Everything the API, the frontend and the assistant need about one forecast."""

    store_id: str | None
    product_id: str | None
    horizon: int
    selected_model: str
    forecast: pd.DataFrame            # columns: date, prediction
    metrics: dict[str, float | None]  # validation metrics of the selected model
    model_comparison: list[dict]
    backtest: pd.DataFrame            # selected model: date, actual, predicted, fold
    history_start: str
    history_end: str
    n_observations: int
    n_missing_filled: int
    selection_rule: str
    warnings: list[str] = field(default_factory=list)
    fallback: dict | None = None

    @property
    def total_expected(self) -> float:
        return float(self.forecast["prediction"].sum())

    def to_dict(self) -> dict:
        """JSON-serializable representation."""
        return {
            "store_id": self.store_id, "product_id": self.product_id, "horizon": self.horizon,
            "selected_model": self.selected_model,
            "forecast": [{"date": d.strftime("%Y-%m-%d"), "prediction": round(float(v), 3)}
                         for d, v in zip(self.forecast["date"], self.forecast["prediction"], strict=True)],
            "total_expected_demand": round(self.total_expected, 3),
            "metrics": self.metrics, "model_comparison": self.model_comparison,
            "backtest": [{"date": r.date.strftime("%Y-%m-%d"), "actual": float(r.actual),
                          "predicted": round(float(r.predicted), 3), "fold": int(r.fold)}
                         for r in self.backtest.itertuples()],
            "history_start": self.history_start, "history_end": self.history_end,
            "n_observations": self.n_observations, "n_missing_filled": self.n_missing_filled,
            "selection_rule": self.selection_rule, "warnings": self.warnings,
            "fallback": self.fallback, "uncertainty": None, "uncertainty_note": UNCERTAINTY_NOTE,
        }


class ForecastService:
    """Select the best candidate model on chronological validation and forecast.

    Args:
        candidates: model factories, ordered from simplest to most complex.
        n_folds: number of rolling-origin validation folds.
        min_history_days: below this many observed days, a series is "too short".
        tolerance: a more complex model must beat the simplest near-best one by
            more than this relative margin (default 2%) to be selected.
    """

    def __init__(self, candidates: list[ModelFactory] | None = None, n_folds: int = 3,
                 min_history_days: int | None = None, tolerance: float = 0.02) -> None:
        settings = get_settings()
        self.candidates = candidates or default_candidates()
        self.n_folds = n_folds
        self.min_history_days = min_history_days or settings.min_history_days
        self.max_horizon = settings.max_horizon
        self.tolerance = tolerance

    # ------------------------------------------------------------------ #
    def check_horizon(self, horizon: int) -> None:
        if not isinstance(horizon, int) or horizon < 1 or horizon > self.max_horizon:
            raise InvalidRequestError(f"Forecast horizon must be an integer between 1 and {self.max_horizon} days.")

    def _validation_horizon(self, n: int, horizon: int) -> int:
        """Validate on the requested horizon, but never on more than ~1/4 of the history."""
        return max(1, min(horizon, max(7, n // 4)))

    def _select(self, evaluations: list[ModelEvaluation]) -> tuple[ModelEvaluation, str]:
        ok = [e for e in evaluations if e.status == "ok"]
        if not ok:
            raise InsufficientHistoryError("No candidate model could be validated on this series.")

        def score(e: ModelEvaluation) -> float:
            wape_value = e.metrics.get("wape")
            return float("inf") if wape_value is None else wape_value

        best = min(ok, key=lambda e: (score(e), e.metrics["mae"]))
        if np.isinf(score(best)):  # all-zero validation windows: WAPE undefined, fall back to MAE
            best_mae = min(e.metrics["mae"] for e in ok)
            chosen = next(e for e in ok if e.metrics["mae"] <= best_mae * (1 + self.tolerance) + 1e-12)
            return chosen, "lowest MAE (WAPE undefined: no sales in the validation windows)"
        chosen = next(e for e in ok if score(e) <= score(best) * (1 + self.tolerance) + 1e-12)
        if chosen is not best:
            rule = (f"simplest model within {self.tolerance:.0%} of the best validation WAPE "
                    f"({best.model} was marginally better)")
        else:
            rule = "lowest validation WAPE"
        return chosen, rule

    # ------------------------------------------------------------------ #
    def forecast_series(self, y: pd.Series, horizon: int, store_id: str | None = None,
                        product_id: str | None = None) -> ForecastResult:
        """Forecast a daily series (may contain NaN gaps, which are interpolated)."""
        self.check_horizon(horizon)
        if observed_days(y) < self.min_history_days:
            raise InsufficientHistoryError(
                f"Only {observed_days(y)} days of history; at least {self.min_history_days} are required.")
        n_missing = count_missing(y)
        y = fill_missing(y)
        if not np.isfinite(y.to_numpy()).all() or (y < 0).any():
            raise InsufficientHistoryError("The series contains invalid values (negative or non-finite).")

        warnings_: list[str] = []
        if n_missing:
            warnings_.append(f"{n_missing} missing day(s) were filled by linear interpolation.")
        if float(y.sum()) == 0.0:
            warnings_.append("The series contains no sales at all; the forecast is zero.")

        val_h = self._validation_horizon(len(y), horizon)
        evaluations = [evaluate_model(factory, y, val_h, self.n_folds) for factory in self.candidates]
        chosen, rule = self._select(evaluations)
        for e in evaluations:
            if e.status == "skipped":
                warnings_.append(f"Model '{e.model}' skipped: {e.reason}")
        if val_h < horizon:
            warnings_.append(f"Validation used a {val_h}-day window (shorter than the {horizon}-day horizon) because history is limited.")

        factory = next(f for f in self.candidates if f().name == chosen.model)
        final_model = factory().fit(y)
        predictions = final_model.predict(horizon)
        future = pd.date_range(y.index[-1] + pd.Timedelta(days=1), periods=horizon, freq="D")

        comparison = [{"model": e.model, "description": e.description, "status": e.status, "reason": e.reason,
                       "n_folds": e.n_folds, "selected": e.model == chosen.model, **{
                           k: e.metrics.get(k) for k in ("mae", "rmse", "wape", "mape")}}
                      for e in evaluations]
        return ForecastResult(
            store_id=store_id, product_id=product_id, horizon=horizon, selected_model=chosen.model,
            forecast=pd.DataFrame({"date": future, "prediction": predictions}), metrics=chosen.metrics,
            model_comparison=comparison, backtest=chosen.backtest, history_start=y.index[0].strftime("%Y-%m-%d"),
            history_end=y.index[-1].strftime("%Y-%m-%d"), n_observations=len(y), n_missing_filled=n_missing,
            selection_rule=rule, warnings=warnings_)

    def forecast_pair(self, df: pd.DataFrame, store_id: str | None, product_id: str | None,
                      horizon: int) -> ForecastResult:
        """Forecast a store/product selection, with a fallback for short histories."""
        self.check_horizon(horizon)
        own = build_series(df, store_id, product_id)
        if observed_days(own) >= self.min_history_days:
            return self.forecast_series(own, horizon, store_id, product_id)
        return self._fallback(df, own, store_id, product_id, horizon)

    def _fallback(self, df: pd.DataFrame, own: pd.Series, store_id: str | None, product_id: str | None,
                  horizon: int) -> ForecastResult:
        n_own = observed_days(own)
        if store_id is None or product_id is None:
            raise InsufficientHistoryError(
                f"Only {n_own} day(s) of history for this selection; at least {self.min_history_days} are required.")
        peer = peer_average_series(df, store_id, product_id)
        if peer is None or observed_days(peer[0]) < self.min_history_days:
            raise InsufficientHistoryError(
                f"{product_id} has only {n_own} day(s) of history in {store_id} (minimum {self.min_history_days}) "
                "and no comparable products exist to build a fallback. No forecast was produced.")
        peer_series, level = peer
        result = self.forecast_series(peer_series, horizon, store_id, product_id)

        overlap = peer_series.reindex(own.index)
        valid = own.notna() & overlap.notna()
        scale, scaled = 1.0, False
        if valid.sum() >= 3 and overlap[valid].mean() > 0:
            scale = float(own[valid].mean() / overlap[valid].mean())
            scaled = True
            result.forecast["prediction"] = result.forecast["prediction"] * scale
        result.fallback = {
            "strategy": level, "own_history_days": n_own, "min_history_days": self.min_history_days,
            "scale_factor": round(scale, 3) if scaled else None,
        }
        result.n_observations, result.n_missing_filled = n_own, 0
        result.warnings.insert(0, (
            f"LIMITED HISTORY: {product_id} has only {n_own} day(s) of sales in {store_id}. "
            f"This forecast is derived from the {level}"
            + (f", scaled by {scale:.2f} to match the product's own recent level" if scaled else "")
            + ". Validation metrics describe that average series, not this product. Treat it as a rough planning guide."))
        return result


class ForecastProvider:
    """Forecast access bound to one dataset, with a small in-memory cache.

    The API, the frontend pages and the assistant often ask for the same
    forecast repeatedly; caching avoids refitting every candidate model each time.
    """

    MAX_ENTRIES = 256

    def __init__(self, df: pd.DataFrame, service: ForecastService | None = None) -> None:
        self._df = df
        self.service = service or ForecastService()
        self._cache: dict[tuple, ForecastResult] = {}

    def get(self, store_id: str | None, product_id: str | None, horizon: int) -> ForecastResult:
        """Return the (possibly cached) forecast for a selection and horizon."""
        key = (store_id, product_id, horizon)
        if key not in self._cache:
            if len(self._cache) >= self.MAX_ENTRIES:
                self._cache.pop(next(iter(self._cache)))
            self._cache[key] = self.service.forecast_pair(self._df, store_id, product_id, horizon)
        return self._cache[key]
