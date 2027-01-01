import { useQuery } from "@tanstack/react-query";
import { getStockAnalysis } from "../services/analysisService";

export function useStockAnalysis(symbol: string | null, refreshKey = 0) {
    return useQuery({
        queryKey: ["stock-analysis", symbol, refreshKey],
        queryFn: ({ signal }) => getStockAnalysis(symbol!, refreshKey > 0, signal),
        enabled: Boolean(symbol && symbol.trim().length > 0),
        staleTime: 5 * 60 * 1000,
        retry: 0,
    });
}
