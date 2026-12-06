#!/usr/bin/env python3
"""Write the per-platform posting kit for an episode: the vertical cut, its
covers, and a caption with hashtags for each platform, so posting is a copy and
a paste and not a re-edit.

  python3 tools/make_publish.py --episode ep12

What goes where: episodes/<ep>/publish/{tiktok,instagram,facebook}.json plus
publish/cover_vertical_1080x1920.png and publish/cover_square_1080x1080.png.

Captions: episodes/<ep>/publish.json may carry per-platform overrides, which is
where a human writes the words that fit the platform. Without an override the
caption is built from the episode's own Short metadata, cut at that platform's
visible length, and every number in it is one the episode already says.

Nothing here posts anything. There is no API route from this repo to TikTok,
Instagram or Facebook (see episodes/<ep>/publish/README.md), so the kit is what
a publisher picks up.
"""
import argparse
import json
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]

# how much of a caption each surface shows before "more" - the cut is here so a
# number never lands past the fold
PLATFORMS = {
    "tiktok": {"surface": "reels", "visible": 150},
    "instagram": {"surface": "reels", "visible": 220},
    "facebook": {"surface": "reels", "visible": 260},
}


def clip(text, n):
    text = " ".join(text.split())
    if len(text) <= n:
        return text
    cut = text[:n].rsplit(" ", 1)[0].rstrip("،,. ")
    return cut + "…"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()
    pkg = ROOT / "episodes" / args.episode
    meta_path = pkg / "youtube.json"
    if not meta_path.exists():
        print("no youtube.json for %s: nothing to write captions from" % args.episode)
        return
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    short = meta.get("short")
    if not short:
        print("no short entry in youtube.json for %s: no vertical cut to post" % args.episode)
        return
    overrides = {}
    op = pkg / "publish.json"
    if op.exists():
        overrides = json.loads(op.read_text(encoding="utf-8"))

    out = pkg / "publish"
    out.mkdir(exist_ok=True)

    vertical = pkg / "cover_9x16.png"
    wide = pkg / "cover_16x9.png"
    if vertical.exists():
        Image.open(vertical).convert("RGB").save(out / "cover_vertical_1080x1920.png")
    if wide.exists():
        im = Image.open(wide).convert("RGB")
        w, h = im.size
        side = min(w, h)
        im.crop(((w - side) // 2, 0, (w - side) // 2 + side, side)).resize(
            (1080, 1080), Image.LANCZOS).save(out / "cover_square_1080x1080.png")

    base_caption = short.get("description") or short.get("title") or ""
    tags = [t for t in (short.get("tags") or []) if t]
    made = []
    for name, cfg in PLATFORMS.items():
        ov = overrides.get(name, {})
        caption = ov.get("caption") or clip(base_caption, cfg["visible"])
        hashtags = ov.get("hashtags") or ["#" + t.replace(" ", "_") for t in tags[:8]]
        doc = {
            "platform": name,
            "surface": ov.get("surface", cfg["surface"]),
            "video": "out/%s_short.mp4" % args.episode,
            "cover": "publish/cover_vertical_1080x1920.png" if vertical.exists() else "",
            "caption": caption,
            "hashtags": hashtags,
            "caption_visible_chars": cfg["visible"],
            "caption_source": "episodes/%s/publish.json" % args.episode if ov.get("caption") else "youtube.json short description",
            "posts": False,
        }
        if name == "facebook" and wide.exists():
            doc["feed_cover"] = "publish/cover_square_1080x1080.png"
        if ov.get("note"):
            doc["note"] = ov["note"]
        (out / ("%s.json" % name)).write_text(
            json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        made.append(name)
    print("publish kit for %s: %s" % (args.episode, ", ".join(made)))


if __name__ == "__main__":
    main()
