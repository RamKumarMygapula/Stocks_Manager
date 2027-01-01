"""
schemas.py

Typed Pydantic contracts for the LangGraph Analysis pipeline, Governance Gate,
and FastAPI REST response. Every class documents its producer and consumer.
"""

from datetime import datetime
from typing import List, Literal, Optional
from pydantic import BaseModel, Field

from app.mcp_server.schemas import MarketAndEventsOutput, PortfolioExposureOutput


class CitedPoint(BaseModel):
    """
    Single evidence-backed analytical claim.

    Produced by: Specialist LangGraph nodes (`fundamentals_analyst`, `bull_catalyst_analyst`, `bear_risk_critic`).
    Consumed by: `judge_synthesizer` node (for cross-weighing) and React `AnalysisPage.tsx` (bullet cards + source chips).
    """

    claim: str = Field(..., description="Concise analytical statement grounded strictly in MCP context")
    evidence: str = Field(..., description="Exact metric figure or headline supporting the claim")
    source_url: Optional[str] = Field(None, description="Verified news URL from MCP context when news-based")


class FundamentalsAssessment(BaseModel):
    """
    Structured valuation and financial-health output from the Fundamentals Specialist.

    Produced by: LangGraph node `fundamentals_analyst` via `.with_structured_output(FundamentalsAssessment)`.
    Consumed by: LangGraph node `judge_synthesizer` and serialized inside `AnalysisResponse.fundamentals` for React UI.
    """

    valuation_stance: Literal["Undervalued", "Fairly Valued", "Richly Valued", "Insufficient Data"]
    financial_health_summary: str
    key_observations: List[CitedPoint] = Field(..., min_length=2, max_length=4)


class PerspectiveAssessment(BaseModel):
    """
    Structured Bull-case or Bear-case argument list with mandatory evidence citations.

    Produced by: LangGraph nodes `bull_catalyst_analyst` and `bear_risk_critic`.
    Consumed by: LangGraph node `judge_synthesizer`, `governance.compute_citation_score()`, and React Bull/Bear cards.
    """

    headline_thesis: str
    points: List[CitedPoint] = Field(..., min_length=2, max_length=4)


class JudgeVerdict(BaseModel):
    """
    Synthesized cross-perspective verdict leaving final investment authority to the human user.

    Produced by: LangGraph node `judge_synthesizer`.
    Consumed by: LangGraph node `governance_gate` (audits numbers & policy compliance) and React Verdict Banner.
    """

    executive_summary: str = Field(..., description="Balanced 3-sentence synthesis of fundamentals, catalysts, and risks")
    alignment_score: int = Field(..., ge=0, le=100, description="0-100 agreement score across specialist signals")
    conviction_label: Literal["High Alignment", "Moderate Alignment", "Conflicting Signals"]
    portfolio_fit_takeaway: str = Field(..., description="Impact on user's current portfolio sector concentration")
    key_watch_triggers: List[str] = Field(..., min_length=2, max_length=3)


class GovernanceReport(BaseModel):
    """
    Deterministic runtime guardrail and evaluation scorecard for a single analysis run.

    Produced by: LangGraph node `governance_gate` (`analysis/governance.py`).
    Consumed by: Conditional retry router in `graph.py`, `ai_audit_logs` DB writer, and React Governance badge.
    """

    numeric_check_passed: bool
    policy_check_passed: bool
    citation_score: float
    retry_count: int
    notes: Optional[str] = None


class AnalysisResponse(BaseModel):
    """
    Top-level REST API contract for Stock Analysis.

    Produced by: `AnalysisService.analyze_stock()` (cached in Neon `stock_analysis_cache.analysis_payload`).
    Consumed by: FastAPI `GET /analysis/{symbol}` router and React `useStockAnalysis` hook (`AnalysisPage.tsx`).
    """

    symbol: str
    company_name: str
    sector: str
    cached: bool
    analyzed_at: datetime
    market_snapshot: MarketAndEventsOutput
    portfolio_fit: PortfolioExposureOutput
    fundamentals: FundamentalsAssessment
    bull_case: PerspectiveAssessment
    bear_case: PerspectiveAssessment
    verdict: JudgeVerdict
    governance: GovernanceReport
