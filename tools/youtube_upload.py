#!/usr/bin/env python3
"""Upload one rendered video to YouTube with the channel's own OAuth token.

Standard library only. Credentials come from the environment, never from the repo:

  YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN

Usage:
  python3 tools/youtube_upload.py --file out/ep2_9x16.mp4 --metadata episodes/ep2/youtube.json

The metadata file holds the title/description/tags per variant, for example:

  {
    "16x9": {"title": "...", "description": "...", "tags": ["..."], "categoryId": "22"},
    "9x16": {"title": "...", "description": "...", "tags": ["..."], "categoryId": "22", "short": true}
  }

Privacy defaults to "private". A scheduled publish needs --publish-at (RFC3339, UTC).
If the credentials are missing the script prints a skip line and exits 0, so the
workflow can run without the upload secret.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = (
    "https://www.googleapis.com/upload/youtube/v3/videos"
    "?uploadType=resumable&part=snippet,status"
)


def die(msg):
    print("ERROR: " + msg, file=sys.stderr)
    sys.exit(1)


def access_token():
    cid = os.environ.get("YT_CLIENT_ID", "").strip()
    secret = os.environ.get("YT_CLIENT_SECRET", "").strip()
    refresh = os.environ.get("YT_REFRESH_TOKEN", "").strip()
    if not (cid and secret and refresh):
        return None
    body = urllib.parse.urlencode(
        {
            "client_id": cid,
            "client_secret": secret,
            "refresh_token": refresh,
            "grant_type": "refresh_token",
        }
    ).encode()
    req = urllib.request.Request(
        TOKEN_URL, data=body, headers={"Content-Type": "application/x-www-form-urlencoded"}
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            payload = json.load(r)
    except urllib.error.HTTPError as e:
        die("token refresh failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:600]))
    if "access_token" not in payload:
        die("token refresh returned no access_token: %s" % json.dumps(payload)[:400])
    # Google shortens this to ~7 days while the OAuth app stays in Testing.
    if "refresh_token_expires_in" in payload:
        days = payload["refresh_token_expires_in"] / 86400.0
        print("note: refresh token expires in %.1f days (app is in Testing mode)" % days)
    return payload["access_token"]


def variant_key(path):
    name = os.path.basename(path)
    if "short" in name:
        return "short"
    return "9x16" if "9x16" in name else "16x9"


def build_body(meta, args):
    snippet = {
        "title": (meta["title"] + getattr(args, "title_suffix", ""))[:100],
        "description": meta.get("description", "")[:4900],
        "categoryId": str(meta.get("categoryId", "22")),
    }
    if meta.get("tags"):
        snippet["tags"] = meta["tags"]
    if meta.get("defaultLanguage"):
        snippet["defaultLanguage"] = meta["defaultLanguage"]
    status = {
        "privacyStatus": args.privacy,
        "selfDeclaredMadeForKids": bool(meta.get("madeForKids", False)),
        # the narration is synthetic, so the platform's own disclosure field is
        # answered yes here, at upload. This is not the on-screen AI label the
        # channel refused; it is YouTube's status field.
        "containsSyntheticMedia": True,
    }
    if args.publish_at:
        status["privacyStatus"] = "private"
        status["publishAt"] = args.publish_at
    return {"snippet": snippet, "status": status}


def upload(token, path, body):
    size = os.path.getsize(path)
    start = urllib.request.Request(
        UPLOAD_URL,
        data=json.dumps(body).encode(),
        headers={
            "Authorization": "Bearer " + token,
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": "video/mp4",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(start, timeout=120) as r:
            session = r.headers.get("Location")
    except urllib.error.HTTPError as e:
        die("upload start failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:600]))
    if not session:
        die("upload start returned no resumable session URL")

    with open(path, "rb") as fh:
        data = fh.read()
    put = urllib.request.Request(
        session,
        data=data,
        headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
        method="PUT",
    )
    try:
        with urllib.request.urlopen(put, timeout=1800) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        die("upload failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:600]))


def set_thumbnail(token, video_id, path):
    """Attach the episode cover. Needs the channel verified for custom thumbnails."""
    if not os.path.exists(path):
        print("thumbnail skipped: no such file %s" % path)
        return False
    with open(path, "rb") as fh:
        data = fh.read()
    url = ("https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
           "?videoId=%s&uploadType=media" % urllib.parse.quote(video_id))
    req = urllib.request.Request(
        url, data=data,
        headers={"Authorization": "Bearer " + token,
                 "Content-Type": "image/png",
                 "Content-Length": str(len(data))},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return bool(json.load(r))
    except urllib.error.HTTPError as e:
        print("thumbnail failed: HTTP %s %s" % (e.code, e.read().decode("utf-8", "replace")[:400]),
              file=sys.stderr)
        return False


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--file", required=True)
    p.add_argument("--metadata", required=True)
    p.add_argument("--privacy", default="private", choices=["private", "unlisted", "public"])
    p.add_argument("--publish-at", default="")
    p.add_argument("--thumbnail", default="", help="image to set as the video thumbnail")
    p.add_argument("--title-suffix", default="",
                   help="appended to the title at upload time only, e.g. ' (v2)' for a re-upload; "
                        "the metadata file stays clean so the suffix cannot leak into a publish")
    p.add_argument("--dry-run", action="store_true")
    args = p.parse_args()

    if not os.path.exists(args.file):
        die("no such file: " + args.file)
    with open(args.metadata, encoding="utf-8") as fh:
        meta_all = json.load(fh)
    key = variant_key(args.file)
    if key not in meta_all:
        die("metadata has no '%s' entry for %s" % (key, os.path.basename(args.file)))
    body = build_body(meta_all[key], args)
    print("variant: %s" % key)
    print("title: %s" % body["snippet"]["title"])
    print("privacy: %s publishAt: %s" % (body["status"]["privacyStatus"], body["status"].get("publishAt", "-")))
    if args.dry_run:
        print("dry run, nothing uploaded")
        return

    token = access_token()
    if token is None:
        print("skipped: YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN not set")
        return
    res = upload(token, args.file, body)
    vid = res.get("id", "")
    print("uploaded id: %s" % vid)
    print("url: https://youtu.be/%s" % vid)
    print("status: %s" % json.dumps(res.get("status", {}), ensure_ascii=False))
    if args.thumbnail and vid:
        if set_thumbnail(token, vid, args.thumbnail):
            print("thumbnail set from %s" % args.thumbnail)


if __name__ == "__main__":
    main()
