export interface CitedPoint {
    claim: string;
    evidence: string;
    source_url?: string | null;
}

export interface FundamentalsAssessment {
    valuation_stance: "Undervalued" | "Fairly Valued" | "Richly Valued" | "Insufficient Data";
    financial_health_summary: string;
    key_observations: CitedPoint[];
}

export interface PerspectiveAssessment {
    headline_thesis: string;
    points: CitedPoint[];
}

export interface JudgeVerdict {
    executive_summary: string;
    alignment_score: number;
    conviction_label: "High Alignment" | "Moderate Alignment" | "Conflicting Signals";
    portfolio_fit_takeaway: string;
    key_watch_triggers: string[];
}

export interface GovernanceReport {
    numeric_check_passed: boolean;
    policy_check_passed: boolean;
    citation_score: number;
    retry_count: number;
    notes?: string | null;
}

export interface CorporateEvents {
    earnings_date?: string | null;
    ex_dividend_date?: string | null;
    dividend_date?: string | null;
}

export interface MarketSnapshot {
    symbol: string;
    company_name: string;
    sector: string;
    current_price?: number | null;
    previous_close?: number | null;
    today_change_percent?: number | null;
    week_52_high?: number | null;
    week_52_low?: number | null;
    volume?: number | null;
    market_cap?: number | null;
    revenue?: number | null;
    profit?: number | null;
    eps?: number | null;
    pe_ratio?: number | null;
    pb_ratio?: number | null;
    book_value?: number | null;
    debt?: number | null;
    debt_equity?: number | null;
    roe?: number | null;
    roce?: number | null;
    dividend_yield?: number | null;
    events: CorporateEvents;
}

export interface PortfolioFit {
    symbol: string;
    sector: string;
    is_held: boolean;
    held_quantity: number;
    held_value: number;
    position_weight_percent: number;
    sector_weight_percent: number;
    total_portfolio_value: number;
    concentration_label: "DIVERSIFYING" | "MODERATE" | "HIGH_CONCENTRATION";
}

export interface AnalysisResponse {
    symbol: string;
    company_name: string;
    sector: string;
    cached: boolean;
    analyzed_at: string;
    market_snapshot: MarketSnapshot;
    portfolio_fit: PortfolioFit;
    fundamentals: FundamentalsAssessment;
    bull_case: PerspectiveAssessment;
    bear_case: PerspectiveAssessment;
    verdict: JudgeVerdict;
    governance: GovernanceReport;
}
