#!/usr/bin/env python3
"""Record the hours watched on a long video's first full day.

Marwan, 2026-12-20: views do not say whether the new long format holds people.
Hours watched is the number that does - but only if it is named correctly.

What YouTube Analytics actually gives (main's review, 2026-12-20):
  * it aggregates by PACIFIC calendar day (America/Los_Angeles), not by a
    rolling 24-hour window from publication;
  * a video published at 00:14 Cairo time was published in the middle of the
    previous Pacific day, so "publish day + 1" would have measured ~34 hours and
    called it "first 24 hours".

So this tool measures, and names, the first FULL Pacific calendar day after
publication: publish_at -> Pacific date -> +1 day, 00:00 to 23:59 PT. That window
is written into every row. There is no rolling-24h number here and none is
claimed: the API does not expose one.

An empty answer is PENDING, never zero. A video is recorded only when the whole
window is at or before the last day the API has data for.

  python3 tools/first_day_hours.py
  python3 tools/first_day_hours.py --since 2026-12-18
"""
import argparse, datetime as dt, json, os, re, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
PT = ZoneInfo("America/Los_Angeles")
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
BASIS = "first full Pacific calendar day after publication (00:00-23:59 America/Los_Angeles)"


def token(refresh):
    data = urllib.parse.urlencode({"client_id": os.environ["WID"], "client_secret": os.environ["WSEC"],
                                   "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data))["access_token"]


def get(url, tok):
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})))


def iso_dur(s):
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
            out.append((name, "-", "token fail: %s" % e))
            continue
        up = get(API + "/channels?part=contentDetails&mine=true", at)["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        items = get(API + "/playlistItems?part=snippet,contentDetails&playlistId=%s&maxResults=50" % up, at).get("items", [])
        ids = [it["contentDetails"]["videoId"] for it in items]
        if not ids:
            continue
        # publishedAt comes from the video resource, not the playlist item
        vids = {v["id"]: v for v in get(API + "/videos?part=snippet,contentDetails&id=%s" % ",".join(ids), at).get("items", [])}
        probe = get(AN + "?" + urllib.parse.urlencode({"ids": "channel==" + cid, "startDate": "2026-12-01",
              "endDate": now.strftime("%Y-%m-%d"), "metrics": "estimatedMinutesWatched", "dimensions": "day",
              "sort": "day"}), at)
        rows = probe.get("rows") or []
        last_day = rows[-1][0] if rows else None
        for vid in ids:
            v = vids.get(vid)
            if not v:
                continue
            pub_raw = v["snippet"].get("publishedAt") or ""
            dur = iso_dur(v["contentDetails"].get("duration"))
            if not pub_raw or dur < a.min_seconds:
                continue
            if pub_raw[:10] < a.since:
                continue
            pub = dt.datetime.fromisoformat(pub_raw.replace("Z", "+00:00"))
            win_start = (pub.astimezone(PT).date() + dt.timedelta(days=1)).isoformat()
            win_end = win_start  # one Pacific calendar day
            if not last_day or win_end > last_day:
                out.append((name, vid, "PENDING: window %s needs API data through %s, API has %s" % (win_start, win_end, last_day)))
                continue
            q = urllib.parse.urlencode({"ids": "channel==" + cid, "startDate": win_start, "endDate": win_end,
                                        "metrics": "estimatedMinutesWatched", "filters": "video==" + vid})
            rep = get(AN + "?" + q, at)
            rws = rep.get("rows") or []
            if not rws:
                # an empty answer is not zero views: keep it pending and say why
                out.append((name, vid, "PENDING: API answered with no row for %s (not zero)" % win_start))
                continue
            mins = sum(r[0] for r in rws)
            hours[vid] = {
                "channel": name, "published_at": pub_raw, "published_pacific": pub.astimezone(PT).isoformat(timespec="minutes"),
                "seconds": dur, "window_start": win_start, "window_end": win_end, "window_basis": BASIS,
                "minutes_watched": round(mins, 2), "hours_watched": round(mins / 60.0, 2),
                "read_at": now.isoformat(timespec="minutes"), "data_through": last_day,
            }
            out.append((name, vid, "%s: %.2f h on %s (%s)" % (pub_raw[:10], mins / 60.0, win_start, BASIS)))
    STATE.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for row in out:
        print(" | ".join(str(x) for x in row))
    print("read at %s Cairo; window basis: %s" % (now.isoformat(timespec="minutes"), BASIS))


if __name__ == "__main__":
    main()
