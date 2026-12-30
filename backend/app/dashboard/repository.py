"""
repository.py

Repository layer for Portfolio backed by Neon PostgreSQL (SQLModel).

Responsibilities:
1. Read holdings from portfolio_holdings
2. CRUD Operations

NOTE:
No business logic should be added here.
"""

import logging
from typing import List, Optional

from sqlmodel import Session, select

from app.db import engine
from app.models import PortfolioHolding
from app.dashboard.schemas import (
    Portfolio,
    CreatePortfolio,
    UpdatePortfolio,
)

logger = logging.getLogger(__name__)


def _to_schema(row: PortfolioHolding) -> Portfolio:
    return Portfolio(
        id=row.id,
        symbol=row.symbol,
        buy_date=row.buy_date,
        buy_price=row.buy_price,
        quantity=row.quantity,
        notes=row.notes or "",
    )


class PortfolioRepository:
    @classmethod
    def get_all(cls, session: Optional[Session] = None) -> List[Portfolio]:
        """Return all holdings ordered by ID."""
        stmt = select(PortfolioHolding).order_by(PortfolioHolding.id)
        if session is not None:
            rows = session.exec(stmt).all()
            return [_to_schema(row) for row in rows]
        with Session(engine) as s:
            rows = s.exec(stmt).all()
            return [_to_schema(row) for row in rows]

    @classmethod
    def get_by_id(
        cls,
        portfolio_id: int,
        session: Optional[Session] = None,
    ) -> Optional[Portfolio]:
        """Get one holding using ID."""
        if session is not None:
            row = session.get(PortfolioHolding, portfolio_id)
            return _to_schema(row) if row else None
        with Session(engine) as s:
            row = s.get(PortfolioHolding, portfolio_id)
            return _to_schema(row) if row else None

    @classmethod
    def add(
        cls,
        stock: CreatePortfolio,
        session: Optional[Session] = None,
    ) -> Portfolio:
        """Add a new stock holding."""
        row = PortfolioHolding(**stock.model_dump())
        if session is not None:
            session.add(row)
            session.commit()
            session.refresh(row)
            logger.info("Added stock %s (id=%s)", row.symbol, row.id)
            return _to_schema(row)
        with Session(engine) as s:
            s.add(row)
            s.commit()
            s.refresh(row)
            logger.info("Added stock %s (id=%s)", row.symbol, row.id)
            return _to_schema(row)

    @classmethod
    def update(
        cls,
        portfolio_id: int,
        stock: UpdatePortfolio,
        session: Optional[Session] = None,
    ) -> Portfolio:
        """Update an existing holding."""
        update_values = stock.model_dump(exclude_unset=True, exclude_none=True)

        def _do_update(s: Session) -> Portfolio:
            row = s.get(PortfolioHolding, portfolio_id)
            if row is None:
                raise ValueError(f"Portfolio ID {portfolio_id} not found.")
            for field, value in update_values.items():
                setattr(row, field, value)
            s.add(row)
            s.commit()
            s.refresh(row)
            logger.info("Updated Portfolio ID %d", portfolio_id)
            return _to_schema(row)

        if session is not None:
            return _do_update(session)
        with Session(engine) as s:
            return _do_update(s)

    @classmethod
    def delete(
        cls,
        portfolio_id: int,
        session: Optional[Session] = None,
    ) -> bool:
        """Delete a stock holding by ID."""

        def _do_delete(s: Session) -> bool:
            row = s.get(PortfolioHolding, portfolio_id)
            if row is None:
                return False
            s.delete(row)
            s.commit()
            logger.info("Deleted Portfolio ID %d", portfolio_id)
            return True

        if session is not None:
            return _do_delete(session)
        with Session(engine) as s:
            return _do_delete(s)
