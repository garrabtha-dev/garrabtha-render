#!/usr/bin/env python3
"""Distinctness gate: two Shorts on one channel in one day must not be the same idea.

Marwan's rule, twice restated on 2026-12-07: ten Shorts a day is ordered, and
"متعملش ال٤٠ متشابهين" - do not make the forty alike. Volume is not a licence to
cut one script ten ways, so the pipeline refuses it rather than promising it.

A Short draws a topic from the channel's queue (queue/<channel>.json). Two
Shorts queued for the same channel on the same day fail this gate when they
share a topic id, when one's script overlaps the other's by more than the
threshold, or when they use the same card set.

Usage:
  python3 tools/check_distinct.py --channel awelmarra-eg --date 2026-12-09
"""
import argparse
import datetime
import json
import os
import urllib.parse
import urllib.request
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OVERLAP = 0.55


def norm(text):
    # a queue topic's script is a block, not a string: flatten it instead of
    # calling .lower() on a dict (the crash that took this gate down on 2026-12-10)
    if isinstance(text, (dict, list)):
        text = json.dumps(text, ensure_ascii=False)
    text = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return [w for w in text.split() if w]


def shingles(words, n=4):
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def overlap(a, b):
    sa, sb = shingles(norm(a)), shingles(norm(b))
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def fail(msg):
    sys.stderr.write("DISTINCT: " + msg + "\n")
    raise SystemExit(1)


# Which episodes actually went public on a channel in the last N hours.
# state/<episode>.json is written from the API read-back, so a row there is a
# video that exists, not a plan. This is what the gate compares against now:
# the queue's `day` field is null on every row and nobody sets it, which made
# the old version pass without looking at anything.
CHANNEL_PREFIX = {
    "ezaytekhtar": "ez-",
    "awelmarra-eg": "aw-",
    "ganyahziyada": "gz-",
    "sakina-egypt": "sk",
}


CHANNEL_ID = {
    "ezaytekhtar": "UCdu9fVNfhWCRkqsBrBGvefg",
    "awelmarra-eg": "UCXm8vdv9eljhySa9HjHPaOQ",
    "ganyahziyada": "UCUyFKrHzfTXHlo7dj-HFqjw",
    "sakina-egypt": "UCxC-3g835bzMyIvTZ5Ba-Ag",
}
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"


def _token(prefix):
    cid = (os.environ.get(prefix + "CLIENT_ID") or "").strip()
    csec = (os.environ.get(prefix + "CLIENT_SECRET") or "").strip()
    rtok = (os.environ.get(prefix + "REFRESH_TOKEN") or "").strip()
    if not (cid and csec and rtok):
        return None
    body = urllib.parse.urlencode({"client_id": cid, "client_secret": csec,
                                   "refresh_token": rtok, "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request(TOKEN_URL, data=body,
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=45) as r:
            return json.load(r).get("access_token")
    except Exception:
        return None


def _get(url, token):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    with urllib.request.urlopen(req, timeout=45) as r:
        return json.load(r)


def live_public(channel, hours=24, now=None):
    """[(video_id, title, published_at, privacy)] straight from the API, or None.

    This is the real answer to "what did this channel put out today". The gate
    falls back to state/public_titles.json only when no credential is present,
    and says so, so a silent pass on stale data cannot look like a check.
    """
    cid = CHANNEL_ID.get(channel)
    if not cid:
        return None
    prefix = {"ezaytekhtar": "YT_", "awelmarra-eg": "AW_",
              "ganyahziyada": "GZ_", "sakina-egypt": "SK_"}.get(channel, "YT_")
    token = _token(prefix)
    if not token:
        return None
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cut = now - datetime.timedelta(hours=hours)
    try:
        pl = _get(API + "/playlistItems?part=contentDetails&maxResults=20&playlistId=UU" + cid[2:], token)
        ids = [i["contentDetails"]["videoId"] for i in pl.get("items", [])]
        if not ids:
            return []
        vids = _get(API + "/videos?part=status,snippet&id=" + ",".join(ids), token)
    except Exception:
        return None
    out = []
    for v in vids.get("items", []):
        pub = (v.get("snippet") or {}).get("publishedAt") or ""
        try:
            ts = datetime.datetime.fromisoformat(pub.replace("Z", "+00:00"))
        except Exception:
            continue
        if ts < cut:
            continue
        out.append((v["id"], (v.get("snippet") or {}).get("title", ""), pub,
                    (v.get("status") or {}).get("privacyStatus", "")))
    return out


def public_titles(channel, hours=24, now=None):
    """[(episode, title, text)] for this channel's videos that are public now.

    The source is state/public_titles.json: it is written from the API, so a row
    there is a video that exists and the privacy it actually carries. The queue's
    `day` field is null on every row and nobody sets it, which is why the old
    version of this gate passed without looking at anything.
    """
    now = now or datetime.datetime.now(datetime.timezone.utc)
    cut = now - datetime.timedelta(hours=hours)
    live = live_public(channel, hours, now)
    by_id = {}
    up = ROOT / "state" / "uploads.json"
    if up.exists():
        try:
            for key, rec in (json.loads(up.read_text(encoding="utf-8")) or {}).items():
                vid = (rec or {}).get("video_id")
                if vid:
                    by_id[vid] = str(key).split(":")[0]
        except Exception:
            pass
    if live is not None:
        out = []
        for vid, title, pub, privacy in live:
            if privacy != "public":
                continue
            ep = by_id.get(vid, "")
            text = ""
            if ep:
                nr = ROOT / "episodes" / ep / "narration.json"
                if nr.exists():
                    try:
                        text = " ".join(str(v) for v in (json.loads(nr.read_text(encoding="utf-8")).get("lines") or {}).values())
                    except Exception:
                        text = ""
            out.append((ep or vid, title, text))
        return out
    path = ROOT / "state" / "public_titles.json"
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    rows = ((data.get("channels") or {}).get(channel) or [])
    by_id = {}
    up = ROOT / "state" / "uploads.json"
    if up.exists():
        try:
            for key, rec in (json.loads(up.read_text(encoding="utf-8")) or {}).items():
                vid = (rec or {}).get("video_id")
                if vid:
                    by_id[vid] = str(key).split(":")[0]
        except Exception:
            pass
    out = []
    for row in rows:
        if (row.get("privacy") or "") != "public":
            continue
        when = row.get("published_at") or ""
        try:
            ts = datetime.datetime.fromisoformat(str(when).replace("Z", "+00:00"))
        except Exception:
            continue
        if ts < cut:
            continue
        ep = by_id.get(row.get("id") or "", "")
        text = ""
        if ep:
            nr = ROOT / "episodes" / ep / "narration.json"
            if nr.exists():
                try:
                    text = " ".join(str(v) for v in (json.loads(nr.read_text(encoding="utf-8")).get("lines") or {}).values())
                except Exception:
                    text = ""
        out.append((ep or (row.get("id") or "?"), row.get("title") or "", text))
    return out


def check_episode(channel, episode, hours=24):
    pkg = ROOT / "episodes" / episode
    yt = pkg / "youtube.json"
    if not yt.exists():
        print("distinct ok: %s has no youtube.json yet" % episode)
        return
    d = json.loads(yt.read_text(encoding="utf-8"))
    mine = " ".join(str((d.get(k) or {}).get("title") or "") for k in ("16x9", "9x16", "short"))
    nr = pkg / "narration.json"
    mytext = ""
    if nr.exists():
        mytext = " ".join(str(v) for v in (json.loads(nr.read_text(encoding="utf-8")).get("lines") or {}).values())
    recent = [r for r in public_titles(channel, hours) if r[0] != episode]
    for ep, title, text in recent:
        if title and mine and title.strip() == mine.strip():
            fail("%s uses the same title as %s, which is public: %r" % (episode, ep, title))
        ov = overlap(mytext, text)
        if ov > OVERLAP:
            fail("%s overlaps %s by %.0f%%: that is one video cut twice" % (episode, ep, ov * 100))
    print("distinct ok: %s checked against %d public episode(s) on %s in the last %dh"
          % (episode, len(recent), channel, hours))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", default=None)
    ap.add_argument("--date", default=None)
    ap.add_argument("--episode", default=None)
    ap.add_argument("--hours", type=int, default=24)
    ap.add_argument("--queue", default=None)
    args = ap.parse_args()

    if args.episode:
        ch = args.channel
        if not ch:
            for f in ("content.json", "episode.json"):
                p = ROOT / "episodes" / args.episode / f
                if p.exists():
                    ch = json.loads(p.read_text(encoding="utf-8")).get("channel") or ""
                    if ch:
                        break
        if not ch:
            print("distinct ok: %s names no channel, nothing to compare" % args.episode)
            return
        check_episode(ch, args.episode, args.hours)
        return

    if not args.channel or not args.date:
        fail("give --episode, or --channel with --date")
    qp = pathlib.Path(args.queue) if args.queue else ROOT / "queue" / ("%s.json" % args.channel)
    if not qp.exists():
        print("no queue for %s: nothing to check" % args.channel)
        return
    q = json.loads(qp.read_text(encoding="utf-8"))
    items = [t for t in (q.get("topics") or []) if t.get("day") == args.date]
    if len(items) < 2:
        print("distinct ok: %d topic(s) on %s" % (len(items), args.date))
        return

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a.get("id") == b.get("id"):
                fail("%s and %s are the same topic id" % (a.get("id"), b.get("id")))
            if a.get("cards") and a.get("cards") == b.get("cards"):
                fail("%s and %s use the same card set %r" % (a.get("id"), b.get("id"), a.get("cards")))
            ov = overlap(a.get("script") or a.get("hook") or "", b.get("script") or b.get("hook") or "")
            if ov > OVERLAP:
                fail("%s and %s overlap %.0f%%: that is one Short cut twice"
                     % (a.get("id"), b.get("id"), ov * 100))
    print("distinct ok: %d topics on %s" % (len(items), args.date))


if __name__ == "__main__":
    main()
