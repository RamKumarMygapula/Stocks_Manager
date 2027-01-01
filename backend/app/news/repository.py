"""
repository.py

Persistence layer for news articles backed by Neon PostgreSQL (SQLModel).

- Excludes the `embedding` JSONB column when serving GET /news.
- Fetches recent bucket embeddings only during POST /news/refresh.
- Auto-prunes articles older than NEWS_RETENTION_DAYS (default 14 days).
"""

import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, List, Optional, Tuple

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlmodel import Session, select

from app.config import settings
from app.db import engine
from app.models import NewsArticleDB
from app.news.schemas import NewsArticle

logger = logging.getLogger(__name__)


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class NewsRepository:
    @classmethod
    def get_all(cls) -> List[NewsArticle]:
        """Return stored news ordered newest first (without loading embeddings)."""
        stmt = (
            select(
                NewsArticleDB.article_id,
                NewsArticleDB.category,
                NewsArticleDB.symbol,
                NewsArticleDB.sector,
                NewsArticleDB.query,
                NewsArticleDB.title,
                NewsArticleDB.sentiment,
                NewsArticleDB.sentiment_score,
                NewsArticleDB.source,
                NewsArticleDB.published_at,
                NewsArticleDB.google_news_url,
                NewsArticleDB.fetched_at,
            )
            .order_by(
                NewsArticleDB.published_at.desc().nullslast(),
                NewsArticleDB.fetched_at.desc(),
            )
        )

        with Session(engine) as session:
            rows = session.exec(stmt).all()

        return [
            NewsArticle(
                article_id=row.article_id,
                category=row.category,
                symbol=row.symbol,
                sector=row.sector,
                query=row.query,
                title=row.title,
                sentiment=row.sentiment,
                sentiment_score=row.sentiment_score,
                source=row.source,
                published_at=_ensure_utc(row.published_at),
                google_news_url=row.google_news_url,
                fetched_at=_ensure_utc(row.fetched_at) or _utc_now(),
            )
            for row in rows
        ]

    @classmethod
    def get_existing_ids(cls) -> set[str]:
        """Return all stored article IDs for fast exact deduplication."""
        with Session(engine) as session:
            ids = session.exec(select(NewsArticleDB.article_id)).all()
        return set(ids)

    @classmethod
    def get_bucket_embeddings(
        cls,
        lookback_days: int = 7,
    ) -> Dict[Tuple[str, str], List[List[float]]]:
        """Load stored 384-d embeddings grouped by (category, symbol|sector|'NIFTY')."""
        cutoff = _utc_now() - timedelta(days=lookback_days)
        stmt = select(
            NewsArticleDB.category,
            NewsArticleDB.symbol,
            NewsArticleDB.sector,
            NewsArticleDB.embedding,
        ).where(
            NewsArticleDB.embedding.is_not(None),
            NewsArticleDB.fetched_at >= cutoff,
        )

        buckets: Dict[Tuple[str, str], List[List[float]]] = {}
        with Session(engine) as session:
            rows = session.exec(stmt).all()

        for category, symbol, sector, embedding in rows:
            if not embedding:
                continue
            key = (category, symbol or sector or "NIFTY")
            buckets.setdefault(key, []).append(embedding)

        return buckets

    @classmethod
    def add_articles_with_embeddings(
        cls,
        items: List[Tuple[NewsArticle, List[float]]],
    ) -> int:
        """Insert unique articles atomically so parallel LangGraph nodes never collide on PK."""
        if not items:
            return 0

        with Session(engine) as session:
            is_pg = session.get_bind().dialect.name == "postgresql"
            for article, embedding in items:
                payload = {
                    "article_id": article.article_id,
                    "category": article.category,
                    "symbol": article.symbol,
                    "sector": article.sector,
                    "query": article.query,
                    "title": article.title,
                    "sentiment": article.sentiment,
                    "sentiment_score": article.sentiment_score,
                    "source": article.source,
                    "published_at": _ensure_utc(article.published_at),
                    "google_news_url": article.google_news_url,
                    "embedding": embedding,
                    "fetched_at": _ensure_utc(article.fetched_at) or _utc_now(),
                }
                if is_pg:
                    stmt = pg_insert(NewsArticleDB).values(**payload)
                    session.exec(
                        stmt.on_conflict_do_nothing(index_elements=["article_id"])
                    )
                else:
                    session.merge(NewsArticleDB(**payload))
            session.commit()

        logger.info("Upserted %d unique news articles into DB.", len(items))
        return len(items)

    @classmethod
    def prune_old_articles(cls, retention_days: Optional[int] = None) -> int:
        """Delete news articles older than retention_days (default 14 days)."""
        days = retention_days if retention_days is not None else settings.NEWS_RETENTION_DAYS
        cutoff = _utc_now() - timedelta(days=days)

        with Session(engine) as session:
            result = session.exec(
                delete(NewsArticleDB).where(
                    (
                        NewsArticleDB.published_at.is_not(None)
                        & (NewsArticleDB.published_at < cutoff)
                    )
                    | (
                        NewsArticleDB.published_at.is_(None)
                        & (NewsArticleDB.fetched_at < cutoff)
                    )
                )
            )
            session.commit()
            deleted = result.rowcount or 0

        if deleted:
            logger.info("Pruned %d news articles older than %d days.", deleted, days)
        return deleted
