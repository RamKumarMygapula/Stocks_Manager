"""
server.py

FastMCP server registering Stock Manager's 4 single-responsibility tools.

Test interactively with MCP Inspector (from stock_manager/backend/):
    uv run mcp dev app/mcp_server/server.py
"""

import sys
from pathlib import Path

# Ensure `backend/` is on sys.path when launched directly by `mcp dev` or stdio transport.
_BACKEND_DIR = str(Path(__file__).resolve().parents[2])
if _BACKEND_DIR not in sys.path:
    sys.path.insert(0, _BACKEND_DIR)

from mcp.server.fastmcp import FastMCP

from app.mcp_server.schemas import (
    ContextualNewsOutput,
    MarketAndEventsOutput,
    PortfolioExposureOutput,
    TickerResolverOutput,
)
from app.mcp_server.tools import (
    get_contextual_news as _get_contextual_news,
    get_market_and_events as _get_market_and_events,
    get_portfolio_exposure as _get_portfolio_exposure,
    resolve_stock_ticker as _resolve_stock_ticker,
)

mcp = FastMCP("stocks-manager-mcp")


@mcp.tool()
def resolve_stock_ticker(query: str, limit: int = 5) -> TickerResolverOutput:
    """Resolve an Indian company name or partial ticker (e.g. 'Tata Steel') to canonical NSE/BSE Yahoo symbols (.NS/.BO)."""
    return _resolve_stock_ticker(query=query, limit=limit)


@mcp.tool()
def get_market_and_events(symbol: str) -> MarketAndEventsOutput:
    """Fetch cached market price, 52W high/low, market cap, P/E, P/B, ROE, Debt/Equity, sector, and upcoming earnings/dividend dates."""
    return _get_market_and_events(symbol=symbol)


@mcp.tool()
def get_contextual_news(symbol: str) -> ContextualNewsOutput:
    """Retrieve top 8 contextual news headlines (stock + sector + NIFTY 50). Fetches live GNews and deduplicates semantically if sparse."""
    return _get_contextual_news(symbol=symbol)


@mcp.tool()
def get_portfolio_exposure(symbol: str, sector: str = "Unknown") -> PortfolioExposureOutput:
    """Calculate user's existing held quantity, position weight %, sector weight %, and concentration classification (DIVERSIFYING/MODERATE/HIGH_CONCENTRATION)."""
    return _get_portfolio_exposure(symbol=symbol, sector=sector)


if __name__ == "__main__":
    mcp.run()
