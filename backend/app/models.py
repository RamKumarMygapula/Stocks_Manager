"""
SQLModel database tables for Milestone 1 (Neon Serverless PostgreSQL).

Tables:
1. portfolio_holdings       - User holdings (Tier 1: permanent state)
2. stock_quote_cache        - Intraday quotes (Tier 3: 3m TTL in market hours)
3. stock_fundamentals_cache - Fundamentals & sector (Tier 2: 24h TTL)
4. news_articles            - Deduplicated news + 384-d MiniLM embeddings
"""

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, Column, DateTime, JSON, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, SQLModel


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class PortfolioHolding(SQLModel, table=True):
    __tablename__ = "portfolio_holdings"

    id: Optional[int] = Field(default=None, primary_key=True)
    symbol: str = Field(index=True, max_length=32)
    buy_date: date
    buy_price: float
    quantity: int
    notes: Optional[str] = Field(default="", sa_column=Column(Text, nullable=True))
    created_at: datetime = Field(
        default_factory=_utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class StockQuoteCache(SQLModel, table=True):
    __tablename__ = "stock_quote_cache"

    symbol: str = Field(primary_key=True, max_length=32)
    current_price: Optional[float] = Field(default=None)
    previous_close: Optional[float] = Field(default=None)
    volume: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, nullable=True),
    )
    market_cap: Optional[float] = Field(default=None)
    updated_at: datetime = Field(
        default_factory=_utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class StockFundamentalsCache(SQLModel, table=True):
    __tablename__ = "stock_fundamentals_cache"

    symbol: str = Field(primary_key=True, max_length=32)
    company_name: Optional[str] = Field(default=None, max_length=255)
    sector: Optional[str] = Field(default=None, max_length=128)
    revenue: Optional[float] = Field(default=None)
    profit: Optional[float] = Field(default=None)
    eps: Optional[float] = Field(default=None)
    pe_ratio: Optional[float] = Field(default=None)
    pb_ratio: Optional[float] = Field(default=None)
    book_value: Optional[float] = Field(default=None)
    debt: Optional[float] = Field(default=None)
    debt_equity: Optional[float] = Field(default=None)
    roe: Optional[float] = Field(default=None)
    roce: Optional[float] = Field(default=None)
    dividend_yield: Optional[float] = Field(default=None)
    week_52_high: Optional[float] = Field(default=None)
    week_52_low: Optional[float] = Field(default=None)
    updated_at: datetime = Field(
        default_factory=_utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class NewsArticleDB(SQLModel, table=True):
    __tablename__ = "news_articles"

    article_id: str = Field(primary_key=True, max_length=20)
    category: str = Field(max_length=16, index=True)
    symbol: Optional[str] = Field(default=None, max_length=32, index=True)
    sector: Optional[str] = Field(default=None, max_length=128, index=True)
    query: str = Field(max_length=255)
    title: str = Field(sa_column=Column(Text, nullable=False))
    sentiment: str = Field(default="neutral", max_length=16)
    sentiment_score: float = Field(default=0.0)
    source: Optional[str] = Field(default=None, max_length=255)
    published_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True, index=True),
    )
    google_news_url: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    embedding: Optional[list[float]] = Field(
        default=None,
        sa_column=Column(
            JSON().with_variant(JSONB(), "postgresql"),
            nullable=True,
        ),
    )
    fetched_at: datetime = Field(
        default_factory=_utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


# ==========================================================
# Milestone 2 Tables
# ==========================================================


class StockDirectory(SQLModel, table=True):
    """Canonical NSE/BSE stock directory used for autocomplete and ticker resolution."""

    __tablename__ = "stock_directory"

    symbol: str = Field(primary_key=True, max_length=32)  # e.g. TATASTEEL.NS
    base_symbol: str = Field(index=True, max_length=24)   # e.g. TATASTEEL
    company_name: str = Field(index=True, max_length=255)
    exchange: str = Field(default="NSE", max_length=8)    # NSE | BSE
    isin: Optional[str] = Field(default=None, max_length=20)


class StockAnalysisCache(SQLModel, table=True):
    """Cached structured AnalysisResponse per symbol (default 6h TTL)."""

    __tablename__ = "stock_analysis_cache"

    symbol: str = Field(primary_key=True, max_length=32)
    analysis_payload: dict = Field(
        sa_column=Column(
            JSON().with_variant(JSONB(), "postgresql"),
            nullable=False,
        ),
    )
    alignment_score: int = Field(default=50)
    conviction_label: str = Field(max_length=32)
    updated_at: datetime = Field(
        default_factory=_utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class AiAuditLog(SQLModel, table=True):
    """Observability & governance log row linking 1-to-1 with a LangSmith trace."""

    __tablename__ = "ai_audit_logs"

    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: str = Field(index=True, max_length=64)
    page: str = Field(default="analysis", max_length=32)
    symbol: str = Field(index=True, max_length=32)
    mcp_tools_called: list[str] = Field(
        default_factory=list,
        sa_column=Column(
            JSON().with_variant(JSONB(), "postgresql"),
            nullable=False,
        ),
    )
    models_used: dict[str, str] = Field(
        default_factory=dict,
        sa_column=Column(
            JSON().with_variant(JSONB(), "postgresql"),
            nullable=False,
        ),
    )
    numeric_guardrail_passed: bool = Field(default=True)
    policy_guardrail_passed: bool = Field(default=True)
    citation_score: float = Field(default=0.0)
    retry_count: int = Field(default=0)
    latency_ms: int = Field(default=0)
    governance_notes: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    created_at: datetime = Field(
        default_factory=_utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False, index=True),
    )
