
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

API_URL = "https://www.xflot.com/api/public/market/ipos?limit=200"

OUTPUT_DIR = Path("data/api_tests")
OUTPUT_FILE = OUTPUT_DIR / "xflot_ipo_response.json"


def normalize_name(name):
    """Normalize company names for basic duplicate detection."""
    return "".join(
        character.lower()
        for character in str(name or "")
        if character.isalnum()
    )


def extract_records(data):
    """Support common API response shapes."""
    if isinstance(data, list):
        return data

    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object or list.")

    # Try common list keys.
    for key in ["ipos", "data", "results", "items"]:
        value = data.get(key)
        if isinstance(value, list):
            return value

    # Some APIs return a list under a nested data object.
    nested = data.get("data")
    if isinstance(nested, dict):
        for key in ["ipos", "results", "items"]:
            value = nested.get(key)
            if isinstance(value, list):
                return value

    return []


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({
        "User-Agent": "StockManager-IPO-Research/1.0",
        "Accept": "application/json",
    })

    print("=" * 75)
    print("XFLOT IPO API TEST")
    print("=" * 75)
    print("Checked at:", datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).isoformat())
    print("URL:", API_URL)

    try:
        response = session.get(API_URL, timeout=30)

        print("HTTP status:", response.status_code)
        response.raise_for_status()

        data = response.json()

        OUTPUT_FILE.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        print("\nAPI RESPONSE SUMMARY")
        print("-" * 75)

        if isinstance(data, dict):
            for key, value in data.items():
                if isinstance(value, list):
                    print(f"{key}: {len(value)} records")
                elif isinstance(value, dict):
                    print(f"{key}: object")
                else:
                    print(f"{key}: {str(value)[:200]}")

        records = extract_records(data)

        print("\nIPO RECORDS")
        print("-" * 75)
        print("Records extracted:", len(records))

        by_name = defaultdict(list)

        for index, ipo in enumerate(records, start=1):
            if not isinstance(ipo, dict):
                print(f"\nRecord {index}: Invalid record format")
                continue

            name = (
                ipo.get("name")
                or ipo.get("companyName")
                or ipo.get("company_name")
                or ipo.get("issuerName")
                or "UNKNOWN"
            )

            by_name[normalize_name(name)].append(ipo)

            print(f"\n{'=' * 60}")
            print(f"IPO #{index}: {name}")
            print(f"{'=' * 60}")

            # Print all fields to expose the actual schema and values.
            for key, value in ipo.items():
                print(f"{key}: {value}")

        print("\nDUPLICATE-NAME CHECK")
        print("-" * 75)

        duplicates_found = False

        for normalized, matching_records in by_name.items():
            if normalized and len(matching_records) > 1:
                duplicates_found = True
                print(
                    f"\nPossible duplicate: "
                    f"{matching_records[0].get('name', normalized)}"
                )

                for record in matching_records:
                    print(
                        "  slug:", record.get("slug"),
                        "| status:", record.get("status"),
                        "| open:", record.get("openDate")
                        or record.get("open_date"),
                        "| close:", record.get("closeDate")
                        or record.get("close_date"),
                        "| priceMin:", record.get("priceMin"),
                        "| priceMax:", record.get("priceMax"),
                        "| issueSizeCr:", record.get("issueSizeCr"),
                        "| updatedAt:", record.get("updatedAt"),
                    )

        if not duplicates_found:
            print("No duplicate normalized names detected.")

        print("\nRESULT")
        print("-" * 75)
        print("API fetch successful.")
        print("Saved response:", OUTPUT_FILE.resolve())
        print(
            "Duplicate names are warnings, not proof of duplicate IPOs. "
            "Compare identifiers, dates, prices and issue sizes."
        )

    except requests.RequestException as exc:
        print("HTTP/request error:", repr(exc))
    except (ValueError, json.JSONDecodeError) as exc:
        print("Response/data error:", repr(exc))


if __name__ == "__main__":
    main()
