"""
schemas.py

Pydantic contracts for NSE/BSE stock search and autocomplete.
"""

from typing import List, Optional
from pydantic import BaseModel, Field


class StockSearchResult(BaseModel):
    """
    Single canonical NSE/BSE stock match returned by autocomplete and MCP ticker resolver.

    Produced by: `StockSearchService.search()` (`app/stocks/service.py`) and
                 `resolve_stock_ticker` MCP tool (`app/mcp_server/tools/ticker_resolver_tool.py`).
    Consumed by: `GET /stocks/search` router, React `StockAutocomplete.tsx`,
                 and downstream analysis lookups needing a canonical `.NS` / `.BO` symbol.
    """

    symbol: str = Field(..., description="Canonical Yahoo Finance symbol (e.g., TATASTEEL.NS)")
    base_symbol: str = Field(..., description="Exchange ticker without suffix (e.g., TATASTEEL)")
    company_name: str = Field(..., description="Official listed company name")
    exchange: str = Field(..., description="Listing exchange: NSE or BSE")
    isin: Optional[str] = Field(None, description="ISIN identifier when available")


class StockSearchResponse(BaseModel):
    """
    Envelope returned by the stock search endpoint.

    Produced by: FastAPI `GET /stocks/search` router (`app/stocks/router.py`).
    Consumed by: React `StockAutocomplete.tsx` (in `AddStockDialog` and `AnalysisPage`).
    """

    query: str
    results: List[StockSearchResult]
    total: int
