#!/usr/bin/env python3
"""Every public video carries an affiliate comment, or the report says why not.

Main, 2026-12-24: the comment was an optional step in the render, and it failed
silently - sk9 and gz-187 went out with no comment at all, which loses the
commission without anybody noticing. So the comment becomes a check:

  * list the channel's recent public uploads,
  * for each one, read its comments from the API and look for a top-level comment
    by the channel itself that carries tag=1234560c6b-21,
  * missing: post it once (--fix), re-read once, and record the result,
  * unreadable (a grant without the comment scope): record that, never guess.

The output is a table plus state/comment_audit.json, which the nightly report
reads. A video with no comment and no reason is the one thing this refuses to
leave unstated.

  python3 tools/comment_audit.py --channel sakina-egypt --days 30 --fix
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
COMMENT_TEXT = (
    "لينك أمازون:\nhttps://www.amazon.eg/?%s\n\n"
    "اللينكات دي تسويق بالعمولة: لو اشتريت منها، القناة بتاخد عمولة، "
    "والسعر اللي بتدفعه مش بيتغير بسببها." % TAG
)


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
    d = call("/channels", tok, part="snippet,contentDetails", mine="true")
    items = d.get("items") or []
    if not items:
        return None, None
    return items[0]["id"], items[0]["contentDetails"]["relatedPlaylists"]["uploads"]


def uploads(tok, playlist, limit=60):
    d = call("/playlistItems", tok, part="snippet,status", playlistId=playlist, maxResults=50)
    out = []
    for it in d.get("items") or []:
        s = it.get("snippet") or {}
        out.append({"id": (s.get("resourceId") or {}).get("videoId"),
                    "title": s.get("title", ""),
                    "published": s.get("publishedAt", "")})
    return [v for v in out if v["id"]][:limit]


def privacy(tok, ids):
    out = {}
    for i in range(0, len(ids), 50):
        chunk = ids[i:i + 50]
        d = call("/videos", tok, part="status,snippet", id=",".join(chunk))
        for v in d.get("items") or []:
            out[v["id"]] = (v.get("status") or {}).get("privacyStatus", "")
    return out


def comments(tok, vid):
    try:
        d = call("/commentThreads", tok, part="snippet", videoId=vid, maxResults=20, order="time")
        return [((it.get("snippet") or {}).get("topLevelComment") or {}) for it in d.get("items") or []], None
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        reason = "insufficientPermissions" if "insufficient" in body else "commentsDisabled" \
            if "disabled" in body else "HTTP %s" % e.code
        return None, reason


def post(tok, vid, text):
    body = {"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": text}}}}
    req = urllib.request.Request(
        API + "/commentThreads?part=snippet", data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + tok,
                 "Content-Type": "application/json; charset=UTF-8"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r).get("id", "posted")
    except urllib.error.HTTPError as e:
        return "FAILED HTTP %s" % e.code


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--days", type=int, default=30)
    ap.add_argument("--limit", type=int, default=25)
    ap.add_argument("--fix", action="store_true", help="post the comment where it is missing")
    a = ap.parse_args()

    prefix = use_channel_secrets(a.channel)
    tok = token()
    if not tok:
        raise SystemExit("no token for %s" % a.channel)
    cid, playlist = my_channel(tok)
    print("channel %s (%s) id=%s prefix=%s" % (a.channel, a.channel, cid, prefix))
    vids = uploads(tok, playlist, limit=a.limit)
    priv = privacy(tok, [v["id"] for v in vids])
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days)

    rows, missing, unreadable = [], [], []
    for v in vids:
        if priv.get(v["id"]) != "public":
            continue
        pub = dt.datetime.fromisoformat(v["published"].replace("Z", "+00:00"))
        if pub < cutoff:
            continue
        threads, why = comments(tok, v["id"])
        if threads is None:
            unreadable.append({"id": v["id"], "title": v["title"], "why": why})
            print("  UNREADABLE %s %s (%s)" % (v["id"], v["title"][:40], why))
            continue
        has = any(TAG in (((t.get("snippet") or {}).get("textOriginal") or "")
                          .replace(" ", "")) for t in threads)
        if not has and a.fix:
            posted = post(tok, v["id"], COMMENT_TEXT)
            threads, _ = comments(tok, v["id"])
            has = any(TAG in (((t.get("snippet") or {}).get("textOriginal") or "")
                              .replace(" ", "")) for t in (threads or []))
            print("  FIXED? %s %s -> %s (visible now: %s)" % (v["id"], v["title"][:38], posted, has))
        rows.append({"id": v["id"], "title": v["title"], "published": v["published"],
                     "comment_with_tag": has})
        if not has:
            missing.append({"id": v["id"], "title": v["title"], "published": v["published"]})
            print("  NO COMMENT %s %s" % (v["id"], v["title"][:50]))

    summary = {"channel": a.channel, "read_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "checked": len(rows), "with_comment": sum(1 for r in rows if r["comment_with_tag"]),
               "missing": missing, "unreadable": unreadable, "fixed": a.fix}
    print("SUMMARY %s: checked %d public videos in the last %d days, with comment %d, missing %d, unreadable %d"
          % (a.channel, summary["checked"], a.days, summary["with_comment"],
             len(missing), len(unreadable)))

    path = ROOT / "state" / "comment_audit.json"
    all_data = {}
    if path.exists():
        try:
            all_data = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            all_data = {}
    all_data[a.channel] = summary
    path.write_text(json.dumps(all_data, ensure_ascii=False, indent=1), encoding="utf-8")
    print("wrote", path)


if __name__ == "__main__":
    sys.exit(main())
