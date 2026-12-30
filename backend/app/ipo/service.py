
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from app.config import DATA_DIR, IPO_FILE

XFlot_URL = "https://www.xflot.com/api/public/market/ipos"
GMP_TODAY_URL = "https://gmptoday.in/api/gmp.json"


def normalize_name(name: str) -> str:
    """Normalize names to improve matching between IPO data sources."""
    value = re.sub(r"[^a-z0-9 ]", " ", name.casefold())
    words = value.split()

    while words and words[-1] in {
        "limited", "ltd", "inc", "corporation", "corp"
    }:
        words.pop()

    return " ".join(words)


def as_number(value: Any) -> float | None:
    if value is None or value == "":
        return None

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def fetch_xflot_ipos() -> list[dict]:
    response = requests.get(XFlot_URL, timeout=25)
    response.raise_for_status()

    payload = response.json()
    ipos = payload.get("ipos", [])

    if not isinstance(ipos, list):
        raise ValueError("Xflot returned an invalid IPO list.")

    return ipos


def fetch_gmp_data() -> dict[str, dict]:
    """GMP is supplementary, so its failure must not block IPO loading."""
    try:
        response = requests.get(GMP_TODAY_URL, timeout=15)
        response.raise_for_status()

        payload = response.json()
        result = {}

        for ipo in payload.get("ipos", []):
            name = ipo.get("name", "")
            key = normalize_name(name)

            if key:
                result[key] = ipo

        return result

    except (requests.RequestException, ValueError, TypeError) as exc:
        print(f"GMP Today unavailable; continuing without it: {exc}")
        return {}


def normalize_ipo(
    raw: dict,
    gmp_records: dict[str, dict],
) -> dict | None:
    name = raw.get("name")
    if not name:
        return None

    status = str(raw.get("status", "")).casefold()
    if status != "upcoming":
        return None

    key = normalize_name(name)
    gmp_record = gmp_records.get(key, {})

    # Prefer GMP Today when a matching record exists.
    # Otherwise use Xflot's GMP fields when available.
    if gmp_record:
        gmp_value = as_number(gmp_record.get("gmp_median"))
        gmp_min = as_number(gmp_record.get("gmp_min"))
        gmp_max = as_number(gmp_record.get("gmp_max"))
        source = "GMP Today"
        source_count = int(gmp_record.get("gmp_sources") or 0)
        confidence = gmp_record.get("confidence")
        gmp_updated = (
            gmp_record.get("updated_at")
            or gmp_record.get("generated_at")
        )
    else:
        gmp_value = as_number(raw.get("lastGmp"))
        gmp_min = None
        gmp_max = None
        source_count = int(raw.get("gmpSources") or 0)
        source = "Xflot" if gmp_value is not None else None
        confidence = None
        gmp_updated = None

    if confidence not in {"low", "medium", "high"}:
        confidence = None

    if gmp_value is None:
        source = None
        source_count = 0
        confidence = None
        gmp_updated = None
        gmp_min = None
        gmp_max = None

    board_value = str(raw.get("board") or "").upper()
    board = "SME" if "SME" in board_value else "MAINBOARD"

    return {
        "id": str(raw.get("slug") or key.replace(" ", "-")),
        "name": name,
        "symbol": raw.get("symbol"),
        "board": board,
        "status": "upcoming",
        "open_date": str(raw.get("openDate") or "")[:10] or None,
        "close_date": str(raw.get("closeDate") or "")[:10] or None,
        "listing_date": str(raw.get("listingDate") or "")[:10] or None,
        "price_min": as_number(raw.get("priceMin")),
        "price_max": as_number(raw.get("priceMax")),
        "lot_size": (
            int(raw["lotSize"])
            if raw.get("lotSize") is not None
            else None
        ),
        "gmp": {
            "value": gmp_value,
            "min": gmp_min,
            "max": gmp_max,
            "source": source,
            "source_count": source_count,
            "confidence": confidence,
            "updated_at": gmp_updated,
        },
    }


def refresh_upcoming_ipos() -> dict:
    """Fetch IPO data, normalize it, and atomically update the local cache."""
    raw_ipos = fetch_xflot_ipos()
    gmp_records = fetch_gmp_data()

    normalized = []
    seen = set()

    for raw in raw_ipos:
        ipo = normalize_ipo(raw, gmp_records)

        if ipo is None or ipo["id"] in seen:
            continue

        seen.add(ipo["id"])
        normalized.append(ipo)

    result = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "count": len(normalized),
        "ipos": normalized,
    }

    # Validate before writing, so malformed API data cannot replace the cache.
    from app.ipo.schemas import IPOListResponse

    validated = IPOListResponse.model_validate(result)
    result = validated.model_dump(mode="json")

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    temporary_file = Path(str(IPO_FILE) + ".tmp")

    try:
        with temporary_file.open("w", encoding="utf-8") as file:
            json.dump(result, file, indent=2, ensure_ascii=False)

        temporary_file.replace(IPO_FILE)
    finally:
        if temporary_file.exists():
            temporary_file.unlink()

    return result
