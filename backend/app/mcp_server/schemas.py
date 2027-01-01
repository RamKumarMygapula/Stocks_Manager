"""
schemas.py

Typed Pydantic I/O contracts for every FastMCP tool.
Every schema explicitly documents who produces it and who consumes it.
"""

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

from app.stocks.schemas import StockSearchResult


class TickerResolverOutput(BaseModel):
    """
    Canonical ticker lookup result for an ambiguous company name or partial symbol.

    Produced by: `resolve_stock_ticker` MCP tool (`mcp_server/tools/ticker_resolver_tool.py`).
    Consumed by: MCP Inspector clients and LangGraph agents resolving free-text names to `.NS` / `.BO`.
    """

    query: str
    matches: List[StockSearchResult]
    total: int


class CorporateEvents(BaseModel):
    """
    Upcoming corporate calendar dates extracted safely from Yahoo Finance.

    Produced by: `get_market_and_events` MCP tool (`mcp_server/tools/market_data_tool.py`).
    Consumed by: `MarketAndEventsOutput`, `bull_catalyst_analyst`, and `bear_risk_critic`.
    """

    earnings_date: Optional[str] = Field(None, description="Next earnings announcement date (ISO string)")
    ex_dividend_date: Optional[str] = Field(None, description="Upcoming ex-dividend date (ISO string)")
    dividend_date: Optional[str] = Field(None, description="Upcoming dividend payout date (ISO string)")


class MarketAndEventsOutput(BaseModel):
    """
    Exact cached market snapshot, core fundamentals, and upcoming corporate events for one stock.

    Produced by: `get_market_and_events` MCP tool (`mcp_server/tools/market_data_tool.py`).
    Consumed by: `fundamentals_analyst`, `bear_risk_critic`, `governance_gate` (numeric check),
                 and embedded inside `AnalysisResponse.market_snapshot` for React UI.
    """

    symbol: str
    company_name: str
    sector: str
    current_price: Optional[float] = None
    previous_close: Optional[float] = None
    today_change_percent: Optional[float] = None
    week_52_high: Optional[float] = None
    week_52_low: Optional[float] = None
    volume: Optional[int] = None
    market_cap: Optional[float] = None
    revenue: Optional[float] = None
    profit: Optional[float] = None
    eps: Optional[float] = None
    pe_ratio: Optional[float] = None
    pb_ratio: Optional[float] = None
    book_value: Optional[float] = None
    debt: Optional[float] = None
    debt_equity: Optional[float] = None
    roe: Optional[float] = None
    roce: Optional[float] = None
    dividend_yield: Optional[float] = None
    events: CorporateEvents = Field(default_factory=CorporateEvents)


class NewsItemSummary(BaseModel):
    """
    Lightweight news headline item without embedding vectors.

    Produced by: `get_contextual_news` MCP tool (`mcp_server/tools/news_catalysts_tool.py`).
    Consumed by: `bull_catalyst_analyst`, `bear_risk_critic`, and `governance_gate` citation checks.
    """

    article_id: str
    category: str
    title: str
    sentiment: str = "neutral"
    sentiment_score: float = 0.0
    source: Optional[str] = None
    published_at: Optional[datetime] = None
    google_news_url: Optional[str] = None


class ContextualNewsOutput(BaseModel):
    """
    Top contextual news (stock + sector + market) for one symbol.

    Produced by: `get_contextual_news` MCP tool (`mcp_server/tools/news_catalysts_tool.py`).
    Consumed by: `bull_catalyst_analyst`, `bear_risk_critic`, and `governance_gate`.
    """

    symbol: str
    sector: Optional[str] = None
    fetched_on_demand: bool = Field(
        False,
        description="True when GNews was fetched live because < 3 stock articles existed in Neon",
    )
    articles: List[NewsItemSummary]
    total: int


class PortfolioExposureOutput(BaseModel):
    """
    User's existing position and sector concentration metrics for a candidate stock.

    Produced by: `get_portfolio_exposure` MCP tool (`mcp_server/tools/portfolio_exposure_tool.py`).
    Consumed by: `bear_risk_critic`, `judge_synthesizer`, and embedded in `AnalysisResponse.portfolio_fit`.
    """

    symbol: str
    sector: str
    is_held: bool
    held_quantity: int = 0
    held_value: float = 0.0
    position_weight_percent: float = 0.0
    sector_weight_percent: float = 0.0
    total_portfolio_value: float = 0.0
    concentration_label: Literal["DIVERSIFYING", "MODERATE", "HIGH_CONCENTRATION"]
