#!/usr/bin/env python3
"""Build a long test episode by tiling an existing package until it reaches N minutes.

Used to measure real render time and file size for 60-minute episodes without
committing a 60-minute fixture. Assets are hard-linked (copied if that fails).

  python3 tools/make_long_test.py --source episodes/ep2 --seconds 3600 --out episodes/ep60
"""
import argparse
import json
import os
import shutil
from pathlib import Path


def link_or_copy(src, dst):
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists():
        return
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", required=True)
    ap.add_argument("--seconds", type=float, default=3600.0)
    ap.add_argument("--out", required=True)
    ap.add_argument("--slug", default="ep60")
    ap.add_argument("--variant", default="16x9")
    args = ap.parse_args()

    src = Path(args.source).resolve()
    out = Path(args.out).resolve()
    ep = json.loads((src / "episode.json").read_text(encoding="utf-8"))
    var = ep["variants"][args.variant]
    base_scenes = var["scenes"]
    base_audio = var.get("audio", {}).get("clips", [])
    span = max(float(s["end"]) for s in base_scenes)
    target = float(args.seconds)

    scenes, clips = [], []
    r = 0
    while r * span < target - 0.5:
        off = r * span
        for s in base_scenes:
            st, en = off + float(s.get("start", 0)), off + float(s["end"])
            if st >= target:
                break
            scenes.append({"start": st, "end": min(en, target), "source": s["source"],
                           "motion": s.get("motion")})
        for c in base_audio:
            st, en = off + float(c.get("start", 0)), off + float(c["end"])
            if st >= target:
                break
            clips.append({"file": c["file"], "start": st, "end": min(en, target)})
        r += 1

    for s in scenes:
        link_or_copy(src / s["source"], out / s["source"])
    for c in clips:
        link_or_copy(src / c["file"], out / c["file"])
    d = src / "fonts"
    if d.is_dir():
        for f in d.iterdir():
            link_or_copy(f, out / "fonts" / f.name)

    long_ep = {"slug": args.slug, "fps": ep.get("fps", 25),
               "motion_default": ep.get("motion_default", "hold"),
               "variants": {args.variant: {"scenes": scenes, "audio": {"clips": clips}}}}
    out.mkdir(parents=True, exist_ok=True)
    (out / "episode.json").write_text(json.dumps(long_ep, ensure_ascii=False, indent=1), encoding="utf-8")
    print("built %s: %.1fs, %d scenes, %d audio clips"
          % (out, scenes[-1]["end"], len(scenes), len(clips)))


if __name__ == "__main__":
    main()
