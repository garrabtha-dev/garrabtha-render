#!/usr/bin/env python3
"""Record what a video had at about 48 hours, so an experiment can compare like with
like instead of comparing a 2-day-old Short with a 3-week-old one.

Main, 2026-12-25, for the awelmarra-eg one-question test: measure the first 48 hours
of the new Shorts and compare them with the channel's own average at the same age.

Every run samples each public video whose age is inside the window (44-56 hours by
default) and stores the first sample it gets; a video is never sampled twice, so the
file stays one row per video. Age is stored with every row - a row measured at 45.3
hours says so.

  python3 tools/views_at_48h.py
  python3 tools/views_at_48h.py --window 40:60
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
STATE = ROOT / "state" / "views_48h.json"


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
    if not iso or not iso.startswith("PT"):
        return 0
    s, n, out = iso[2:], "", 0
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
    ap.add_argument("--window", default="44:56", help="age window in hours, lo:hi")
    a = ap.parse_args()
    lo, hi = [float(x) for x in a.window.split(":")]

    state = {}
    if STATE.exists():
        try:
            state = json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            state = {}
    now = dt.datetime.now(dt.timezone.utc)
    added = 0
    for ch in CHANNELS:
        use_channel_secrets(ch)
        tok = token()
        if not tok:
            print("SKIP %s: no token" % ch)
            continue
        me = call("/channels", tok, part="contentDetails", mine="true")
        items = me.get("items") or []
        if not items:
            continue
        playlist = items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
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
            if not page or len(vids) >= 200:
                break
        want = []
        for v in vids:
            if not v["id"] or v["id"] in state:
                continue
            try:
                when = dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00"))
            except ValueError:
                continue
            age = (now - when).total_seconds() / 3600
            if lo <= age <= hi:
                want.append((v["id"], v["published"], age))
        if not want:
            print("%s: nothing in the %g-%gh window" % (ch, lo, hi))
            continue
        for i in range(0, len(want), 50):
            chunk = want[i:i + 50]
            d = call("/videos", tok, part="snippet,contentDetails,statistics,status",
                     id=",".join(x[0] for x in chunk))
            got = {v["id"]: v for v in d.get("items") or []}
            for vid, pub, age in chunk:
                v = got.get(vid)
                if not v:
                    continue
                if (v.get("status") or {}).get("privacyStatus") != "public":
                    continue
                sn = v.get("snippet") or {}
                secs = seconds((v.get("contentDetails") or {}).get("duration", ""))
                state[vid] = {
                    "channel": ch, "published": pub, "age_h": round(age, 1),
                    "views": int((v.get("statistics") or {}).get("viewCount") or 0),
                    "seconds": secs,
                    "type": "short" if ("#shorts" in sn.get("title", "").lower() or secs <= 60) else "long",
                    "title": sn.get("title", ""),
                    "at": now.isoformat(timespec="seconds"),
                }
                added += 1
        print("%s: sampled %d" % (ch, len(want)))
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    print("added %d rows, %d total, wrote state/views_48h.json" % (added, len(state)))


if __name__ == "__main__":
    main()
