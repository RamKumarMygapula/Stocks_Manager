"""
repository.py

Persistence layer for `stock_analysis_cache` and `ai_audit_logs` in Neon Postgres.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlmodel import Session

from app.config import settings
from app.db import engine
from app.models import AiAuditLog, StockAnalysisCache


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _ensure_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class AnalysisRepository:
    @classmethod
    def get_cached(cls, symbol: str) -> Optional[StockAnalysisCache]:
        """Return fresh cached analysis if within ANALYSIS_CACHE_TTL_HOURS, else None."""
        with Session(engine) as session:
            row = session.get(StockAnalysisCache, symbol)
            if row is None:
                return None
            updated = _ensure_utc(row.updated_at)
            if updated is None:
                return None
            age_seconds = (_utc_now() - updated).total_seconds()
            if age_seconds > settings.ANALYSIS_CACHE_TTL_HOURS * 3600:
                return None
            return row

    @classmethod
    def save_cache(
        cls,
        symbol: str,
        payload: dict,
        alignment_score: int,
        conviction_label: str,
    ) -> None:
        now = _utc_now()
        with Session(engine) as session:
            row = session.get(StockAnalysisCache, symbol)
            if row is None:
                row = StockAnalysisCache(
                    symbol=symbol,
                    analysis_payload=payload,
                    alignment_score=alignment_score,
                    conviction_label=conviction_label,
                    updated_at=now,
                )
            else:
                row.analysis_payload = payload
                row.alignment_score = alignment_score
                row.conviction_label = conviction_label
                row.updated_at = now
            session.add(row)
            session.commit()

    @classmethod
    def log_audit(
        cls,
        *,
        run_id: str,
        symbol: str,
        mcp_tools_called: list[str],
        models_used: dict[str, str],
        numeric_guardrail_passed: bool,
        policy_guardrail_passed: bool,
        citation_score: float,
        retry_count: int,
        latency_ms: int,
        governance_notes: Optional[str],
    ) -> None:
        with Session(engine) as session:
            session.add(
                AiAuditLog(
                    run_id=run_id,
                    page="analysis",
                    symbol=symbol,
                    mcp_tools_called=mcp_tools_called,
                    models_used=models_used,
                    numeric_guardrail_passed=numeric_guardrail_passed,
                    policy_guardrail_passed=policy_guardrail_passed,
                    citation_score=citation_score,
                    retry_count=retry_count,
                    latency_ms=latency_ms,
                    governance_notes=governance_notes,
                    created_at=_utc_now(),
                )
            )
            session.commit()
