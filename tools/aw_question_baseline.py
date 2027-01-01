#!/usr/bin/env python3
"""Freeze the baseline for the awelmarra-eg one-question test.

Main, 2026-12-26, before the sample grows: the baseline is awelmarra-eg's own
VERTICAL Shorts published before 2026-12-25, measured at their first 48 hours.
The definition is written to state/aw_question_baseline.json once and is not
changed afterwards - changing it after the experiment Shorts land would let the
comparison pick whichever reading flatters the test.

Two things decide the shape of this file.

1. A rolling 48-hour window is not exposed by YouTube Analytics: it aggregates by
   Pacific calendar day (tools/first_day_hours.py, main's review 2026-12-20). So
   the frozen metric is views in the first two Pacific days - the Pacific date a
   video was published on, plus the next one. For the 16:00Z slot that window is
   about 40 hours. It is named in every row instead of being called "48 hours".

2. The Data API's viewCount sampled inside a 44-56h window (tools/views_at_48h.py)
   is a real ~48h number, but it can only be taken forward: no such sample exists
   for the videos published before the sampler started. It stays the second
   instrument and a cross-check, never the baseline.

A video enters the baseline only when it is served as a Short (200 on
/shorts/<id>, not 303), runs 60 seconds or less, is not hidden, and was published
before 2026-12-25 00:00 Cairo. A video whose second Pacific day has no Analytics
data yet is PENDING, never zero.

  python3 tools/aw_question_baseline.py            # print, change nothing
  python3 tools/aw_question_baseline.py --write    # write state/aw_question_baseline.json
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
CHANNEL = "UCXm8vdv9eljhySa9HjHPaOQ"
CHANNEL_NAME = "awelmarra-eg"
CAIRO = ZoneInfo("Africa/Cairo")
PT = ZoneInfo("America/Los_Angeles")
STATE = ROOT / "state" / "aw_question_baseline.json"
SAMPLES = ROOT / "state" / "views_48h.json"
CUTOFF = dt.datetime(2026, 12, 25, 0, 0, tzinfo=CAIRO)
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/120.0.0.0 Safari/537.36")


def token():
    for k in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN"):
        v = os.environ.get("AW_" + k, "").strip()
        if v:
            os.environ["YT_" + k] = v
    return access_token()


def get_json(url, tok):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", "replace")[:400]
        raise RuntimeError("HTTP %s on %s\n%s" % (e.code, url, detail))


def uploads_playlist(tok):
    """Ask the channel for its own uploads playlist instead of assuming UU+rest."""
    q = {"part": "contentDetails", "id": CHANNEL}
    body = get_json(API + "/channels?" + urllib.parse.urlencode(q), tok)
    items = body.get("items") or []
    if items:
        return items[0]["contentDetails"]["relatedPlaylists"]["uploads"]
    return "UU" + CHANNEL[2:]


def upload_ids(tok):
    """The uploads playlist, and a search.list fallback if that call is refused."""
    playlist = uploads_playlist(tok)
    print("uploads playlist: %s" % playlist)
    ids, page = [], None
    try:
        while True:
            # part=snippet, the same call tools/views_at_48h.py makes; part=contentDetails
            # on this endpoint answers 400 Invalid Value for this channel (2026-12-26).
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
    except RuntimeError as e:
        print("playlistItems refused, falling back to search.list:\n%s" % e)
    ids, page = [], None
    while True:
        p = {"part": "snippet", "channelId": CHANNEL, "type": "video",
             "order": "date", "maxResults": 50}
        if page:
            p["pageToken"] = page
        body = get_json(API + "/search?" + urllib.parse.urlencode(p), tok)
        ids += [i["id"]["videoId"] for i in body.get("items", [])]
        page = body.get("nextPageToken")
        if not page:
            return ids


def seconds(iso):
    """PT1M30S -> 90. Zero when the field is missing."""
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
        q = {"part": "snippet,contentDetails,status", "id": ",".join(ids[i:i + 50])}
        body = get_json(API + "/videos?" + urllib.parse.urlencode(q), tok)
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
    """200 = YouTube serves it as a Short. 303 = it does not. Retry 429/5xx once."""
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
        q = {
            "ids": "channel==MINE",
            "startDate": start,
            "endDate": end,
            "metrics": "views",
            "dimensions": "video,day",
            "filters": "video==" + ",".join(ids[i:i + 20]),
        }
        body = get_json(ANALYTICS + "?" + urllib.parse.urlencode(q), tok)
        rows += body.get("rows", [])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    # The experiment sample is measured with the same code path as the baseline -
    # same 200-on-/shorts filter, same <=60s rule, same d0+d1 Pacific metric - but
    # over a window instead of "before the cutoff", and it never touches the frozen
    # baseline file. main, 2027-01-01: read the sample, do not rewrite the baseline.
    ap.add_argument("--sample", action="store_true",
                    help="measure Shorts published in [--sample-start, --sample-end) with the "
                         "baseline's metric, into state/aw_question_sample.json")
    ap.add_argument("--sample-start", default="2026-12-25T00:00:00")
    ap.add_argument("--sample-end", default="2027-01-01T00:00:00")
    a = ap.parse_args()
    lo = (dt.datetime.fromisoformat(a.sample_start).replace(tzinfo=CAIRO) if a.sample
          else CUTOFF)
    hi = (dt.datetime.fromisoformat(a.sample_end).replace(tzinfo=CAIRO) if a.sample
          else None)

    tok = token()
    ids = upload_ids(tok)
    det = details(ids, tok)

    candidates, hidden = [], 0
    for vid, d in det.items():
        if d["privacy"] == "private":
            hidden += 1
            continue
        pub = dt.datetime.fromisoformat(d["published"].replace("Z", "+00:00"))
        if pub < lo:
            continue
        if hi is not None and pub >= hi:
            continue
        if d["seconds"] > 60:
            continue
        candidates.append((vid, pub))

    served, horizontal = [], []
    for vid, pub in sorted(candidates, key=lambda x: x[1]):
        code = shorts_status(vid)
        (served if code == 200 else horizontal).append(
            {"id": vid, "shorts_status": code, "published": pub.isoformat()})

    served_ids = [r["id"] for r in served]
    if not served_ids:
        print("no vertical Shorts in the %s window - nothing to measure"
              % ("sample" if a.sample else "pre-cutoff"))
        return 1

    today_pt = dt.datetime.now(PT).date()
    start = min(dt.datetime.fromisoformat(r["published"]).astimezone(PT).date()
                for r in served).isoformat()
    rows = analytics_rows(tok, start, today_pt.isoformat(), served_ids)
    by_video, last_day = {}, None
    for vid, day, views in rows:
        by_video.setdefault(vid, {})[day] = int(views)
        if last_day is None or day > last_day:
            last_day = day
    if last_day is None:
        print("Analytics returned no rows for the window %s..%s" % (start, today_pt))
        return 1

    done, pending = [], []
    for r in served:
        vid = r["id"]
        d = det[vid]
        pub = dt.datetime.fromisoformat(r["published"]).astimezone(PT)
        d0 = pub.date()
        d1 = d0 + dt.timedelta(days=1)
        row = {
            "id": vid,
            "title": d["title"],
            "published": d["published"],
            "publish_pacific_date": d0.isoformat(),
            "seconds": d["seconds"],
            "privacy": d["privacy"],
            "window": [d0.isoformat(), d1.isoformat()],
        }
        if d1.isoformat() > last_day:
            row["status"] = "PENDING"
            row["reason"] = "second Pacific day not in Analytics yet (last day %s)" % last_day
            pending.append(row)
            continue
        days = by_video.get(vid, {})
        row["views_d1d2"] = sum(days.get(x.isoformat(), 0) for x in (d0, d1))
        row["day_views"] = {x.isoformat(): days.get(x.isoformat(), 0) for x in (d0, d1)}
        row["status"] = "DONE"
        done.append(row)

    vals = [r["views_d1d2"] for r in done]
    over100 = sum(1 for v in vals if v > 100)
    summary = {
        "n": len(vals),
        "median": statistics.median(vals) if vals else None,
        "over_100": over100,
        "pct_over_100": round(100.0 * over100 / len(vals), 1) if vals else None,
        "min": min(vals) if vals else None,
        "max": max(vals) if vals else None,
        "mean": round(statistics.mean(vals), 1) if vals else None,
    }

    samples = {}
    if SAMPLES.exists():
        try:
            book = json.loads(SAMPLES.read_text(encoding="utf-8"))
        except Exception:
            book = {}
        for vid in served_ids:
            if vid in book:
                samples[vid] = {"views": book[vid].get("views"), "age_h": book[vid].get("age_h"),
                                "at": book[vid].get("at")}

    if a.sample:
        sample_out = {
            "id": "aw-question-sample",
            "measured_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "channel": CHANNEL_NAME,
            "window_cairo": [lo.isoformat(), hi.isoformat() if hi else None],
            "metric": "views_d1d2 = YouTube Analytics views on the publication Pacific date plus the next Pacific date (the frozen baseline's metric, unchanged)",
            "baseline_file_untouched": "state/aw_question_baseline.json",
            "sample_size_rule": "if the sample is about 14 Shorts this reading is directional, not conclusive",
            "comparison": "share over 100 views AND median, both; the mean is not the measure",
            "analytics_last_day": last_day,
            "counts": {
                "uploads_seen": len(ids),
                "hidden_private_excluded": hidden,
                "candidates_in_window_60s_or_less": len(candidates),
                "vertical_shorts": len(served),
                "horizontal_or_not_served_as_short": len(horizontal),
                "measured": len(done),
                "pending": len(pending),
            },
            "summary": summary,
            "rows": sorted(done, key=lambda r: r["views_d1d2"], reverse=True),
            "pending_rows": pending,
        }
        path = ROOT / "state" / "aw_question_sample.json"
        path.write_text(json.dumps(sample_out, ensure_ascii=False, indent=1) + "\n",
                        encoding="utf-8")
        print(json.dumps({"counts": sample_out["counts"], "summary": summary},
                         ensure_ascii=False))
        for r in sample_out["rows"]:
            print("%-12s %4d  %s" % (r["id"], r["views_d1d2"], r["title"][:60]))
        for r in pending:
            print("%-12s PENDING %s" % (r["id"], r["title"][:50]))
        print("wrote %s" % path)
        return 0

    out = {
        "id": "aw-question-baseline-2026-12-26",
        "frozen_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "frozen_by": "main, 2026-12-26: define the baseline now, before the sample grows; do not change it after",
        "channel": CHANNEL_NAME,
        "channel_id": CHANNEL,
        "rule": "This definition is fixed. Changing it after the experiment Shorts land would let the comparison pick its own answer.",
        "metric": "views_d1d2 = YouTube Analytics views on the publication Pacific date plus the next Pacific date",
        "window_note": "Analytics aggregates by Pacific calendar day, so a rolling 48h window does not exist. For the 16:00Z slot this window is about 40 hours; it is named, not called '48 hours'.",
        "secondary_instrument": {
            "what": "Data API viewCount sampled once inside the 44-56h age window (state/views_48h.json)",
            "why_not_the_baseline": "it can only be taken forward; no such sample exists for Shorts published before 2026-12-25",
            "use": "cross-check on the experiment Shorts only",
        },
        "inclusion": {
            "served_as_short": "HTTP 200 on https://www.youtube.com/shorts/<id> (303 = not served as a Short)",
            "max_seconds": 60,
            "published_before_cairo": CUTOFF.isoformat(),
            "privacy": "not private (hidden videos are counted, not measured)",
        },
        "sample_size_rule": "A week is small: if the experiment ends with about 14 Shorts, the 2027-01-01 reading is directional, not conclusive. Either extend to 30 Shorts or say 'directional' - never present it as one settled number.",
        "comparison": "share over 100 views AND median, both. The mean is not the measure here: aw Shorts run from 0 to 600+.",
        "analytics_last_day": last_day,
        "counts": {
            "uploads_seen": len(ids),
            "hidden_private_excluded": hidden,
            "candidates_before_cutoff_60s_or_less": len(candidates),
            "vertical_shorts": len(served),
            "horizontal_or_not_served_as_short": len(horizontal),
            "measured": len(done),
            "pending": len(pending),
        },
        "summary": summary,
        "cross_check_48h_samples": samples,
        "videos": sorted(done + pending, key=lambda r: r["published"]),
        "excluded_not_served_as_short": [
            {"id": r["id"], "shorts_status": r["shorts_status"], "published": r["published"],
             "title": det[r["id"]]["title"], "seconds": det[r["id"]]["seconds"]}
            for r in sorted(horizontal, key=lambda x: x["published"])
        ],
    }

    print("baseline frozen at %s" % out["frozen_at"])
    print("vertical Shorts before the cutoff: %d (horizontal/not served: %d, pending: %d)"
          % (len(served), len(horizontal), len(pending)))
    print("measured: n=%s median=%s over_100=%s (%s%%) min=%s max=%s"
          % (summary["n"], summary["median"], summary["over_100"],
             summary["pct_over_100"], summary["min"], summary["max"]))
    print("Analytics last day: %s" % last_day)

    if a.write:
        STATE.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("wrote %s" % STATE.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except RuntimeError as e:
        print(str(e))
        sys.exit(1)
