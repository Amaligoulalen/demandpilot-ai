"""Centralized configuration, read from environment variables.

No secret is hardcoded: API keys only come from the environment (see ``.env.example``).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[2]
SAMPLE_DIR = PROJECT_ROOT / "data" / "sample"


def _resolve(raw: str) -> Path:
    path = Path(raw).expanduser()
    return path if path.is_absolute() else PROJECT_ROOT / path


def _load_dotenv(path: Path) -> None:
    """Minimal .env reader (KEY=VALUE lines). Existing environment variables win."""
    if not path.is_file():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


@dataclass(frozen=True)
class Settings:
    """Immutable application settings."""

    sales_path: Path
    inventory_path: Path | None
    log_level: str
    max_horizon: int
    min_history_days: int
    llm_api_key: str
    llm_model: str

    @property
    def uses_sample_data(self) -> bool:
        """True when the configured sales file lives in ``data/sample``."""
        try:
            return self.sales_path.resolve().is_relative_to(SAMPLE_DIR.resolve())
        except OSError:
            return False

    @property
    def data_source_label(self) -> str:
        """Human-readable provenance label. The bundled sample is SYNTHETIC."""
        return "synthetic development sample" if self.uses_sample_data else "user-provided dataset"

    @property
    def llm_enabled(self) -> bool:
        return bool(self.llm_api_key)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Build settings once from the environment (and an optional .env file)."""
    _load_dotenv(PROJECT_ROOT / ".env")
    inventory_raw = os.getenv("DEMANDPILOT_INVENTORY_PATH", "data/sample/inventory_sample.csv")
    inventory = _resolve(inventory_raw) if inventory_raw else None
    return Settings(
        sales_path=_resolve(os.getenv("DEMANDPILOT_SALES_PATH", "data/sample/sales_sample.csv")),
        inventory_path=inventory if inventory and inventory.is_file() else None,
        log_level=os.getenv("DEMANDPILOT_LOG_LEVEL", "INFO").upper(),
        max_horizon=int(os.getenv("DEMANDPILOT_MAX_HORIZON", "90")),
        min_history_days=int(os.getenv("DEMANDPILOT_MIN_HISTORY_DAYS", "28")),
        llm_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        llm_model=os.getenv("DEMANDPILOT_LLM_MODEL", "gemini-3.5-flash-lite"),
    )
