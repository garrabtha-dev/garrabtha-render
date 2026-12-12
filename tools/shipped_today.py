#!/usr/bin/env python3
"""Count what actually went public today, per channel, from the API.

The nightly number is a count of videos that became public, not a forecast and
not a count of uploads: a staged video with a publishAt in the future is not
shipped yet. Reads each channel's uploads, keeps the ids whose publishedAt
falls on the given Cairo date.

  python3 tools/shipped_today.py                    # today in Cairo
  python3 tools/shipped_today.py --date 2026-12-12
  python3 tools/shipped_today.py --date 2026-12-12 --detail
"""
import argparse, datetime as dt, json, os, sys, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
CHANNELS = [
    ("ezaytekhtar", "/downloads/.keys/tokw_yt.json"),
    ("awelmarra", "/tmp/tok_aw.json"),
    ("ganyahziyada", "/downloads/.keys/tokw_gz.json"),
    ("sakina", "/tmp/sk_token.json"),
]


def token(refresh):
    data = urllib.parse.urlencode({"client_id": os.environ["WID"], "client_secret": os.environ["WSEC"],
                                   "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data))["access_token"]


def api(t, path, params):
    url = "https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(params)
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + t})))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="Cairo date, YYYY-MM-DD (default today)")
    ap.add_argument("--detail", action="store_true")
    a = ap.parse_args()
    tz = ZoneInfo("Africa/Cairo")
    day = a.date or dt.datetime.now(tz).date().isoformat()
    total = 0
    for name, tokfile in CHANNELS:
        if not Path(tokfile).exists():
            print("%s: no token at %s, skipped" % (name, tokfile))
            continue
        t = token(json.load(open(tokfile, encoding="utf-8"))["refresh_token"])
        ch = api(t, "channels", {"part": "contentDetails", "mine": "true"})["items"][0]
        up = ch["contentDetails"]["relatedPlaylists"]["uploads"]
        ids, page = [], None
        while True:
            p = {"part": "snippet", "playlistId": up, "maxResults": "50"}
            if page:
                p["pageToken"] = page
            d = api(t, "playlistItems", p)
            for it in d.get("items", []):
                ids.append(it["snippet"]["resourceId"]["videoId"])
            page = d.get("nextPageToken")
            if not page:
                break
        shipped = []
        for i in range(0, len(ids), 50):
            d = api(t, "videos", {"part": "snippet,status", "id": ",".join(ids[i:i + 50])})
            for it in d.get("items", []):
                pub = it["snippet"].get("publishedAt")
                if not pub:
                    continue
                when = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(tz)
                if when.date().isoformat() == day and it["status"].get("privacyStatus") == "public":
                    shipped.append((it["id"], when.strftime("%H:%M"), it["snippet"]["title"]))
        total += len(shipped)
        print("%s: %d public today" % (name, len(shipped)))
        if a.detail:
            for vid, at, title in shipped:
                print("   %s %s %s" % (at, vid, title[:70]))
    print("TOTAL %d (%s Cairo)" % (total, day))


if __name__ == "__main__":
    main()
