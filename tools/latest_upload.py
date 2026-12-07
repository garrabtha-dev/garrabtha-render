#!/usr/bin/env python3
"""Print the ids of the channel's newest uploads, so a chain can find what a
render run just uploaded without guessing an id.

  python3 tools/latest_upload.py --prefix AW_ --limit 3
"""
import argparse
import json
import os
import sys
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"


def token(prefix):
    body = urllib.parse.urlencode({
        "client_id": os.environ.get(prefix + "CLIENT_ID", "").strip(),
        "client_secret": os.environ.get(prefix + "CLIENT_SECRET", "").strip(),
        "refresh_token": os.environ.get(prefix + "REFRESH_TOKEN", "").strip(),
        "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]


def get(url, tok):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="AW_")
    ap.add_argument("--limit", type=int, default=3)
    ap.add_argument("--after", default="", help="only uploads at or after this RFC3339 time")
    args = ap.parse_args()

    tok = token(args.prefix)
    mine = get(API + "/channels?part=contentDetails&mine=true", tok)
    up = mine["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
    items = get(API + "/playlistItems?part=snippet,contentDetails&playlistId=%s&maxResults=%d"
                % (up, max(args.limit, 1)), tok).get("items", [])
    for it in items:
        at = it["snippet"]["publishedAt"]
        if args.after and at < args.after:
            continue
        print("%s\t%s\t%s" % (it["contentDetails"]["videoId"], at,
                              (it["snippet"].get("title") or "")[:60]))


if __name__ == "__main__":
    main()
