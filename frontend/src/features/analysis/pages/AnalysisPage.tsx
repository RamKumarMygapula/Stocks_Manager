import React, { useState } from "react";
import {
    Alert,
    Box,
    Button,
    Chip,
    CircularProgress,
    Divider,
    Grid,
    LinearProgress,
    Paper,
    Stack,
    Tooltip,
    Typography,
} from "@mui/material";
import RefreshIcon from "@mui/icons-material/Refresh";
import StopCircleIcon from "@mui/icons-material/StopCircle";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import VerifiedUserIcon from "@mui/icons-material/VerifiedUser";
import WarningAmberIcon from "@mui/icons-material/WarningAmber";
import InfoOutlinedIcon from "@mui/icons-material/InfoOutlined";
import { useQueryClient } from "@tanstack/react-query";

import StockAutocomplete from "../../../components/StockAutocomplete";
import { useDashboard } from "../../dashboard/hooks/useDashboard";
import { useStockAnalysis } from "../hooks/useStockAnalysis";
import type { CitedPoint } from "../types/analysis";

// ============================================================================
// Formatting & Highlighting Helpers (0 LLM Cost)
// ============================================================================

function formatNumber(val?: number | null, prefix = "", suffix = ""): string {
    if (val === null || val === undefined || Number.isNaN(val)) return "—";
    return `${prefix}${val.toLocaleString("en-IN", { maximumFractionDigits: 2 })}${suffix}`;
}

function formatMarketCap(val?: number | null): string {
    if (!val) return "—";
    const crores = val / 1e7;
    if (crores >= 1000) return `₹${(crores / 1000).toFixed(2)}K Cr`;
    return `₹${crores.toFixed(0)} Cr`;
}

/**
 * Highlights key terms (currency, percentages, financial ratios, valuation stances)
 * without altering backend responses or costing extra tokens.
 */
function renderHighlightedText(text: string): React.ReactNode {
    if (!text) return text;

    // Pattern matches:
    // 1. Currency figures: ₹123, ₹ 123.45, Rs. 120
    // 2. Percentages: 15.5%, -3.2%
    // 3. Multipliers & Ranges: 15x, 52W High, 52-week low
    // 4. Core metrics & valuation terms: P/E, P/B, ROE, ROCE, EPS, EBITDA, Debt/Equity
    // 5. Stances: Undervalued, Overvalued, Fairly Valued, Richly Valued, High Alignment, Conflicting Signals
    const pattern =
        /(?:(?:₹|rs\.?)\s*\d+(?:,\d+)*(?:\.\d+)?(?:\s*(?:cr|crore|lakh|bn|billion))?|\b-?\d+(?:\.\d+)?%|\b\d+(?:\.\d+)?x\b|\b52(?:W|-week)\s+(?:high|low)\b|\b(?:P\/E|P\/B|ROE|ROCE|EPS|EBITDA|Debt\/Equity)\b|\b(?:Undervalued|Fairly Valued|Richly Valued|Overvalued|High Alignment|Moderate Alignment|Conflicting Signals|DIVERSIFYING|MODERATE|HIGH_CONCENTRATION)\b)/gi;

    const parts: React.ReactNode[] = [];
    let lastIndex = 0;
    let match: RegExpExecArray | null;

    while ((match = pattern.exec(text)) !== null) {
        if (match.index > lastIndex) {
            parts.push(text.substring(lastIndex, match.index));
        }
        parts.push(
            <Box
                component="strong"
                key={match.index}
                sx={{
                    fontWeight: 700,
                    color: "text.primary",
                }}
            >
                {match[0]}
            </Box>
        );
        lastIndex = pattern.lastIndex;
    }

    if (lastIndex < text.length) {
        parts.push(text.substring(lastIndex));
    }

    return parts;
}

// Tooltip dictionary for colored chips
const CHIP_TOOLTIPS: Record<string, string> = {
    // Valuation stances
    "Undervalued": "Valuation Stance: Trading at favorable P/E or P/B relative to growth, margins, and historical averages.",
    "Fairly Valued": "Valuation Stance: Current price aligns with historical multiples and sector median valuation.",
    "Richly Valued": "Valuation Stance: Trading at elevated multiples with high growth expectations already priced in.",
    "Insufficient Data": "Valuation Stance: Incomplete or unavailable metrics from market feeds to establish valuation.",

    // Conviction / Alignment labels
    "High Alignment": "Signal Agreement (70–100): Fundamentals, catalysts, and risk critic reach consistent directional consensus.",
    "Moderate Alignment": "Signal Agreement (40–69): General directional tilt with notable countervailing concerns or risks.",
    "Conflicting Signals": "Signal Agreement (0–39): Strong divergent signals between valuation, catalysts, and risk factors.",

    // Portfolio Concentration labels
    "DIVERSIFYING": "Portfolio Exposure (<10%): Low sector concentration, offering positive portfolio diversification benefit.",
    "MODERATE": "Portfolio Exposure (10%–30%): Balanced allocation within this sector across your overall portfolio.",
    "HIGH_CONCENTRATION": "Portfolio Exposure (>30%): Significant portfolio capital concentrated in this single sector.",

    // Cache badges
    "Cached (<6h)": "Retrieved from Neon 6-hour cache (<50ms, 0 LLM tokens). Click 'Refresh Analysis' to rerun specialists.",
    "Fresh Run": "Freshly synthesized by parallel LangGraph specialists and verified by the Governance Gate.",
};

function InfoChip({
    label,
    tooltip,
    color,
    variant = "filled",
    size = "small",
}: {
    label: string;
    tooltip?: string;
    color?: "default" | "primary" | "secondary" | "error" | "info" | "success" | "warning";
    variant?: "filled" | "outlined";
    size?: "small" | "medium";
}) {
    const title = tooltip || CHIP_TOOLTIPS[label] || label;
    return (
        <Tooltip title={title} arrow placement="top">
            <Chip
                label={label}
                color={color}
                variant={variant}
                size={size}
                icon={<InfoOutlinedIcon sx={{ fontSize: "14px !important" }} />}
                sx={{ cursor: "help" }}
            />
        </Tooltip>
    );
}

function PointList({ points }: { points: CitedPoint[] }) {
    return (
        <Stack spacing={1.5}>
            {points.map((p, idx) => (
                <Box
                    key={idx}
                    sx={{
                        p: 1.5,
                        borderRadius: 2,
                        bgcolor: "action.hover",
                    }}
                >
                    <Typography variant="body2">
                        {renderHighlightedText(p.claim)}
                    </Typography>
                    <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                        {renderHighlightedText(p.evidence)}
                    </Typography>
                    {p.source_url && (
                        <Chip
                            component="a"
                            href={p.source_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            clickable
                            icon={<OpenInNewIcon fontSize="small" />}
                            label="Source"
                            size="small"
                            variant="outlined"
                            sx={{ mt: 0.75 }}
                        />
                    )}
                </Box>
            ))}
        </Stack>
    );
}

// ============================================================================
// Main Page Component
// ============================================================================

export default function AnalysisPage() {
    const [searchText, setSearchText] = useState("");
    const [activeSymbol, setActiveSymbol] = useState<string | null>(null);
    const [refreshKey, setRefreshKey] = useState(0);

    const queryClient = useQueryClient();
    const { data: dashboard } = useDashboard();
    const holdings = dashboard?.portfolio ?? [];

    const { data, isFetching, isError, error } = useStockAnalysis(
        activeSymbol,
        refreshKey
    );

    // Only triggers analysis when explicitly requested (Analyze click or Enter press)
    const handleAnalyze = () => {
        const cleaned = searchText.trim().toUpperCase();
        if (!cleaned) return;
        setRefreshKey(0);
        setActiveSymbol(cleaned);
    };

    // Refinement 1: Quick-chip clicks only populate searchText, never auto-start
    const handleChipClick = (symbol: string) => {
        setSearchText(symbol);
    };

    // User can cancel/stop in-flight analysis immediately
    const handleCancel = () => {
        if (activeSymbol) {
            queryClient.cancelQueries({ queryKey: ["stock-analysis", activeSymbol] });
        }
        setActiveSymbol(null);
    };

    const handleKeyDown = (e: React.KeyboardEvent) => {
        if (e.key === "Enter" && searchText.trim() && !isFetching) {
            handleAnalyze();
        }
    };

    const convictionColor =
        data?.verdict.conviction_label === "High Alignment"
            ? "success"
            : data?.verdict.conviction_label === "Moderate Alignment"
              ? "warning"
              : "error";

    const concentrationColor =
        data?.portfolio_fit.concentration_label === "DIVERSIFYING"
            ? "success"
            : data?.portfolio_fit.concentration_label === "MODERATE"
              ? "warning"
              : "error";

    return (
        <Box sx={{ p: 3 }}>
            {/* Header */}
            <Box
                sx={{
                    display: "flex",
                    justifyContent: "space-between",
                    alignItems: "center",
                    flexWrap: "wrap",
                    gap: 2,
                    mb: 3,
                }}
            >
                <Box>
                    <Typography variant="h4" fontWeight={700}>
                        AI Stock Analysis
                    </Typography>
                    <Typography variant="body2" color="text.secondary">
                        Multi-agent research powered by FastMCP, LangGraph &amp; LangSmith
                    </Typography>
                </Box>

                {activeSymbol && !isFetching && (
                    <Button
                        variant="outlined"
                        startIcon={<RefreshIcon />}
                        onClick={() => setRefreshKey((k) => k + 1)}
                    >
                        Refresh Analysis
                    </Button>
                )}
            </Box>

            {/* Search Bar & Actions */}
            <Paper sx={{ p: 2.5, borderRadius: 3, mb: 3 }}>
                <Stack
                    direction={{ xs: "column", sm: "row" }}
                    spacing={2}
                    alignItems="center"
                    onKeyDown={handleKeyDown}
                >
                    <StockAutocomplete
                        label="Search NSE / BSE Stock"
                        placeholder="e.g. TCS, Tata Steel, BHEL, IRFC... (Press Enter or click Analyze)"
                        value={searchText}
                        onChange={(val) => setSearchText(val)}
                        // Refinement 1: Autocomplete selection populates search box only, does not auto-fire
                        onSelectOption={(opt) => {
                            if (opt) setSearchText(opt.symbol);
                        }}
                    />
                    <Stack direction="row" spacing={1.5} sx={{ minWidth: { sm: "auto" } }}>
                        <Button
                            variant="contained"
                            size="large"
                            disabled={!searchText.trim() || isFetching}
                            onClick={handleAnalyze}
                            sx={{ minWidth: 130, height: 56 }}
                        >
                            Analyze
                        </Button>

                        {/* Enhancement #2: Stop / Cancel Button */}
                        {isFetching && (
                            <Button
                                variant="outlined"
                                color="error"
                                size="large"
                                startIcon={<StopCircleIcon />}
                                onClick={handleCancel}
                                sx={{ minWidth: 120, height: 56 }}
                            >
                                Stop
                            </Button>
                        )}
                    </Stack>
                </Stack>

                {/* Enhancement #1: Portfolio Quick-Chips (click populates search box only) */}
                {holdings.length > 0 && (
                    <Box sx={{ mt: 2 }}>
                        <Typography variant="caption" color="text.secondary" mr={1}>
                            Your holdings (click to populate):
                        </Typography>
                        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap mt={0.5}>
                            {holdings.map((h) => {
                                const isSelected =
                                    searchText.toUpperCase() === h.symbol.toUpperCase() ||
                                    searchText.toUpperCase() ===
                                        h.symbol.replace(".NS", "").replace(".BO", "").toUpperCase();
                                return (
                                    <Tooltip
                                        key={h.id}
                                        title={`Populate search with ${h.symbol} (${h.quantity} shares)`}
                                        arrow
                                    >
                                        <Chip
                                            label={`${h.symbol.replace(".NS", "").replace(".BO", "")} (${h.quantity})`}
                                            size="small"
                                            color={isSelected ? "primary" : "default"}
                                            variant={isSelected ? "filled" : "outlined"}
                                            onClick={() => handleChipClick(h.symbol)}
                                            clickable
                                        />
                                    </Tooltip>
                                );
                            })}
                        </Stack>
                    </Box>
                )}
            </Paper>

            {/* Empty State */}
            {!activeSymbol && !isFetching && (
                <Paper sx={{ p: 5, textAlign: "center", borderRadius: 3 }}>
                    <Typography variant="h6" fontWeight={600}>
                        Select a holding above or search any NSE/BSE stock
                    </Typography>
                    <Typography variant="body2" color="text.secondary" mt={1}>
                        Three parallel specialists (Fundamentals, Bull Catalysts, Bear Risks) gather
                        cached market data, news, and portfolio exposure via FastMCP, synthesized by
                        a Judge with a deterministic Governance Gate.
                    </Typography>
                </Paper>
            )}

            {/* Loading State with Stop capability */}
            {isFetching && (
                <Paper sx={{ p: 5, textAlign: "center", borderRadius: 3 }}>
                    <CircularProgress />
                    <Typography variant="body1" fontWeight={600} mt={2}>
                        Analyzing {activeSymbol}...
                    </Typography>
                    <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                        Running Fundamentals, Bull Catalyst, and Bear Risk specialists in parallel
                    </Typography>
                    <Button
                        variant="outlined"
                        color="error"
                        size="small"
                        startIcon={<StopCircleIcon />}
                        onClick={handleCancel}
                        sx={{ mt: 3 }}
                    >
                        Cancel Analysis
                    </Button>
                </Paper>
            )}

            {/* Error State */}
            {isError && !isFetching && (
                <Alert severity="error" sx={{ borderRadius: 2 }}>
                    {(error as Error)?.message || "Failed to analyze stock."}
                </Alert>
            )}

            {/* Analysis Results */}
            {data && !isFetching && (
                <Stack spacing={3}>
                    {/* Verdict Banner */}
                    <Paper sx={{ p: 3, borderRadius: 3 }}>
                        <Box
                            sx={{
                                display: "flex",
                                justifyContent: "space-between",
                                alignItems: "flex-start",
                                flexWrap: "wrap",
                                gap: 2,
                            }}
                        >
                            <Box>
                                <Typography variant="h5" fontWeight={700}>
                                    {data.company_name} ({data.symbol})
                                </Typography>
                                <Stack direction="row" spacing={1} mt={1} flexWrap="wrap" useFlexGap>
                                    <Chip label={data.sector} size="small" variant="outlined" />
                                    {/* Enhancement #4: Hover tooltips on colored chips */}
                                    <InfoChip
                                        label={data.verdict.conviction_label}
                                        color={convictionColor}
                                    />
                                    <InfoChip
                                        label={data.cached ? "Cached (<6h)" : "Fresh Run"}
                                        variant="outlined"
                                    />
                                </Stack>
                            </Box>

                            <Box sx={{ minWidth: 200 }}>
                                <Typography variant="caption" color="text.secondary">
                                    Signal Alignment Score
                                </Typography>
                                <Typography variant="h4" fontWeight={700}>
                                    {data.verdict.alignment_score} / 100
                                </Typography>
                                <LinearProgress
                                    variant="determinate"
                                    value={data.verdict.alignment_score}
                                    color={convictionColor}
                                    sx={{ height: 8, borderRadius: 4, mt: 0.5 }}
                                />
                            </Box>
                        </Box>

                        {/* Enhancement #5: Bolding key terms */}
                        <Typography variant="body1" mt={2.5}>
                            {renderHighlightedText(data.verdict.executive_summary)}
                        </Typography>

                        <Divider sx={{ my: 2 }} />

                        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap alignItems="center">
                            <Typography variant="caption" fontWeight={700} color="text.secondary">
                                KEY TRIGGERS TO WATCH:
                            </Typography>
                            {data.verdict.key_watch_triggers.map((t, i) => (
                                <Chip
                                    key={i}
                                    label={t}
                                    size="small"
                                    variant="outlined"
                                />
                            ))}
                        </Stack>
                    </Paper>

                    {/* Market & Portfolio Exposure Grid */}
                    <Grid container spacing={3}>
                        {/* Market Snapshot */}
                        <Grid size={{ xs: 12, md: 7 }}>
                            <Paper sx={{ p: 2.5, borderRadius: 3, height: "100%" }}>
                                <Typography variant="subtitle1" fontWeight={700} mb={1.5}>
                                    Market Snapshot
                                </Typography>
                                <Grid container spacing={2}>
                                    <Grid size={{ xs: 6, sm: 4 }}>
                                        <Typography variant="caption" color="text.secondary">Price</Typography>
                                        <Typography fontWeight={700}>
                                            {formatNumber(data.market_snapshot.current_price, "₹")}
                                        </Typography>
                                    </Grid>
                                    <Grid size={{ xs: 6, sm: 4 }}>
                                        <Typography variant="caption" color="text.secondary">Market Cap</Typography>
                                        <Typography fontWeight={700}>
                                            {formatMarketCap(data.market_snapshot.market_cap)}
                                        </Typography>
                                    </Grid>
                                    <Grid size={{ xs: 6, sm: 4 }}>
                                        <Typography variant="caption" color="text.secondary">P/E Ratio</Typography>
                                        <Typography fontWeight={700}>
                                            {formatNumber(data.market_snapshot.pe_ratio)}
                                        </Typography>
                                    </Grid>
                                    <Grid size={{ xs: 6, sm: 4 }}>
                                        <Typography variant="caption" color="text.secondary">52W High / Low</Typography>
                                        <Typography fontWeight={700}>
                                            {formatNumber(data.market_snapshot.week_52_high, "₹")} /{" "}
                                            {formatNumber(data.market_snapshot.week_52_low, "₹")}
                                        </Typography>
                                    </Grid>
                                    <Grid size={{ xs: 6, sm: 4 }}>
                                        <Typography variant="caption" color="text.secondary">P/B Ratio</Typography>
                                        <Typography fontWeight={700}>
                                            {formatNumber(data.market_snapshot.pb_ratio)}
                                        </Typography>
                                    </Grid>
                                    <Grid size={{ xs: 6, sm: 4 }}>
                                        <Typography variant="caption" color="text.secondary">ROE</Typography>
                                        <Typography fontWeight={700}>
                                            {data.market_snapshot.roe != null
                                                ? formatNumber(data.market_snapshot.roe * 100, "", "%")
                                                : "—"}
                                        </Typography>
                                    </Grid>
                                </Grid>
                            </Paper>
                        </Grid>

                        {/* Enhancement #6: Portfolio Exposure (Cleanly unifies metrics + Judge's diversification takeaway) */}
                        <Grid size={{ xs: 12, md: 5 }}>
                            <Paper sx={{ p: 2.5, borderRadius: 3, height: "100%" }}>
                                <Box
                                    sx={{
                                        display: "flex",
                                        justifyContent: "space-between",
                                        alignItems: "center",
                                        mb: 1.5,
                                    }}
                                >
                                    <Typography variant="subtitle1" fontWeight={700}>
                                        Portfolio Exposure
                                    </Typography>
                                    {/* Enhancement #4: Tooltip on concentration chip */}
                                    <InfoChip
                                        label={data.portfolio_fit.concentration_label}
                                        color={concentrationColor}
                                    />
                                </Box>
                                <Grid container spacing={2}>
                                    <Grid size={{ xs: 6 }}>
                                        <Typography variant="caption" color="text.secondary">Held Quantity</Typography>
                                        <Typography fontWeight={700}>
                                            {data.portfolio_fit.held_quantity > 0
                                                ? `${data.portfolio_fit.held_quantity} shares`
                                                : "Not in portfolio"}
                                        </Typography>
                                    </Grid>
                                    <Grid size={{ xs: 6 }}>
                                        <Typography variant="caption" color="text.secondary">Position Weight</Typography>
                                        <Typography fontWeight={700}>
                                            {formatNumber(data.portfolio_fit.position_weight_percent, "", "%")}
                                        </Typography>
                                    </Grid>
                                    <Grid size={{ xs: 6 }}>
                                        <Typography variant="caption" color="text.secondary">Sector Weight</Typography>
                                        <Typography fontWeight={700}>
                                            {formatNumber(data.portfolio_fit.sector_weight_percent, "", "%")}
                                        </Typography>
                                    </Grid>
                                    <Grid size={{ xs: 6 }}>
                                        <Typography variant="caption" color="text.secondary">Current Position Value</Typography>
                                        <Typography fontWeight={700}>
                                            {formatNumber(data.portfolio_fit.held_value, "₹")}
                                        </Typography>
                                    </Grid>
                                </Grid>

                                {/* Enhancement #6: Diversification Takeaway integrated cleanly into exposure box */}
                                <Divider sx={{ my: 2 }} />
                                <Box sx={{ bgcolor: "action.hover", p: 1.5, borderRadius: 2 }}>
                                    <Typography variant="caption" fontWeight={700} color="primary.main" display="block">
                                        DIVERSIFICATION TAKEAWAY
                                    </Typography>
                                    <Typography variant="body2" mt={0.5}>
                                        {renderHighlightedText(data.verdict.portfolio_fit_takeaway)}
                                    </Typography>
                                </Box>
                            </Paper>
                        </Grid>
                    </Grid>

                    {/* 3 Specialist Cards */}
                    <Grid container spacing={3}>
                        <Grid size={{ xs: 12, lg: 4 }}>
                            <Paper sx={{ p: 2.5, borderRadius: 3, height: "100%" }}>
                                <Box
                                    sx={{
                                        display: "flex",
                                        justifyContent: "space-between",
                                        alignItems: "center",
                                        mb: 1,
                                    }}
                                >
                                    <Typography variant="h6" fontWeight={700}>
                                        Fundamentals
                                    </Typography>
                                    {/* Enhancement #4: Tooltip on Valuation Stance */}
                                    <InfoChip
                                        label={data.fundamentals.valuation_stance}
                                        color="info"
                                    />
                                </Box>
                                <Typography variant="body2" color="text.secondary" mb={2}>
                                    {renderHighlightedText(data.fundamentals.financial_health_summary)}
                                </Typography>
                                <PointList points={data.fundamentals.key_observations} />
                            </Paper>
                        </Grid>

                        <Grid size={{ xs: 12, lg: 4 }}>
                            <Paper
                                sx={{
                                    p: 2.5,
                                    borderRadius: 3,
                                    height: "100%",
                                    borderTop: 4,
                                    borderColor: "success.main",
                                }}
                            >
                                <Typography variant="h6" fontWeight={700} color="success.main" mb={1}>
                                    Bull Catalysts
                                </Typography>
                                <Typography variant="body2" color="text.secondary" mb={2}>
                                    {renderHighlightedText(data.bull_case.headline_thesis)}
                                </Typography>
                                <PointList points={data.bull_case.points} />
                            </Paper>
                        </Grid>

                        <Grid size={{ xs: 12, lg: 4 }}>
                            <Paper
                                sx={{
                                    p: 2.5,
                                    borderRadius: 3,
                                    height: "100%",
                                    borderTop: 4,
                                    borderColor: "error.main",
                                }}
                            >
                                <Typography variant="h6" fontWeight={700} color="error.main" mb={1}>
                                    Bear Risks
                                </Typography>
                                <Typography variant="body2" color="text.secondary" mb={2}>
                                    {renderHighlightedText(data.bear_case.headline_thesis)}
                                </Typography>
                                <PointList points={data.bear_case.points} />
                            </Paper>
                        </Grid>
                    </Grid>

                    {/* Governance Footer */}
                    <Paper sx={{ p: 2, borderRadius: 3 }}>
                        <Stack
                            direction="row"
                            spacing={1.5}
                            alignItems="center"
                            flexWrap="wrap"
                            useFlexGap
                        >
                            <Typography variant="caption" fontWeight={700} color="text.secondary">
                                GOVERNANCE GATE:
                            </Typography>
                            <Chip
                                size="small"
                                icon={
                                    data.governance.numeric_check_passed ? (
                                        <VerifiedUserIcon />
                                    ) : (
                                        <WarningAmberIcon />
                                    )
                                }
                                color={data.governance.numeric_check_passed ? "success" : "warning"}
                                label={`Numeric Check: ${data.governance.numeric_check_passed ? "Passed" : "Flagged"}`}
                            />
                            <Chip
                                size="small"
                                icon={
                                    data.governance.policy_check_passed ? (
                                        <VerifiedUserIcon />
                                    ) : (
                                        <WarningAmberIcon />
                                    )
                                }
                                color={data.governance.policy_check_passed ? "success" : "warning"}
                                label={`Non-Advisory Policy: ${data.governance.policy_check_passed ? "Passed" : "Flagged"}`}
                            />
                            <Chip
                                size="small"
                                variant="outlined"
                                label={`Citation Score: ${Math.round(data.governance.citation_score * 100)}%`}
                            />
                            <Chip
                                size="small"
                                variant="outlined"
                                label={`Retries: ${data.governance.retry_count}`}
                            />
                            {data.governance.notes && (
                                <Typography variant="caption" color="warning.main">
                                    {data.governance.notes}
                                </Typography>
                            )}
                        </Stack>
                    </Paper>
                </Stack>
            )}
        </Box>
    );
}
