"""Assistant endpoint (F5)."""

from __future__ import annotations

from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends

from demandpilot.agent.explanation_service import ExplanationService
from demandpilot.api import schemas
from demandpilot.api.dependencies import get_agent

router = APIRouter(prefix="/agent", tags=["agent"])
Agent = Annotated[ExplanationService, Depends(get_agent)]


@router.post("/chat", response_model=schemas.ChatResponse)
def chat(request: schemas.ChatRequest, agent: Agent) -> dict:
    """Answer a question using the application's computed results only."""
    reply = agent.chat(request.message, request.store_id, request.product_id, request.horizon)
    return asdict(reply)
