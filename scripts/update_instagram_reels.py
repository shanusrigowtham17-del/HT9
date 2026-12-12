#!/usr/bin/env python3
"""Collect visible, public HT9 reel links without account credentials."""
import json
import re
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

PROFILE = "https://www.instagram.com/hyderabad_times9/"
class ReelLinks(HTMLParser):
    def __init__(self):
        super().__init__()
        self.codes = []
    def handle_starttag(self, tag, attrs):
        if tag != "a":
            return
        href = dict(attrs).get("href", "")
        url = urlparse(urljoin(PROFILE, href))
        if url.scheme != "https" or url.hostname not in ("www.instagram.com", "instagram.com"):
            return
        match = re.fullmatch(r"/hyderabad_times9/reel/([A-Za-z0-9_-]{5,30})/?", url.path, re.I)
        if match and match.group(1) not in self.codes:
            self.codes.append(match.group(1))

def main():
    request = Request(PROFILE, headers={"User-Agent": "Mozilla/5.0 (compatible; HT9ReelFeed/1.0)", "Accept": "text/html"})
    try:
        with urlopen(request, timeout=20) as response:
            if urlparse(response.geturl()).hostname not in ("www.instagram.com", "instagram.com"):
                raise ValueError("Unexpected redirect")
            page = response.read(4_000_001)
        if len(page) > 4_000_000:
            raise ValueError("Profile response is too large")
        parser = ReelLinks()
        parser.feed(page.decode("utf-8", errors="replace"))
        reels = parser.codes[:5]
        if len(reels) < 5:
            raise ValueError("Fewer than five public reel links found")
        output = {"reels": reels, "updated_at": datetime.now(timezone.utc).isoformat()}
        Path("instagram-reels.json").write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
        print("Updated public reel feed with", len(reels), "entries")
        return 0
    except Exception as exc:
        print("Public Instagram update failed; existing reels retained:", type(exc).__name__, file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
