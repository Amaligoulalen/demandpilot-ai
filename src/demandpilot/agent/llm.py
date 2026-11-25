"""Optional LLM wording layer, isolated behind a tiny interface.

The deterministic tools remain the source of truth. An LLM may only *rephrase*
an already computed answer, and its output is rejected if it contains numbers
that were not present in the facts (see :func:`numbers_are_grounded`).
Nothing here is required: without an API key the assistant is fully functional.
"""

from __future__ import annotations

import logging
import re
from typing import Protocol

from demandpilot.config import Settings

logger = logging.getLogger(__name__)
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


class LLMProvider(Protocol):
    """Minimal contract: swap providers by implementing ``complete``."""

    def complete(self, system: str, user: str) -> str: ...


class AnthropicProvider:
    """Anthropic Messages API (needs ``pip install anthropic`` and ANTHROPIC_API_KEY)."""

    def __init__(self, api_key: str, model: str) -> None:
        import anthropic  # imported lazily: the SDK is an optional dependency

        self._client = anthropic.Anthropic(api_key=api_key)
        self._model = model

    def complete(self, system: str, user: str) -> str:
        message = self._client.messages.create(
            model=self._model, max_tokens=700, system=system,
            messages=[{"role": "user", "content": user}])
        return "".join(block.text for block in message.content if getattr(block, "type", "") == "text")


def build_llm_provider(settings: Settings) -> LLMProvider | None:
    """Return a provider when a key is configured and the SDK is installed, else ``None``."""
    if not settings.llm_enabled:
        return None
    try:
        return AnthropicProvider(settings.llm_api_key, settings.llm_model)
    except ImportError:
        logger.warning("ANTHROPIC_API_KEY is set but the 'anthropic' package is not installed; using the deterministic assistant.")
    except Exception:  # noqa: BLE001 - never let provider setup break the app
        logger.exception("LLM provider could not be initialised; using the deterministic assistant.")
    return None


def _normalize(token: str) -> str:
    return token.replace(",", ".").rstrip("0").rstrip(".") if "." in token else token


def numbers_are_grounded(candidate: str, facts: str) -> bool:
    """True if every number in ``candidate`` also appears in ``facts``."""
    allowed = {_normalize(n) for n in _NUMBER.findall(facts)}
    return all(_normalize(n) in allowed for n in _NUMBER.findall(candidate))
