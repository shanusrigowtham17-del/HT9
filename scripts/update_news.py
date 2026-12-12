import json
import os
import time
from datetime import datetime, timezone
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError

API = "https://api.currentsapi.services/v1/"
# Limit headlines to known publishers; links always lead to the original article.
DOMAINS = {
    "reuters.com", "apnews.com", "bbc.com", "bbc.co.uk",
    "thehindu.com", "indianexpress.com", "timesofindia.indiatimes.com",
    "thehansindia.com", "deccanchronicle.com", "newindianexpress.com",
}
QUERIES = {
    "local": ("search", {"keywords": "Hyderabad", "language": "en", "page_size": 20}),
    "regional": ("search", {"keywords": "Telangana", "language": "en", "page_size": 20}),
    "national": ("search", {"keywords": "India", "language": "en", "page_size": 20}),
    "international": ("search", {"domain": "bbc.com", "language": "en", "page_size": 20}),
}
def fetch(endpoint, params):
    key = os.environ.get("CURRENTS_API_KEY", "")
    if not key:
        raise RuntimeError("CURRENTS_API_KEY secret is missing")
    request = Request(API + endpoint + "?" + urlencode(params),
                      headers={"Authorization": "Bearer " + key, "User-Agent": "HT9News/1.0"})
    # Exactly one attempt per section; failed runs preserve the existing feed.
    with urlopen(request, timeout=45) as response:
        data = json.load(response)
    if data.get("status") != "ok" or not isinstance(data.get("news"), list):
        raise ValueError("Currents response did not contain a valid article list")
    articles = []
    for article in data["news"]:
        url = article.get("url") or ""
        title = (article.get("title") or "").strip()
        if title and allowed(url):
            articles.append({"title": title[:300], "url": url,
                             "source": urlparse(url).hostname.lower(),
                             "seen": article.get("published", "")})
    return articles[:20]



def allowed(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(host == d or host.endswith("." + d) for d in DOMAINS)

def main():
    sections = {}
    for section, query in QUERIES.items():
        sections[section] = fetch(*query)
        if not sections[section] and section != "regional":
            raise ValueError("No trusted headlines returned for " + section)
    existing = {item["url"] for item in sections["local"]}
    sections["local"].extend(item for item in sections.pop("regional") if item["url"] not in existing)
    payload = {"updated_at": datetime.now(timezone.utc).isoformat(), "sections": sections}
    with open("news.json.tmp", "w", encoding="utf-8") as output:
        json.dump(payload, output, ensure_ascii=False, indent=2)
    os.replace("news.json.tmp", "news.json")
    print("Updated all three sections")

if __name__ == "__main__":
    main()

