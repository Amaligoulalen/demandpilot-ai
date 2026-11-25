"""Dependency providers (overridable in tests with ``app.dependency_overrides``)."""

from __future__ import annotations

from functools import lru_cache

from demandpilot.agent.explanation_service import ExplanationService
from demandpilot.agent.llm import build_llm_provider
from demandpilot.agent.tools import AgentTools
from demandpilot.config import get_settings
from demandpilot.data.loader import SalesRepository, get_repository
from demandpilot.forecasting.forecast_service import ForecastProvider


def get_repo() -> SalesRepository:
    """Shared, validated dataset."""
    return get_repository()


@lru_cache(maxsize=4)
def _provider_for(repo: SalesRepository) -> ForecastProvider:
    return ForecastProvider(repo.sales)


@lru_cache(maxsize=4)
def _agent_for(repo: SalesRepository) -> ExplanationService:
    tools = AgentTools(repo, _provider_for(repo))
    return ExplanationService(tools, build_llm_provider(get_settings()))


def get_provider() -> ForecastProvider:
    return _provider_for(get_repo())


def get_agent() -> ExplanationService:
    return _agent_for(get_repo())
