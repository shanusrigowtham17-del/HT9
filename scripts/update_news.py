import json
import html
import os
import time
import xml.etree.ElementTree as ET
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
    "aajtak.in", "jagran.com", "livehindustan.com", "bhaskar.com", "bbc.com", "abplive.com",
}
QUERIES = {
    "local": ("search", {"keywords": "Hyderabad", "language": "en", "page_size": 20}),
    "regional": ("search", {"keywords": "Telangana", "language": "en", "page_size": 20}),
    "national": ("search", {"keywords": "India", "language": "en", "page_size": 20}),
    "international": ("search", {"domain": "bbc.com", "language": "en", "page_size": 20}),
    "hindi": ("latest-news", {"country": "IN", "language": "hi", "page_size": 20}),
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
        if title and allowed(url) and article.get("language") == params.get("language"):
            articles.append({"title": title[:300], "url": url,
                             "source": urlparse(url).hostname.lower(),
                             "language": article.get("language"), "seen": article.get("published", "")})
    return articles[:20]



def allowed(url):
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(host == d or host.endswith("." + d) for d in DOMAINS)

def translate_headlines(sections):
    key = os.environ.get("GOOGLE_TRANSLATE_API_KEY", "")
    if not key:
        print("Translation key missing; original headlines retained")
        return
    articles = [item for items in sections.values() for item in items]
    texts = [item["title"] for item in articles]
    # Limit translation to 8,000 input characters total across both languages per run.
    if sum(len(text) for text in texts) * 2 > 8000:
        print("Translation budget exceeded; original headlines retained")
        return
    try:
        translations = {}
        for language in ("te", "hi"):
            request = Request(
                "https://translation.googleapis.com/language/translate/v2",
                data=json.dumps({"q": texts, "target": language, "source": "en", "format": "text"}).encode(),
                headers={"Content-Type": "application/json", "X-goog-api-key": key},
                method="POST",
            )
            with urlopen(request, timeout=45) as response:
                result = json.load(response)
            items = result["data"]["translations"]
            if len(items) != len(articles):
                raise ValueError("Translation count mismatch")
            translations[language] = [html.unescape(item["translatedText"]) for item in items]
        for index, article in enumerate(articles):
            article["translations"] = {language: translations[language][index] for language in translations}
    except (HTTPError, OSError, KeyError, ValueError, json.JSONDecodeError):
        print("Translation unavailable; original headlines retained")

def fetch_telugu_news():
    # Oneindia provides this public RSS feed and offers its news widgets for websites.
    feed_url = "https://telugu.oneindia.com/rss/feeds/telugu-news-fb.xml"
    try:
        request = Request(feed_url, headers={"User-Agent": "HT9News/1.0"})
        with urlopen(request, timeout=30) as response:
            content = response.read(1024 * 1024 + 1)
        if len(content) > 1024 * 1024:
            raise ValueError("Feed exceeds size limit")
        root = ET.fromstring(content)
        stories = []
        for item in root.findall("./channel/item"):
            title = (item.findtext("title") or "").strip()
            url = (item.findtext("link") or "").strip()
            parsed = urlparse(url)
            if title and parsed.scheme == "https" and parsed.hostname == "telugu.oneindia.com":
                stories.append({"title": title[:300], "url": url, "source": parsed.hostname,
                                "language": "te", "seen": item.findtext("pubDate") or ""})
        if not stories:
            raise ValueError("No valid Telugu headlines in RSS")
        return stories[:20]
    except (OSError, ValueError, ET.ParseError):
        print("Telugu RSS unavailable; retaining previously published Telugu headlines")
        try:
            with open("news.json", encoding="utf-8") as saved:
                existing = json.load(saved)
            return [item for section in existing.get("sections", {}).values()
                    for item in section if item.get("language") == "te"][:20]
        except (OSError, ValueError, TypeError):
            return []


def main():
    sections = {}
    for section, query in QUERIES.items():
        sections[section] = fetch(*query)
        if not sections[section] and section not in ("regional", "hindi"):
            raise ValueError("No trusted headlines returned for " + section)
    existing = {item["url"] for item in sections["local"]}
    sections["local"].extend(item for item in sections.pop("regional") if item["url"] not in existing)
    sections["national"].extend(sections.pop("hindi"))
    for item in fetch_telugu_news():
        path = urlparse(item["url"]).path.lower()
        if "/news/international/" in path or "/news/world/" in path:
            sections["international"].append(item)
        elif "/news/india/" in path:
            sections["national"].append(item)
        else:
            sections["local"].append(item)
    payload = {"updated_at": datetime.now(timezone.utc).isoformat(), "sections": sections}
    with open("news.json.tmp", "w", encoding="utf-8") as output:
        json.dump(payload, output, ensure_ascii=False, indent=2)
    os.replace("news.json.tmp", "news.json")
    print("Updated all three sections")

if __name__ == "__main__":
    main()


