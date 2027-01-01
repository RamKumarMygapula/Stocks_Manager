"""
graph.py

LangGraph StateGraph orchestrating Stock Manager's multi-agent analysis:
  START
    ├── fundamentals_analyst  (selects Market & Fundamentals MCP tool, max_rounds=1)
    ├── bull_catalyst_analyst (selects News & Events MCP tools, max_rounds=1)
    └── bear_risk_critic      (selects Market, News & Portfolio Exposure MCP tools, max_rounds=1)
  (fan-in)
    └── judge_synthesizer     (synthesizes all 3 reports + computes alignment score)
          └── governance_gate (deterministic policy + numeric + citation check)
                ├── FAIL & retry_count < 1  ──> judge_synthesizer (self-correction!)
                └── PASS or retry_count >= 1 ──> END
"""

import json
import logging
import operator
from typing import Annotated, Any, Dict, List, Optional, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import END, START, StateGraph

from app.analysis.governance import evaluate_governance
from app.analysis.llm_factory import build_llm
from app.analysis.prompts import (
    BEAR_RISK_SYSTEM_PROMPT,
    BULL_CATALYST_SYSTEM_PROMPT,
    FUNDAMENTALS_SYSTEM_PROMPT,
    JUDGE_SYSTEM_PROMPT,
)
from app.analysis.schemas import (
    FundamentalsAssessment,
    GovernanceReport,
    JudgeVerdict,
    PerspectiveAssessment,
)
from app.config import settings
from app.mcp_server.schemas import (
    ContextualNewsOutput,
    MarketAndEventsOutput,
    PortfolioExposureOutput,
)
from app.mcp_server.tools import (
    get_contextual_news,
    get_market_and_events,
    get_portfolio_exposure,
)

logger = logging.getLogger(__name__)


def _merge_dicts(left: Dict[str, str], right: Dict[str, str]) -> Dict[str, str]:
    merged = dict(left or {})
    merged.update(right or {})
    return merged


class AnalysisGraphState(TypedDict):
    symbol: str
    # Reducers let all 3 parallel specialist nodes safely append without overwriting each other.
    mcp_tools_called: Annotated[List[str], operator.add]
    models_used: Annotated[Dict[str, str], _merge_dicts]
    # Shared MCP artifacts captured for Judge + Governance + API response
    market_snapshot: Optional[MarketAndEventsOutput]
    portfolio_fit: Optional[PortfolioExposureOutput]
    news_context: Optional[ContextualNewsOutput]
    # Specialist outputs
    fundamentals: Optional[FundamentalsAssessment]
    bull_case: Optional[PerspectiveAssessment]
    bear_case: Optional[PerspectiveAssessment]
    # Judge & Governance
    verdict: Optional[JudgeVerdict]
    governance: Optional[GovernanceReport]
    governance_feedback: Optional[str]
    retry_count: int


# ==========================================================
# Build role-scoped LangChain StructuredTools wrapping FastMCP functions
# (In-process execution avoids spawning 3 Python stdio subprocesses on Windows!)
# ==========================================================

def _make_mcp_tool_registry() -> Dict[str, StructuredTool]:
    def _market_tool(symbol: str) -> str:
        return get_market_and_events(symbol).model_dump_json()

    def _news_tool(symbol: str) -> str:
        return get_contextual_news(symbol).model_dump_json()

    def _portfolio_tool(symbol: str, sector: str = "Unknown") -> str:
        return get_portfolio_exposure(symbol, sector).model_dump_json()

    return {
        "get_market_and_events": StructuredTool.from_function(
            func=_market_tool,
            name="get_market_and_events",
            description=(
                "Fetch exact cached market price, 52W high/low, market cap, P/E, P/B, ROE, "
                "Debt/Equity, sector, and upcoming earnings/dividend dates for a stock symbol."
            ),
        ),
        "get_contextual_news": StructuredTool.from_function(
            func=_news_tool,
            name="get_contextual_news",
            description=(
                "Fetch top 8 contextual news headlines (stock + sector + NIFTY 50) "
                "with sentiment scores and URLs."
            ),
        ),
        "get_portfolio_exposure": StructuredTool.from_function(
            func=_portfolio_tool,
            name="get_portfolio_exposure",
            description=(
                "Compute user's held quantity, position weight %, sector weight %, and "
                "concentration label (DIVERSIFYING/MODERATE/HIGH_CONCENTRATION)."
            ),
        ),
    }


def _run_specialist(
    *,
    role_name: str,
    model_spec: str,
    system_prompt: str,
    user_prompt: str,
    allowed_tool_names: List[str],
    output_schema: type,
    symbol: str,
) -> tuple[Any, str, List[str], Dict[str, Any]]:
    """
    Single-round MCP tool-selection pattern (`max_tool_rounds = 1`):
    1. LLM chooses which allowed MCP tools to call for its role.
    2. Execute selected MCP tools (and fallback to calling allowed tools if LLM skips tool use).
    3. Feed ToolMessages back and emit a strict Pydantic structured output.
    """
    llm, resolved_model = build_llm(model_spec, temperature=0.2)
    registry = _make_mcp_tool_registry()
    tools = [registry[name] for name in allowed_tool_names]

    llm_with_tools = llm.bind_tools(tools)
    messages: List[Any] = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]

    ai_msg = llm_with_tools.invoke(messages)
    tool_calls = getattr(ai_msg, "tool_calls", None) or []

    called_names: List[str] = []
    tool_messages: List[ToolMessage] = []
    captured_payloads: Dict[str, Any] = {}

    if not tool_calls:
        # Ensure grounded execution even if a smaller model skips tool selection.
        tool_calls = [
            {
                "id": f"auto_{name}_{symbol}",
                "name": name,
                "args": {"symbol": symbol},
            }
            for name in allowed_tool_names
        ]
        ai_msg = None

    for call in tool_calls:
        name = call.get("name")
        args = call.get("args") or {"symbol": symbol}
        if name not in registry:
            continue
        if "symbol" not in args:
            args["symbol"] = symbol
        raw_json = registry[name].invoke(args)
        called_names.append(f"{role_name}:{name}")
        captured_payloads[name] = json.loads(raw_json)
        tool_messages.append(
            ToolMessage(
                content=raw_json,
                tool_call_id=call.get("id", f"call_{name}"),
                name=name,
            )
        )

    final_messages: List[Any] = [
        SystemMessage(content=system_prompt),
        HumanMessage(content=user_prompt),
    ]
    if ai_msg is not None:
        final_messages.append(ai_msg)
    final_messages.extend(tool_messages)
    final_messages.append(
        HumanMessage(
            content=(
                "Now synthesize ONLY the MCP tool outputs above into the required structured JSON schema. "
                "Do not invent any metric or URL."
            )
        )
    )

    structured_llm = llm.with_structured_output(output_schema)
    result = structured_llm.invoke(final_messages)
    return result, resolved_model, called_names, captured_payloads


# ==========================================================
# LangGraph Nodes
# ==========================================================

def fundamentals_analyst(state: AnalysisGraphState) -> dict:
    symbol = state["symbol"]
    result, resolved_model, called, payloads = _run_specialist(
        role_name="fundamentals",
        model_spec=settings.SPECIALIST_FUND_MODEL,
        system_prompt=FUNDAMENTALS_SYSTEM_PROMPT,
        user_prompt=f"Analyze the fundamentals and valuation of {symbol}. Use the available MCP tool first.",
        allowed_tool_names=["get_market_and_events"],
        output_schema=FundamentalsAssessment,
        symbol=symbol,
    )
    update: dict = {
        "fundamentals": result,
        "mcp_tools_called": called,
        "models_used": {"fundamentals_analyst": resolved_model},
    }
    if "get_market_and_events" in payloads:
        update["market_snapshot"] = MarketAndEventsOutput(**payloads["get_market_and_events"])
    return update


def bull_catalyst_analyst(state: AnalysisGraphState) -> dict:
    symbol = state["symbol"]
    result, resolved_model, called, payloads = _run_specialist(
        role_name="bull",
        model_spec=settings.SPECIALIST_BULL_MODEL,
        system_prompt=BULL_CATALYST_SYSTEM_PROMPT,
        user_prompt=(
            f"Build the evidence-backed BULL catalyst case for {symbol}. "
            "Use the MCP tools to gather news headlines and upcoming corporate events."
        ),
        allowed_tool_names=["get_contextual_news", "get_market_and_events"],
        output_schema=PerspectiveAssessment,
        symbol=symbol,
    )
    update: dict = {
        "bull_case": result,
        "mcp_tools_called": called,
        "models_used": {"bull_catalyst_analyst": resolved_model},
    }
    if "get_contextual_news" in payloads:
        update["news_context"] = ContextualNewsOutput(**payloads["get_contextual_news"])
    return update


def bear_risk_critic(state: AnalysisGraphState) -> dict:
    symbol = state["symbol"]
    result, resolved_model, called, payloads = _run_specialist(
        role_name="bear",
        model_spec=settings.SPECIALIST_BEAR_MODEL,
        system_prompt=BEAR_RISK_SYSTEM_PROMPT,
        user_prompt=(
            f"Build the evidence-backed BEAR risk case for {symbol}. "
            "Use the MCP tools to inspect portfolio concentration, valuation/debt risks, and news."
        ),
        allowed_tool_names=["get_portfolio_exposure", "get_contextual_news", "get_market_and_events"],
        output_schema=PerspectiveAssessment,
        symbol=symbol,
    )
    update: dict = {
        "bear_case": result,
        "mcp_tools_called": called,
        "models_used": {"bear_risk_critic": resolved_model},
    }
    if "get_portfolio_exposure" in payloads:
        update["portfolio_fit"] = PortfolioExposureOutput(**payloads["get_portfolio_exposure"])
    return update


def judge_synthesizer(state: AnalysisGraphState) -> dict:
    symbol = state["symbol"]
    market = state.get("market_snapshot") or get_market_and_events(symbol)
    portfolio = state.get("portfolio_fit") or get_portfolio_exposure(symbol, market.sector)
    fundamentals = state["fundamentals"]
    bull_case = state["bull_case"]
    bear_case = state["bear_case"]
    feedback = state.get("governance_feedback")
    retry_count = state.get("retry_count", 0)

    if feedback:
        retry_count += 1

    llm, resolved_model = build_llm(settings.JUDGE_MODEL, temperature=0.1)
    structured_llm = llm.with_structured_output(JudgeVerdict)

    prompt = (
        f"Stock: {market.company_name} ({symbol}) | Sector: {market.sector}\n"
        f"Market Reference Snapshot:\n{market.model_dump_json(indent=2)}\n\n"
        f"Portfolio Exposure Snapshot:\n{portfolio.model_dump_json(indent=2)}\n\n"
        f"Fundamentals Specialist Report:\n{fundamentals.model_dump_json(indent=2)}\n\n"
        f"Bull Catalyst Report:\n{bull_case.model_dump_json(indent=2)}\n\n"
        f"Bear Risk Critic Report:\n{bear_case.model_dump_json(indent=2)}\n"
    )
    if feedback:
        prompt += (
            f"\nIMPORTANT GOVERNANCE CORRECTION REQUIRED:\n{feedback}\n"
            "Rewrite the verdict strictly fixing these issues."
        )

    verdict = structured_llm.invoke(
        [
            SystemMessage(content=JUDGE_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ]
    )

    return {
        "market_snapshot": market,
        "portfolio_fit": portfolio,
        "verdict": verdict,
        "retry_count": retry_count,
        "models_used": {"judge_synthesizer": resolved_model},
    }


def governance_gate(state: AnalysisGraphState) -> dict:
    report = evaluate_governance(
        verdict=state["verdict"],
        market=state["market_snapshot"],
        portfolio=state["portfolio_fit"],
        fundamentals=state.get("fundamentals"),
        bull_case=state.get("bull_case"),
        bear_case=state.get("bear_case"),
        retry_count=state.get("retry_count", 0),
    )
    return {
        "governance": report,
        "governance_feedback": report.notes,
    }


def _route_after_governance(state: AnalysisGraphState) -> str:
    report = state["governance"]
    passed = report.numeric_check_passed and report.policy_check_passed
    if not passed and state.get("retry_count", 0) < 1:
        logger.warning("Governance gate failed for %s — retrying Judge once: %s", state["symbol"], report.notes)
        return "retry_judge"
    return "finish"


# ==========================================================
# Compile Graph
# ==========================================================

def build_analysis_graph():
    builder = StateGraph(AnalysisGraphState)

    builder.add_node("fundamentals_analyst", fundamentals_analyst)
    builder.add_node("bull_catalyst_analyst", bull_catalyst_analyst)
    builder.add_node("bear_risk_critic", bear_risk_critic)
    builder.add_node("judge_synthesizer", judge_synthesizer)
    builder.add_node("governance_gate", governance_gate)

    # Parallel fan-out from START to all 3 specialists
    builder.add_edge(START, "fundamentals_analyst")
    builder.add_edge(START, "bull_catalyst_analyst")
    builder.add_edge(START, "bear_risk_critic")

    # Fan-in to Judge -> Governance Gate
    builder.add_edge("fundamentals_analyst", "judge_synthesizer")
    builder.add_edge("bull_catalyst_analyst", "judge_synthesizer")
    builder.add_edge("bear_risk_critic", "judge_synthesizer")
    builder.add_edge("judge_synthesizer", "governance_gate")

    # Conditional self-correction loop (max 1 retry)
    builder.add_conditional_edges(
        "governance_gate",
        _route_after_governance,
        {
            "retry_judge": "judge_synthesizer",
            "finish": END,
        },
    )

    return builder.compile()


analysis_graph = build_analysis_graph()
