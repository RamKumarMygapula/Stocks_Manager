import { useState } from "react";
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
    Typography,
} from "@mui/material";
import RefreshIcon from "@mui/icons-material/Refresh";
import OpenInNewIcon from "@mui/icons-material/OpenInNew";
import VerifiedUserIcon from "@mui/icons-material/VerifiedUser";
import WarningAmberIcon from "@mui/icons-material/WarningAmber";

import StockAutocomplete from "../../../components/StockAutocomplete";
import { useDashboard } from "../../dashboard/hooks/useDashboard";
import { useStockAnalysis } from "../hooks/useStockAnalysis";
import type { CitedPoint } from "../types/analysis";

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
                    <Typography variant="body2" fontWeight={600}>
                        {p.claim}
                    </Typography>
                    <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                        {p.evidence}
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

export default function AnalysisPage() {
    const [searchText, setSearchText] = useState("");
    const [activeSymbol, setActiveSymbol] = useState<string | null>(null);
    const [refreshKey, setRefreshKey] = useState(0);

    const { data: dashboard } = useDashboard();
    const holdings = dashboard?.portfolio ?? [];

    const { data, isFetching, isError, error } = useStockAnalysis(
        activeSymbol,
        refreshKey
    );

    const handleAnalyze = (symbol: string) => {
        const cleaned = symbol.trim().toUpperCase();
        if (!cleaned) return;
        setSearchText(cleaned);
        setRefreshKey(0);
        setActiveSymbol(cleaned);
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

                {activeSymbol && (
                    <Button
                        variant="outlined"
                        startIcon={<RefreshIcon />}
                        disabled={isFetching}
                        onClick={() => setRefreshKey((k) => k + 1)}
                    >
                        Refresh Analysis
                    </Button>
                )}
            </Box>

            {/* Search Bar */}
            <Paper sx={{ p: 2.5, borderRadius: 3, mb: 3 }}>
                <Stack direction={{ xs: "column", sm: "row" }} spacing={2} alignItems="center">
                    <StockAutocomplete
                        label="Search NSE / BSE Stock"
                        placeholder="e.g. TCS, Tata Steel, BHEL, IRFC..."
                        value={searchText}
                        onChange={(val) => setSearchText(val)}
                        onSelectOption={(opt) => {
                            if (opt) handleAnalyze(opt.symbol);
                        }}
                    />
                    <Button
                        variant="contained"
                        size="large"
                        disabled={!searchText.trim() || isFetching}
                        onClick={() => handleAnalyze(searchText)}
                        sx={{ minWidth: 140, height: 56 }}
                    >
                        Analyze
                    </Button>
                </Stack>

                {/* Portfolio Quick-Chips */}
                {holdings.length > 0 && (
                    <Box sx={{ mt: 2 }}>
                        <Typography variant="caption" color="text.secondary" mr={1}>
                            Your holdings:
                        </Typography>
                        <Stack direction="row" spacing={1} flexWrap="wrap" useFlexGap mt={0.5}>
                            {holdings.map((h) => (
                                <Chip
                                    key={h.id}
                                    label={h.symbol.replace(".NS", "").replace(".BO", "")}
                                    size="small"
                                    color={activeSymbol === h.symbol ? "primary" : "default"}
                                    variant={activeSymbol === h.symbol ? "filled" : "outlined"}
                                    onClick={() => handleAnalyze(h.symbol)}
                                    clickable
                                />
                            ))}
                        </Stack>
                    </Box>
                )}
            </Paper>

            {/* Empty State */}
            {!activeSymbol && (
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

            {/* Loading State */}
            {isFetching && (
                <Paper sx={{ p: 5, textAlign: "center", borderRadius: 3 }}>
                    <CircularProgress />
                    <Typography variant="body1" fontWeight={600} mt={2}>
                        Analyzing {activeSymbol}...
                    </Typography>
                    <Typography variant="caption" color="text.secondary" display="block" mt={0.5}>
                        Running Fundamentals, Bull Catalyst, and Bear Risk specialists in parallel
                    </Typography>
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
                                    <Chip
                                        label={data.verdict.conviction_label}
                                        color={convictionColor}
                                        size="small"
                                    />
                                    <Chip
                                        label={data.cached ? "Cached (<6h)" : "Fresh Run"}
                                        size="small"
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

                        <Typography variant="body1" mt={2.5}>
                            {data.verdict.executive_summary}
                        </Typography>

                        <Divider sx={{ my: 2 }} />

                        <Typography variant="body2" color="text.secondary">
                            <strong>Portfolio Fit:</strong> {data.verdict.portfolio_fit_takeaway}
                        </Typography>

                        <Stack direction="row" spacing={1} mt={1.5} flexWrap="wrap" useFlexGap>
                            {data.verdict.key_watch_triggers.map((t, i) => (
                                <Chip key={i} label={`Watch: ${t}`} size="small" />
                            ))}
                        </Stack>
                    </Paper>

                    {/* Market & Portfolio Fit Snapshot */}
                    <Grid container spacing={3}>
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
                                    <Chip
                                        label={data.portfolio_fit.concentration_label}
                                        color={concentrationColor}
                                        size="small"
                                    />
                                </Box>
                                <Grid container spacing={2}>
                                    <Grid size={{ xs: 6 }}>
                                        <Typography variant="caption" color="text.secondary">Held Qty</Typography>
                                        <Typography fontWeight={700}>
                                            {data.portfolio_fit.held_quantity}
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
                                        <Typography variant="caption" color="text.secondary">Held Value</Typography>
                                        <Typography fontWeight={700}>
                                            {formatNumber(data.portfolio_fit.held_value, "₹")}
                                        </Typography>
                                    </Grid>
                                </Grid>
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
                                    <Chip
                                        label={data.fundamentals.valuation_stance}
                                        size="small"
                                        color="info"
                                    />
                                </Box>
                                <Typography variant="body2" color="text.secondary" mb={2}>
                                    {data.fundamentals.financial_health_summary}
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
                                    {data.bull_case.headline_thesis}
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
                                    {data.bear_case.headline_thesis}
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
