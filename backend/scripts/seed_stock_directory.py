"""
One-time idempotent seeder for `stock_directory` using NSE's official EQUITY_L.csv.

Usage (from stock_manager/backend/):
    uv run python -m scripts.seed_stock_directory
"""

import csv
import io
import requests
from sqlmodel import Session, select

from app.db import engine, init_db
from app.models import StockDirectory

NSE_EQUITY_CSV_URL = "https://archives.nseindia.com/content/equities/EQUITY_L.csv"

# Extra non-NSE entries we always want searchable (e.g., user's BSE holdings).
EXTRA_ENTRIES = [
    {
        "symbol": "NSE.BO",
        "base_symbol": "NSE",
        "company_name": "National Stock Exchange of India",
        "exchange": "BSE",
        "isin": None,
    }
]


def fetch_nse_rows() -> list[dict]:
    resp = requests.get(
        NSE_EQUITY_CSV_URL,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
        },
        timeout=20,
    )
    resp.raise_for_status()

    reader = csv.DictReader(io.StringIO(resp.text))
    rows: list[dict] = []
    for raw in reader:
        # NSE CSV headers sometimes have leading spaces.
        clean = {k.strip(): (v or "").strip() for k, v in raw.items() if k}
        base = clean.get("SYMBOL")
        name = clean.get("NAME OF COMPANY")
        if not base or not name:
            continue
        rows.append(
            {
                "symbol": f"{base}.NS",
                "base_symbol": base,
                "company_name": name,
                "exchange": "NSE",
                "isin": clean.get("ISIN NUMBER") or None,
            }
        )
    return rows


def seed_stock_directory() -> None:
    init_db()
    rows = fetch_nse_rows() + EXTRA_ENTRIES

    with Session(engine) as session:
        existing_symbols = set(session.exec(select(StockDirectory.symbol)).all())

        to_insert = [
            StockDirectory(**item)
            for item in rows
            if item["symbol"] not in existing_symbols
        ]

        if to_insert:
            session.add_all(to_insert)
            session.commit()

    print(
        f"[SEED] stock_directory done. Inserted={len(to_insert)}, "
        f"Skipped={len(rows) - len(to_insert)}."
    )


if __name__ == "__main__":
    seed_stock_directory()
