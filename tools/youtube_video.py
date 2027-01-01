#!/usr/bin/env python3
"""Read a video's real state from YouTube, or delete a video and prove it is gone.

The publish gate is "do not say it is published until the state has been read back
from the API". This is that read. Standard library only; credentials come from the
environment (YT_CLIENT_ID, YT_CLIENT_SECRET, YT_REFRESH_TOKEN), never from the repo.

  python3 tools/youtube_video.py --state VIDEO_ID
  python3 tools/youtube_video.py --delete VIDEO_ID --confirm VIDEO_ID
  python3 tools/youtube_video.py --delete VIDEO_ID --confirm VIDEO_ID --force

--force skips the pre-read, for a token that can write but not read. Only for a video
whose id you already know is a test upload.

--delete refuses a public video, a video with a scheduled publish, and a mismatched
confirm, and it re-reads after the delete so a delete that did not happen cannot be
reported as one.
"""
import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from youtube_upload import access_token  # noqa: E402

API = "https://www.googleapis.com/youtube/v3/videos"


def call(token, url, method="GET"):
    req = urllib.request.Request(url, headers={"Authorization": "Bearer " + token}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            body = r.read().decode("utf-8", "replace")
            return (json.loads(body) if body.strip() else {}), None
    except urllib.error.HTTPError as e:
        return None, (e.code, e.read().decode("utf-8", "replace")[:600])


def read(token, vid):
    url = "%s?part=snippet,status,fileDetails,statistics&id=%s" % (API, urllib.parse.quote(vid))
    data, err = call(token, url)
    if err:
        return None, "HTTP %s %s" % err
    items = (data or {}).get("items") or []
    if not items:
        return None, "not found"
    it = items[0]
    st = it.get("status", {})
    fd = it.get("fileDetails", {}) or {}
    vsd = fd.get("videoStreamingData", {}) or {}
    w = vsd.get("widthPixels") or 0
    h = vsd.get("heightPixels") or 0
    try:
        ms = int(fd.get("durationMs") or 0)
    except (TypeError, ValueError):
        ms = 0
    shape = ""
    if w and h:
        shape = "16x9" if w > h else ("9x16" if h > w else "square")
    th = (it.get("snippet", {}).get("thumbnails") or {})
    tw = thh = 0
    for key in ("maxres", "standard", "high", "medium", "default"):
        t = th.get(key) or {}
        if t.get("width") and t.get("height"):
            tw, thh = t["width"], t["height"]
            break
    return {
        "id": it.get("id", vid),
        "title": it.get("snippet", {}).get("title", ""),
        "description": it.get("snippet", {}).get("description", ""),
        "privacy": st.get("privacyStatus", ""),
        "uploadStatus": st.get("uploadStatus", ""),
        "publishAt": st.get("publishAt", ""),
        "madeForKids": st.get("selfDeclaredMadeForKids"),
        "width": w,
        "height": h,
        "shape": shape,
        "duration_secs": round(ms / 1000.0, 1) if ms else None,
        "thumb": [tw, thh],
        "thumb_shape": ("16x9" if tw > thh else ("9x16" if thh > tw else "")) if tw and thh else "",
        "views": (it.get("statistics") or {}).get("viewCount"),
        "comments": (it.get("statistics") or {}).get("commentCount"),
    }, None


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state", default="")
    p.add_argument("--describe", default="",
                   help="print what the description actually says: its length, first line and last "
                        "line, read from the API rather than from the package (main, 2026-12-29)")
    p.add_argument("--delete", default="")
    p.add_argument("--confirm", default="")
    p.add_argument("--force", action="store_true",
                   help="skip the pre-read; only for a known test upload")
    args = p.parse_args()

    token = access_token()
    if token is None:
        print("skipped: YT_CLIENT_ID / YT_CLIENT_SECRET / YT_REFRESH_TOKEN not set")
        return 0

    if args.describe:
        st, err = read(token, args.describe)
        if err:
            print("describe: %s %s" % (args.describe, err))
            return 1
        desc = st.get("description") or ""
        lines = [ln for ln in desc.split("\n")]
        print(json.dumps({
            "id": args.describe,
            "chars": len(desc),
            "first": lines[0] if lines else "",
            "last": next((ln for ln in reversed(lines) if ln.strip()), ""),
            "link_first": "tag=1234560c6b-21" in (lines[0] if lines else ""),
            "disclosure_last": "تسويق بالعمولة" in (next((ln for ln in reversed(lines) if ln.strip()), "")),
        }, ensure_ascii=False))
        return 0

    if args.state:
        ids = [v.strip() for v in args.state.split(",") if v.strip()]
        rc = 0
        for vid in ids:
            st, err = read(token, vid)
            if err:
                print("state: %s %s" % (vid, err))
                rc = 1
                continue
            print(json.dumps(st, ensure_ascii=False))
        return rc

    if not args.delete:
        print("ERROR: nothing to do; pass --state or --delete", file=sys.stderr)
        return 2
    if args.confirm != args.delete:
        print("ERROR: --confirm must repeat the same id as --delete", file=sys.stderr)
        return 2
    if args.force:
        print("force: skipping the pre-read; deleting %s on the caller's word" % args.delete)
        st, err = {"privacy": "", "publishAt": ""}, None
    else:
        st, err = read(token, args.delete)
    if err:
        print("ERROR: cannot read %s before deleting: %s" % (args.delete, err), file=sys.stderr)
        return 1
    if st["privacy"] == "public":
        print("ERROR: %s is public; refusing to delete a published video" % args.delete,
              file=sys.stderr)
        return 1
    if st.get("publishAt"):
        print("ERROR: %s has a scheduled publish; refusing" % args.delete, file=sys.stderr)
        return 1
    url = "%s?id=%s" % (API, urllib.parse.quote(args.delete))
    _, err = call(token, url, method="DELETE")
    if err and err[0] != 404:
        print("ERROR: delete failed: HTTP %s %s" % err, file=sys.stderr)
        return 1
    print("delete call accepted: %s (HTTP %s)" % (args.delete, err[0] if err else 204))
    st2, err2 = read(token, args.delete)
    if err2 == "not found":
        print("deleted: %s is gone (API says not found)" % args.delete)
        return 0
    if err2:
        print("delete call accepted but the state cannot be read back: %s" % err2)
        return 1
    print("ERROR: delete returned but the video is still readable: %s"
          % json.dumps(st2, ensure_ascii=False), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
