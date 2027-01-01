"""
router.py

FastAPI routes for NSE/BSE stock search autocomplete.
"""

from fastapi import APIRouter, Query

from app.stocks.schemas import StockSearchResponse
from app.stocks.service import StockSearchService

router = APIRouter(
    prefix="/stocks",
    tags=["Stocks"],
)


@router.get("/search", response_model=StockSearchResponse)
def search_stocks(
    q: str = Query(..., min_length=1, max_length=64, description="Symbol or company name"),
    limit: int = Query(8, ge=1, le=25),
):
    results = StockSearchService.search(query=q, limit=limit)
    return StockSearchResponse(
        query=q,
        results=results,
        total=len(results),
    )
