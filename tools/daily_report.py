#!/usr/bin/env python3
"""The nightly count, in the shape the rule actually uses: the long first.

The rule changed on 2026-12-16: the daily long is the first dispatch on every
channel, Shorts fill whatever upload room is left, and the only brake is the
channel's own upload cap - not a number anyone invented. So the count has to
answer three questions per channel:

  * did a long go out today?
  * how many uploads did the channel take today, against its observed cap?
  * what is the failure, if there is one?

A day with no long on a channel that still has upload room is the failure to
report. An empty channel because the cap is spent is not.

  python3 tools/daily_report.py
  python3 tools/daily_report.py --date 2026-12-16 --detail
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
LONG_SECONDS = 60


def kind_map():
    """id -> "long" | "short", from the state rows the uploader writes.

    Duration is a bad classifier here: ez-127's long master is a 16x9 video that runs
    34 seconds, shorter than the 60-second guess, so it was counted as a Short and the
    channel still read NO LONG with its long live (2026-12-16). The state row knows
    which key it uploaded the id under, and that is the truth.
    """
    m = {}
    for f in (ROOT / "state").glob("*.json"):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        ids = d.get("ids") or {}
        for k, v in ids.items():
            if not isinstance(v, str):
                continue
            m[v] = "short" if k == "short" else "long"
        for sup in (d.get("superseded") or []):
            if isinstance(sup, dict) and sup.get("id"):
                m.setdefault(sup["id"], "short")
    return m


def token(refresh):
    data = urllib.parse.urlencode({"client_id": os.environ["WID"], "client_secret": os.environ["WSEC"],
                                   "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data))["access_token"]


def api(t, path, params):
    url = "https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(params)
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + t})))


def seconds(iso):
    # PT#H#M#S
    import re
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", iso or "")
    if not m:
        return 0
    h, mi, s = (int(x) if x else 0 for x in m.groups())
    return h * 3600 + mi * 60 + s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", help="Cairo date, YYYY-MM-DD (default today)")
    ap.add_argument("--detail", action="store_true")
    a = ap.parse_args()
    tz = ZoneInfo("Africa/Cairo")
    day = a.date or dt.datetime.now(tz).date().isoformat()
    caps = json.loads((ROOT / "state" / "upload_caps.json").read_text(encoding="utf-8"))
    kinds = kind_map()
    problems = []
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
        rows = []
        for i in range(0, len(ids), 50):
            d = api(t, "videos", {"part": "snippet,status,contentDetails", "id": ",".join(ids[i:i + 50])})
            for it in d.get("items", []):
                pub = it["snippet"].get("publishedAt")
                if not pub:
                    continue
                when = dt.datetime.fromisoformat(pub.replace("Z", "+00:00")).astimezone(tz)
                if when.date().isoformat() != day:
                    continue
                dur = seconds(it.get("contentDetails", {}).get("duration"))
                rows.append((it["id"], when.strftime("%H:%M"), dur, it["status"].get("privacyStatus"),
                             it["snippet"]["title"]))
        longs = [r for r in rows if kinds.get(r[0], "long" if r[2] >= LONG_SECONDS else "short") == "long"]
        shorts = [r for r in rows if kinds.get(r[0], "long" if r[2] >= LONG_SECONDS else "short") == "short"]
        cap = caps.get(name, {})
        used = len(rows)
        obs = cap.get("observed_max")
        verdict = "ok"
        if cap.get("note", "").startswith("gated"):
            verdict = "gated"
        elif not longs and (obs is None or used < obs):
            verdict = "NO LONG - this is the failure"
            problems.append(name)
        print("%-13s public %2d (long %d, short %d) | uploads %2d | observed cap %s | %s"
              % (name, len(rows), len(longs), len(shorts), used, obs, verdict))
        if a.detail:
            for vid, at, dur, priv, title in rows:
                print("   %s %-6s %s %5ds %s" % (at, vid, priv, dur, title[:60]))
    print("PROBLEMS: %s" % (", ".join(problems) if problems else "none"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
