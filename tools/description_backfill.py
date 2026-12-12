#!/usr/bin/env python3
"""Add the affiliate block to the description of videos that are already live.

Marwan's rule from 2026-12-13 puts the tagged amazon.eg link in the description as
well as the first comment. Episodes uploaded before that rule carry no link, and a
description is not fixed by rebuilding: it has to be updated on the video.

videos.update with part=snippet replaces the whole snippet, so this reads the live
snippet first and resends title, description, tags and categoryId unchanged, with
the affiliate block appended only when the tag is not already there.

  python3 tools/description_backfill.py --token-file /tmp/tok_aw.json \
      --episode aw-029 --video LCoQ6s7cBDU --dry-run
  python3 tools/description_backfill.py --token-file /tmp/tok_aw.json \
      --episode aw-029 --video LCoQ6s7cBDU
"""
import argparse
import json
import os
import pathlib
import subprocess
import sys
import time
import urllib.parse
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAG = "tag=1234560c6b-21"
TOKEN_URL = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3/videos"


def access_token(tokfile):
    d = json.loads(pathlib.Path(tokfile).read_text(encoding="utf-8"))
    body = urllib.parse.urlencode({
        "client_id": d.get("client_id") or os.environ["WID"],
        "client_secret": d.get("client_secret") or os.environ["WSEC"],
        "refresh_token": d["refresh_token"], "grant_type": "refresh_token"}).encode()
    return json.load(urllib.request.urlopen(urllib.request.Request(TOKEN_URL, data=body)))["access_token"]


def call(url, token, payload=None, method=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url, data=data, method=method or ("POST" if data else "GET"),
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json"})
    return json.load(urllib.request.urlopen(req))


def affiliate_block(episode):
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "first_comment.py"),
                          "--episode", episode], capture_output=True, text=True)
    if out.returncode != 0:
        sys.stderr.write(out.stderr)
        raise SystemExit(1)
    return out.stdout.strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--token-file", required=True)
    ap.add_argument("--episode", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true",
                    help="rewrite the description even when it already carries a tag")
    a = ap.parse_args()
    token = access_token(a.token_file)
    q = urllib.parse.urlencode({"part": "snippet,status", "id": a.video})
    items = call(API + "?" + q, token).get("items") or []
    if not items:
        print("no such video: %s" % a.video)
        raise SystemExit(1)
    it = items[0]
    sn = it["snippet"]
    desc = sn.get("description") or ""
    print("%s %s | %s | privacy %s" % (a.video, a.episode, sn.get("title"), it["status"]["privacyStatus"]))
    if TAG in desc and not a.force:
        print("  already carries the tag, nothing to do")
        return
    blk = affiliate_block(a.episode)
    import re as _re
    head = _re.split(r"\n\s*\n\s*(?:لينك أمازون:|لينكات أمازون:)", desc)[0].rstrip() if a.force else desc.rstrip()
    new_desc = head + "\n\n" + blk
    print("  description %d -> %d chars" % (len(desc), len(new_desc)))
    if a.dry_run:
        print("  dry run, not written")
        return
    payload = {"id": a.video, "snippet": {
        "title": sn.get("title"), "description": new_desc,
        "tags": sn.get("tags") or [], "categoryId": sn.get("categoryId"),
        "defaultLanguage": sn.get("defaultLanguage")}}
    payload["snippet"] = {k: v for k, v in payload["snippet"].items() if v is not None}
    call(API + "?part=snippet", token, payload, method="PUT")
    q2 = urllib.parse.urlencode({"part": "snippet", "id": a.video})
    ok = False
    for _ in range(4):  # the read can lag the write by a second or two
        back = call(API + "?" + q2, token)["items"][0]["snippet"]
        if TAG in (back.get("description") or ""):
            ok = True
            break
        time.sleep(3)
    print("  read back: tag present=%s, title=%s" % (ok, back.get("title")))
    if not ok:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
