#!/usr/bin/env python3
"""The control for the aw one-question test: the same measurement on a channel
that did not change its package.

main, 2027-01-02: aw changed its Short package on 2026-12-25 and ez/gz did not.
So the same metric - views on the publication Pacific date plus the next one,
for vertical Shorts of 60 seconds or less that answer 200 on /shorts/<id> - has
to be run on ez and gz over the same two windows. If all three move together the
movement is not the package; if aw moves and the controls do not, the package
has a claim.

Nothing here touches state/aw_question_baseline.json or state/aw_question_sample.json.
The result goes to state/shorts_control.json, one row per channel and window.

  python3 tools/shorts_control.py --channel ezaytekhtar --channel-id UCdu9fVNfhWCRkqsBrBGvefg --prefix YT_ --write
"""
import argparse
import datetime as dt
import json
import os
import statistics
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
from youtube_upload import access_token  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
CAIRO = ZoneInfo("Africa/Cairo")
PT = ZoneInfo("America/Los_Angeles")
CUTOFF = dt.datetime(2026, 12, 25, 0, 0, tzinfo=CAIRO)
WINDOW_END = dt.datetime(2027, 1, 1, 0, 0, tzinfo=CAIRO)
OUT = ROOT / "state" / "shorts_control.json"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120.0.0.0 Safari/537.36")


def token(prefix):
    for k in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"):
        v = os.environ.get(prefix + k, "").strip()
        if v:
            os.environ["YT_" + k] = v
    return access_token()


def get_json(url, tok):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError("HTTP %s on %s\n%s" % (e.code, url, e.read().decode("utf-8", "replace")[:300]))


def uploads_playlist(channel, tok):
    body = get_json(API + "/channels?" + urllib.parse.urlencode(
        {"part": "contentDetails", "id": channel}), tok)
    items = body.get("items") or []
    if items:
        return items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    return "UU" + channel[2:]


def upload_ids(channel, tok):
    playlist = uploads_playlist(channel, tok)
    ids, page = [], None
    while True:
        p = {"part": "snippet", "playlistId": playlist, "maxResults": 50}
        if page:
            p["pageToken"] = page
        body = get_json(API + "/playlistItems?" + urllib.parse.urlencode(p), tok)
        for it in body.get("items", []):
            vid = ((it.get("snippet") or {}).get("resourceId") or {}).get("videoId")
            if vid:
                ids.append(vid)
        page = body.get("nextPageToken")
        if not page:
            return ids


def seconds(iso):
    if not iso or not iso.startswith("PT"):
        return 0
    n, out, cur = iso[2:], 0, ""
    for ch in n:
        if ch.isdigit():
            cur += ch
        elif ch in "HMS" and cur:
            out += int(cur) * {"H": 3600, "M": 60, "S": 1}[ch]
            cur = ""
    return out


def details(ids, tok):
    out = {}
    for i in range(0, len(ids), 50):
        body = get_json(API + "/videos?" + urllib.parse.urlencode(
            {"part": "snippet,contentDetails,status", "id": ",".join(ids[i:i + 50])}), tok)
        for v in body.get("items", []):
            out[v["id"]] = {
                "title": v["snippet"].get("title", ""),
                "published": v["snippet"].get("publishedAt", ""),
                "seconds": seconds(v.get("contentDetails", {}).get("duration", "")),
                "privacy": v.get("status", {}).get("privacyStatus", ""),
            }
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def shorts_status(vid):
    for attempt in (1, 2):
        try:
            req = urllib.request.Request("https://www.youtube.com/shorts/" + vid,
                                         headers={"User-Agent": UA})
            with _OPENER.open(req, timeout=30) as r:
                return r.status
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and attempt == 1:
                continue
            return e.code
        except Exception:
            if attempt == 1:
                continue
            return 0
    return 0


def analytics_rows(tok, start, end, ids):
    rows = []
    for i in range(0, len(ids), 20):
        q = {"ids": "channel==MINE", "startDate": start, "endDate": end, "metrics": "views",
             "dimensions": "video,day", "filters": "video==" + ",".join(ids[i:i + 20])}
        rows += get_json(ANALYTICS + "?" + urllib.parse.urlencode(q), tok).get("rows", [])
    return rows


def summarise(rows):
    vals = [r["views_d1d2"] for r in rows]
    over = sum(1 for v in vals if v > 100)
    return {"n": len(vals), "median": statistics.median(vals) if vals else None,
            "over_100": over,
            "pct_over_100": round(100.0 * over / len(vals), 1) if vals else None,
            "min": min(vals) if vals else None, "max": max(vals) if vals else None}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--channel-id", required=True)
    ap.add_argument("--prefix", required=True)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()

    tok = token(a.prefix)
    ids = upload_ids(a.channel_id, tok)
    det = details(ids, tok)

    hidden = 0
    cands = []
    for vid, d in det.items():
        if d["privacy"] == "private":
            hidden += 1
            continue
        if d["seconds"] > 60:
            continue
        pub = dt.datetime.fromisoformat(d["published"].replace("Z", "+00:00"))
        cands.append((vid, pub))

    served, not_served = [], []
    for vid, pub in sorted(cands, key=lambda x: x[1]):
        code = shorts_status(vid)
        (served if code == 200 else not_served).append({"id": vid, "published": pub.isoformat(), "code": code})

    served_ids = [r["id"] for r in served]
    if not served_ids:
        print("no vertical Shorts at all on %s" % a.channel)
        return 1

    today_pt = dt.datetime.now(PT).date()
    start = min(dt.datetime.fromisoformat(r["published"]).astimezone(PT).date() for r in served).isoformat()
    rows = analytics_rows(tok, start, today_pt.isoformat(), served_ids)
    by_video, last_day = {}, None
    for vid, day, views in rows:
        by_video.setdefault(vid, {})[day] = int(views)
        if last_day is None or day > last_day:
            last_day = day

    windows = {"before_cutoff": [], "after_cutoff": []}
    pending = {"before_cutoff": 0, "after_cutoff": 0}
    for r in served:
        vid = r["id"]
        pub = dt.datetime.fromisoformat(r["published"]).astimezone(PT)
        d0, d1 = pub.date(), pub.date() + dt.timedelta(days=1)
        key = "before_cutoff" if dt.datetime.fromisoformat(r["published"]) < CUTOFF else "after_cutoff"
        if key == "after_cutoff" and dt.datetime.fromisoformat(r["published"]) >= WINDOW_END:
            continue
        row = {"id": vid, "title": det[vid]["title"], "published": det[vid]["published"],
               "pacific_date": d0.isoformat(), "seconds": det[vid]["seconds"]}
        if d1.isoformat() > last_day:
            pending[key] += 1
            row["status"] = "PENDING"
        else:
            days = by_video.get(vid, {})
            row["views_d1d2"] = sum(days.get(x.isoformat(), 0) for x in (d0, d1))
            row["status"] = "DONE"
            windows[key].append(row)

    out = {"channel": a.channel, "channel_id": a.channel_id,
           "measured_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "metric": "views on the publication Pacific date plus the next Pacific date (the aw test's metric, unchanged)",
           "cutoff_cairo": CUTOFF.isoformat(), "window_end_cairo": WINDOW_END.isoformat(),
           "analytics_last_day": last_day,
           "counts": {"uploads_seen": len(ids), "hidden_private": hidden,
                      "candidates_60s_or_less": len(cands), "vertical_shorts": len(served),
                      "not_served_as_short": len(not_served),
                      "before_cutoff_n": len(windows["before_cutoff"]),
                      "after_cutoff_n": len(windows["after_cutoff"]),
                      "before_pending": pending["before_cutoff"],
                      "after_pending": pending["after_cutoff"]},
           "summary": {k: summarise(v) for k, v in windows.items()},
           "rows": windows, "not_served": not_served}

    print(json.dumps({"channel": a.channel, "counts": out["counts"], "summary": out["summary"]},
                     ensure_ascii=False))
    if a.write:
        book = {}
        if OUT.exists():
            try:
                book = json.loads(OUT.read_text(encoding="utf-8"))
            except Exception:
                book = {}
        book.setdefault("_note", "The control for the aw one-question test (main, 2027-01-02): the same metric on channels that did not change their Short package.")
        book.setdefault("channels", {})
        book["channels"][a.channel] = out
        OUT.write_text(json.dumps(book, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("wrote %s" % OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
