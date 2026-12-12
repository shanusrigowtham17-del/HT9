import json
import math
import os
from datetime import datetime, timezone
from urllib.request import Request, urlopen

BASE = "https://api.apimitra.in"
TIME = datetime.now(timezone.utc).isoformat()

def get(path):
    key = os.environ.get("APIMITRA_API_KEY", "")
    if not key:
        raise ValueError("API Mitra key missing")
    request = Request(BASE + path, headers={"User-Agent": "HT9News/1.0", "Accept": "application/json", "x-api-key": key})
    with urlopen(request, timeout=20) as response:
        data = json.load(response)
    if data.get("status") != "ok":
        raise ValueError("Data unavailable")
    return data

def number(value):
    n = float(value)
    if not math.isfinite(n) or n <= 0:
        raise ValueError("Invalid value")
    return n

def city_row(data):
    row = data.get("price") or next(iter(data.get("data") or []), {})
    if not isinstance(row, dict) or str(row.get("location", "")).lower() != "hyderabad":
        raise ValueError("Hyderabad data unavailable")
    return row

def main():
    values = {}
    try:
        data = get("/weather?city=hyderabad")
        if str(data.get("city", "")).lower() != "hyderabad":
            raise ValueError("Incorrect weather city")
        value = float(data["temperature"]["value"])
        if math.isfinite(value) and -10 <= value <= 60 and data["temperature"].get("unit") in ("°C", "C"):
            values["weather"] = {"value": value, "unit": "°C", "retrieved_at": TIME}
    except (OSError, ValueError, TypeError, KeyError, IndexError) as error:
        print("Weather unavailable:", type(error).__name__, getattr(error, "code", ""))
    try:
        data = get("/fuel?city=hyderabad")
        row = city_row(data)
        for key in ("petrol", "diesel"):
            if row[key].get("unit") != "per_litre":
                raise ValueError("Unexpected fuel unit")
            values[key] = {"value": number(row[key]["price"]), "unit": "₹/L",
                           "source_updated_at": row.get("updated_at") or data.get("fetched_at"),
                           "retrieved_at": TIME}
    except (OSError, ValueError, TypeError, KeyError, IndexError) as error:
        print("Fuel unavailable:", type(error).__name__, getattr(error, "code", ""))
    for metal in ("gold", "silver"):
        try:
            data = get("/commodities?metal=" + metal + "&city=hyderabad")
            row = city_row(data)
            unit = row.get("unit")
            permitted = {"gold": {"per_gram_24k": "₹/g · 24K"},
                         "silver": {"per_10g": "₹/10g", "per_gram": "₹/g", "per_kg": "₹/kg"}}
            if unit not in permitted[metal]:
                raise ValueError("Unexpected metal unit")
            values[metal] = {"value": number(row["price"]), "unit": permitted[metal][unit],
                             "source_updated_at": row.get("updated_at") or data.get("fetched_at"),
                             "retrieved_at": TIME}
        except (OSError, ValueError, TypeError, KeyError, IndexError) as error:
            print(metal + " unavailable:", type(error).__name__, getattr(error, "code", ""))
    with open("rates.json.tmp", "w", encoding="utf-8") as out:
        json.dump({"retrieved_at": TIME, "source": "API Mitra", "values": values}, out, ensure_ascii=False)
    os.replace("rates.json.tmp", "rates.json")
    print("Available data:", ", ".join(values) or "none")

if __name__ == "__main__":
    main()

