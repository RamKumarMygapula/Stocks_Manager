"""
Application configuration.

Central place for environment settings (loaded from backend/.env),
TTL constants, LLM routing, LangSmith tracing, and legacy JSON paths.
"""

import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict

# Root directory (backend/app)
BASE_DIR = Path(__file__).resolve().parent

# Backend directory (backend/)
BACKEND_DIR = BASE_DIR.parent

# Data directory (legacy JSON files & seed source)
DATA_DIR = BASE_DIR / "data"

# Portfolio JSON file (used by scripts/seed_from_json.py)
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"

# IPO JSON files
IPO_FILE = DATA_DIR / "upcoming_ipos.json"
APPLIED_IPO_FILE = DATA_DIR / "applied_ipos.json"


class Settings(BaseSettings):
    """Environment-backed runtime settings."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Milestone 1: Database, Market Cache & News
    DATABASE_URL: str = f"sqlite:///{(DATA_DIR / 'local.db').as_posix()}"
    QUOTE_TTL_SECONDS: int = 180
    FUNDAMENTALS_TTL_HOURS: int = 24
    NEWS_RETENTION_DAYS: int = 14
    NEWS_SIMILARITY_THRESHOLD: float = 0.82

    # Milestone 2: LLMs & Analysis Cache
    GROQ_API_KEY: Optional[str] = None
    GEMINI_API_KEY: Optional[str] = None
    SPECIALIST_BULL_MODEL: str = "gemini:gemini-3.5-flash-lite"
    SPECIALIST_BEAR_MODEL: str = "gemini:gemini-3.5-flash-lite"
    SPECIALIST_FUND_MODEL: str = "gemini:gemini-3.5-flash-lite"
    JUDGE_MODEL: str = "gemini:gemini-3.5-flash-lite"
    FALLBACK_GROQ_MODEL: str = "llama-3.3-70b-versatile"
    FALLBACK_GEMINI_MODEL: str = "gemini-3.5-flash-lite"
    ANALYSIS_CACHE_TTL_HOURS: int = 6

    # Milestone 2: LangSmith Tracing
    LANGCHAIN_TRACING_V2: Optional[str] = None
    LANGSMITH_TRACING: Optional[str] = None
    LANGSMITH_ENDPOINT: str = "https://aws.api.smith.langchain.com"
    LANGSMITH_API_KEY: Optional[str] = None
    LANGSMITH_PROJECT: str = "stocks-manager-analysis"
    LANGSMITH_AGENT_ID: Optional[str] = None
    LANGSMITH_AGENT_ENVIRONMENT: Optional[str] = None


settings = Settings()

# Export LangSmith vars into os.environ so SDKs pick them up automatically.
# When LANGSMITH_AGENT_ID is set, skip LANGSMITH_PROJECT so LangSmith doesn't
# disable tracing due to conflicting destination settings.
_langsmith_vars = [
    "LANGCHAIN_TRACING_V2",
    "LANGSMITH_TRACING",
    "LANGSMITH_ENDPOINT",
    "LANGSMITH_API_KEY",
    "LANGSMITH_AGENT_ID",
    "LANGSMITH_AGENT_ENVIRONMENT",
]
if not settings.LANGSMITH_AGENT_ID:
    _langsmith_vars.append("LANGSMITH_PROJECT")

for _var in _langsmith_vars:
    _val = getattr(settings, _var, None)
    if _val and _var not in os.environ:
        os.environ[_var] = _val
