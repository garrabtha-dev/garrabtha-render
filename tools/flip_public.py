#!/usr/bin/env python3
"""Flip uploaded videos to their final privacy and read the state back.

videos.update with part=status replaces the whole status object, so every field
has to be resent or YouTube resets it. This does that, then reads the video back
with videos.list and refuses to report a video as public unless the API answers
public.

Standard library only, same OAuth env vars as the rest of the tools:

  python3 tools/flip_public.py --prefix AW_ --ids abc123,def456 --privacy public
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3/videos"


def access_token(prefix):
    body = urllib.parse.urlencode({
        "client_id": os.environ.get(prefix + "CLIENT_ID", "").strip(),
        "client_secret": os.environ.get(prefix + "CLIENT_SECRET", "").strip(),
        "refresh_token": os.environ.get(prefix + "REFRESH_TOKEN", "").strip(),
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(TOKEN_URL, data=body, method="POST")
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]


def call(url, token, method="GET", payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        return {"error": json.loads(exc.read().decode() or "{}")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prefix", default="AW_")
    ap.add_argument("--ids", required=True, help="comma separated video ids")
    ap.add_argument("--privacy", default="public")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--comment-text", default="", help="posted AFTER the video is public")
    ap.add_argument("--episode", default="", help="build the comment from tools/first_comment.py")
    args = ap.parse_args()

    ids = [i.strip() for i in args.ids.split(",") if i.strip()]
    if not ids:
        raise SystemExit("no ids")
    token = access_token(args.prefix)

    bad = []
    for vid in ids:
        status = {
            "privacyStatus": args.privacy,
            "license": "youtube",
            "embeddable": True,
            "publicStatsViewable": True,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,
        }
        if args.dry_run:
            print("%s would be set to %s" % (vid, args.privacy))
            continue
        got = call(API + "?part=status", token, "PUT", {"id": vid, "status": status})
        if "error" in got:
            reason = got["error"].get("error", {}).get("errors", [{}])[0].get("reason", "?")
            print("%s: write refused (%s)" % (vid, reason))
            bad.append(vid)
            continue
        # read it back: the write response is not the proof the user asked for.
        # videos.list lags a second or two behind videos.update, so an immediate
        # read can answer the old privacy and turn a good write into a false
        # "NOT CONFIRMED" (measured 2026-12-31 on sk-012 and sk-014). Retry.
        import time as _time
        back, item = {}, {}
        for _attempt in range(5):
            back = call(API + "?part=status,snippet&id=" + vid, token)
            item = (back.get("items") or [{}])[0]
            if item.get("status", {}).get("privacyStatus") == args.privacy:
                break
            _time.sleep(3)
        st = item.get("status", {})
        print("%s | %s | privacy=%s upload=%s embed=%s stats=%s" % (
            vid, (item.get("snippet", {}).get("title") or "")[:40],
            st.get("privacyStatus"), st.get("uploadStatus"),
            st.get("embeddable"), st.get("publicStatsViewable")))
        if st.get("privacyStatus") != args.privacy:
            bad.append(vid)
            continue
        # A comment on a private video is refused with 403 forbidden (measured
        # 2026-12-07 20:21 on this very channel), so the comment goes after the
        # flip, never before it.
        text = args.comment_text
        if not text and args.episode:
            import subprocess
            text = subprocess.run([sys.executable, "tools/first_comment.py",
                                   "--episode", args.episode],
                                  capture_output=True, text=True).stdout.strip()
        if text and args.privacy == "public":
            posted = call("https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
                          token, "POST", {"snippet": {"videoId": vid,
                                                      "topLevelComment": {"snippet": {"textOriginal": text}}}})
            cid = posted.get("id")
            if not cid:
                reason = posted.get("error", {}).get("error", {}).get("errors", [{}])[0].get("reason", "?")
                print("%s: comment refused (%s)" % (vid, reason))
                bad.append(vid + "(comment)")
            else:
                # the comment thread takes a few seconds to appear in a read
                import time
                got = None
                for _ in range(4):
                    back = call("https://www.googleapis.com/youtube/v3/commentThreads?part=snippet&videoId=" + vid, token)
                    got = (back.get("items") or [{}])[0].get("id")
                    if got == cid:
                        break
                    time.sleep(4)
                print("%s: comment %s, read back %s" % (vid, cid, got))
                if got != cid:
                    bad.append(vid + "(comment readback)")

    if bad:
        print("NOT CONFIRMED: " + ", ".join(bad))
        raise SystemExit(1)


if __name__ == "__main__":
    main()
