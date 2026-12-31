#!/usr/bin/env python3
"""Why did one Short travel and another not: traffic sources and video status.

Views alone cannot tell a distribution problem from a content one. For each
video this prints two things side by side:

  * the Analytics traffic sources (SHORTSFEED, BROWSE, SUGGESTED, ...) as views
    per source, so a Short that got zero Shorts-feed impressions is visible as a
    distribution fact and not an opinion;
  * the Data API status of the video: privacyStatus, madeForKids,
    containsSyntheticMedia, uploadStatus, the processing status with any warning
    or rejection, and the duration and aspect the player sees.

Both channels' numbers and statuses are read with that channel's own grant.

  python3 tools/short_traffic.py \
      --today "ez=YGJtikVX_T8,aw=gdUaqIWB4VY,gz=24vbvrmWyc8,sk=sQKfQNtywNk" \
      --yesterday "ez=jm0EluGa8BI,aw=codqFlczkJY,gz=Q2ai2kaDeYw,sk=r1pCjBj-iDU"
"""
import argparse
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from youtube_upload import access_token  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
CAIRO = ZoneInfo("Africa/Cairo")
CHANNELS = {
    "ez": ("ezaytekhtar", "UCdu9fVNfhWCRkqsBrBGvefg", "YT"),
    "aw": ("awelmarra-eg", "UCXm8vdv9eljhySa9HjHPaOQ", "AW"),
    "gz": ("ganyahziyada", "UCUyFKrHzfTXHlo7dj-HFqjw", "GZ"),
    "sk": ("sakina-egypt", "UCxC-3g835bzMyIvTZ5Ba-Ag", "SK"),
}


def get(url, token):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def channel_token(prefix):
    cid = os.environ.get(prefix + "_CLIENT_ID", "").strip()
    sec = os.environ.get(prefix + "_CLIENT_SECRET", "").strip()
    ref = os.environ.get(prefix + "_REFRESH_TOKEN", "").strip()
    if not (cid and sec and ref):
        return None, "no %s_* secrets here" % prefix
    saved = {k: os.environ.get("YT_" + k) for k in ("CLIENT_ID", "CLIENT_SECRET", "REFRESH_TOKEN")}
    os.environ.update({"YT_CLIENT_ID": cid, "YT_CLIENT_SECRET": sec, "YT_REFRESH_TOKEN": ref})
    try:
        tok = access_token()
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop("YT_" + k, None)
            else:
                os.environ["YT_" + k] = v
    return tok, (None if tok else "the refresh returned no token")


def video_status(vid, token):
    q = {"part": "status,processingDetails,contentDetails,statistics,snippet", "id": vid}
    try:
        body = get(API + "/videos?" + urllib.parse.urlencode(q), token)
    except urllib.error.HTTPError as e:
        return None, "videos.list HTTP %s" % e.code
    items = body.get("items") or []
    if not items:
        return None, "not found on this channel"
    it = items[0]
    st = it.get("status") or {}
    pd = it.get("processingDetails") or {}
    cd = it.get("contentDetails") or {}
    return {
        "privacy": st.get("privacyStatus"),
        "madeForKids": st.get("madeForKids"),
        "synthetic": st.get("containsSyntheticMedia"),
        "uploadStatus": st.get("uploadStatus"),
        "rejectionReason": st.get("rejectionReason"),
        "processing": pd.get("processingStatus"),
        "processing_warnings": (pd.get("processingProgress") or {}),
        "processing_failures": [w.get("reason") for w in (pd.get("processingFailureReason") or [])]
        if isinstance(pd.get("processingFailureReason"), list) else pd.get("processingFailureReason"),
        "duration": cd.get("duration"),
        "definition": cd.get("definition"),
        "caption": cd.get("caption"),
        "views": (it.get("statistics") or {}).get("viewCount"),
        "published": (it.get("snippet") or {}).get("publishedAt"),
        "title": (it.get("snippet") or {}).get("title"),
    }, None


def traffic(vid, channel, token, start, end):
    q = {"ids": "channel==" + channel, "startDate": start, "endDate": end,
         "metrics": "views", "dimensions": "insightTrafficSourceType",
         "filters": "video==" + vid, "sort": "-views"}
    try:
        body = get(ANALYTICS + "?" + urllib.parse.urlencode(q), token)
    except urllib.error.HTTPError as e:
        return None, "analytics HTTP %s" % e.code
    rows = body.get("rows") or []
    if not rows:
        return {}, None
    return {r[0]: int(r[1]) for r in rows}, None


def total_views(vid, channel, token, start, end):
    q = {"ids": "channel==" + channel, "startDate": start, "endDate": end,
         "metrics": "views", "filters": "video==" + vid}
    try:
        body = get(ANALYTICS + "?" + urllib.parse.urlencode(q), token)
    except urllib.error.HTTPError as e:
        return None, "analytics HTTP %s" % e.code
    rows = body.get("rows") or []
    return (int(rows[0][0]) if rows else 0), None


def parse(spec):
    out = {}
    for part in (spec or "").split(","):
        part = part.strip()
        if not part:
            continue
        k, _, v = part.partition("=")
        out[k.strip()] = v.strip()
    return out


def control(key, days=90):
    """Positive control: pick the biggest video on a channel and ask the same question.

    If a video with thousands of views also returns no traffic rows, then the
    per-video traffic query is broken and every "zero from Shorts feed" read off
    it is an artefact of the query, not a fact about distribution.
    """
    ch, channel_id, prefix = CHANNELS[key]
    tok, err = channel_token(prefix)
    if not tok:
        print("control %s: %s" % (key, err))
        return
    end = dt.datetime.now(CAIRO).date()
    start = end - dt.timedelta(days=days)
    q = {"ids": "channel==" + channel_id, "startDate": start.isoformat(),
         "endDate": end.isoformat(), "metrics": "views", "dimensions": "video",
         "sort": "-views", "maxResults": 3}
    try:
        body = get(ANALYTICS + "?" + urllib.parse.urlencode(q), tok)
    except urllib.error.HTTPError as e:
        print("control %s: analytics HTTP %s" % (key, e.code))
        return
    rows = body.get("rows") or []
    print("== control %s (%s..%s, top videos by views)" % (ch, start, end))
    if not rows:
        print("   no per-video rows at all on this channel")
        return
    for vid, views in rows:
        st, _ = video_status(vid, tok)
        print("   %s views=%s %s" % (vid, views, (st or {}).get("title", "")[:40]))
        tr, trerr = traffic(vid, channel_id, tok, start.isoformat(), end.isoformat())
        if trerr:
            print("      traffic: %s" % trerr)
        elif not tr:
            print("      traffic: NO ROWS for a video with %s views" % views)
        else:
            tot = sum(tr.values()) or 1
            print("      traffic: " + ", ".join(
                "%s %d (%.0f%%)" % (k, v, 100.0 * v / tot)
                for k, v in sorted(tr.items(), key=lambda kv: -kv[1])))


def probe(vid, channel, token, start, end):
    """Print the raw answer to three query shapes, so an empty table is explained."""
    shapes = [
        ("channel total, no filters", {"ids": "channel==" + channel, "startDate": start,
                                       "endDate": end, "metrics": "views"}),
        ("MINE total, no filters", {"ids": "channel==MINE", "startDate": start,
                                    "endDate": end, "metrics": "views"}),
        ("this video, views", {"ids": "channel==" + channel, "startDate": start,
                               "endDate": end, "metrics": "views",
                               "filters": "video==" + vid}),
        ("channel, dimensions=video", {"ids": "channel==" + channel, "startDate": start,
                                       "endDate": end, "metrics": "views",
                                       "dimensions": "video", "sort": "-views",
                                       "maxResults": 5}),
        ("this video, traffic", {"ids": "channel==" + channel, "startDate": start,
                                 "endDate": end, "metrics": "views",
                                 "dimensions": "insightTrafficSourceType",
                                 "filters": "video==" + vid}),
    ]
    for label, q in shapes:
        url = ANALYTICS + "?" + urllib.parse.urlencode(q)
        try:
            body = get(url, token)
            print("   probe %-26s -> rows=%s %s" % (label, len(body.get("rows") or []),
                                                    (body.get("rows") or [])[:3]))
        except urllib.error.HTTPError as e:
            print("   probe %-26s -> HTTP %s %s" % (label, e.code,
                                                    e.read().decode()[:200]))
        except Exception as e:
            print("   probe %-26s -> %s" % (label, e))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", default="", help="ez=ID,aw=ID,gz=ID,sk=ID")
    ap.add_argument("--yesterday", default="")
    ap.add_argument("--probe-ids", default="",
                    help="key=ID pairs to run the raw probe on, e.g. ez=ID,sk=ID")
    ap.add_argument("--probe-days", type=int, default=30)
    ap.add_argument("--mix", default="", help="channel-level traffic-source mix: comma list of ez,aw,gz,sk")
    ap.add_argument("--mix-days", type=int, default=90)
    ap.add_argument("--control", default="",
                    help="comma list of channel keys to run the positive control on: ez,aw,gz,sk")
    ap.add_argument("--probe", action="store_true",
                    help="print the raw Analytics answers for the first video of each day")
    a = ap.parse_args()
    if a.probe_ids:
        end = dt.datetime.now(CAIRO).date()
        start = end - dt.timedelta(days=a.probe_days)
        print("== probe window %s..%s" % (start, end))
        for pair in [x.strip() for x in a.probe_ids.split(",") if x.strip()]:
            key, _, vid = pair.partition("=")
            key, vid = key.strip(), vid.strip()
            if key not in CHANNELS:
                print("   %s: unknown channel key" % key)
                continue
            ch, channel_id, prefix = CHANNELS[key]
            tok, err = channel_token(prefix)
            if not tok:
                print("   %s %s: %s" % (key, vid, err))
                continue
            print("   %s %s (%s)" % (key, vid, ch))
            probe(vid, channel_id, tok, start.isoformat(), end.isoformat())
    if a.mix:
        end = dt.datetime.now(CAIRO).date()
        start = end - dt.timedelta(days=a.mix_days)
        print("== channel traffic mix %s..%s" % (start, end))
        for key in [k.strip() for k in a.mix.split(",") if k.strip()]:
            if key not in CHANNELS:
                print("   %s: unknown channel key" % key)
                continue
            ch, channel_id, prefix = CHANNELS[key]
            tok, err = channel_token(prefix)
            if not tok:
                print("   %s: %s" % (ch, err))
                continue
            q = {"ids": "channel==" + channel_id, "startDate": start.isoformat(),
                 "endDate": end.isoformat(), "metrics": "views",
                 "dimensions": "insightTrafficSourceType", "sort": "-views"}
            try:
                body = get(ANALYTICS + "?" + urllib.parse.urlencode(q), tok)
            except urllib.error.HTTPError as e:
                print("   %s: HTTP %s" % (ch, e.code))
                continue
            rows = body.get("rows") or []
            tot = sum(r[1] for r in rows) or 1
            print("   %-16s total=%d  %s" % (ch, tot, ", ".join(
                "%s %d (%.1f%%)" % (r[0], r[1], 100.0 * r[1] / tot) for r in rows)))
    if a.control:
        for key in [k.strip() for k in a.control.split(",") if k.strip()]:
            control(key)
        if not (a.today or a.yesterday):
            return
    if not (a.today and a.yesterday):
        if a.control or a.probe_ids or a.mix:
            return
        ap.error("--today and --yesterday are both needed unless --control/--probe-ids is used alone")
    today = dt.datetime.now(CAIRO).date()
    start = (today - dt.timedelta(days=14)).isoformat()
    end = today.isoformat()
    tokens = {}
    probed = False
    for label, spec in (("today", parse(a.today)), ("yesterday", parse(a.yesterday))):
        for key, vid in spec.items():
            ch, channel_id, prefix = CHANNELS[key]
            if prefix not in tokens:
                tokens[prefix] = channel_token(prefix)[0]
            tok = tokens[prefix]
            if not tok:
                print("%s %s %s: no token" % (label, key, vid))
                continue
            st, err = video_status(vid, tok)
            tv, terr = total_views(vid, channel_id, tok, start, end)
            tr, trerr = traffic(vid, channel_id, tok, start, end)
            print("== %s %s %s (%s)" % (label, key, vid, (st or {}).get("title", "")))
            if err:
                print("   status: %s" % err)
            else:
                print("   privacy=%s madeForKids=%s synthetic=%s upload=%s rejection=%s"
                      % (st["privacy"], st["madeForKids"], st["synthetic"],
                         st["uploadStatus"], st["rejectionReason"]))
                print("   processing=%s failures=%s duration=%s definition=%s published=%s"
                      % (st["processing"], st["processing_failures"], st["duration"],
                         st["definition"], st["published"]))
                print("   API views=%s" % st["views"])
            if terr:
                print("   analytics total: %s" % terr)
            else:
                print("   analytics views %s..%s = %s" % (start, end, tv))
            if a.probe and not probed:
                probe(vid, channel_id, tok, start, end)
                probed = True
            if trerr:
                print("   traffic: %s" % trerr)
            elif not tr:
                print("   traffic: no rows (Analytics has nothing for this video yet)")
            else:
                tot = sum(tr.values()) or 1
                parts = ", ".join("%s %d (%.0f%%)" % (k, v, 100.0 * v / tot)
                                  for k, v in sorted(tr.items(), key=lambda kv: -kv[1]))
                print("   traffic: %s" % parts)


if __name__ == "__main__":
    main()
