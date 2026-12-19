#!/usr/bin/env python3
"""Record the hours watched in a long video's first 24 hours.

Marwan, 2026-12-20: views do not say whether the new long format holds people.
Hours watched per long video in its first day is the number that does, so every
long is measured once its 24h window is inside the Analytics API's data.

The API lags: on 2026-12-20 00:15 Cairo it answered up to 2026-12-17 only, so a
video published today is PENDING, not zero. A video is recorded only when
publish date + 1 day is at or before the last data day.

  python3 tools/first_day_hours.py                 # record what can be recorded
  python3 tools/first_day_hours.py --since 2026-12-18
"""
import argparse, datetime as dt, json, os, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CAIRO = ZoneInfo("Africa/Cairo")
STATE = ROOT / "state" / "first_day.json"
CH = {
    "ez": ("/downloads/.keys/tokw_yt.json", "UCdu9fVNfhWCRkqsBrBGvefg"),
    "aw": ("/tmp/tok_aw.json", "UCXm8vdv9eljhySa9HjHPaOQ"),
    "gz": ("/downloads/.keys/tokw_gz.json", "UCUyFKrHzfTXHlo7dj-HFqjw"),
    "sk": ("/tmp/sk_token.json", "UCxC-3g835bzMyIvTZ5Ba-Ag"),
}
API = "https://www.googleapis.com/youtube/v3"
AN = "https://youtubeanalytics.googleapis.com/v2/reports"


def token(refresh):
    data = urllib.parse.urlencode({"client_id": os.environ["WID"], "client_secret": os.environ["WSEC"],
                                   "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data))["access_token"]


def get(url, tok):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})))


def iso_dur(s):
    import re
    m = re.match(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0
    h, mi, se = (int(x) if x else 0 for x in m.groups())
    return h * 3600 + mi * 60 + se


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-12-18")
    ap.add_argument("--min-seconds", type=int, default=120)
    a = ap.parse_args()
    now = dt.datetime.now(CAIRO)
    state = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    hours = state.setdefault("hours_watched", {})
    out = []
    for name, (path, cid) in CH.items():
        try:
            at = token(json.load(open(path))["refresh_token"])
        except Exception as e:
            out.append((name, "token fail", str(e)))
            continue
        try:
            up = get(API + "/channels?part=contentDetails&mine=true", at)["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
            items = get(API + "/playlistItems?part=snippet,contentDetails&playlistId=%s&maxResults=50" % up, at).get("items", [])
        except Exception as e:
            out.append((name, "list fail", str(e)))
            continue
        cand = [it for it in items if (it["snippet"].get("publishedAt") or "") >= a.since]
        ids = [it["contentDetails"]["videoId"] for it in cand]
        durs = {}
        if ids:
            v = get(API + "/videos?part=contentDetails,status&id=%s" % ",".join(ids), at).get("items", [])
            durs = {x["id"]: iso_dur(x["contentDetails"].get("duration")) for x in v}
        # the last day the analytics API has data for
        probe = get(AN + "?" + urllib.parse.urlencode({"ids": "channel==" + cid, "startDate": "2026-12-01",
              "endDate": now.strftime("%Y-%m-%d"), "metrics": "estimatedMinutesWatched", "dimensions": "day",
              "sort": "day"}), at)
        rows = probe.get("rows") or []
        last_day = rows[-1][0] if rows else None
        for it in cand:
            vid = it["contentDetails"]["videoId"]
            pub = (it["snippet"].get("publishedAt") or "")[:10]
            dur = durs.get(vid, 0)
            if dur < a.min_seconds:
                continue
            window_end = (dt.date.fromisoformat(pub) + dt.timedelta(days=1)).isoformat()
            if not last_day or window_end > last_day:
                out.append((name, vid, "PENDING (needs data through %s, API has %s)" % (window_end, last_day)))
                continue
            q = urllib.parse.urlencode({"ids": "channel==" + cid, "startDate": pub, "endDate": window_end,
                                        "metrics": "estimatedMinutesWatched", "filters": "video==" + vid})
            rep = get(AN + "?" + q, at)
            mins = sum((r[0] for r in (rep.get("rows") or [])), 0.0)
            hours[vid] = {"channel": name, "published_at": pub, "seconds": dur,
                          "first_24h_hours": round(mins / 60.0, 2), "read_at": now.isoformat(timespec="minutes"),
                          "data_through": last_day}
            out.append((name, vid, "%s: %.2f h first 24h (data through %s)" % (pub, mins / 60.0, last_day)))
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for row in out:
        print(" | ".join(str(x) for x in row))
    print("read at %s Cairo" % now.isoformat(timespec="minutes"))


if __name__ == "__main__":
    main()
