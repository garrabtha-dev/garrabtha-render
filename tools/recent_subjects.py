#!/usr/bin/env python3
"""List the titles a channel published in the last N days, newest first.

The queue is not a record of what a channel has done (see tools/reconcile_queue.py),
and the last-30-titles window stops covering the period once a channel posts more
than thirty videos inside it. This asks the API for a date window instead, so a
subject already used this week is visible before a package is built for it.

  python3 tools/recent_subjects.py --channel ez --days 7
  python3 tools/recent_subjects.py --channel gz --days 7 --words مكواة,غلاية
"""
import argparse, datetime as dt, json, os, re, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
CAIRO = ZoneInfo("Africa/Cairo")
CH = {
    "ez": ("/downloads/.keys/tokw_yt.json", "UCdu9fVNfhWCRkqsBrBGvefg"),
    "aw": ("/tmp/tok_aw.json", "UCXm8vdv9eljhySa9HjHPaOQ"),
    "gz": ("/downloads/.keys/tokw_gz.json", "UCUyFKrHzfTXHlo7dj-HFqjw"),
    "sk": ("/tmp/sk_token.json", "UCxC-3g835bzMyIvTZ5Ba-Ag"),
}


def token(refresh):
    data = urllib.parse.urlencode({"client_id": os.environ["WID"], "client_secret": os.environ["WSEC"],
                                   "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data))["access_token"]


def api(t, path, params):
    url = "https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(params)
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + t})))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True, choices=sorted(CH))
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--words", default="", help="comma-separated words to look for in the titles")
    a = ap.parse_args()
    tokfile, cid = CH[a.channel]
    t = token(json.loads(Path(tokfile).read_text(encoding="utf-8"))["refresh_token"])
    cut = dt.datetime.now(CAIRO) - dt.timedelta(days=a.days)
    ids, nxt = [], None
    while True:
        p = {"part": "contentDetails", "maxResults": 50, "playlistId": "UU" + cid[2:]}
        if nxt:
            p["pageToken"] = nxt
        r = api(t, "playlistItems", p)
        ids += [i["contentDetails"]["videoId"] for i in r["items"]]
        nxt = r.get("nextPageToken")
        if not nxt:
            break
    rows = []
    for i in range(0, len(ids), 50):
        for x in api(t, "videos", {"part": "snippet,status", "id": ",".join(ids[i:i + 50])})["items"]:
            when = dt.datetime.fromisoformat(x["snippet"]["publishedAt"].replace("Z", "+00:00")).astimezone(CAIRO)
            if when >= cut:
                rows.append((when, x["id"], x["status"]["privacyStatus"], x["snippet"]["title"]))
    rows.sort(reverse=True)
    words = [w.strip() for w in a.words.split(",") if w.strip()]
    for when, vid, priv, title in rows:
        mark = ""
        if words:
            mark = " <== " + ",".join(w for w in words if w in title) if any(w in title for w in words) else ""
        print("%s %-6s %-8s %s%s" % (when.strftime("%m-%d %H:%M"), priv, vid, title[:70], mark))
    print("-- %d video(s) in the last %d day(s) on %s" % (len(rows), a.days, a.channel))


if __name__ == "__main__":
    main()
