#!/usr/bin/env python3
"""Set the state of videos that are already on the channel: privacy, and the
metadata that goes with it.

  python3 tools/publish_video.py --episode ep12 --ids 16x9:4-ShC8HvV_I,short:X6QFKHpKzP0 --privacy public

Why this exists: a re-uploaded video carries a private title suffix that must
not survive the publish, and a partial patch would have to read the current
metadata first and merge it. Writing the whole snippet from
episodes/<ep>/youtube.json is one call and cannot leave a half-updated video.

Every number of the run is printed, including the state the API answers with.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def die(msg):
    sys.stderr.write(msg + "\n")
    raise SystemExit(1)


def access_token():
    cid = os.environ.get("YT_CLIENT_ID")
    secret = os.environ.get("YT_CLIENT_SECRET")
    refresh = os.environ.get("YT_REFRESH_TOKEN")
    if not (cid and secret and refresh):
        die("missing YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN")
    data = urllib.parse.urlencode({
        "client_id": cid, "client_secret": secret,
        "refresh_token": refresh, "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request("https://oauth2.googleapis.com/token", data=data)
    with urllib.request.urlopen(req, timeout=60) as r:
        payload = json.load(r)
    if "access_token" not in payload:
        die("token refresh returned no access_token: %s" % json.dumps(payload)[:400])
    return payload["access_token"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--ids", required=True, help="shape:videoId,shape:videoId")
    ap.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    ap.add_argument("--synthetic", default="true",
                    help="true to declare the synthetic voice in the video's status")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    meta = json.loads((ROOT / "episodes" / args.episode / "youtube.json").read_text(encoding="utf-8"))
    token = access_token() if not args.dry_run else ""
    pairs = []
    for item in args.ids.split(","):
        if ":" not in item:
            die("--ids wants shape:videoId, got %r" % item)
        shape, vid = item.split(":", 1)
        shape, vid = shape.strip(), vid.strip()
        if shape not in meta:
            die("youtube.json has no %r entry" % shape)
        pairs.append((shape, vid))

    for shape, vid in pairs:
        m = meta[shape]
        # the description goes out exactly as the episode wrote it: the channel's
        # own rule is no AI wording anywhere on the page, so this step must not
        # add a line of its own
        desc = (m.get("description") or "").rstrip()
        body = {
            "id": vid,
            "snippet": {
                "title": m["title"][:100],
                "description": desc[:4900],
                "categoryId": str(m.get("categoryId", "22")),
            },
            # part=status replaces the whole status object, so every field is
            # resent: leaving one out sets it back to its default, which once
            # flipped published videos to non-embeddable with stats hidden
            "status": {
                "privacyStatus": args.privacy,
                "selfDeclaredMadeForKids": bool(m.get("madeForKids", False)),
                "containsSyntheticMedia": args.synthetic == "true",
                "embeddable": True,
                "publicStatsViewable": True,
                "license": "youtube",
            },
        }
        if m.get("tags"):
            body["snippet"]["tags"] = m["tags"]
        print("== %s %s -> %s" % (shape, vid, args.privacy))
        print("title: %s" % body["snippet"]["title"])
        if args.dry_run:
            continue
        req = urllib.request.Request(
            "https://www.googleapis.com/youtube/v3/videos?part=snippet,status",
            data=json.dumps(body).encode("utf-8"),
            headers={"Authorization": "Bearer " + token,
                     "Content-Type": "application/json; charset=UTF-8"},
            method="PUT")
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                payload = json.load(r)
        except urllib.error.HTTPError as e:
            die("update failed for %s: HTTP %s %s" % (vid, e.code, e.read().decode("utf-8", "replace")[:600]))
        st = payload.get("status", {})
        sn = payload.get("snippet", {})
        print("state: %s" % json.dumps({
            "privacyStatus": st.get("privacyStatus"),
            "uploadStatus": st.get("uploadStatus"),
            "containsSyntheticMedia": st.get("containsSyntheticMedia"),
            "madeForKids": st.get("selfDeclaredMadeForKids"),
        }, ensure_ascii=False))
        print("title now: %s" % sn.get("title"))
        print("url: https://youtu.be/%s" % vid)


if __name__ == "__main__":
    main()
