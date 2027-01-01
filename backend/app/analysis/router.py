"""
router.py

FastAPI route exposing the multi-agent Stock Analysis endpoint.
"""

from fastapi import APIRouter, HTTPException, Query

from app.analysis.schemas import AnalysisResponse
from app.analysis.service import AnalysisService

router = APIRouter(
    prefix="/analysis",
    tags=["Analysis"],
)


@router.get("/{symbol}", response_model=AnalysisResponse)
def get_stock_analysis(
    symbol: str,
    refresh: bool = Query(False, description="Bypass 6h cache and re-run LangGraph agents"),
):
    try:
        return AnalysisService.analyze_stock(symbol=symbol, refresh=refresh)
    except Exception as ex:
        raise HTTPException(status_code=500, detail=str(ex))
