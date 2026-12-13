import json
import os
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

CHANNEL_URL = "https://youtube.com/@htninetelugu"
OUT_PATH = Path("youtube-videos.json")
MAX_ITEMS = 3


def http_get(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; HT9-Bot/1.0; +https://github.com/shanusrigowtham17-del/HT9)",
            "Accept-Language": "en-US,en;q=0.9,te;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read()


def resolve_channel_id() -> str:
    env_id = os.environ.get("YT_CHANNEL_ID", "").strip()
    if env_id:
        return env_id

    html = http_get(CHANNEL_URL).decode("utf-8", errors="ignore")
    patterns = [
        r'"channelId":"(UC[a-zA-Z0-9_-]{20,})"',
        r'"externalId":"(UC[a-zA-Z0-9_-]{20,})"',
        r'https://www\.youtube\.com/channel/(UC[a-zA-Z0-9_-]{20,})',
        r'data-channel-external-id="(UC[a-zA-Z0-9_-]{20,})"',
    ]
    for pat in patterns:
        m = re.search(pat, html)
        if m:
            return m.group(1)
    raise RuntimeError("Could not resolve YouTube channel ID for @htninetelugu")


def fetch_feed_videos(channel_id: str) -> list[dict]:
    feed_url = f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}"
    xml_bytes = http_get(feed_url)
    root = ET.fromstring(xml_bytes)

    ns = {
        "atom": "http://www.w3.org/2005/Atom",
        "yt": "http://www.youtube.com/xml/schemas/2015",
    }

    videos: list[dict] = []
    for entry in root.findall("atom:entry", ns):
        vid_el = entry.find("yt:videoId", ns)
        title_el = entry.find("atom:title", ns)
        pub_el = entry.find("atom:published", ns)
        if vid_el is None or not vid_el.text:
            continue
        vid = vid_el.text.strip()
        title = (title_el.text or "").strip() if title_el is not None else ""
        published = (pub_el.text or "").strip() if pub_el is not None else ""
        videos.append(
            {
                "id": vid,
                "title": title,
                "url": f"https://www.youtube.com/watch?v={vid}",
                "embed_url": f"https://www.youtube.com/embed/{vid}",
                "thumbnail": f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg",
                "published_at": published,
            }
        )
    return videos


def load_existing() -> dict:
    if not OUT_PATH.exists():
        return {
            "channel": CHANNEL_URL,
            "channel_id": "",
            "updated_at": None,
            "items": [],
        }
    try:
        data = json.loads(OUT_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("items"), list):
            return data
    except Exception:
        pass
    return {
        "channel": CHANNEL_URL,
        "channel_id": "",
        "updated_at": None,
        "items": [],
    }


def main() -> int:
    channel_id = resolve_channel_id()
    latest = fetch_feed_videos(channel_id)
    if not latest:
        print("No videos found in feed; leaving youtube-videos.json unchanged.")
        return 0

    existing = load_existing()
    existing_items: list[dict] = existing.get("items", [])
    seen_ids = {item.get("id") for item in existing_items if item.get("id")}

    new_videos = [v for v in latest if v["id"] not in seen_ids]
    if not new_videos:
        print("No new YouTube videos; no changes made.")
        return 0

    merged = (new_videos + existing_items)[:MAX_ITEMS]

    payload = {
        "channel": CHANNEL_URL,
        "channel_id": channel_id,
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "items": merged,
    }
    OUT_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Added {len(new_videos)} new video(s); total kept: {len(merged)}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"YouTube refresh failed (non-blocking): {exc}", file=sys.stderr)
        sys.exit(0)
