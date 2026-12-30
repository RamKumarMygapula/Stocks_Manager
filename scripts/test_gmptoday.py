import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

API_URL = "https://gmptoday.in/api/gmp.json"
OUTPUT_DIR = Path("data/api_tests")
OUTPUT_FILE = OUTPUT_DIR / "gmptoday_response.json"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({
        "User-Agent": "StockManager-IPO-Research/1.0"
    })

    print("=" * 75)
    print("GMP TODAY API TEST")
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

        if not isinstance(data, dict):
            raise ValueError("Expected a JSON object.")

        # Save the exact parsed API response.
        OUTPUT_FILE.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        print("\nGENERAL INFORMATION")
        print("-" * 75)
        for key in [
            "generated_at",
            "updated_at",
            "source",
            "docs",
            "license",
            "sample",
            "n_ipos_in_sample",
            "n_ipos_tracked",
            "full_data",
        ]:
            print(f"{key}: {data.get(key)}")

        trackers = data.get("trackers", [])
        print("\nTRACKERS")
        print("-" * 75)
        print("Tracker count:", len(trackers))

        for tracker in trackers:
            if isinstance(tracker, dict):
                print(
                    f"- {tracker.get('name')} | "
                    f"responded={tracker.get('responded')} | "
                    f"{tracker.get('url')}"
                )

        ipos = data.get("ipos", [])

        if not isinstance(ipos, list):
            raise ValueError("'ipos' must be a list.")

        print("\nIPO RECORDS")
        print("-" * 75)
        print("Records returned:", len(ipos))

        for index, ipo in enumerate(ipos, start=1):
            if not isinstance(ipo, dict):
                print(f"\nRecord {index}: Invalid record format")
                continue

            print(f"\n{'=' * 60}")
            print(f"IPO #{index}")
            print(f"{'=' * 60}")

            fields = [
                "name",
                "slug",
                "status",
                "type",
                "bidding",
                "open_date",
                "close_date",
                "allotment_date",
                "listing_date",
                "price_band",
                "lot_size",
                "min_investment",
                "issue_size",
                "gmp_median",
                "gmp_min",
                "gmp_max",
                "gmp_sources",
                "confidence",
                "score",
                "est_listing_gain_pct",
                "subscription",
                "url",
            ]

            for field in fields:
                print(f"{field}: {ipo.get(field)}")

        print("\nRESULT")
        print("-" * 75)
        print("API fetch successful.")
        print("Saved response:", OUTPUT_FILE.resolve())
        print(
            "IMPORTANT: Check whether this is a sample response "
            "before using it as the complete IPO list."
        )

    except requests.RequestException as exc:
        print("HTTP/request error:", repr(exc))
    except (ValueError, json.JSONDecodeError) as exc:
        print("Response/data error:", repr(exc))


if __name__ == "__main__":
    main()
