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


class GeminiProvider:
    """Google Gemini text API (needs ``google-genai`` and ``GEMINI_API_KEY``)."""

    def __init__(self, api_key: str, model: str) -> None:
        from google import genai  # imported lazily so Gemini remains optional
        from google.genai import types

        self._client = genai.Client(api_key=api_key)
        self._types = types
        self._model = model

    def complete(self, system: str, user: str) -> str:
        response = self._client.models.generate_content(
            model=self._model,
            contents=user,
            config=self._types.GenerateContentConfig(
                system_instruction=system,
                max_output_tokens=700,
                temperature=0.2,
            ),
        )
        return response.text or ""


def build_llm_provider(settings: Settings) -> LLMProvider | None:
    """Return a provider when a key is configured and the SDK is installed, else ``None``."""
    if not settings.llm_enabled:
        return None
    try:
        return GeminiProvider(settings.llm_api_key, settings.llm_model)
    except ImportError:
        logger.warning("GEMINI_API_KEY is set but 'google-genai' is not installed; using the deterministic assistant.")
    except Exception:  # noqa: BLE001 - never let provider setup break the app
        logger.exception("LLM provider could not be initialised; using the deterministic assistant.")
    return None


def _normalize(token: str) -> str:
    return token.replace(",", ".").rstrip("0").rstrip(".") if "." in token else token


def numbers_are_grounded(candidate: str, facts: str) -> bool:
    """True if every number in ``candidate`` also appears in ``facts``."""
    allowed = {_normalize(n) for n in _NUMBER.findall(facts)}
    return all(_normalize(n) in allowed for n in _NUMBER.findall(candidate))
