#!/usr/bin/env python3
"""Read a video's first top-level comments from the API, not from the page.

Main, 2026-12-24: «عايز النص الحرفي لأول كومنت ... من API الكومنتات مش من صفحة
الويب» - to prove the affiliate link is in the comment itself and not only in the
description. This prints the comment threads a video actually carries, oldest
first, with the author channel and the text exactly as stored.

  python3 tools/list_comments.py --episode sk9 --video 582kQ3YRJxQ
  python3 tools/list_comments.py --channel ganyahziyada --video tAm0JFV3tEM --limit 5
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3/commentThreads"


def channel_of(slug):
    for name in ("content.json", "episode.json"):
        p = ROOT / "episodes" / slug / name
        if p.exists():
            ch = json.loads(p.read_text(encoding="utf-8")).get("channel") or ""
            if ch:
                return ch
    return "ezaytekhtar"


def use_channel_secrets(channel):
    path = ROOT / "channels" / ("%s.json" % channel)
    prefix = "YT_"
    if path.exists():
        prefix = json.loads(path.read_text(encoding="utf-8")).get("upload", {}).get(
            "secret_prefix", "YT_")
    for k in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"):
        v = os.environ.get(prefix + k, "").strip()
        if v:
            os.environ["YT_" + k] = v
    return prefix


def access_token():
    body = urllib.parse.urlencode({
        "client_id": os.environ.get("YT_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("YT_CLIENT_SECRET", "").strip(),
        "refresh_token": os.environ.get("YT_REFRESH_TOKEN", "").strip(),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        raise SystemExit("token refresh failed: HTTP %s %s"
                         % (e.code, e.read().decode("utf-8", "replace")[:300]))
    return payload.get("access_token") or ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--episode", default="")
    ap.add_argument("--channel", default="")
    ap.add_argument("--limit", type=int, default=3)
    a = ap.parse_args()

    channel = a.channel or (channel_of(a.episode) if a.episode else "ezaytekhtar")
    prefix = use_channel_secrets(channel)
    print("video %s on %s (secrets prefix %s)" % (a.video, channel, prefix))

    token = access_token()
    if not token:
        raise SystemExit("no token for %s" % channel)
    url = (API + "?part=snippet&maxResults=%d&order=time&videoId=%s"
           % (a.limit, urllib.parse.quote(a.video)))
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        print("comments read failed: HTTP %s %s" % (e.code, body[:400]))
        raise SystemExit(1)

    items = data.get("items") or []
    print("comment threads returned: %d" % len(items))
    for i, it in enumerate(items, 1):
        s = (it.get("snippet") or {}).get("topLevelComment", {}).get("snippet", {})
        print("--- comment %d" % i)
        print("author: %s" % s.get("authorDisplayName", ""))
        print("published: %s" % s.get("publishedAt", ""))
        print("text:")
        print(s.get("textOriginal") or s.get("textDisplay") or "")
    if not items:
        print("no top-level comment on this video")


if __name__ == "__main__":
    main()
