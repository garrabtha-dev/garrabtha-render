#!/usr/bin/env python3
"""Post the first comment on an uploaded video (the affiliate links).

Same OAuth token as the upload. Standard library only.

Usage: python3 tools/yt_comment.py --video VIDEO_ID --text "..." [--dry-run]
"""
import argparse
import json
import os
import pathlib
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet"


def channel_of(slug):
    """The channel an episode belongs to, so the comment is posted with that
    channel's own grant. Without this every comment went out on the first
    channel's token, which is why the other three answered 403 (main,
    2026-12-27: one probe on sakina before deciding whether comments come back)."""
    for name in ("content.json", "episode.json"):
        p = ROOT / "episodes" / slug / name
        if p.exists():
            ch = json.loads(p.read_text(encoding="utf-8")).get("channel") or ""
            if ch:
                return ch
    return "ezaytekhtar"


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


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def access_token():
    body = urllib.parse.urlencode({
        "client_id": os.environ.get("YT_CLIENT_ID", "").strip(),
        "client_secret": os.environ.get("YT_CLIENT_SECRET", "").strip(),
        "refresh_token": os.environ.get("YT_REFRESH_TOKEN", "").strip(),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        die("token refresh failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:400]))
    if "access_token" not in payload:
        die("token refresh returned no access_token")
    return payload["access_token"]


def call_api(url, token):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode("utf-8", "replace")[:300]}


def own_channel_id(token):
    got = call_api("https://www.googleapis.com/youtube/v3/channels?part=id&mine=true", token)
    items = got.get("items") or []
    return items[0]["id"] if items else ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--text", required=True)
    ap.add_argument("--episode", default="", help="the episode, so the right channel's grant posts it")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    if args.episode:
        print("channel: %s (secrets prefix %s)" % (
            channel_of(args.episode), use_channel_secrets(channel_of(args.episode))))

    body = {"snippet": {"videoId": args.video,
                        "topLevelComment": {"snippet": {"textOriginal": args.text}}}}
    if args.dry_run:
        print(json.dumps(body, ensure_ascii=False, indent=1))
        return
    token = access_token()

    # main, 2026-12-31: the affiliate comment went up twice on ez-156 because a
    # manual dispatch did not read the comments first. The check belongs here,
    # not in whoever is dispatching: a video that already carries a comment from
    # this channel gets no second one.
    mine = own_channel_id(token)
    existing = call_api(API.replace("/commentThreads?part=snippet", "") +
                        "/commentThreads?part=snippet&videoId=" + args.video +
                        "&maxResults=20&order=time", token)
    for it in (existing.get("items") or []):
        s = it.get("snippet", {})
        top = (s.get("topLevelComment") or {}).get("snippet", {})
        author = (top.get("authorChannelId") or {}).get("value", "")
        if author and author == mine:
            print("REFUSED: %s already carries a comment from this channel (%s, %s)" % (
                args.video, (s.get("topLevelComment") or {}).get("id", ""),
                top.get("publishedAt", "")))
            print("nothing posted. Read it with action=comments, and delete it with "
                  "action=delete-comment if it is wrong.")
            return
    req = urllib.request.Request(
        API, data=json.dumps(body).encode(),
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "application/json; charset=UTF-8"},
        method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        die("comment failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:600]))
    print("comment id: %s" % res.get("id", ""))
    print("video: %s" % res.get("snippet", {}).get("videoId", ""))


if __name__ == "__main__":
    main()
