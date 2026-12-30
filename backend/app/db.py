"""
Database engine and session management (SQLModel).

Configured for Neon Serverless PostgreSQL scale-to-zero behavior:
- pool_pre_ping=True verifies connections after idle wake-up
- pool_recycle=300 recycles pooled connections every 5 minutes
"""

from collections.abc import Generator
from sqlmodel import SQLModel, Session, create_engine

from app.config import settings


def _normalize_database_url(url: str) -> str:
    """Ensure Postgres URLs use the psycopg v3 SQLAlchemy dialect."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    return url


_db_url = _normalize_database_url(settings.DATABASE_URL)

_engine_kwargs: dict = {
    "echo": False,
}

if _db_url.startswith("sqlite"):
    _engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    _engine_kwargs["pool_pre_ping"] = True
    _engine_kwargs["pool_recycle"] = 300

engine = create_engine(_db_url, **_engine_kwargs)


def init_db() -> None:
    """Create all registered SQLModel tables if they do not exist."""
    import app.models  # noqa: F401 - registers table metadata

    SQLModel.metadata.create_all(engine)


def get_session() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    with Session(engine) as session:
        yield session
