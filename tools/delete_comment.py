#!/usr/bin/env python3
"""Delete one comment the channel itself wrote, and prove what is left.

Why this exists (main, 2026-12-31): the affiliate comment went up twice on
ez-156 — once from comment-after-publish and once from a manual dispatch that
did not read the comments first. A duplicate we wrote ourselves is ours to
clean up; a viewer's comment is not.

The rules this tool enforces, in order:

  * one exact comment id. There is no "delete every comment on this video".
  * the comment must belong to the video named on the command line.
  * the comment must be authored by this channel's own account: the author's
    channel id is compared with the id channels.list(mine=true) answers for the
    same credential. Anything else is refused and the author id is printed.
  * after the delete the video's comments are read again and printed, so the
    caller sees what is left instead of trusting the write.

Standard library only, same OAuth env vars as the rest of the tools:

  python3 tools/delete_comment.py --episode ez-156 --video nZnQGO15xJY \
      --comment-id UgxXXXX --dry-run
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
API = "https://www.googleapis.com/youtube/v3"


def channel_of(slug):
    for name in ("content.json", "episode.json"):
        p = ROOT / "episodes" / slug / name
        if p.exists():
            ch = json.loads(p.read_text(encoding="utf-8")).get("channel") or ""
            if ch:
                return ch
    return ""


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


def call(url, token, method="GET"):
    req = urllib.request.Request(url, method=method,
                                 headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read().decode("utf-8", "replace")
            # comments.delete answers 204 with an empty body, so an empty body is
            # a success here, not a parse error
            return json.loads(raw) if raw.strip() else {}
    except urllib.error.HTTPError as e:
        return {"error": e.code, "body": e.read().decode("utf-8", "replace")[:400]}


def my_channel_id(token):
    got = call(API + "/channels?part=id&mine=true", token)
    items = got.get("items") or []
    if not items:
        die("channels.list(mine=true) answered nothing: cannot prove which account we are")
    return items[0]["id"]


def comments_on(video, token, limit=20):
    got = call(API + "/commentThreads?part=snippet&videoId=" + video +
               "&maxResults=%d&order=time" % limit, token)
    if "error" in got:
        die("cannot read the comments: %s" % json.dumps(got)[:300])
    return got.get("items") or []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", required=True)
    ap.add_argument("--comment-id", default="", help="the exact comment id; not needed with --list")
    ap.add_argument("--list", action="store_true",
                    help="only print the video's comments with their ids and authors, delete nothing")
    ap.add_argument("--episode", default="", help="the episode, so the right channel's credential is used")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.episode:
        ch = channel_of(args.episode)
        if not ch:
            die("episodes/%s names no channel" % args.episode)
        print("channel: %s (secrets prefix %s)" % (ch, use_channel_secrets(ch)))

    token = access_token()
    mine = my_channel_id(token)
    print("this account's channel id: %s" % mine)

    if args.list:
        items = comments_on(args.video, token)
        print("comments on %s: %d" % (args.video, len(items)))
        for i, it in enumerate(items, 1):
            s = it.get("snippet", {})
            top = (s.get("topLevelComment") or {}).get("snippet", {})
            cid = (s.get("topLevelComment") or {}).get("id", "")
            author = (top.get("authorChannelId") or {}).get("value", "")
            print("--- %d" % i)
            print("id: %s" % cid)
            print("author: %s (%s)" % (top.get("authorDisplayName", ""), author))
            print("mine: %s" % ("yes" if author == mine else "no"))
            print("published: %s" % top.get("publishedAt", ""))
            print("text: %s" % (top.get("textDisplay") or "").strip()[:160].replace("\n", " | "))
        return

    if not args.comment_id:
        die("--comment-id is required (or use --list to see the ids)")

    got = call(API + "/comments?part=snippet&id=" + urllib.parse.quote(args.comment_id), token)
    items = got.get("items") or []
    if not items:
        die("no comment with id %s (already gone?): %s" % (args.comment_id, json.dumps(got)[:300]))
    snip = items[0].get("snippet", {})
    vid = snip.get("videoId", "")
    author = (snip.get("authorChannelId") or {}).get("value", "")
    text = (snip.get("textDisplay") or "").strip()
    print("comment %s on video %s by %s" % (args.comment_id, vid, author or "?"))
    print("text: %s" % text[:160].replace("\n", " | "))

    # comments.list does not answer snippet.videoId for a top-level comment, so
    # the video check is made the other way: the id has to appear among this
    # video's own threads.
    threads = comments_on(args.video, token)
    ids_here = [(t.get("snippet", {}).get("topLevelComment") or {}).get("id", "") for t in threads]
    if args.comment_id not in ids_here:
        die("comment %s is not on %s (it carries %s): refusing" % (
            args.comment_id, args.video, ", ".join(i for i in ids_here if i) or "no comments"))
    if author != mine:
        die("that comment was written by %s, not by this channel (%s): someone else's "
            "comment is not ours to delete" % (author or "an unknown author", mine))
    if args.dry_run:
        print("dry run: would delete %s" % args.comment_id)
        return

    res = call(API + "/comments?id=" + urllib.parse.quote(args.comment_id), token, method="DELETE")
    if "error" in res:
        die("delete refused: %s" % json.dumps(res)[:300])
    print("deleted %s" % args.comment_id)

    left = comments_on(args.video, token)
    print("comments left on %s: %d" % (args.video, len(left)))
    for i, it in enumerate(left, 1):
        s = it.get("snippet", {})
        top = (s.get("topLevelComment") or {}).get("snippet", {})
        print("--- comment %d" % i)
        print("id: %s" % it.get("id", ""))
        print("author: %s" % top.get("authorDisplayName", ""))
        print("published: %s" % top.get("publishedAt", ""))
        print("text:")
        print((top.get("textDisplay") or "").strip())


if __name__ == "__main__":
    main()
