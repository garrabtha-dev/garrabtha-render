#!/usr/bin/env python3
"""The numbers a report needs: subscribers, views, watch hours, per channel.

Nothing here reads the queue. Subscribers and per-video views come from the Data
API; watch hours come from the Analytics API (estimatedMinutesWatched), which
needs the yt-analytics.readonly scope on the channel's grant. When a scope is
missing this prints that it is missing and carries on, so one channel's gap does
not empty the report.

Writes state/numbers.json (the shape tools/nightly_report.py reads) and prints a
summary. Each channel is read with its own secrets:

  EZ_CLIENT_ID/EZ_CLIENT_SECRET/EZ_REFRESH_TOKEN
  AW_...  GZ_...  SK_...

  python3 tools/channel_numbers.py
  python3 tools/channel_numbers.py --date 2026-12-21 --out state/numbers.json
"""
import argparse, datetime as dt, json, os, sys, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from youtube_upload import access_token  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"
ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
CAIRO = ZoneInfo("Africa/Cairo")
CHANNELS = [
    ("ezaytekhtar", "UCdu9fVNfhWCRkqsBrBGvefg", "YT"),
    ("awelmarra-eg", "UCXm8vdv9eljhySa9HjHPaOQ", "AW"),
    ("ganyahziyada", "UCUyFKrHzfTXHlo7dj-HFqjw", "GZ"),
    ("sakina-egypt", "UCxC-3g835bzMyIvTZ5Ba-Ag", "SK"),
]


def get(url, token):
    # Count the read before it happens: the report's quota line is only honest if
    # the nightly number reads are in the meter too (they were not, 2026-12-22).
    try:
        import api_meter
        path = urllib.parse.urlparse(url).path
        if path.startswith("/youtube/v3/"):
            api_meter.record(path[len("/youtube/v3/"):].split("/")[0], "list",
                             source="channel_numbers")
    except Exception:
        pass
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def channel_token(prefix):
    """access_token() reads YT_*; point them at this channel's secrets for one call."""
    cid = os.environ.get(prefix + "_CLIENT_ID", "").strip()
    sec = os.environ.get(prefix + "_CLIENT_SECRET", "").strip()
    ref = os.environ.get(prefix + "_REFRESH_TOKEN", "").strip()
    if not (cid and sec and ref):
        return None, "no %s_* secrets in this environment" % prefix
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
    return tok, (None if tok else "the refresh did not return a token")


def uploads(channel, token):
    ids, page = [], None
    while True:
        p = {"part": "contentDetails", "playlistId": "UU" + channel[2:], "maxResults": 50}
        if page:
            p["pageToken"] = page
        body = get(API + "/playlistItems?" + urllib.parse.urlencode(p), token)
        ids += [i["contentDetails"]["videoId"] for i in body.get("items", [])]
        page = body.get("nextPageToken")
        if not page:
            return ids


def stats(channel, token):
    body = get(API + "/channels?" + urllib.parse.urlencode(
        {"part": "statistics", "id": channel}), token)
    for it in body.get("items", []):
        s = it.get("statistics", {})
        return {"subscribers": int(s.get("subscriberCount", 0)),
                "channel_views_cached": int(s.get("viewCount", 0)),
                "videos_total": int(s.get("videoCount", 0))}
    return {}


def analytics_window(channel, token, start, end):
    """Analytics for one date range: watch minutes, views, subscribers gained.

    All three come from the same call so they describe the same window. A raw
    subscriber count divided by a raw video count is not a conversion rate - it has
    no attribution and no shared period - so the only ratio taken here is over one
    window, and it is reported as a signal, never as proof.
    """
    q = {"ids": "channel==" + channel, "startDate": start, "endDate": end,
         "metrics": "estimatedMinutesWatched,views,subscribersGained"}
    try:
        body = get(ANALYTICS + "?" + urllib.parse.urlencode(q), token)
    except urllib.error.HTTPError as e:
        detail = e.read().decode()[:300]
        if e.code == 403:
            return None, "analytics scope missing or not granted (403)"
        return None, "analytics %d: %s" % (e.code, detail)
    except Exception as e:
        return None, str(e)
    rows = body.get("rows") or []
    if not rows:
        # No row is not zero: Analytics has not filled that day in yet.
        return None, "no row for that window (Analytics lags a day or more)"
    row = rows[0]
    return {"minutes": float(row[0]), "views": int(row[1]), "subs": int(row[2])}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD in Cairo (default today)")
    ap.add_argument("--out", default="state/numbers.json")
    a = ap.parse_args()
    day = a.date or dt.datetime.now(CAIRO).strftime("%Y-%m-%d")
    read_at = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {"read_at": read_at, "date": day, "channels": {}, "source": "YouTube Data API + Analytics API"}
    for name, cid, prefix in CHANNELS:
        rec = {"channel_id": cid}
        tok, err = channel_token(prefix)
        if not tok:
            rec["error"] = err
            out["channels"][name] = rec
            print("%s: %s" % (name, err))
            continue
        try:
            rec.update(stats(cid, tok))
        except Exception as e:
            rec["stats_error"] = str(e)
        # YouTube Analytics lags: today's minutes are usually not there yet, and a
        # zero from a lagging report is not the same as zero watch time. So read
        # yesterday and the seven days before it, and label the window.
        d = dt.date.fromisoformat(day)
        y = (d - dt.timedelta(days=1)).isoformat()
        w0 = (d - dt.timedelta(days=7)).isoformat()
        win, why = analytics_window(cid, tok, y, y)
        rec["watch_date"] = y
        if win:
            rec["watch_minutes_yesterday"] = win["minutes"]
            rec["views_yesterday"] = win["views"]
            rec["subs_gained_yesterday"] = win["subs"]
        else:
            rec["watch_minutes_error"] = why
            for back in (2, 3, 4):
                probe = (d - dt.timedelta(days=back)).isoformat()
                pw, _ = analytics_window(cid, tok, probe, probe)
                if pw is not None:
                    rec["watch_minutes_latest"] = pw["minutes"]
                    rec["views_latest"] = pw["views"]
                    rec["subs_gained_latest"] = pw["subs"]
                    rec["watch_date_latest"] = probe
                    break
        # Anchor the seven-day window on the last day Analytics actually has, not on
        # yesterday: asking for 14-20 while the report stops at 18 returns four days
        # and the label "last 7 days" was wrong (owner correction 2026-12-22). Seven
        # complete days ending at the last available day, and the label says which.
        anchor = rec.get("watch_date_latest") or rec.get("watch_date")
        if anchor:
            a1 = dt.date.fromisoformat(anchor)
            w0 = (a1 - dt.timedelta(days=6)).isoformat()
            win7, why7 = analytics_window(cid, tok, w0, anchor)
            rec["watch_window_7d"] = [w0, anchor]
            rec["watch_window_7d_label"] = "7 أيام كاملة تنتهي %s" % anchor
        else:
            win7, why7 = None, "no available Analytics day to anchor the seven-day window"
            rec["watch_window_7d_label"] = "7 أيام: مفيش يوم متاح نثبت عليه" 
        if win7:
            rec["watch_minutes_7d"] = win7["minutes"]
            rec["views_7d"] = win7["views"]
            rec["subs_gained_7d"] = win7["subs"]
            if win7["views"] > 0:
                rec["subs_per_1000_views_7d"] = round(win7["subs"] * 1000.0 / win7["views"], 2)
        elif why7 and not why:
            rec["watch_minutes_error"] = why7
        try:
            ids = uploads(cid, tok)
            vids, todays = [], []
            for i in range(0, len(ids), 50):
                body = get(API + "/videos?" + urllib.parse.urlencode(
                    {"part": "snippet,status,statistics", "id": ",".join(ids[i:i + 50])}), tok)
                for v in body.get("items", []):
                    st = v.get("statistics", {})
                    row = {"id": v["id"], "privacy": v["status"]["privacyStatus"],
                           "views": int(st.get("viewCount", 0)),
                           "likes": int(st.get("likeCount", 0)),
                           "published": v["snippet"]["publishedAt"],
                           "title": v["snippet"]["title"]}
                    vids.append(row)
                    if dt.datetime.fromisoformat(row["published"].replace("Z", "+00:00")).astimezone(CAIRO).strftime("%Y-%m-%d") == day:
                        todays.append(row)
            # Two different things, and only one of them is "عدد الفيديوهات":
            # the uploads playlist holds private and unlisted videos too, so it ran
            # 15, 5, 11 and 2 higher than the public count on 2026-12-27 and those
            # numbers reached Marawan (main, 2026-12-28). `videos` is the public
            # count, the only one a report may say; `videos_all` is named for what
            # it is and stays out of any spoken number.
            rec["videos_all"] = len(vids)
            rec["videos"] = sum(1 for v in vids if v["privacy"] == "public")
            rec["views_sum"] = sum(v["views"] for v in vids if v["privacy"] == "public")
            rec["today"] = sorted(todays, key=lambda r: r["published"])
        except Exception as e:
            rec["videos_error"] = str(e)
        out["channels"][name] = rec
        print("%s: subs=%s views=%s videos_public=%s videos_all=%s today=%s watch_min=%s%s" % (
            name, rec.get("subscribers"), rec.get("views_sum"), rec.get("videos"),
            rec.get("videos_all"),
            len(rec.get("today") or []), rec.get("watch_minutes_yesterday"),
            "" if not rec.get("watch_minutes_error") else " (%s)" % rec["watch_minutes_error"]))
        for v in rec.get("today") or []:
            print("   %s %s views=%d %s" % (v["published"][11:16], v["id"], v["views"], v["title"][:48]))
    p = Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote %s" % p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
