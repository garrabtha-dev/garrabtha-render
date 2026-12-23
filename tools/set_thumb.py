#!/usr/bin/env python3
"""Attach an episode's finished cover to a video that is already uploaded.

The daily upload cap is low (ten in one day was the observed figure on
awelmarra-eg, docs/upload-limits.md), so a cover fix must not cost an upload.
thumbnails.set is 50 units from the general bucket and changes nothing else.

  python3 tools/set_thumb.py --episode gz-176 --video tWqrUXznUbg
  python3 tools/set_thumb.py --episode aw-079 --video v8vzoYfvrFs --shape 16x9
"""
import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from youtube_upload import access_token, set_thumbnail  # noqa: E402


def channel_of(slug):
    for name in ("content.json", "episode.json"):
        p = ROOT / "episodes" / slug / name
        if p.exists():
            ch = json.loads(p.read_text(encoding="utf-8")).get("channel") or ""
            if ch:
                return ch
    return "ezaytekhtar"


def use_channel_secrets(channel):
    """Point YT_* at this channel's own grant, the way render.yml does."""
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--video", required=True)
    ap.add_argument("--shape", default="16x9", choices=["16x9", "9x16"])
    a = ap.parse_args()

    channel = channel_of(a.episode)
    prefix = use_channel_secrets(channel)
    print("episode %s on %s (secrets prefix %s)" % (a.episode, channel, prefix))

    cover = ROOT / "episodes" / a.episode / ("cover_%s.png" % a.shape)
    if not cover.exists():
        raise SystemExit("no cover at %s - run tools/make_cover.py first" % cover)
    token = access_token()
    if not token:
        raise SystemExit("no token for %s" % channel)
    ok = set_thumbnail(token, a.video, str(cover))
    print("thumbnail %s for %s (%s, %d bytes)"
          % ("set" if ok else "FAILED", a.video, cover.name, cover.stat().st_size))
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
