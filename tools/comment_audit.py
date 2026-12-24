#!/usr/bin/env python3
"""Every public video carries the affiliate comment from its own channel - or the
report says exactly what could not be established.

Main, 2026-12-24, after reviewing the first version of this tool:

  1. a scheduled run with no channel input looped over nothing and printed "clean"
     without checking a single channel;
  2. 19:00 Cairo ran before the 20:00 and 22:00 slots, so the day's episode was
     only looked at tomorrow;
  3. the match accepted any comment carrying the tag, not the video channel's own;
  4. only the newest 20 threads were read;
  5. and the worst: zero from the API was treated as zero comments. That false zero
     is what posted a duplicate on 582kQ3YRJxQ earlier today.

So this tool only ever READS. It never posts. A missing or unreadable result is
recorded as such; posting a comment is a separate, deliberate step
(`youtube.yml action=comment`) taken after the video page itself was checked.

  python3 tools/comment_audit.py --channel all --days 30
  python3 tools/comment_audit.py --channel sakina-egypt --days 7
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

ROOT = Path(__file__).resolve().parents[1]
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
TAG = "tag=1234560c6b-21"
CHANNELS = ["ezaytekhtar", "awelmarra-eg", "ganyahziyada", "sakina-egypt"]


def use_channel_secrets(channel):
    path = ROOT / "channels" / ("%s.json" % channel)
    prefix = "YT_"
    if path.exists():
        prefix = json.loads(path.read_text(encoding="utf-8")).get("upload", {}).get(
            "secret_prefix", "YT_")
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
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r).get("access_token") or ""


def call(path, tok, **params):
    url = API + path + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + tok})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def my_channel(tok):
    d = call("/channels", tok, part="contentDetails", mine="true")
    items = d.get("items") or []
    if not items:
        return None, None
    return items[0]["id"], items[0]["contentDetails"]["relatedPlaylists"]["uploads"]


def all_uploads(tok, playlist, cap=200):
    out, page = [], None
    while True:
        params = dict(part="snippet", playlistId=playlist, maxResults=50)
        if page:
            params["pageToken"] = page
        d = call("/playlistItems", tok, **params)
        for it in d.get("items") or []:
            s = it.get("snippet") or {}
            out.append({"id": (s.get("resourceId") or {}).get("videoId"),
                        "published": s.get("publishedAt", "")})
        page = d.get("nextPageToken")
        if not page or len(out) >= cap:
            break
    return [v for v in out if v["id"]][:cap]


def statuses(tok, ids):
    out = {}
    for i in range(0, len(ids), 50):
        d = call("/videos", tok, part="status,snippet", id=",".join(ids[i:i + 50]))
        for v in d.get("items") or []:
            out[v["id"]] = {"privacy": (v.get("status") or {}).get("privacyStatus", ""),
                            "title": (v.get("snippet") or {}).get("title", "")}
    return out


def threads(tok, vid):
    """All top-level comment threads on a video, or the reason they cannot be read."""
    out, page = [], None
    while True:
        params = dict(part="snippet", videoId=vid, maxResults=100, order="time")
        if page:
            params["pageToken"] = page
        try:
            d = call("/commentThreads", tok, **params)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            reason = ("insufficientPermissions" if "insufficient" in body
                      else "commentsDisabled" if "disabled" in body
                      else "HTTP %s" % e.code)
            return None, reason
        for it in d.get("items") or []:
            out.append((it.get("snippet") or {}).get("topLevelComment") or {})
        page = d.get("nextPageToken")
        if not page or len(out) >= 500:
            break
    return out, None


def own_comment(tok_comment_list, channel_id):
    """True when the channel itself wrote a comment carrying the tag."""
    for c in tok_comment_list:
        s = c.get("snippet") or {}
        author = ((s.get("authorChannelId") or {}).get("value")) or ""
        text = (s.get("textOriginal") or s.get("textDisplay") or "").replace(" ", "")
        if author == channel_id and TAG in text:
            return True, s.get("publishedAt", "")
    return False, ""


def audit(channel, days, cap):
    prefix = use_channel_secrets(channel)
    tok = token()
    if not tok:
        print("SKIP %s: no token" % channel)
        return None
    cid, playlist = my_channel(tok)
    if not cid:
        print("SKIP %s: no channel on this grant" % channel)
        return None
    print("channel %s id=%s prefix=%s" % (channel, cid, prefix))
    uploads = all_uploads(tok, playlist, cap=cap)
    st = statuses(tok, [v["id"] for v in uploads])
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=days)

    rows, missing, unreadable = [], [], []
    for v in uploads:
        meta = st.get(v["id"]) or {}
        if meta.get("privacy") != "public":
            continue
        try:
            when = dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00"))
        except ValueError:
            when = dt.datetime.now(dt.timezone.utc)
        if when < cutoff:
            continue
        title = meta.get("title", "")
        got, why = threads(tok, v["id"])
        if got is None:
            unreadable.append({"id": v["id"], "title": title, "why": why})
            print("  UNREADABLE %s %s (%s)" % (v["id"], title[:40], why))
            continue
        has, at = own_comment(got, cid)
        rows.append({"id": v["id"], "title": title, "published": v["published"],
                     "own_comment_with_tag": has, "threads_seen": len(got),
                     "comment_at": at})
        if not has:
            missing.append({"id": v["id"], "title": title, "published": v["published"],
                            "threads_seen": len(got)})
            print("  NO OWN COMMENT %s %s (threads seen: %d)" % (v["id"], title[:44], len(got)))

    summary = {"channel": channel,
               "read_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "videos_in_window": len(rows) + len(unreadable),
               "checked": len(rows),
               "with_own_comment": sum(1 for r in rows if r["own_comment_with_tag"]),
               "missing": missing, "unreadable": unreadable,
               "note": "read-only: a missing or unreadable result is never posted against"}
    print("SUMMARY %s: %d public videos in %d days, %d read, %d with the channel's own tagged comment, "
          "%d without, %d unreadable" % (channel, summary["videos_in_window"], days,
                                         summary["checked"], summary["with_own_comment"],
                                         len(missing), len(unreadable)))
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", default="all", help="channel id, or all")
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--cap", type=int, default=200, help="max uploads to list per channel")
    a = ap.parse_args()

    chans = CHANNELS if a.channel in ("all", "", None) else [a.channel]
    print("comment audit starting %s, channels: %s"
          % (dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), ", ".join(chans)))
    data, done = {}, []
    path = ROOT / "state" / "comment_audit.json"
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            data = {}
    for ch in chans:
        s = audit(ch, a.days, a.cap)
        if s is None:
            data[ch] = {"channel": ch, "skipped": True,
                        "read_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")}
            continue
        data[ch] = s
        done.append(ch)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("audited %d of %d channel(s): %s" % (len(done), len(chans), ", ".join(done) or "none"))
    print("wrote", path)
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main())
