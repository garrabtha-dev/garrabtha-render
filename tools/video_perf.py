#!/usr/bin/env python3
"""Read every public video's views, length and publish date, so a pattern can be
looked at with numbers instead of impressions.

Main, 2026-12-24: why did 269 videos get few views? Top 10 and bottom 10 by views,
only videos at least 48 hours old (a video published today is at zero because of its
age, not its content). This tool only reads; it writes state/video_perf.json.

  python3 tools/video_perf.py --days 30 --min-age-hours 48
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
CHANNELS = ["ezaytekhtar", "awelmarra-eg", "ganyahziyada", "sakina-egypt"]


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


def token():
    body = urllib.parse.urlencode({
        "client_id": os.environ.get("YT_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("YT_CLIENT_SECRET", "").strip(),
        "refresh_token": os.environ.get("YT_REFRESH_TOKEN", "").strip(),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("access_token") or ""


def call(path, tok, **params):
    url = API + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def seconds(iso):
    """PT#H#M#S -> seconds."""
    if not iso or not iso.startswith("PT"):
        return 0
    s = iso[2:]
    n, out = "", 0
    for ch in s:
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
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--min-age-hours", type=int, default=48)
    a = ap.parse_args()

    now = dt.datetime.now(dt.timezone.utc)
    cutoff = now - dt.timedelta(days=a.days)
    fresh = now - dt.timedelta(hours=a.min_age_hours)
    rows, skipped = [], []
    for ch in CHANNELS:
        prefix = use_channel_secrets(ch)
        tok = token()
        if not tok:
            print("SKIP %s: no token" % ch)
            continue
        me = call("/channels", tok, part="contentDetails", mine="true")
        items = me.get("items") or []
        playlist = items[0]["contentDetails"]["relatedPlaylists"]["uploads"] if items else None
        if not playlist:
            print("SKIP %s: no uploads playlist" % ch)
            continue
        vids, page = [], None
        while True:
            params = dict(part="snippet", playlistId=playlist, maxResults=50)
            if page:
                params["pageToken"] = page
            d = call("/playlistItems", tok, **params)
            for it in d.get("items") or []:
                s = it.get("snippet") or {}
                vids.append({"id": (s.get("resourceId") or {}).get("videoId"),
                             "published": s.get("publishedAt", "")})
            page = d.get("nextPageToken")
            if not page or len(vids) >= 500:
                break
        vids = [v for v in vids if v["id"]]
        for i in range(0, len(vids), 50):
            ids = [v["id"] for v in vids[i:i + 50]]
            d = call("/videos", tok, part="snippet,contentDetails,statistics,status",
                     id=",".join(ids))
            for v in d.get("items") or []:
                st = v.get("status") or {}
                if st.get("privacyStatus") != "public":
                    continue
                sn = v.get("snippet") or {}
                pub = sn.get("publishedAt", "")
                try:
                    when = dt.datetime.fromisoformat(pub.replace("Z", "+00:00"))
                except ValueError:
                    continue
                if when < cutoff:
                    continue
                secs = seconds((v.get("contentDetails") or {}).get("duration", ""))
                rec = {"channel": ch, "id": v["id"], "title": sn.get("title", ""),
                       "published": pub, "seconds": secs,
                       "views": int((v.get("statistics") or {}).get("viewCount") or 0),
                       "type": "short" if secs <= 60 else "long",
                       "thumb": ((sn.get("thumbnails") or {}).get("maxres")
                                 or (sn.get("thumbnails") or {}).get("high") or {}).get("url", "")}
                (rows if when <= fresh else skipped).append(rec)
        print("%s: %d public in %d days" % (ch, sum(1 for r in rows if r["channel"] == ch), a.days))

    rows.sort(key=lambda r: r["views"])
    print("TOTAL %d public, %d at least %dh old, %d too new to judge"
          % (len(rows) + len(skipped), len(rows), a.min_age_hours, len(skipped)))
    out = {"read_at": now.isoformat(timespec="seconds"), "days": a.days,
           "min_age_hours": a.min_age_hours, "videos": rows, "too_new": skipped}
    (ROOT / "state").mkdir(exist_ok=True)
    (ROOT / "state" / "video_perf.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote state/video_perf.json")


if __name__ == "__main__":
    main()
