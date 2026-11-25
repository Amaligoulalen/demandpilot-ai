"""Domain exceptions shared by every layer (data, forecasting, API)."""

from __future__ import annotations


class DemandPilotError(Exception):
    """Base class for expected, user-presentable errors."""

    code = "demandpilot_error"


class DataValidationError(DemandPilotError):
    """The sales data does not respect the expected schema or rules."""

    code = "invalid_data"


class NotFoundError(DemandPilotError):
    """A requested store, product or series does not exist."""

    code = "not_found"


class InvalidRequestError(DemandPilotError):
    """A request parameter is outside the accepted range."""

    code = "invalid_request"


class InsufficientHistoryError(DemandPilotError):
    """Not enough observations to produce a reliable forecast."""

    code = "insufficient_history"


class ModelNotApplicableError(DemandPilotError):
    """A forecasting model cannot be fitted on the given series."""

    code = "model_not_applicable"
