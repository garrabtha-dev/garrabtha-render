#!/usr/bin/env python3
"""Make the episode cover (YouTube thumbnail) from the same card template.

The cover is not a new design: it is compose_spec, the function that draws every
card in the episode, at 1280x720. Same colours, same fonts, same honesty label,
same footnote - so a viewer who clicks sees the video they were promised.

Every number on the cover has to be one the episode says. Keep it to the two
prices and their difference.

Usage: python3 tools/make_cover.py --episode ep11
"""
import argparse
import json
from pathlib import Path

from textcard import compose_spec

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()
    pkg = ROOT / "episodes" / args.episode

    spec = json.loads((pkg / "cover.json").read_text(encoding="utf-8"))
    out = pkg / "cover_16x9.png"
    compose_spec(
        pkg / spec.get("image", ""),
        out,
        size=(1280, 720),
        headline=spec["headline"],
        bullets=spec.get("bullets") or [],
        badge=spec.get("badge", "إزاي تختار"),
        label=spec.get("label", "مراجعة مواصفات - مش تجربة عملية"),
        footnote=spec.get("footnote", "دي أرقام الشركة وصفحات المتاجر، مش قياسي"),
    )
    print("wrote", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
