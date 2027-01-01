"""
ticker_resolver_tool.py

MCP tool that resolves company names or partial tickers to canonical `.NS` / `.BO` symbols.
"""

from app.mcp_server.schemas import TickerResolverOutput
from app.stocks.service import StockSearchService


def resolve_stock_ticker(query: str, limit: int = 5) -> TickerResolverOutput:
    """Resolve an Indian company name or partial ticker to canonical NSE/BSE Yahoo symbols."""
    matches = StockSearchService.search(query=query, limit=limit)
    return TickerResolverOutput(
        query=query,
        matches=matches,
        total=len(matches),
    )
