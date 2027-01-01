"""
market_service.py

3-Speed IST-Aware Market Data Cache backed by Neon PostgreSQL + Yahoo Finance.

Tiers:
- Tier 2 (stock_fundamentals_cache): Sector, P/E, P/B, ROE, 52W H/L — 24h TTL.
- Tier 3 (stock_quote_cache): Price, prev close, volume, market cap —
    * During NSE hours (Mon-Fri 09:15-15:35 IST): 180s (3 min) TTL via fast_info.
    * Outside NSE hours / weekends: Refresh only if cached before last 15:35 IST close.
"""

import logging
import math
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, time, timedelta, timezone
from typing import Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo

import yfinance as yf
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlmodel import Session, select

from app.config import settings
from app.dashboard.schemas import LiveStockData
from app.db import engine
from app.models import StockFundamentalsCache, StockQuoteCache

logger = logging.getLogger(__name__)

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN_IST = time(9, 15)
MARKET_CLOSE_IST = time(15, 35)


# ==========================================================
# Helpers
# ==========================================================

def safe_float(value, default=None):
    """Convert a value to a JSON-safe float (rejects None, NaN, Inf)."""
    if value is None:
        return default
    try:
        value = float(value)
    except (TypeError, ValueError):
        return default
    if not math.isfinite(value):
        return default
    return value


def safe_int(value, default=None):
    """Convert a value to int safely."""
    if value is None:
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_market_open(now_utc: datetime) -> bool:
    now_ist = now_utc.astimezone(IST)
    if now_ist.weekday() >= 5:  # Sat=5, Sun=6
        return False
    return MARKET_OPEN_IST <= now_ist.time() <= MARKET_CLOSE_IST


def _last_market_close_utc(now_utc: datetime) -> datetime:
    """Return the most recent NSE close (15:35 IST on a weekday) as UTC."""
    now_ist = now_utc.astimezone(IST)
    close_day = now_ist.date()

    if now_ist.weekday() >= 5:
        # Weekend -> go back to Friday
        days_back = now_ist.weekday() - 4
        close_day = close_day - timedelta(days=days_back)
    elif now_ist.time() < MARKET_CLOSE_IST:
        # Before today's close -> previous trading weekday
        close_day = close_day - timedelta(days=1)
        while close_day.weekday() >= 5:
            close_day = close_day - timedelta(days=1)

    close_ist = datetime.combine(close_day, MARKET_CLOSE_IST, tzinfo=IST)
    return close_ist.astimezone(timezone.utc)


def _quote_needs_refresh(
    cached: Optional[StockQuoteCache],
    now_utc: datetime,
) -> bool:
    if cached is None or cached.updated_at is None:
        return True
    updated_at = _ensure_utc(cached.updated_at)
    if _is_market_open(now_utc):
        return (now_utc - updated_at).total_seconds() > settings.QUOTE_TTL_SECONDS
    return updated_at < _last_market_close_utc(now_utc)


def _fundamentals_need_refresh(
    cached: Optional[StockFundamentalsCache],
    now_utc: datetime,
) -> bool:
    if cached is None or cached.updated_at is None:
        return True
    updated_at = _ensure_utc(cached.updated_at)
    max_age = settings.FUNDAMENTALS_TTL_HOURS * 3600
    return (now_utc - updated_at).total_seconds() > max_age


def _build_live_stock_data(
    symbol: str,
    quote: Optional[StockQuoteCache],
    fund: Optional[StockFundamentalsCache],
) -> LiveStockData:
    return LiveStockData(
        company_name=(fund.company_name if fund and fund.company_name else symbol),
        current_price=safe_float(quote.current_price if quote else None, 0),
        previous_close=safe_float(quote.previous_close if quote else None, 0),
        market_cap=safe_float(quote.market_cap if quote else None, None),
        sector=(fund.sector if fund and fund.sector else "Unknown"),
        book_value=safe_float(fund.book_value if fund else None, None),
    )


def _fetch_from_yahoo(
    symbol: str,
    fetch_quote: bool,
    fetch_fundamentals: bool,
) -> Tuple[str, Optional[dict], Optional[dict]]:
    """Fetch fast quote and/or heavy fundamentals from Yahoo Finance."""
    quote_payload = None
    fund_payload = None
    now_utc = _utc_now()

    try:
        ticker = yf.Ticker(symbol)
        fast_info = ticker.fast_info if fetch_quote else None
        info = ticker.info if fetch_fundamentals else None

        if fetch_quote:
            current_price = safe_float(fast_info.get("lastPrice"), None) if fast_info else None
            previous_close = safe_float(fast_info.get("previousClose"), None) if fast_info else None
            market_cap = safe_float(fast_info.get("marketCap"), None) if fast_info else None
            volume = safe_int(fast_info.get("lastVolume"), None) if fast_info else None

            if info:
                if current_price is None:
                    current_price = safe_float(info.get("currentPrice"), None)
                if previous_close is None:
                    previous_close = safe_float(info.get("previousClose"), None)
                if market_cap is None:
                    market_cap = safe_float(info.get("marketCap"), None)
                if volume is None:
                    volume = safe_int(info.get("volume"), None)

            if current_price is None or previous_close is None:
                try:
                    history = ticker.history(period="2d")
                    if not history.empty:
                        if current_price is None:
                            current_price = safe_float(history["Close"].iloc[-1], 0)
                        if previous_close is None and len(history) > 1:
                            previous_close = safe_float(history["Close"].iloc[-2], 0)
                except Exception as hist_err:
                    logger.warning("History fallback failed for %s: %s", symbol, hist_err)

            quote_payload = {
                "symbol": symbol,
                "current_price": current_price if current_price is not None else 0,
                "previous_close": previous_close if previous_close is not None else 0,
                "volume": volume,
                "market_cap": market_cap,
                "updated_at": now_utc,
            }

        if fetch_fundamentals and info:
            fund_payload = {
                "symbol": symbol,
                "company_name": info.get("shortName") or info.get("longName") or symbol,
                "sector": info.get("sector") or "Unknown",
                "revenue": safe_float(info.get("totalRevenue"), None),
                "profit": safe_float(info.get("netIncomeToCommon"), None),
                "eps": safe_float(info.get("trailingEps"), None),
                "pe_ratio": safe_float(info.get("trailingPE"), None),
                "pb_ratio": safe_float(info.get("priceToBook"), None),
                "book_value": safe_float(info.get("bookValue"), None),
                "debt": safe_float(info.get("totalDebt"), None),
                "debt_equity": safe_float(info.get("debtToEquity"), None),
                "roe": safe_float(info.get("returnOnEquity"), None),
                "roce": None,  # ROA != ROCE; kept empty consistently
                "dividend_yield": safe_float(info.get("dividendYield"), None),
                "week_52_high": safe_float(info.get("fiftyTwoWeekHigh"), None),
                "week_52_low": safe_float(info.get("fiftyTwoWeekLow"), None),
                "updated_at": now_utc,
            }

        logger.info(
            "Fetched %s from Yahoo (quote=%s, fundamentals=%s)",
            symbol,
            fetch_quote,
            fetch_fundamentals,
        )
    except Exception as ex:
        logger.exception("Failed fetching Yahoo data for %s: %s", symbol, ex)

    return symbol, quote_payload, fund_payload


def _upsert_cache(
    session: Session,
    quote_payloads: List[dict],
    fund_payloads: List[dict],
) -> None:
    """Atomic upsert so parallel LangGraph specialists never collide on PK insert."""
    is_pg = session.get_bind().dialect.name == "postgresql"

    if is_pg:
        for payload in quote_payloads:
            stmt = pg_insert(StockQuoteCache).values(**payload)
            update_cols = {k: stmt.excluded[k] for k in payload if k != "symbol"}
            session.exec(
                stmt.on_conflict_do_update(
                    index_elements=["symbol"],
                    set_=update_cols,
                )
            )
        for payload in fund_payloads:
            stmt = pg_insert(StockFundamentalsCache).values(**payload)
            update_cols = {k: stmt.excluded[k] for k in payload if k != "symbol"}
            session.exec(
                stmt.on_conflict_do_update(
                    index_elements=["symbol"],
                    set_=update_cols,
                )
            )
    else:
        for payload in quote_payloads:
            session.merge(StockQuoteCache(**payload))
        for payload in fund_payloads:
            session.merge(StockFundamentalsCache(**payload))

    if quote_payloads or fund_payloads:
        session.commit()


# ==========================================================
# Market Service
# ==========================================================

class MarketService:
    """Serves market data from Neon cache, falling back to Yahoo Finance on miss."""

    @classmethod
    def get_multiple_stock_data(
        cls,
        symbols: List[str],
    ) -> Dict[str, LiveStockData]:
        """Batch-read cached quotes + fundamentals; refresh only stale symbols."""
        unique_symbols = list(dict.fromkeys(symbols))
        if not unique_symbols:
            return {}

        now_utc = _utc_now()

        with Session(engine) as session:
            quote_rows = session.exec(
                select(StockQuoteCache).where(
                    StockQuoteCache.symbol.in_(unique_symbols)
                )
            ).all()
            fund_rows = session.exec(
                select(StockFundamentalsCache).where(
                    StockFundamentalsCache.symbol.in_(unique_symbols)
                )
            ).all()

            quotes_by_sym = {r.symbol: r for r in quote_rows}
            funds_by_sym = {r.symbol: r for r in fund_rows}

            stale_tasks = []
            for sym in unique_symbols:
                need_q = _quote_needs_refresh(quotes_by_sym.get(sym), now_utc)
                need_f = _fundamentals_need_refresh(funds_by_sym.get(sym), now_utc)
                if need_q or need_f:
                    stale_tasks.append((sym, need_q, need_f))

            if stale_tasks:
                new_quotes: List[dict] = []
                new_funds: List[dict] = []

                with ThreadPoolExecutor(max_workers=5) as executor:
                    futures = {
                        executor.submit(_fetch_from_yahoo, sym, need_q, need_f): sym
                        for sym, need_q, need_f in stale_tasks
                    }
                    for future in as_completed(futures):
                        sym = futures[future]
                        try:
                            _, q_payload, f_payload = future.result()
                            if q_payload:
                                new_quotes.append(q_payload)
                            if f_payload:
                                new_funds.append(f_payload)
                        except Exception as ex:
                            logger.exception("Error processing %s: %s", sym, ex)

                _upsert_cache(session, new_quotes, new_funds)

                for p in new_quotes:
                    quotes_by_sym[p["symbol"]] = StockQuoteCache(**p)
                for p in new_funds:
                    funds_by_sym[p["symbol"]] = StockFundamentalsCache(**p)

            return {
                sym: _build_live_stock_data(
                    sym,
                    quotes_by_sym.get(sym),
                    funds_by_sym.get(sym),
                )
                for sym in unique_symbols
            }

    @classmethod
    def get_stock_data(cls, symbol: str) -> LiveStockData:
        """Fetch/return cached data for a single stock."""
        return cls.get_multiple_stock_data([symbol]).get(
            symbol,
            LiveStockData(company_name=symbol, sector="Unknown"),
        )

    @classmethod
    def get_stock_details(cls, symbol: str) -> dict:
        """
        Return detailed market + fundamental data for StockDetailsDrawer.
        Served from Neon cache; refreshes only if quote or fundamentals are stale.
        """
        now_utc = _utc_now()

        with Session(engine) as session:
            quote = session.get(StockQuoteCache, symbol)
            fund = session.get(StockFundamentalsCache, symbol)

            need_q = _quote_needs_refresh(quote, now_utc)
            need_f = _fundamentals_need_refresh(fund, now_utc)

            if need_q or need_f:
                _, q_payload, f_payload = _fetch_from_yahoo(symbol, need_q, need_f)
                _upsert_cache(
                    session,
                    [q_payload] if q_payload else [],
                    [f_payload] if f_payload else [],
                )
                quote = session.get(StockQuoteCache, symbol)
                fund = session.get(StockFundamentalsCache, symbol)

            current_price = safe_float(quote.current_price if quote else None, None)
            previous_close = safe_float(quote.previous_close if quote else None, None)

            today_change = None
            today_change_percent = None
            if (
                current_price is not None
                and previous_close is not None
                and previous_close != 0
            ):
                today_change = current_price - previous_close
                today_change_percent = (today_change / previous_close) * 100

            return {
                "symbol": symbol,
                "company_name": (fund.company_name if fund and fund.company_name else symbol),
                "sector": (fund.sector if fund and fund.sector else "Unknown"),
                "market": {
                    "current_price": current_price,
                    "previous_close": previous_close,
                    "today_change": round(today_change, 2) if today_change is not None else None,
                    "today_change_percent": (
                        round(today_change_percent, 2)
                        if today_change_percent is not None
                        else None
                    ),
                    "week_52_high": safe_float(fund.week_52_high if fund else None, None),
                    "week_52_low": safe_float(fund.week_52_low if fund else None, None),
                    "volume": safe_int(quote.volume if quote else None, None),
                    "market_cap": safe_float(quote.market_cap if quote else None, None),
                },
                "fundamentals": {
                    "revenue": safe_float(fund.revenue if fund else None, None),
                    "profit": safe_float(fund.profit if fund else None, None),
                    "eps": safe_float(fund.eps if fund else None, None),
                    "pe_ratio": safe_float(fund.pe_ratio if fund else None, None),
                    "pb_ratio": safe_float(fund.pb_ratio if fund else None, None),
                    "book_value": safe_float(fund.book_value if fund else None, None),
                    "debt": safe_float(fund.debt if fund else None, None),
                    "debt_equity": safe_float(fund.debt_equity if fund else None, None),
                    "roe": safe_float(fund.roe if fund else None, None),
                    "roce": safe_float(fund.roce if fund else None, None),
                    "dividend_yield": safe_float(fund.dividend_yield if fund else None, None),
                },
            }
