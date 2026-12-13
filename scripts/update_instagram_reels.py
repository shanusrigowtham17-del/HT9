#!/usr/bin/env python3
"""Fetch latest public HT9 reels without IDs or tokens; keep existing feed on failure."""
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

PROFILE = "https://www.instagram.com/hyderabad_times9/"
WEB_API = "https://www.instagram.com/api/v1/users/web_profile_info/?username=hyderabad_times9"
OUT_PATH = Path("instagram-reels.json")
CODE_RE = re.compile(r"^[A-Za-z0-9_-]{5,30}$")


class ReelParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.codes = []

    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href", "")
        parsed = urlparse(urljoin(PROFILE, href))
        if parsed.scheme != "https" or parsed.hostname not in ("www.instagram.com", "instagram.com"):
            return
        match = re.fullmatch(r"/(?:hyderabad_times9/)?(?:reel|reels)/([A-Za-z0-9_-]{5,30})/?", parsed.path, re.I)
        if match:
            code = match.group(1)
            if code not in self.codes:
                self.codes.append(code)


def fetch_html_reels():
    req = Request(
        PROFILE,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.9",
        },
    )
    with urlopen(req, timeout=20) as resp:
        html = resp.read(4_000_000).decode("utf-8", errors="replace")

    parser = ReelParser()
    parser.feed(html)
    codes = list(parser.codes)

    for match in re.finditer(r"/(?:hyderabad_times9/)?(?:reel|reels)/([A-Za-z0-9_-]{5,30})", html):
        code = match.group(1)
        if code not in codes:
            codes.append(code)

    return [c for c in codes if CODE_RE.match(c)][:5]


def fetch_web_api_reels():
    req = Request(
        WEB_API,
        headers={
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Accept": "*/*",
            "x-ig-app-id": "936619743392459",
            "Referer": PROFILE,
        },
    )
    with urlopen(req, timeout=20) as resp:
        data = json.load(resp)

    edges = (
        data.get("data", {})
        .get("user", {})
        .get("edge_owner_to_timeline_media", {})
        .get("edges", [])
    )
    codes = []
    for edge in edges:
        node = edge.get("node", {})
        if not node.get("is_video"):
            continue
        code = node.get("shortcode", "")
        if CODE_RE.match(code) and code not in codes:
            codes.append(code)
        if len(codes) == 5:
            break
    return codes


def main():
    reels = []
    for fn in (fetch_web_api_reels, fetch_html_reels):
        try:
            reels = fn()
            if reels:
                break
        except Exception as exc:
            print(f"{fn.__name__} skipped: {type(exc).__name__}", file=sys.stderr)

    if not reels:
        print("No public reels returned; keeping existing instagram-reels.json.", file=sys.stderr)
        return 0

    existing = []
    if OUT_PATH.exists():
        try:
            prev = json.loads(OUT_PATH.read_text(encoding="utf-8"))
            if isinstance(prev.get("reels"), list):
                existing = [c for c in prev["reels"] if isinstance(c, str) and CODE_RE.match(c)]
        except Exception:
            existing = []

    if reels == existing[:5]:
        print("Instagram reels unchanged; no file update needed.")
        return 0

    payload = {
        "reels": reels[:5],
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    OUT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print(f"Updated instagram-reels.json with {len(payload['reels'])} reels.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
