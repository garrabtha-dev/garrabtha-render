#!/usr/bin/env python3
"""Make the episode cover (YouTube thumbnail) in the channel's own look.

Same palette, fonts, honesty chip and footnote as every card in the episode, but
composed for 168x94 in a feed: two readable lines, the product named small, the
product shot big, no bullets. See compose_cover in tools/textcard.py.

Every number on the cover has to be one the episode says.

Usage: python3 tools/make_cover.py --episode ep11
"""
import argparse
import json
from pathlib import Path

from textcard import compose_cover

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()
    pkg = ROOT / "episodes" / args.episode

    spec = json.loads((pkg / "cover.json").read_text(encoding="utf-8"))
    out = pkg / "cover_16x9.png"
    compose_cover(
        pkg / spec.get("image", ""),
        out,
        size=(1280, 720),
        product=spec.get("product", ""),
        line1=spec["line1"],
        line2=spec["line2"],
        badge=spec.get("badge", "إزاي تختار"),
        label=spec.get("label", "مراجعة مواصفات - مش تجربة عملية"),
        footnote=spec.get("footnote", "دي أرقام الشركة وصفحات المتاجر، مش قياسي"),
    )
    print("wrote", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
