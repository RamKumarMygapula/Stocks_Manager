import json
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import requests

API_URL = (
    "https://raw.githubusercontent.com/"
    "Spectrumz00/india-ipo-gmp-data/"
    "main/data/gmp-latest.json"
)

OUTPUT_DIR = Path("data/api_tests")
OUTPUT_FILE = OUTPUT_DIR / "github_gmp_response.json"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({
        "User-Agent": "StockManager-IPO-Research/1.0"
    })

    print("=" * 75)
    print("GITHUB GMP DATASET TEST")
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

        OUTPUT_FILE.write_text(
            json.dumps(data, indent=2, ensure_ascii=False),
            encoding="utf-8"
        )

        print("\nDATASET METADATA")
        print("-" * 75)

        for key in [
            "generated_at",
            "generated_display",
            "n_official",
            "segment_sources",
            "sources",
            "failures",
            "accuracy",
        ]:
            value = data.get(key)

            if isinstance(value, (dict, list)):
                print(f"{key}: {json.dumps(value, ensure_ascii=False)}")
            else:
                print(f"{key}: {value}")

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

            # Print every field because this dataset's schema
            # may differ from the GMP Today API.
            for key, value in ipo.items():
                print(f"{key}: {value}")

        print("\nRESULT")
        print("-" * 75)
        print("API fetch successful.")
        print("Saved response:", OUTPUT_FILE.resolve())
        print(
            "Compare generated_at with today's date. "
            "An old timestamp means the data may be stale."
        )

    except requests.RequestException as exc:
        print("HTTP/request error:", repr(exc))
    except (ValueError, json.JSONDecodeError) as exc:
        print("Response/data error:", repr(exc))


if __name__ == "__main__":
    main()
