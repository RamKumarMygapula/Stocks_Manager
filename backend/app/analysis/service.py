"""
service.py

High-level orchestration for `GET /analysis/{symbol}`:
1. Check 6h Neon cache (`stock_analysis_cache`) — 0 LLM calls on hit.
2. Invoke LangGraph multi-agent pipeline with LangSmith run metadata.
3. Persist structured report in `stock_analysis_cache` + audit row in `ai_audit_logs`.
"""

import time
import uuid
from datetime import datetime, timezone

from app.analysis.graph import analysis_graph
from app.analysis.repository import AnalysisRepository
from app.analysis.schemas import AnalysisResponse
from app.mcp_server.tools import get_portfolio_exposure
from app.stocks.service import StockSearchService


class AnalysisService:
    @classmethod
    def analyze_stock(cls, symbol: str, refresh: bool = False) -> AnalysisResponse:
        cleaned = symbol.strip().upper()

        # Auto-resolve bare symbols or company names missing .NS / .BO
        if not (cleaned.endswith(".NS") or cleaned.endswith(".BO")):
            matches = StockSearchService.search(cleaned, limit=1)
            canonical = matches[0].symbol if matches else f"{cleaned}.NS"
        else:
            canonical = cleaned

        # 1. Cache check (0 LLM tokens on fresh hit)
        if not refresh:
            cached_row = AnalysisRepository.get_cached(canonical)
            if cached_row is not None:
                payload = dict(cached_row.analysis_payload)
                payload["cached"] = True
                # Recompute portfolio_fit live on every cache hit (0 LLM tokens)
                # so holding edits or overall portfolio value changes are immediately reflected
                target_sector = payload.get("sector") or (
                    payload.get("market_snapshot", {}).get("sector", "Unknown")
                )
                live_fit = get_portfolio_exposure(canonical, target_sector)
                payload["portfolio_fit"] = live_fit.model_dump(mode="json")
                return AnalysisResponse.model_validate(payload)

        # 2. Fresh LangGraph run with LangSmith trace metadata
        run_id = str(uuid.uuid4())
        start = time.perf_counter()

        final_state = analysis_graph.invoke(
            {
                "symbol": canonical,
                "mcp_tools_called": [],
                "models_used": {},
                "market_snapshot": None,
                "portfolio_fit": None,
                "news_context": None,
                "fundamentals": None,
                "bull_case": None,
                "bear_case": None,
                "verdict": None,
                "governance": None,
                "governance_feedback": None,
                "retry_count": 0,
            },
            config={
                "run_name": f"analyze_{canonical}",
                "metadata": {"run_id": run_id, "symbol": canonical, "page": "analysis"},
                "tags": ["milestone-2", "stock-analysis"],
            },
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        market = final_state["market_snapshot"]
        verdict = final_state["verdict"]
        governance = final_state["governance"]

        response = AnalysisResponse(
            symbol=canonical,
            company_name=market.company_name,
            sector=market.sector,
            cached=False,
            analyzed_at=datetime.now(timezone.utc),
            market_snapshot=market,
            portfolio_fit=final_state["portfolio_fit"],
            fundamentals=final_state["fundamentals"],
            bull_case=final_state["bull_case"],
            bear_case=final_state["bear_case"],
            verdict=verdict,
            governance=governance,
        )

        # 3. Save cache & audit log (linked 1-to-1 with LangSmith via run_id)
        AnalysisRepository.save_cache(
            symbol=canonical,
            payload=response.model_dump(mode="json"),
            alignment_score=verdict.alignment_score,
            conviction_label=verdict.conviction_label,
        )
        AnalysisRepository.log_audit(
            run_id=run_id,
            symbol=canonical,
            mcp_tools_called=final_state.get("mcp_tools_called", []),
            models_used=final_state.get("models_used", {}),
            numeric_guardrail_passed=governance.numeric_check_passed,
            policy_guardrail_passed=governance.policy_check_passed,
            citation_score=governance.citation_score,
            retry_count=governance.retry_count,
            latency_ms=latency_ms,
            governance_notes=governance.notes,
        )

        return response
