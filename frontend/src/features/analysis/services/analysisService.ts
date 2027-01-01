import axios from "axios";
import type { AnalysisResponse } from "../types/analysis";

const api = axios.create({
    baseURL: "http://127.0.0.1:8000",
});

export async function getStockAnalysis(
    symbol: string,
    refresh = false,
    signal?: AbortSignal
): Promise<AnalysisResponse> {
    const response = await api.get<AnalysisResponse>(
        `/analysis/${encodeURIComponent(symbol)}`,
        {
            params: { refresh },
            signal,
        }
    );
    return response.data;
}
