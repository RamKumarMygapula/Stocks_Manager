"""
market_data_tool.py

MCP tool that fetches cached market snapshot, fundamentals, and upcoming corporate events
for a single stock symbol using the 3-speed IST-aware MarketService cache.
"""

import logging
from datetime import date, datetime
from typing import Optional

import yfinance as yf

from app.dashboard.market_service import MarketService
from app.mcp_server.schemas import CorporateEvents, MarketAndEventsOutput

logger = logging.getLogger(__name__)


def _format_event_date(value) -> Optional[str]:
    """Safely normalize Yahoo calendar date values (list, date, datetime, or string)."""
    if value is None:
        return None
    if isinstance(value, (list, tuple)):
        if not value:
            return None
        value = value[0]
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    return text or None


def _fetch_corporate_events(symbol: str) -> CorporateEvents:
    try:
        cal = yf.Ticker(symbol).calendar
        if not cal:
            return CorporateEvents()
        if isinstance(cal, dict):
            return CorporateEvents(
                earnings_date=_format_event_date(cal.get("Earnings Date")),
                ex_dividend_date=_format_event_date(cal.get("Ex-Dividend Date")),
                dividend_date=_format_event_date(cal.get("Dividend Date")),
            )
    except Exception as ex:
        logger.warning("Could not fetch calendar events for %s: %s", symbol, ex)
    return CorporateEvents()


def get_market_and_events(symbol: str) -> MarketAndEventsOutput:
    """Return cached price, valuation ratios, financial metrics, and upcoming events for a stock."""
    canonical = symbol.strip().upper()
    details = MarketService.get_stock_details(canonical)
    market = details.get("market", {})
    fund = details.get("fundamentals", {})
    events = _fetch_corporate_events(canonical)

    return MarketAndEventsOutput(
        symbol=details.get("symbol", canonical),
        company_name=details.get("company_name") or canonical,
        sector=details.get("sector") or "Unknown",
        current_price=market.get("current_price"),
        previous_close=market.get("previous_close"),
        today_change_percent=market.get("today_change_percent"),
        week_52_high=market.get("week_52_high"),
        week_52_low=market.get("week_52_low"),
        volume=market.get("volume"),
        market_cap=market.get("market_cap"),
        revenue=fund.get("revenue"),
        profit=fund.get("profit"),
        eps=fund.get("eps"),
        pe_ratio=fund.get("pe_ratio"),
        pb_ratio=fund.get("pb_ratio"),
        book_value=fund.get("book_value"),
        debt=fund.get("debt"),
        debt_equity=fund.get("debt_equity"),
        roe=fund.get("roe"),
        roce=fund.get("roce"),
        dividend_yield=fund.get("dividend_yield"),
        events=events,
    )
