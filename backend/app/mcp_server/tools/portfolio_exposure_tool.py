"""
portfolio_exposure_tool.py

MCP tool that computes the user's current position weight and sector concentration
for a target stock using Neon `portfolio_holdings` + cached quotes/fundamentals.
"""

from app.dashboard.market_service import MarketService
from app.dashboard.repository import PortfolioRepository
from app.mcp_server.schemas import PortfolioExposureOutput


def _classify_concentration(sector_weight_percent: float) -> str:
    if sector_weight_percent < 10.0:
        return "DIVERSIFYING"
    if sector_weight_percent <= 30.0:
        return "MODERATE"
    return "HIGH_CONCENTRATION"


def get_portfolio_exposure(symbol: str, sector: str = "Unknown") -> PortfolioExposureOutput:
    """Compute held quantity, position weight %, sector weight %, and concentration risk label."""
    canonical = symbol.strip().upper()
    target_sector = (sector or "Unknown").strip()

    holdings = PortfolioRepository.get_all()
    if not holdings:
        return PortfolioExposureOutput(
            symbol=canonical,
            sector=target_sector,
            is_held=False,
            held_quantity=0,
            held_value=0.0,
            position_weight_percent=0.0,
            sector_weight_percent=0.0,
            total_portfolio_value=0.0,
            concentration_label="DIVERSIFYING",
        )

    symbols = list(dict.fromkeys([h.symbol for h in holdings] + [canonical]))
    market_map = MarketService.get_multiple_stock_data(symbols)

    if target_sector == "Unknown" and canonical in market_map:
        target_sector = market_map[canonical].sector or "Unknown"

    total_value = 0.0
    held_quantity = 0
    held_value = 0.0
    sector_value = 0.0

    for h in holdings:
        m = market_map.get(h.symbol)
        price = m.current_price if (m and m.current_price) else h.buy_price
        row_value = price * h.quantity
        row_sector = (m.sector if m and m.sector else "Unknown").strip()

        total_value += row_value
        if h.symbol.upper() == canonical:
            held_quantity += h.quantity
            held_value += row_value
        if target_sector != "Unknown" and row_sector.lower() == target_sector.lower():
            sector_value += row_value

    position_pct = (held_value / total_value * 100) if total_value > 0 else 0.0
    sector_pct = (sector_value / total_value * 100) if total_value > 0 else 0.0

    return PortfolioExposureOutput(
        symbol=canonical,
        sector=target_sector,
        is_held=held_quantity > 0,
        held_quantity=held_quantity,
        held_value=round(held_value, 2),
        position_weight_percent=round(position_pct, 2),
        sector_weight_percent=round(sector_pct, 2),
        total_portfolio_value=round(total_value, 2),
        concentration_label=_classify_concentration(sector_pct),
    )
