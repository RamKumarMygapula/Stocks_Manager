"""Exports all 4 modular FastMCP tool functions."""

from app.mcp_server.tools.market_data_tool import get_market_and_events
from app.mcp_server.tools.news_catalysts_tool import get_contextual_news
from app.mcp_server.tools.portfolio_exposure_tool import get_portfolio_exposure
from app.mcp_server.tools.ticker_resolver_tool import resolve_stock_ticker

__all__ = [
    "resolve_stock_ticker",
    "get_market_and_events",
    "get_contextual_news",
    "get_portfolio_exposure",
]
