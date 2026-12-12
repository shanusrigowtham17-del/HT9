import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError

API = "https://api.gdeltproject.org/api/v2/doc/doc"
# Limit headlines to known publishers; links always lead to the original article.
DOMAINS = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk",
    "thehindu.com", "indianexpress.com", "timesofindia.indiatimes.com",
    "thehansindia.com", "deccanchronicle.com", "newindianexpress.com",
}
QUERIES = {
    "local": '(Hyderabad OR Telangana) sourcelang:english',
    "national": 'India sourcelang:english',
    "international": '(world OR international) sourcelang:english',
}

def allowed(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(host == d or host.endswith("." + d) for d in DOMAINS)

def fetch(query):
    params = urlencode({"query": query, "mode": "artlist", "format": "json",
                        "timespan": "7d", "sort": "DateDesc", "maxrecords": 250})
    request = Request(API + "?" + params, headers={"User-Agent": "HT9News/1.0"})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=45) as response:
                data = json.load(response)
            break
        except HTTPError as error:
            if error.code != 429 or attempt == 2:
                raise
            time.sleep(30 * (attempt + 1))
    if not isinstance(data.get("articles"), list):
        raise ValueError("GDELT response did not contain an article list")
    articles = []
    for article in data["articles"]:
        url = article.get("url", "")
        title = article.get("title", "").strip()
        if title and allowed(url):
            articles.append({"title": title[:300], "url": url,
                             "source": urlparse(url).hostname.lower(),
                             "seen": article.get("seendate", "")})
    return articles[:20]

def main():
    sections = {}
    for index, (section, query) in enumerate(QUERIES.items()):
        if index:
            time.sleep(15)
        sections[section] = fetch(query)
        if not sections[section]:
            raise ValueError("No trusted headlines returned for " + section)
    payload = {"updated_at": datetime.now(timezone.utc).isoformat(), "sections": sections}
    with open("news.json.tmp", "w", encoding="utf-8") as out:
        json.dump(payload, out, ensure_ascii=False, indent=2)
    os.replace("news.json.tmp", "news.json")
    print("Updated all three sections")

if __name__ == "__main__":
    main()

