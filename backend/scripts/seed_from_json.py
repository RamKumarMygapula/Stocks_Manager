"""
One-time idempotent migration script: portfolio.json -> Neon PostgreSQL.

Usage (from stock_manager/backend/):
    python -m scripts.seed_from_json
"""

import json
from datetime import date

from sqlalchemy import text
from sqlmodel import Session, select

from app.config import PORTFOLIO_FILE
from app.db import engine, init_db
from app.models import PortfolioHolding


def seed_portfolio() -> None:
    init_db()

    if not PORTFOLIO_FILE.exists():
        print(f"[SEED] {PORTFOLIO_FILE} not found. Nothing to seed.")
        return

    with open(PORTFOLIO_FILE, "r", encoding="utf-8") as file:
        payload = json.load(file)

    items = payload.get("portfolio", [])
    if not items:
        print("[SEED] portfolio.json is empty.")
        return

    inserted = 0
    skipped = 0

    with Session(engine) as session:
        existing_rows = session.exec(select(PortfolioHolding)).all()
        existing_keys = {
            (r.symbol, r.buy_date, r.buy_price, r.quantity)
            for r in existing_rows
        }
        existing_ids = {r.id for r in existing_rows if r.id is not None}

        for item in items:
            buy_date = date.fromisoformat(item["buy_date"])
            key = (
                item["symbol"],
                buy_date,
                float(item["buy_price"]),
                int(item["quantity"]),
            )
            if key in existing_keys:
                skipped += 1
                continue

            row_id = item.get("id")
            if row_id in existing_ids:
                row_id = None

            row = PortfolioHolding(
                id=row_id,
                symbol=item["symbol"],
                buy_date=buy_date,
                buy_price=float(item["buy_price"]),
                quantity=int(item["quantity"]),
                notes=item.get("notes") or "",
            )
            session.add(row)
            existing_keys.add(key)
            if row_id is not None:
                existing_ids.add(row_id)
            inserted += 1

        session.commit()

        # Keep PostgreSQL SERIAL sequence in sync with preserved IDs
        if engine.dialect.name == "postgresql":
            session.exec(
                text(
                    "SELECT setval("
                    "pg_get_serial_sequence('portfolio_holdings', 'id'), "
                    "COALESCE((SELECT MAX(id) FROM portfolio_holdings), 1), "
                    "true"
                    ")"
                )
            )
            session.commit()

    print(f"[SEED] Done. Inserted={inserted}, Skipped={skipped}.")


if __name__ == "__main__":
    seed_portfolio()
