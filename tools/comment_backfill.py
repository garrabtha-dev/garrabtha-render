#!/usr/bin/env python3
"""Put the tagged affiliate comment on the videos that were published before the
comment became a gate.

Main, 2026-12-24: 40 public videos have no comment from their own channel. They may
be posted, under these conditions:

  1. at most 15 a day, oldest first - 40 comments back to back on two channels reads
     as spam;
  2. each comment costs about 50 units of the 10,000 daily quota, so 15 is under 800
     and the upload keeps its quota;
  3. after every comment the video is opened and the comment is confirmed there;
     if one does not show up, the whole day stops;
  4. a permission or spam error stops everything at once;
  5. the nightly report says how many were posted, how many are visible, how many
     are left.

This tool does 1-4 for ez and aw only. gz is excluded: its comments are invisible and
its grant cannot read them back, so there is nothing to confirm against.

  python3 tools/comment_backfill.py --channel ezaytekhtar --limit 9
  python3 tools/comment_backfill.py --channel all --limit 15 --dry-run
"""
import argparse
import datetime as dt
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
TAG = "tag=1234560c6b-21"
STORE = "https://www.amazon.eg/?" + TAG
DISCLOSURE = ("اللينكات دي تسويق بالعمولة: لو اشتريت منها، القناة بتاخد عمولة، "
              "والسعر اللي بتدفعه مش بيتغير بسببها.")
TEXT = "لينك أمازون:\n%s\n\n%s" % (STORE, DISCLOSURE)
DAY_CAP = 15
UNITS_PER_COMMENT = 50
# gz: the insert returns an id and the comment never appears; nothing to confirm.
SKIP = {"ganyahziyada"}
STATE = ROOT / "state" / "comment_backfill.json"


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


def call(path, tok, method="GET", body=None, **params):
    url = API + path + ("?" + urllib.parse.urlencode(params) if params else "")
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        url, data=data, method=method,
        headers={"Authorization": "Bearer " + tok,
                 "Content-Type": "application/json; charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def my_channel(tok):
    d = call("/channels", tok, part="contentDetails", mine="true")
    items = d.get("items") or []
    if not items:
        return None
    return items[0]["id"]


def visible(tok, vid, cid):
    """Is the channel's own tagged comment on this video, read from the API?"""
    try:
        d = call("/commentThreads", tok, part="snippet", videoId=vid,
                 maxResults=100, order="time")
    except urllib.error.HTTPError as e:
        return None, "read failed HTTP %s" % e.code
    for it in d.get("items") or []:
        s = ((it.get("snippet") or {}).get("topLevelComment") or {}).get("snippet") or {}
        author = ((s.get("authorChannelId") or {}).get("value")) or ""
        text = (s.get("textOriginal") or s.get("textDisplay") or "").replace(" ", "")
        if author == cid and TAG in text:
            return True, s.get("publishedAt", "")
    return False, ""


def load_state():
    if STATE.exists():
        try:
            return json.loads(STATE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {"posted": {}, "stuck": []}


def save_state(st):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, ensure_ascii=False, indent=1), encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True, help="channel id, or all")
    ap.add_argument("--limit", type=int, default=DAY_CAP)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--wait", type=int, default=20, help="seconds before the second read")
    a = ap.parse_args()

    audit = json.loads((ROOT / "state" / "comment_audit.json").read_text(encoding="utf-8"))
    chans = [c for c in (audit.keys() if a.channel == "all" else [a.channel]) if c in audit]
    if not chans:
        sys.exit("no audit rows for %s" % a.channel)

    st = load_state()
    today = dt.datetime.now(dt.timezone.utc).date().isoformat()
    done_today = sum(1 for r in st["posted"].values() if r.get("day") == today)
    budget = min(a.limit, DAY_CAP - done_today)
    if budget <= 0:
        print("day cap reached: %d posted today, nothing more" % done_today)
        return

    # oldest first across the channels asked for
    queue = []
    for ch in chans:
        if ch in SKIP:
            print("SKIP %s: its comments are not visible and cannot be read back" % ch)
            continue
        for m in audit[ch].get("missing") or []:
            if m["id"] in st["posted"] or m["id"] in st["stuck"]:
                continue
            queue.append((m.get("published", ""), ch, m["id"], m.get("title", "")))
    queue.sort()
    queue = queue[:budget]
    if not queue:
        print("nothing left to post")
        return
    print("about to post %d comment(s), %d already today, quota about %d units"
          % (len(queue), done_today, len(queue) * UNITS_PER_COMMENT))

    stopped = None
    for published, ch, vid, title in queue:
        if a.dry_run:
            print("DRY %s %s %s" % (ch, vid, title[:50]))
            continue
        prefix = use_channel_secrets(ch)
        tok = token()
        cid = my_channel(tok)
        if not cid:
            stopped = "no channel on the %s grant" % ch
            break
        print("POST %s %s (%s) %s" % (ch, vid, published[:10], title[:46]))
        try:
            res = call("/commentThreads", tok, method="POST", part="snippet",
                       body={"snippet": {"videoId": vid, "topLevelComment": {
                           "snippet": {"textOriginal": TEXT}}}})
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            stopped = "%s %s: HTTP %s %s" % (ch, vid, e.code, body[:300])
            print("  ERROR %s" % stopped)
            break
        got_id = res.get("id", "")
        ok, at = visible(tok, vid, cid)
        if ok is False:
            time.sleep(a.wait)
            ok, at = visible(tok, vid, cid)
        print("  id %s - visible on the API read: %s" % (got_id, ok))
        if ok is not True:
            st["stuck"].append(vid)
            save_state(st)
            stopped = "%s %s did not show up (%s); the day stops here" % (ch, vid, ok)
            break
        st["posted"][vid] = {"channel": ch, "id": got_id, "day": today,
                             "at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                             "visible": True}
        save_state(st)

    posted_today = sum(1 for r in st["posted"].values() if r.get("day") == today)
    left = 0
    for ch in chans:
        if ch in SKIP:
            continue
        left += sum(1 for m in audit[ch].get("missing") or []
                    if m["id"] not in st["posted"] and m["id"] not in st["stuck"])
    print("SUMMARY posted today %d, visible %d, left %d"
          % (posted_today, sum(1 for r in st["posted"].values()
                               if r.get("day") == today and r.get("visible")), left))
    if stopped:
        print("STOPPED %s" % stopped)
        sys.exit(1)


if __name__ == "__main__":
    main()
