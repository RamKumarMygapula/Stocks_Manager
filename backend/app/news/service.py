"""
service.py

Business logic for the News module.

Pipeline on refresh:
1. Read portfolio symbols + cached company names/sectors from Neon DB (no Yahoo hits!).
2. Fetch GNews headlines for stocks, unique sectors, and NIFTY 50.
3. Run exact + semantic deduplication (all-MiniLM-L6-v2, threshold 0.82).
4. Insert unique articles + 384-d embeddings into news_articles.
5. Prune articles older than NEWS_RETENTION_DAYS (14 days).
"""

import hashlib
import logging
import re
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import List, Optional, Tuple

from gnews import GNews
from sqlmodel import Session, select

from app.db import engine
from app.models import PortfolioHolding, StockFundamentalsCache
from app.news.deduplicator import SemanticDeduplicator
from app.news.repository import NewsRepository
from app.news.schemas import NewsArticle
from app.news.sentiment import analyze_sentiment

logger = logging.getLogger(__name__)

# ==========================================================
# Configuration
# ==========================================================

LOOKBACK = "7d"
MAX_RESULTS_PER_QUERY = 5
GNEWS_LANGUAGE = "en"
GNEWS_COUNTRY = "IN"
AUTO_REFRESH_HOURS = 15


# ==========================================================
# Helpers
# ==========================================================

def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _normalize_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _create_article_id(
    title: str,
    source: Optional[str],
    published_at: Optional[datetime],
) -> str:
    raw = "|".join(
        [
            title or "",
            source or "",
            published_at.isoformat() if published_at else "",
        ]
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:20]


def _parse_published_date(value) -> Optional[datetime]:
    if not value:
        return None
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except (TypeError, ValueError, OverflowError):
        return None


def _extract_source(article: dict) -> Optional[str]:
    publisher = article.get("publisher")
    if isinstance(publisher, dict):
        return publisher.get("title")
    if isinstance(publisher, str):
        return publisher
    return None


def _is_relevant(title: str, query: str, category: str) -> bool:
    if not title:
        return False
    if category in {"sector", "market"}:
        return True
    title_normalized = _normalize_text(title)
    query_normalized = _normalize_text(query)
    query_words = [word for word in query_normalized.split() if len(word) >= 3]
    if not query_words:
        return True
    return any(word in title_normalized for word in query_words)


def _normalize_article(
    article: dict,
    category: str,
    symbol: Optional[str] = None,
    sector: Optional[str] = None,
    query: str = "",
) -> Optional[NewsArticle]:
    title = article.get("title")
    if not title:
        return None
    source = _extract_source(article)
    published_at = _parse_published_date(article.get("published date"))
    if not _is_relevant(title=title, query=query, category=category):
        return None
    article_id = _create_article_id(
        title=title,
        source=source,
        published_at=published_at,
    )
    sentiment, sentiment_score = analyze_sentiment(title)
    return NewsArticle(
        article_id=article_id,
        category=category,
        symbol=symbol,
        sector=sector,
        query=query,
        title=title,
        sentiment=sentiment,
        sentiment_score=sentiment_score,
        source=source,
        published_at=published_at,
        google_news_url=article.get("url"),
        fetched_at=_utc_now(),
    )


def _create_gnews() -> GNews:
    return GNews(
        language=GNEWS_LANGUAGE,
        country=GNEWS_COUNTRY,
        period=LOOKBACK,
        max_results=MAX_RESULTS_PER_QUERY,
    )


def _load_portfolio_targets() -> List[Tuple[str, str, Optional[str]]]:
    """
    Read (symbol, company_name, sector) directly from Neon Postgres
    without triggering Yahoo Finance calls.
    """
    with Session(engine) as session:
        symbols = list(
            dict.fromkeys(session.exec(select(PortfolioHolding.symbol)).all())
        )
        if not symbols:
            return []
        fund_rows = session.exec(
            select(StockFundamentalsCache).where(
                StockFundamentalsCache.symbol.in_(symbols)
            )
        ).all()
        funds_by_sym = {r.symbol: r for r in fund_rows}

    targets: List[Tuple[str, str, Optional[str]]] = []
    for sym in symbols:
        fund = funds_by_sym.get(sym)
        company_name = (
            fund.company_name
            if fund and fund.company_name
            else sym.replace(".NS", "").replace(".BO", "")
        )
        sector = fund.sector if fund and fund.sector and fund.sector != "Unknown" else None
        targets.append((sym, company_name, sector))
    return targets


# ==========================================================
# Fetchers
# ==========================================================

def fetch_stock_news(
    symbol: str,
    company_name: str,
    sector: Optional[str] = None,
) -> List[NewsArticle]:
    query = company_name.strip()
    news = _create_gnews()
    try:
        raw_articles = news.get_news(query)
    except Exception as exc:
        logger.warning("[NEWS] Stock fetch failed for %s: %s", symbol, exc)
        return []

    articles = []
    for raw_article in raw_articles[:MAX_RESULTS_PER_QUERY]:
        article = _normalize_article(
            article=raw_article,
            category="stock",
            symbol=symbol,
            sector=sector,
            query=query,
        )
        if article:
            articles.append(article)
    return articles


def fetch_sector_news(sector: str) -> List[NewsArticle]:
    query = f"India {sector} sector stocks"
    news = _create_gnews()
    try:
        raw_articles = news.get_news(query)
    except Exception as exc:
        logger.warning("[NEWS] Sector fetch failed for %s: %s", sector, exc)
        return []

    articles = []
    for raw_article in raw_articles[:MAX_RESULTS_PER_QUERY]:
        article = _normalize_article(
            article=raw_article,
            category="sector",
            sector=sector,
            query=query,
        )
        if article:
            articles.append(article)
    return articles


def fetch_market_news() -> List[NewsArticle]:
    query = '"NIFTY 50"'
    news = _create_gnews()
    try:
        raw_articles = news.get_news(query)
    except Exception as exc:
        logger.warning("[NEWS] Market fetch failed: %s", exc)
        return []

    articles = []
    for raw_article in raw_articles[:MAX_RESULTS_PER_QUERY]:
        article = _normalize_article(
            article=raw_article,
            category="market",
            query=query,
        )
        if article:
            articles.append(article)
    return articles


# ==========================================================
# News Service
# ==========================================================

class NewsService:
    """Main service used by the FastAPI news router."""

    @staticmethod
    def get_all_news() -> List[NewsArticle]:
        """Return stored news from Neon; auto-refresh if empty or >15h old."""
        articles = NewsRepository.get_all()
        if not articles:
            return NewsService.refresh_news()

        fetched_times = [a.fetched_at for a in articles if a.fetched_at is not None]
        if not fetched_times:
            return articles

        latest_fetched_at = max(fetched_times)
        if latest_fetched_at.tzinfo is None:
            latest_fetched_at = latest_fetched_at.replace(tzinfo=timezone.utc)

        age_seconds = (_utc_now() - latest_fetched_at).total_seconds()
        if age_seconds >= AUTO_REFRESH_HOURS * 3600:
            return NewsService.refresh_news()

        return articles

    @staticmethod
    def refresh_news() -> List[NewsArticle]:
        """Fetch fresh news, semantically deduplicate, persist, and prune >14d."""
        targets = _load_portfolio_targets()
        candidates: List[NewsArticle] = []

        # 1. Stock news
        for symbol, company_name, sector in targets:
            candidates.extend(
                fetch_stock_news(
                    symbol=symbol,
                    company_name=company_name,
                    sector=sector,
                )
            )

        # 2. Unique sector news
        sectors = {sector for _, _, sector in targets if sector}
        for sector in sectors:
            candidates.extend(fetch_sector_news(sector=sector))

        # 3. Market / NIFTY news
        candidates.extend(fetch_market_news())

        # 4. Exact + Semantic deduplication against DB
        existing_ids = NewsRepository.get_existing_ids()
        existing_embeddings = NewsRepository.get_bucket_embeddings(lookback_days=7)

        deduplicator = SemanticDeduplicator()
        unique_items = deduplicator.deduplicate_with_embeddings(
            candidates=candidates,
            existing_ids=existing_ids,
            existing_bucket_embeddings=existing_embeddings,
        )

        # 5. Insert unique articles + prune old rows
        NewsRepository.add_articles_with_embeddings(unique_items)
        NewsRepository.prune_old_articles()

        return NewsRepository.get_all()
