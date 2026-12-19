#!/usr/bin/env python3
"""Record what each new video did in its first 24 hours, per channel.

Marwan's question on 2026-12-19: which kind of topic holds attention on سكينة.
Views are the only signal the API gives cheaply, so every run records the views
of every video published in the last 48 hours together with its age. A video that
crosses 24h keeps its last reading under 24h as the first-day number.

  python3 tools/first_day_views.py            # record and print
  python3 tools/first_day_views.py --days 3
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


def token(refresh):
    data = urllib.parse.urlencode({"client_id": os.environ["WID"], "client_secret": os.environ["WSEC"],
                                   "refresh_token": refresh, "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen("https://oauth2.googleapis.com/token", data))["access_token"]


def api(t, path, params):
    url = "https://www.googleapis.com/youtube/v3/" + path + "?" + urllib.parse.urlencode(params)
    return json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + t})))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=2)
    a = ap.parse_args()
    now = dt.datetime.now(CAIRO)
    book = json.loads(STATE.read_text(encoding="utf-8")) if STATE.exists() else {}
    for ch, (tokfile, cid) in CH.items():
        t = token(json.loads(Path(tokfile).read_text(encoding="utf-8"))["refresh_token"])
        pl = api(t, "playlistItems", {"part": "contentDetails", "maxResults": 50, "playlistId": "UU" + cid[2:]})
        ids = [i["contentDetails"]["videoId"] for i in pl["items"]]
        cut = now - dt.timedelta(days=a.days)
        for x in api(t, "videos", {"part": "snippet,status,statistics", "id": ",".join(ids)})["items"]:
            if x["status"]["privacyStatus"] != "public":
                continue
            pub = dt.datetime.fromisoformat(x["snippet"]["publishedAt"].replace("Z", "+00:00")).astimezone(CAIRO)
            if pub < cut:
                continue
            age = (now - pub).total_seconds() / 3600.0
            views = int(x["statistics"].get("viewCount", 0))
            row = book.setdefault(x["id"], {"channel": ch, "title": x["snippet"]["title"], "published": pub.isoformat()})
            row["last"] = {"at": now.isoformat(timespec="minutes"), "age_h": round(age, 1), "views": views}
            if age <= 24:
                row["first_day"] = {"age_h": round(age, 1), "views": views}
            print("%-3s %-12s %5.1fh %5d %s" % (ch, x["id"], age, views, x["snippet"]["title"][:46]))
    STATE.write_text(json.dumps(book, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    print("recorded %d video(s) in state/first_day.json" % len(book))


if __name__ == "__main__":
    main()
