# import requests
# from collections import defaultdict
# from pprint import pprint

# url = "https://www.xflot.com/api/public/market/ipos"

# response = requests.get(url, timeout=30)
# print("HTTP status:", response.status_code)
# response.raise_for_status()

# data = response.json()
# ipos = data.get("ipos", [])

# print("API success:", data.get("ok"))
# print("Reported count:", data.get("count"))
# print("Actual records received:", len(ipos))

# # Group records by normalized IPO name
# grouped = defaultdict(list)

# for ipo in ipos:
#     name = " ".join(ipo.get("name", "").casefold().split())
#     if name:
#         grouped[name].append(ipo)

# duplicates = {
#     name: records
#     for name, records in grouped.items()
#     if len(records) > 1
# }

# print("\nDuplicate-name groups:", len(duplicates))

# for name, records in duplicates.items():
#     print(f"\nIPO: {name}")
#     for ipo in records:
#         pprint({
#             "slug": ipo.get("slug"),
#             "name": ipo.get("name"),
#             "board": ipo.get("board"),
#             "status": ipo.get("status"),
#             "priceMin": ipo.get("priceMin"),
#             "priceMax": ipo.get("priceMax"),
#             "openDate": ipo.get("openDate"),
#             "closeDate": ipo.get("closeDate"),
#         })

# print("\nDisclaimer:", data.get("disclaimer"))
# print("Top-level response keys:", list(data.keys()))

# for ipo in ipos:
#     if "national stock exchange" in ipo.get("name", "").casefold():
#         print("\nFull raw IPO record:")
#         pprint(ipo)

# print("\nLIVE GMP RECORD SUMMARY")

# print("Generated at:", data.get("generated_at"))
# print("Updated at:", data.get("updated_at"))
# print("Sample:", data.get("sample"))
# print("Tracked IPOs:", data.get("n_ipos_tracked"))
# print("Records in response:", len(data.get("ipos", [])))

# for ipo in data.get("ipos", []):
#     print("\n" + "=" * 50)
#     print("Name:", ipo.get("name"))
#     print("Status:", ipo.get("status"))
#     print("Type:", ipo.get("type"))
#     print("Dates:", ipo.get("open_date"), "to", ipo.get("close_date"))
#     print("Price band field:", ipo.get("price_band"))
#     print("Lot size:", ipo.get("lot_size"))
#     print("Issue size:", ipo.get("issue_size"))
#     print("GMP median:", ipo.get("gmp_median"))
#     print("GMP range:", ipo.get("gmp_min"), "-", ipo.get("gmp_max"))
#     print("Number of GMP sources:", ipo.get("gmp_sources"))
#     print("Confidence:", ipo.get("confidence"))
#     print("Listing gain estimate:", ipo.get("est_listing_gain_pct"))
#     print("IPO URL:", ipo.get("url"))



import requests

from datetime import datetime
from zoneinfo import ZoneInfo

SOURCES = {
    "GMP Today API": "https://gmptoday.in/api/gmp.json",
    "GitHub GMP mirror": (
        "https://raw.githubusercontent.com/"
        "Spectrumz00/india-ipo-gmp-data/"
        "main/data/gmp-latest.json"
    ),
}

session = requests.Session()
session.headers.update({
    "User-Agent": "StockManager-IPO-Research/1.0"
})

print("Checked at:", datetime.now(
    ZoneInfo("Asia/Kolkata")
).isoformat())

for source_name, url in SOURCES.items():
    print(f"\n{'=' * 65}")
    print(source_name)
    print(url)

    try:
        response = session.get(url, timeout=30)
        print("HTTP status:", response.status_code)
        response.raise_for_status()

        data = response.json()

        print("Response type:", type(data).__name__)

        if isinstance(data, dict):
            print("Top-level keys:", list(data.keys()))

            for key, value in data.items():
                if isinstance(value, list):
                    print(f"{key}: {len(value)} records")
                    if value:
                        print("First record:", value[0])
                elif isinstance(value, dict):
                    print(f"{key}: object with keys "
                          f"{list(value.keys())[:15]}")
                else:
                    print(f"{key}: {str(value)[:250]}")

        elif isinstance(data, list):
            print("Record count:", len(data))
            if data:
                print("First record:", data[0])

    except Exception as exc:
        print("Request failed:", repr(exc))

print("\nLIVE GMP RECORD SUMMARY")

print("Generated at:", data.get("generated_at"))
print("Updated at:", data.get("updated_at"))
print("Sample:", data.get("sample"))
print("Tracked IPOs:", data.get("n_ipos_tracked"))
print("Records in response:", len(data.get("ipos", [])))

for ipo in data.get("ipos", []):
    print("\n" + "=" * 50)
    print("Name:", ipo.get("name"))
    print("Status:", ipo.get("status"))
    print("Type:", ipo.get("type"))
    print("Dates:", ipo.get("open_date"), "to", ipo.get("close_date"))
    print("Price band field:", ipo.get("price_band"))
    print("Lot size:", ipo.get("lot_size"))
    print("Issue size:", ipo.get("issue_size"))
    print("GMP median:", ipo.get("gmp_median"))
    print("GMP range:", ipo.get("gmp_min"), "-", ipo.get("gmp_max"))
    print("Number of GMP sources:", ipo.get("gmp_sources"))
    print("Confidence:", ipo.get("confidence"))
    print("Listing gain estimate:", ipo.get("est_listing_gain_pct"))
    print("IPO URL:", ipo.get("url"))
