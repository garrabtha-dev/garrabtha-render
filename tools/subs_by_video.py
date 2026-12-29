#!/usr/bin/env python3
"""Which videos actually gained subscribers, and how many views each took to do it.

Main, 2026-12-29: subscribers per 1000 views is the number that accumulates, and
the channels differ by an order of magnitude on it. To say why, the per-video
subscriber gain has to be read next to the per-video views - a channel total hides
whether one video did all of it or every video did a little.

Reads the YouTube Analytics API (views, subscribersGained, dimensions=video) for a
date range and joins each row to the video's own title and length from the Data
API. Writes state/subs_by_video.json and prints the rows.

  python3 tools/subs_by_video.py --start 2026-12-22 --end 2026-12-28
"""
import argparse
import datetime as dt
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
AN = "https://youtubeanalytics.googleapis.com/v2/reports"
CHANNELS = ["ezaytekhtar", "awelmarra-eg", "ganyahziyada", "sakina-egypt"]
OUT = ROOT / "state" / "subs_by_video.json"


def use_prefix(channel):
    path = ROOT / "channels" / ("%s.json" % channel)
    prefix = "YT_"
    if path.exists():
        prefix = json.loads(path.read_text(encoding="utf-8")).get("upload", {}).get("secret_prefix", "YT_")
    for k in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"):
        v = os.environ.get(prefix + k, "").strip()
        if v:
            os.environ["YT_" + k] = v


def token():
    body = urllib.parse.urlencode({
        "client_id": os.environ.get("YT_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("YT_CLIENT_SECRET", "").strip(),
        "refresh_token": os.environ.get("YT_REFRESH_TOKEN", "").strip(),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("access_token") or ""


def call(url, tok):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def seconds(iso):
    if not iso or not iso.startswith("PT"):
        return 0
    n, out = "", 0
    for ch in iso[2:]:
        if ch.isdigit():
            n += ch
        elif ch == "H":
            out += int(n or 0) * 3600
            n = ""
        elif ch == "M":
            out += int(n or 0) * 60
            n = ""
        elif ch == "S":
            out += int(n or 0)
            n = ""
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2026-12-22")
    ap.add_argument("--end", default="2026-12-28")
    a = ap.parse_args()
    rows, errors, last_days = [], [], {}
    for ch in CHANNELS:
        use_prefix(ch)
        try:
            tok = token()
            cid = call(API + "/channels?part=id&mine=true", tok)["items"][0]["id"]
            q = urllib.parse.urlencode({
                "ids": "channel==" + cid, "startDate": a.start, "endDate": a.end,
                "metrics": "views,subscribersGained", "dimensions": "video", "maxResults": 200,
                "sort": "-views",
            })
            rep = call(AN + "?" + q, tok)
            cols = [c["name"] for c in rep.get("columnHeaders", [])]
            vids = {}
            for row in rep.get("rows") or []:
                d = dict(zip(cols, row))
                vids[d["video"]] = d
            meta = {}
            ids = list(vids)[:50]
            for i in range(0, len(ids), 50):
                chunk = ids[i:i + 50]
                url = API + "/videos?" + urllib.parse.urlencode(
                    {"part": "snippet,contentDetails,status", "id": ",".join(chunk), "maxResults": 50})
                for v in call(url, tok).get("items", []):
                    meta[v["id"]] = v
            for vid, d in vids.items():
                v = meta.get(vid) or {}
                rows.append({
                    "channel": ch, "id": vid,
                    "title": (v.get("snippet") or {}).get("title") or "",
                    "published_at": (v.get("snippet") or {}).get("publishedAt") or "",
                    "privacy": (v.get("status") or {}).get("privacyStatus") or "",
                    "seconds": seconds((v.get("contentDetails") or {}).get("duration")),
                    "views": int(d.get("views") or 0),
                    "subs": int(d.get("subscribersGained") or 0),
                })
        except Exception as exc:
            errors.append("%s: %s: %s" % (ch, type(exc).__name__, exc))
    rows.sort(key=lambda r: (-r["subs"], -r["views"]))
    payload = {"start": a.start, "end": a.end, "rows": rows, "errors": errors,
               "read_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print("window %s .. %s" % (a.start, a.end))
    for r in rows:
        if r["subs"] or r["views"] >= 100:
            print("%-12s %-11s %4ds views=%-5d subs=%-3d %s" % (
                r["channel"], r["published_at"][:10], r["seconds"], r["views"], r["subs"], r["title"][:60]))
    for e in errors:
        print("ERROR %s" % e)


if __name__ == "__main__":
    main()
