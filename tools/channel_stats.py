#!/usr/bin/env python3
"""Per-video numbers, summed. Never statistics.viewCount.

statistics.viewCount is a cached aggregate: two reads a minute apart on
2026-12-08 answered 310 and then 823 for the same channel with nothing changed,
and it trails the per-video numbers by whatever the cache is behind. Reporting it
gave a wrong number and a wrong explanation to the channel's owner, so this tool
does not read it at all.

What it prints instead: every video in the channel's uploads playlist with its
privacy, views, likes and comments, and the sum of the per-video viewCount, labelled
with the UTC time of the read.

  python3 tools/channel_stats.py \
      --account ezaytekhtar=UCdu9fVNfhWCRkqsBrBGvefg=/downloads/.keys/tokw_yt.json

Standard library only, same OAuth env vars as the rest of the tools, read from the
token file named for each account (WID/WSEC supply the client id and secret).
"""
import argparse
import datetime
import json
import os
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from youtube_upload import access_token  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"


def get(url, token):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def playlist_ids(channel, token):
    ids, page = [], None
    while True:
        params = {"part": "contentDetails", "playlistId": "UU" + channel[2:], "maxResults": 50}
        if page:
            params["pageToken"] = page
        body = get(API + "/playlistItems?" + urllib.parse.urlencode(params), token)
        ids += [i["contentDetails"]["videoId"] for i in body.get("items", [])]
        page = body.get("nextPageToken")
        if not page:
            return ids


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--account", action="append", required=True,
                    help="name=UCxxxx=path/to/token.json")
    a = ap.parse_args()
    read_at = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    for spec in a.account:
        name, channel, token_path = spec.split("=", 2)
        cred = json.load(open(token_path, encoding="utf-8"))
        os.environ["YT_CLIENT_ID"] = os.environ.get("WID", "")
        os.environ["YT_CLIENT_SECRET"] = os.environ.get("WSEC", "")
        os.environ["YT_REFRESH_TOKEN"] = cred.get("refresh_token") or cred.get("refreshToken") or ""
        token = access_token()
        ids = playlist_ids(channel, token)
        rows = []
        for i in range(0, len(ids), 50):
            body = get(API + "/videos?" + urllib.parse.urlencode(
                {"part": "snippet,status,statistics", "id": ",".join(ids[i:i + 50])}), token)
            for v in body.get("items", []):
                st = v.get("statistics", {})
                rows.append({
                    "id": v["id"],
                    "privacy": v["status"]["privacyStatus"],
                    "views": int(st.get("viewCount", 0)),
                    "likes": int(st.get("likeCount", 0)),
                    "comments": int(st.get("commentCount", 0)),
                    "published": v["snippet"]["publishedAt"],
                    "title": v["snippet"]["title"],
                })
        rows.sort(key=lambda r: -r["views"])
        print("== %s (%s), read %s UTC" % (name, channel, read_at))
        for r in rows:
            print("  %-12s %-7s views=%-6d likes=%-4d comments=%-3d %s | %s" % (
                r["id"], r["privacy"], r["views"], r["likes"], r["comments"],
                r["published"][:19], r["title"][:52]))
        pub = sum(r["views"] for r in rows if r["privacy"] == "public")
        allv = sum(r["views"] for r in rows)
        print("  videos: %d (%d public) | views, sum of per-video viewCount: public-only %d, all %d"
              % (len(rows), sum(1 for r in rows if r["privacy"] == "public"), pub, allv))
        print("  statistics.viewCount is deliberately not read: it is a cached aggregate")


if __name__ == "__main__":
    main()
