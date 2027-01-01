"""
service.py

Prefix-prioritized search over the Neon `stock_directory` table, with a
lightweight Yahoo Finance search fallback when no local match is found.
"""

import logging
from typing import List

import requests
from sqlalchemy import or_
from sqlmodel import Session, select

from app.db import engine
from app.models import StockDirectory
from app.stocks.schemas import StockSearchResult

logger = logging.getLogger(__name__)

YAHOO_SEARCH_URL = "https://query2.finance.yahoo.com/v1/finance/search"


class StockSearchService:
    @staticmethod
    def _rank_match(row: StockDirectory, q_upper: str, q_lower: str) -> tuple:
        """Lower tuple sorts first: exact base symbol -> prefix -> name prefix -> substring."""
        base = row.base_symbol.upper()
        name = row.company_name.lower()
        if base == q_upper or row.symbol.upper() == q_upper:
            tier = 0
        elif base.startswith(q_upper):
            tier = 1
        elif name.startswith(q_lower):
            tier = 2
        else:
            tier = 3
        exchange_rank = 0 if row.exchange == "NSE" else 1
        return (tier, exchange_rank, len(base), base)

    @staticmethod
    def _yahoo_fallback(query: str, limit: int) -> List[StockSearchResult]:
        """Fallback to Yahoo Finance search for Indian equities (.NS / .BO)."""
        try:
            resp = requests.get(
                YAHOO_SEARCH_URL,
                params={"q": query, "quotesCount": 12, "newsCount": 0},
                headers={"User-Agent": "Mozilla/5.0"},
                timeout=5,
            )
            resp.raise_for_status()
            quotes = resp.json().get("quotes", [])
        except Exception as ex:
            logger.warning("Yahoo search fallback failed for '%s': %s", query, ex)
            return []

        results: List[StockSearchResult] = []
        for q in quotes:
            sym = q.get("symbol", "")
            if not (sym.endswith(".NS") or sym.endswith(".BO")):
                continue
            exchange = "NSE" if sym.endswith(".NS") else "BSE"
            base = sym.rsplit(".", 1)[0]
            name = q.get("longname") or q.get("shortname") or base
            results.append(
                StockSearchResult(
                    symbol=sym,
                    base_symbol=base,
                    company_name=name,
                    exchange=exchange,
                    isin=None,
                )
            )
            if len(results) >= limit:
                break
        return results

    @classmethod
    def search(cls, query: str, limit: int = 8) -> List[StockSearchResult]:
        """Search `stock_directory` by symbol/name prefix and substring."""
        cleaned = (query or "").strip()
        if not cleaned:
            return []

        q_upper = cleaned.upper()
        q_lower = cleaned.lower()
        like_pattern = f"%{cleaned}%"

        # Fetch a slightly wider candidate pool so Python ranking can prioritize exact/prefix hits.
        with Session(engine) as session:
            stmt = (
                select(StockDirectory)
                .where(
                    or_(
                        StockDirectory.base_symbol.ilike(like_pattern),
                        StockDirectory.symbol.ilike(like_pattern),
                        StockDirectory.company_name.ilike(like_pattern),
                    )
                )
                .limit(max(limit * 5, 40))
            )
            rows = session.exec(stmt).all()

        if rows:
            ranked = sorted(rows, key=lambda r: cls._rank_match(r, q_upper, q_lower))
            return [
                StockSearchResult(
                    symbol=r.symbol,
                    base_symbol=r.base_symbol,
                    company_name=r.company_name,
                    exchange=r.exchange,
                    isin=r.isin,
                )
                for r in ranked[:limit]
            ]

        return cls._yahoo_fallback(cleaned, limit)
