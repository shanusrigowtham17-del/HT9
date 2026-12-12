import json
import math
import os
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

TIME = datetime.now(timezone.utc)
IST = ZoneInfo("Asia/Kolkata")
RATE_URL = "https://www.telanganapatrika.in/daily-rates-hyderabad/"
WEATHER_URL = "https://wttr.in/Hyderabad?format=j1"

class PageText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden = 0
        self.parts = []
    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self.hidden += 1
    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self.hidden:
            self.hidden -= 1
    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data.strip())

def read(url):
    request = Request(url, headers={"User-Agent": "HT9News/1.0", "Accept": "*/*"})
    with urlopen(request, timeout=25) as response:
        data = response.read(2 * 1024 * 1024 + 1)
    if len(data) > 2 * 1024 * 1024:
        raise ValueError("Response too large")
    return data

def price(text, pattern):
    match = re.search(pattern + r".{0,140}?₹\s*([\d,]+(?:\.\d+)?)", text, re.I)
    if not match:
        raise ValueError("Price or unit not found")
    value = float(match.group(1).replace(",", ""))
    if not math.isfinite(value) or value <= 0:
        raise ValueError("Invalid price")
    return value

def main():
    values = {}
    try:
        parser = PageText()
        parser.feed(read(RATE_URL).decode("utf-8", errors="replace"))
        text = " ".join(parser.parts)
        text = re.sub(r"\s+", " ", text)
        match = re.search(r"తేదీ\s*:\s*(\d{2}-\d{2}-\d{4})", text)
        if not match:
            raise ValueError("Source date missing")
        source_date = datetime.strptime(match.group(1), "%d-%m-%Y").date()
        if source_date != TIME.astimezone(IST).date():
            raise ValueError("Source rates are not dated today in India")
        updated = datetime.combine(source_date, datetime.min.time(), IST).isoformat()
        patterns = {
            "gold": (r"24K\s+Gold\s*[·•-]\s*10\s*గ్రాములు", "₹/10g · 24K"),
            "silver": (r"Silver\s*[·•-]\s*1\s*కిలో", "₹/kg"),
            "petrol": (r"Petrol\s*[·•-]\s*1\s*లీటరు", "₹/L"),
            "diesel": (r"Diesel\s*[·•-]\s*1\s*లీటరు", "₹/L"),
        }
        for key, (pattern, unit) in patterns.items():
            values[key] = {"value": price(text, pattern), "unit": unit,
                           "source_updated_at": updated, "retrieved_at": TIME.isoformat(),
                           "source_url": RATE_URL}
    except (OSError, ValueError, UnicodeError):
        print("Hyderabad rate page unavailable or not updated today")
    try:
        data = json.loads(read(WEATHER_URL))
        temp = float(data["current_condition"][0]["temp_C"])
        if not math.isfinite(temp) or not -10 <= temp <= 60:
            raise ValueError("Invalid weather")
        values["weather"] = {"value": temp, "unit": "°C", "retrieved_at": TIME.isoformat(),
                             "source_url": "https://wttr.in/Hyderabad"}
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        print("Weather unavailable")
    with open("rates.json.tmp", "w", encoding="utf-8") as out:
        json.dump({"retrieved_at": TIME.isoformat(), "values": values}, out, ensure_ascii=False)
    os.replace("rates.json.tmp", "rates.json")
    print("Available data:", ", ".join(values) or "none")

if __name__ == "__main__":
    main()
