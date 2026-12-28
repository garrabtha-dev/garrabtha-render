#!/usr/bin/env python3
"""Long video or Short: which one earns more watch time, from Analytics itself.

Main, 2026-12-28: does the new long format (5-8 minutes) do something the Short on
the same channel does not? The number that matters for monetisation is watch hours
per video, not views, so this reads the Analytics API and writes every row it got.

What it reads, and what it does not claim:
  * views, estimatedMinutesWatched, averageViewDuration, averageViewPercentage,
    per video, from the YouTube Analytics API of the channel that owns the video;
  * the window is the video's own publication date to today - not lifetime (the API
    has no lifetime range) and not a normalised 24 hours. Each row carries its
    publish date so an older video's bigger number is read as age, not as quality;
  * private, unlisted and deleted ids are dropped: only a public video is in here;
  * a video with no Analytics row is written as PENDING, never as zero.

  python3 tools/shapes_analytics.py --since 2026-12-20
  python3 tools/shapes_analytics.py --since 2026-12-20 --json
"""
import argparse
import datetime as dt
import json
import os
import re
import statistics
import sys
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
AN = "https://youtubeanalytics.googleapis.com/v2/reports"
CHANNELS = ["ezaytekhtar", "awelmarra-eg", "ganyahziyada", "sakina-egypt"]
STATE = ROOT / "state" / "shapes_analytics.json"
SHORT_MAX = 65          # a Short is at most 60s; a little slack for the container
LONG_MIN = 300          # the long format starts at five minutes


def use_prefix(channel):
    path = ROOT / "channels" / ("%s.json" % channel)
    prefix = "YT_"
    if path.exists():
        prefix = json.loads(path.read_text(encoding="utf-8")).get("upload", {}).get("secret_prefix", "YT_")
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


def uploads(tok):
    ch = call(API + "/channels?part=contentDetails&mine=true", tok)["items"][0]
    return ch["contentDetails"]["relatedPlaylists"]["uploads"]


def channel_videos(tok, since):
    """Every video on the channel published on or after `since`, with its privacy."""
    up = uploads(tok)
    ids, page = [], None
    while True:
        url = API + "/playlistItems?" + urllib.parse.urlencode(
            {"part": "contentDetails", "playlistId": up, "maxResults": 50, **({"pageToken": page} if page else {})})
        rep = call(url, tok)
        got = [it["contentDetails"]["videoId"] for it in rep.get("items", [])]
        ids.extend(got)
        page = rep.get("nextPageToken")
        if not page or not got:
            break
        if len(ids) > 600:      # a channel with more than this needs a narrower window
            break
    out = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        url = API + "/videos?" + urllib.parse.urlencode(
            {"part": "snippet,contentDetails,status", "id": ",".join(chunk), "maxResults": 50})
        for v in call(url, tok).get("items", []):
            pub = (v["snippet"].get("publishedAt") or "")[:10]
            if pub < since:
                continue
            out[v["id"]] = {
                "id": v["id"],
                "title": v["snippet"].get("title") or "",
                "published_at": v["snippet"].get("publishedAt") or "",
                "seconds": seconds(v["contentDetails"].get("duration")),
                "privacy": (v.get("status") or {}).get("privacyStatus") or "",
            }
    return out


def analytics(tok, cid, since, today, ids):
    if not ids:
        return {}
    q = urllib.parse.urlencode({
        "ids": "channel==" + cid,
        "startDate": since, "endDate": today,
        "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage",
        "dimensions": "video",
        "filters": "video==" + ",".join(ids),
        "maxResults": 200,
    })
    rep = call(AN + "?" + q, tok)
    cols = [c["name"] for c in rep.get("columnHeaders", [])]
    out = {}
    for row in rep.get("rows") or []:
        d = dict(zip(cols, row))
        out[d.get("video")] = d
    return out


IMPRESSION_METRICS = [
    ("impressions,impressionsClickThroughRate", "impressions", "impressionsClickThroughRate"),
    ("videoThumbnailImpressions,videoThumbnailImpressionsClickRate",
     "videoThumbnailImpressions", "videoThumbnailImpressionsClickRate"),
]


def impressions(tok, cid, since, today, ids):
    """Impressions and click-through rate, whatever this API version calls them.

    The two names have both been in the API at different times; asking for the
    wrong one is an HTTP 400, not an empty answer, so the caller learns which
    name worked instead of reading a silent zero (main, 2026-12-28: impressions
    near zero means nobody was shown the video; impressions with a near-zero CTR
    means the thumbnail and title are the problem).
    """
    if not ids:
        return {}, None
    for metrics, imp_key, ctr_key in IMPRESSION_METRICS:
        q = urllib.parse.urlencode({
            "ids": "channel==" + cid,
            "startDate": since, "endDate": today,
            "metrics": metrics, "dimensions": "video",
            "filters": "video==" + ",".join(ids), "maxResults": 200,
        })
        try:
            rep = call(AN + "?" + q, tok)
        except Exception:
            continue
        cols = [c["name"] for c in rep.get("columnHeaders", [])]
        out = {}
        for row in rep.get("rows") or []:
            d = dict(zip(cols, row))
            out[d.get("video")] = {"impressions": int(d.get(imp_key) or 0),
                                   "impressions_ctr": round(float(d.get(ctr_key) or 0), 2)}
        return out, metrics
    return {}, None


REP = "https://youtubereporting.googleapis.com/v1"
REACH_REPORT = "channel_reach_basic_a1"


def traffic_by_source(tok, cid, since, today, ids):
    """Where the views came from, per video.

    The Analytics API has no impressions, so this is the closest honest answer to
    "is YouTube showing the video at all": a video that is being surfaced gets
    views from browse, suggested and search; a video nobody is shown gets only
    channel-page and direct views. Dimensions: video + insightTrafficSourceType.
    """
    if not ids:
        return {}
    q = urllib.parse.urlencode({
        "ids": "channel==" + cid, "startDate": since, "endDate": today,
        "metrics": "views", "dimensions": "video,insightTrafficSourceType",
        "filters": "video==" + ",".join(ids), "maxResults": 200,
    })
    try:
        rep = call(AN + "?" + q, tok)
    except Exception as exc:
        return {"_error": str(exc)}
    cols = [c["name"] for c in rep.get("columnHeaders", [])]
    out = {}
    for row in rep.get("rows") or []:
        d = dict(zip(cols, row))
        out.setdefault(d.get("video"), {})[d.get("insightTrafficSourceType") or "?"] = int(d.get("views") or 0)
    return out


def reach_job(tok):
    """Make sure the Reporting API reach job exists, and say what it can give today.

    Impressions and thumbnail click-through rate are not in the YouTube Analytics
    API at all (reports.query rejects them), only in the Reporting API's reach
    reports. A new job's first daily file can take up to 48 hours, so this records
    the job and its state instead of pretending a number exists tonight.
    """
    try:
        jobs = call(REP + "/jobs", tok).get("jobs", [])
    except Exception as exc:
        return {"state": "error", "detail": str(exc)}
    job = next((j for j in jobs if j.get("reportTypeId") == REACH_REPORT), None)
    created = False
    if not job:
        body = json.dumps({"reportTypeId": REACH_REPORT, "name": "reach basic"}).encode()
        req = urllib.request.Request(REP + "/jobs", data=body,
                                     headers={"Authorization": "Bearer " + tok,
                                              "Content-Type": "application/json"})
        try:
            job = json.load(urllib.request.urlopen(req, timeout=60))
            created = True
        except Exception as exc:
            return {"state": "error", "detail": "create failed: %s" % exc}
    try:
        reps = call(REP + "/jobs/%s/reports" % job["id"], tok).get("reports", [])
    except Exception as exc:
        return {"state": "job_exists", "job_id": job.get("id"), "created": created,
                "detail": "no reports readable yet: %s" % exc}
    return {"state": "reports" if reps else "job_exists", "job_id": job.get("id"),
            "created": created, "reports": len(reps),
            "latest": (reps[-1].get("startTime") if reps else None),
            "note": "impressions and thumbnail CTR live here, not in the Analytics API; "
                    "a new job's first daily file can take up to 48 hours"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default="2026-12-20")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    rows, pending, errors = [], [], []
    metric_names = set()
    reach = {}
    for ch in CHANNELS:
        prefix = use_prefix(ch)
        try:
            tok = token()
            if not tok:
                errors.append("%s: no access token (prefix %s)" % (ch, prefix))
                continue
            vids = channel_videos(tok, a.since)
            cid = call(API + "/channels?part=id&mine=true", tok)["items"][0]["id"]
            public = {k: v for k, v in vids.items() if v["privacy"] == "public"}
            stats = analytics(tok, cid, a.since, today, list(public))
            imps, imps_metric = impressions(tok, cid, a.since, today, list(public))
            traffic = traffic_by_source(tok, cid, a.since, today, list(public))
            reach[ch] = reach_job(tok)
            if imps_metric:
                metric_names.add(imps_metric)
            for vid, v in public.items():
                s = stats.get(vid)
                if not s:
                    pending.append({"channel": ch, "id": vid, "published_at": v["published_at"],
                                    "seconds": v["seconds"], "why": "no Analytics row (not zero)"})
                    continue
                mins = float(s.get("estimatedMinutesWatched") or 0)
                rows.append({
                    "channel": ch, "id": vid, "title": v["title"],
                    "published_at": v["published_at"], "seconds": v["seconds"],
                    "shape": "short" if v["seconds"] <= SHORT_MAX else ("long" if v["seconds"] >= LONG_MIN else "mid"),
                    "views": int(s.get("views") or 0),
                    "minutes_watched": round(mins, 2), "hours_watched": round(mins / 60.0, 2),
                    "avg_view_seconds": round(float(s.get("averageViewDuration") or 0), 1),
                    "avg_view_percent": round(float(s.get("averageViewPercentage") or 0), 1),
                    "impressions": (imps.get(vid) or {}).get("impressions", 0),
                    "impressions_ctr": (imps.get(vid) or {}).get("impressions_ctr", 0.0),
                    "has_impressions_row": vid in imps,
                    "traffic": traffic.get(vid, {}),
                    "views_from_surfaces": sum(v for k, v in (traffic.get(vid) or {}).items()
                                               if k in ("YT_SEARCH", "RELATED_VIDEO", "BROWSE",
                                                        "SHORTS_FEED", "SUGGESTED", "PLAYLIST",
                                                        "NOTIFICATION", "SUBSCRIBER")),
                })
        except Exception as exc:
            errors.append("%s: %s: %s" % (ch, type(exc).__name__, exc))

    rows.sort(key=lambda r: (r["channel"], r["published_at"]))
    summary = {}
    for shape in ("long", "short", "mid"):
        sel = [r for r in rows if r["shape"] == shape]
        if not sel:
            summary[shape] = {"n": 0}
            continue
        summary[shape] = {
            "n": len(sel),
            "views_median": statistics.median([r["views"] for r in sel]),
            "hours_median": round(statistics.median([r["hours_watched"] for r in sel]), 2),
            "hours_total": round(sum(r["hours_watched"] for r in sel), 2),
            "avg_view_seconds_median": statistics.median([r["avg_view_seconds"] for r in sel]),
            "avg_view_percent_median": statistics.median([r["avg_view_percent"] for r in sel]),
            "impressions_median": statistics.median([r["impressions"] for r in sel]),
            "impressions_total": sum(r["impressions"] for r in sel),
            "ctr_median": round(statistics.median([r["impressions_ctr"] for r in sel]), 2),
            "with_impressions_row": sum(1 for r in sel if r["has_impressions_row"]),
        }
    payload = {"impressions_metric_used": sorted(metric_names),
               "window": {"from": a.since, "to": today,
                          "basis": "each video's own publication date to today, from YouTube Analytics; not lifetime, not a normalised 24h"},
               "reach_reports": reach,
               "rows": rows, "summary": summary, "pending": pending, "errors": errors,
               "read_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="minutes")}
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    if a.json:
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return 0
    print("window %s -> %s (%s)" % (a.since, today, payload["window"]["basis"]))
    print("impressions metric: %s" % (", ".join(sorted(metric_names)) or "none answered"))
    print("%-12s %-5s %-10s %6s %7s %7s %7s %7s %8s %7s" % (
        "channel", "shape", "published", "secs", "views", "hours", "avg_s", "avg_%", "impr", "ctr%"))
    for r in rows:
        print("%-12s %-5s %-10s %6d %7d %7.2f %7.1f %7.1f %8d %7.2f" % (
            r["channel"], r["shape"], r["published_at"][:10], r["seconds"], r["views"],
            r["hours_watched"], r["avg_view_seconds"], r["avg_view_percent"],
            r["impressions"], r["impressions_ctr"]))
    print()
    for shape, s in summary.items():
        if s.get("n"):
            print("%s: n=%d median views=%.0f median hours=%.2f total hours=%.2f median avg_view=%.0fs median avg_view%%=%.1f"
                  % (shape, s["n"], s["views_median"], s["hours_median"], s["hours_total"],
                     s["avg_view_seconds_median"], s["avg_view_percent_median"]))
        else:
            print("%s: no rows" % shape)
    for p in pending:
        print("PENDING %s %s (%s)" % (p["channel"], p["id"], p["why"]))
    for ch, r in reach.items():
        print("REACH %s: %s (job %s, reports %s)" % (ch, r.get("state"), r.get("job_id"), r.get("reports")))
    for e in errors:
        print("ERROR %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
