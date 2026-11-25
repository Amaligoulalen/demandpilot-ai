"""FastAPI entry point: ``uvicorn demandpilot.api.main:app --reload``."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from demandpilot import __version__
from demandpilot.api import schemas
from demandpilot.api.routes import agent, forecasts, insights, sales
from demandpilot.config import get_settings
from demandpilot.data.loader import get_repository
from demandpilot.exceptions import (
    DataValidationError,
    DemandPilotError,
    InsufficientHistoryError,
    InvalidRequestError,
    ModelNotApplicableError,
    NotFoundError,
)
from demandpilot.utils.logging_config import configure_logging

logger = logging.getLogger(__name__)

STATUS_BY_ERROR: dict[type[DemandPilotError], int] = {
    NotFoundError: 404,
    InvalidRequestError: 400,
    InsufficientHistoryError: 422,
    ModelNotApplicableError: 422,
    DataValidationError: 503,
}


def _error(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": {"code": code, "message": message}})


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Load the dataset at startup so configuration problems show up immediately."""
    configure_logging(get_settings().log_level)
    try:
        get_repository()
    except DemandPilotError:
        logger.exception("The dataset could not be loaded; /health will report 'degraded'.")
    yield


def create_app() -> FastAPI:
    """Application factory."""
    app = FastAPI(title="DemandPilot AI API", version=__version__, lifespan=lifespan,
                  description="Demand forecasting decision-support API (MVP).")

    @app.exception_handler(DemandPilotError)
    async def handle_domain_error(_: Request, exc: DemandPilotError) -> JSONResponse:
        status = next((s for t, s in STATUS_BY_ERROR.items() if isinstance(exc, t)), 400)
        return _error(status, exc.code, str(exc))

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        problems = "; ".join(f"{'.'.join(str(p) for p in e['loc'][1:])}: {e['msg']}" for e in exc.errors())
        return _error(422, "invalid_request", f"Invalid request parameters ({problems}).")

    @app.exception_handler(Exception)
    async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error", exc_info=exc)  # details stay in the server log only
        return _error(500, "internal_error", "An unexpected error occurred. Please try again or contact the team.")

    @app.get("/", response_model=schemas.RootResponse, tags=["system"])
    def root() -> dict:
        """API identity and pointers."""
        return {"name": "DemandPilot AI API", "version": __version__, "docs_url": "/docs",
                "data_source": get_settings().data_source_label}

    @app.get("/health", response_model=schemas.HealthResponse, tags=["system"])
    def health() -> dict:
        """Liveness plus dataset status."""
        settings = get_settings()
        try:
            n_rows, loaded = len(get_repository().sales), True
        except DemandPilotError:
            n_rows, loaded = None, False
        return {"status": "ok" if loaded else "degraded", "data_loaded": loaded, "n_rows": n_rows,
                "data_source": settings.data_source_label, "llm_enabled": settings.llm_enabled,
                "version": __version__}

    for router_module in (sales, insights, forecasts, agent):
        app.include_router(router_module.router)
    return app


app = create_app()
