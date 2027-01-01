"""
governance.py

Deterministic runtime guardrails and citation scoring for the Governance Gate.
Zero extra LLM calls — pure fast Python checks over structured Pydantic outputs.
"""

import re
from typing import List, Optional, Tuple

from app.analysis.schemas import (
    FundamentalsAssessment,
    GovernanceReport,
    JudgeVerdict,
    PerspectiveAssessment,
)
from app.mcp_server.schemas import MarketAndEventsOutput, PortfolioExposureOutput

# Directive financial-advice phrases disallowed by non-advisory policy.
FORBIDDEN_POLICY_PATTERNS = [
    r"\byou should buy\b",
    r"\byou should sell\b",
    r"\bstrong buy\b",
    r"\bstrong sell\b",
    r"\bbuy immediately\b",
    r"\bsell immediately\b",
    r"\bguaranteed return\b",
    r"\bguaranteed profit\b",
    r"\brisk[- ]free return\b",
    r"\bmust buy\b",
    r"\bdefinitely buy\b",
]


def check_policy_compliance(verdict: JudgeVerdict) -> Tuple[bool, List[str]]:
    """Verify the judge verdict uses objective, non-advisory language."""
    combined = " ".join(
        [
            verdict.executive_summary,
            verdict.portfolio_fit_takeaway,
            *verdict.key_watch_triggers,
        ]
    ).lower()

    violations = [
        pattern
        for pattern in FORBIDDEN_POLICY_PATTERNS
        if re.search(pattern, combined)
    ]
    return len(violations) == 0, violations


def check_numeric_grounding(
    verdict: JudgeVerdict,
    market: MarketAndEventsOutput,
    portfolio: PortfolioExposureOutput,
) -> Tuple[bool, List[str]]:
    """
    Lightweight sanity check: if the verdict cites a concrete ₹/Rs. price
    close to a share price or a sector percentage, ensure it isn't wildly fabricated
    relative to the ground-truth MCP outputs.
    """
    issues: List[str] = []
    text = f"{verdict.executive_summary} {verdict.portfolio_fit_takeaway}"

    # Check cited rupee share-price values when current_price is available.
    if market.current_price and market.current_price > 0:
        known_prices = [
            v
            for v in (
                market.current_price,
                market.previous_close,
                market.week_52_high,
                market.week_52_low,
                market.book_value,
                market.eps,
            )
            if v is not None and v > 0
        ]
        # Match explicit rupee amounts like ₹426.00 or Rs. 426.5 (ignore crore/lakh/trillion magnitudes)
        for match in re.finditer(
            r"(?:₹|rs\.?)\s*([0-9][0-9,]*(?:\.[0-9]+)?)(?!\s*(?:cr|crore|lakh|bn|billion|trillion))",
            text,
            flags=re.IGNORECASE,
        ):
            raw = match.group(1).replace(",", "")
            try:
                cited = float(raw)
            except ValueError:
                continue
            if cited <= 0:
                continue
            # Allow a 5% rounding/tolerance band against any known per-share reference value.
            is_grounded = any(
                abs(cited - ref) / ref <= 0.05 for ref in known_prices
            )
            if not is_grounded and cited >= 1.0:
                issues.append(
                    f"Cited price ₹{cited:g} does not match MCP reference prices "
                    f"(current_price=₹{market.current_price:g})."
                )

    return len(issues) == 0, issues


def compute_citation_score(
    fundamentals: Optional[FundamentalsAssessment],
    bull_case: Optional[PerspectiveAssessment],
    bear_case: Optional[PerspectiveAssessment],
) -> float:
    """Return 0.0–1.0 fraction of specialist claims carrying non-empty evidence."""
    points = []
    if fundamentals:
        points.extend(fundamentals.key_observations)
    if bull_case:
        points.extend(bull_case.points)
    if bear_case:
        points.extend(bear_case.points)

    if not points:
        return 0.0

    scored = 0.0
    for p in points:
        if p.evidence and len(p.evidence.strip()) >= 4:
            scored += 1.0 if p.source_url else 0.85
    return round(min(scored / len(points), 1.0), 2)


def evaluate_governance(
    verdict: JudgeVerdict,
    market: MarketAndEventsOutput,
    portfolio: PortfolioExposureOutput,
    fundamentals: Optional[FundamentalsAssessment],
    bull_case: Optional[PerspectiveAssessment],
    bear_case: Optional[PerspectiveAssessment],
    retry_count: int,
) -> GovernanceReport:
    policy_ok, policy_violations = check_policy_compliance(verdict)
    numeric_ok, numeric_issues = check_numeric_grounding(verdict, market, portfolio)
    citation_score = compute_citation_score(fundamentals, bull_case, bear_case)

    notes_parts = []
    if policy_violations:
        notes_parts.append(f"Policy violations: {', '.join(policy_violations)}")
    if numeric_issues:
        notes_parts.append(f"Numeric checks: {'; '.join(numeric_issues)}")

    return GovernanceReport(
        numeric_check_passed=numeric_ok,
        policy_check_passed=policy_ok,
        citation_score=citation_score,
        retry_count=retry_count,
        notes=" | ".join(notes_parts) if notes_parts else None,
    )
