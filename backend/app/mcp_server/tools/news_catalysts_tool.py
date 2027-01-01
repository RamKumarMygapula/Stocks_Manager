"""
news_catalysts_tool.py

MCP tool that retrieves contextual news (stock + sector + NIFTY) from Neon Postgres.
If fewer than 3 stock-specific headlines exist (e.g., analyzing a non-portfolio stock),
it fetches GNews on demand, semantically deduplicates via all-MiniLM-L6-v2, stores unique
rows in Neon, and returns the top 8 articles.
"""

import logging
from typing import List, Optional

from sqlalchemy import or_
from sqlmodel import Session, select

from app.db import engine
from app.mcp_server.schemas import ContextualNewsOutput, NewsItemSummary
from app.models import NewsArticleDB, StockFundamentalsCache
from app.news.deduplicator import SemanticDeduplicator
from app.news.repository import NewsRepository
from app.news.service import fetch_stock_news

logger = logging.getLogger(__name__)

MIN_STOCK_ARTICLES = 3
MAX_RETURNED_ARTICLES = 8


def _query_contextual_articles(
    symbol: str,
    sector: Optional[str],
    limit: int = MAX_RETURNED_ARTICLES,
) -> tuple[int, List[NewsItemSummary]]:
    """Return (stock_specific_count, merged top articles) ordered newest first."""
    filters = [
        NewsArticleDB.symbol == symbol,
        NewsArticleDB.category == "market",
    ]
    if sector and sector != "Unknown":
        filters.append(NewsArticleDB.sector == sector)

    stmt = (
        select(
            NewsArticleDB.article_id,
            NewsArticleDB.category,
            NewsArticleDB.symbol,
            NewsArticleDB.title,
            NewsArticleDB.sentiment,
            NewsArticleDB.sentiment_score,
            NewsArticleDB.source,
            NewsArticleDB.published_at,
            NewsArticleDB.google_news_url,
        )
        .where(or_(*filters))
        .order_by(
            NewsArticleDB.published_at.desc().nullslast(),
            NewsArticleDB.fetched_at.desc(),
        )
    )

    with Session(engine) as session:
        rows = session.exec(stmt).all()

    stock_rows = [r for r in rows if r.symbol == symbol]
    other_rows = [r for r in rows if r.symbol != symbol]
    # Prioritize stock-specific news first, then sector/market context.
    merged = (stock_rows + other_rows)[:limit]

    items = [
        NewsItemSummary(
            article_id=r.article_id,
            category=r.category,
            title=r.title,
            sentiment=r.sentiment,
            sentiment_score=r.sentiment_score,
            source=r.source,
            published_at=r.published_at,
            google_news_url=r.google_news_url,
        )
        for r in merged
    ]
    return len(stock_rows), items


def get_contextual_news(symbol: str) -> ContextualNewsOutput:
    """Return top 8 contextual news headlines (stock + sector + NIFTY), fetching live if sparse."""
    canonical = symbol.strip().upper()

    with Session(engine) as session:
        fund = session.get(StockFundamentalsCache, canonical)
        company_name = (
            fund.company_name
            if fund and fund.company_name
            else canonical.replace(".NS", "").replace(".BO", "")
        )
        sector = fund.sector if fund and fund.sector and fund.sector != "Unknown" else None

    stock_count, articles = _query_contextual_articles(canonical, sector)
    fetched_on_demand = False

    if stock_count < MIN_STOCK_ARTICLES:
        logger.info(
            "Only %d cached stock articles for %s; fetching on demand via GNews.",
            stock_count,
            canonical,
        )
        candidates = fetch_stock_news(
            symbol=canonical,
            company_name=company_name,
            sector=sector,
        )
        if candidates:
            existing_ids = NewsRepository.get_existing_ids()
            existing_embeddings = NewsRepository.get_bucket_embeddings(lookback_days=7)
            unique_items = SemanticDeduplicator().deduplicate_with_embeddings(
                candidates=candidates,
                existing_ids=existing_ids,
                existing_bucket_embeddings=existing_embeddings,
            )
            NewsRepository.add_articles_with_embeddings(unique_items)
            fetched_on_demand = True
            _, articles = _query_contextual_articles(canonical, sector)

    return ContextualNewsOutput(
        symbol=canonical,
        sector=sector,
        fetched_on_demand=fetched_on_demand,
        articles=articles,
        total=len(articles),
    )
