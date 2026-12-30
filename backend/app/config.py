"""
Application configuration.

Central place for environment settings (loaded from backend/.env),
TTL constants, and legacy JSON file paths.
"""

from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

# Root directory (backend/app)
BASE_DIR = Path(__file__).resolve().parent

# Backend directory (backend/)
BACKEND_DIR = BASE_DIR.parent

# Data directory (legacy JSON files & seed source)
DATA_DIR = BASE_DIR / "data"

# Portfolio JSON file (used by scripts/seed_from_json.py)
PORTFOLIO_FILE = DATA_DIR / "portfolio.json"

# IPO JSON files (unchanged in Milestone 1)
IPO_FILE = DATA_DIR / "upcoming_ipos.json"
APPLIED_IPO_FILE = DATA_DIR / "applied_ipos.json"


class Settings(BaseSettings):
    """Environment-backed runtime settings."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    DATABASE_URL: str = f"sqlite:///{(DATA_DIR / 'local.db').as_posix()}"
    QUOTE_TTL_SECONDS: int = 180
    FUNDAMENTALS_TTL_HOURS: int = 24
    NEWS_RETENTION_DAYS: int = 14
    NEWS_SIMILARITY_THRESHOLD: float = 0.82


settings = Settings()
