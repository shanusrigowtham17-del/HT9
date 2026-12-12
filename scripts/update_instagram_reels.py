#!/usr/bin/env python3
"""Refresh public reel IDs using an authorized Instagram Graph API account."""
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen

API = "https://graph.facebook.com/v24.0/"
EXPECTED = "hyderabad_times9"

def get(path, params, token):
    url = API + path + "?" + urlencode(params)
    req = Request(url, headers={"Authorization": "Bearer " + token, "Accept": "application/json"})
    with urlopen(req, timeout=20) as response:
        return json.load(response)

def select_reels(items):
    selected = []
    for item in sorted(items, key=lambda x: x.get("timestamp", ""), reverse=True):
        if item.get("media_product_type") != "REELS":
            continue
        parsed = urlparse(item.get("permalink", ""))
        match = re.fullmatch(r"/(?:reel|reels)/([A-Za-z0-9_-]{5,30})/?", parsed.path)
        if parsed.scheme != "https" or parsed.hostname not in ("instagram.com", "www.instagram.com") or not match:
            continue
        code = match.group(1)
        if code not in selected:
            selected.append(code)
        if len(selected) == 5:
            break
    return selected

def main():
    token = os.environ.get("INSTAGRAM_ACCESS_TOKEN", "").strip()
    user_id = os.environ.get("INSTAGRAM_USER_ID", "").strip()
    if not token or not re.fullmatch(r"[0-9]{5,30}", user_id):
        print("Instagram API credentials not configured; keeping existing reels.")
        return 0
    try:
        profile = get(user_id, {"fields": "username"}, token)
        if profile.get("username", "").lower() != EXPECTED:
            raise ValueError("The configured Instagram account does not match HT9.")
        result = get(user_id + "/media", {"fields": "media_product_type,permalink,timestamp", "limit": "100"}, token)
        reels = select_reels(result["data"])
        if not reels:
            raise ValueError("No public reels returned; keeping existing reels.")
        data = {"reels": reels, "updated_at": datetime.now(timezone.utc).isoformat()}
        Path("instagram-reels.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        print("Updated reel feed with", len(reels), "entries.")
        return 0
    except Exception as exc:
        print("Instagram feed update failed; existing reels retained. Error type:", type(exc).__name__, file=sys.stderr)
        return 1

if __name__ == "__main__":
    sys.exit(main())
