#!/usr/bin/env python3
"""Rewrite one uploaded video's title, description and tags from its package.

A correction that lands before the scheduled publish is not a correction to a
published video: the video is still private, nobody has seen the title, and the
package is the source of truth. Main asked for exactly this on gz-187 (2026-12-23):
the Short title carried a price and the long title claimed two different Pampers
lines were the same diaper.

The status object is resent unchanged, so a scheduled publish keeps its publishAt
and a private video stays private.

  python3 tools/update_meta.py --episode gz-187 --video ZGvLuUE6je4 --variant 16x9
  python3 tools/update_meta.py --episode gz-187 --video l22f4i0LKCY --variant short
"""
import argparse, json, sys, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from youtube_upload import access_token, api_get  # noqa: E402

API = "https://www.googleapis.com/youtube/v3"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--variant", required=True, choices=["16x9", "9x16", "short"])
    a = ap.parse_args()
    meta = json.loads((ROOT / "episodes" / a.episode / "youtube.json").read_text(encoding="utf-8"))[a.variant]
    token = access_token()
    cur = api_get(token, "/videos", {"part": "snippet,status", "id": a.video})
    items = cur.get("items") or []
    if not items:
        print("FAIL %s: the API returned no video for that id" % a.video)
        return 1
    it = items[0]
    old = (it.get("snippet") or {}).get("title")
    status = dict(it.get("status") or {})
    payload = {"id": a.video,
               "snippet": {"title": meta["title"],
                           "description": meta["description"],
                           "tags": meta.get("tags") or [],
                           "categoryId": meta.get("categoryId") or (it.get("snippet") or {}).get("categoryId"),
                           "defaultLanguage": (it.get("snippet") or {}).get("defaultLanguage") or "ar"},
               "status": status}
    req = urllib.request.Request(API + "/videos?part=snippet,status",
                                 data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                                 headers={"Authorization": "Bearer " + token,
                                          "Content-Type": "application/json; charset=UTF-8"},
                                 method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            out = json.load(r)
    except urllib.error.HTTPError as e:
        print("FAIL %s: HTTP %s %s" % (a.video, e.code, e.read().decode("utf-8", "replace")[:600]))
        return 1
    sn = out.get("snippet") or {}
    st = out.get("status") or {}
    print("old title: %s" % old)
    print("new title: %s" % sn.get("title"))
    print("privacy: %s publishAt: %s" % (st.get("privacyStatus"), st.get("publishAt") or "none"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
