#!/usr/bin/env python3
"""Make the episode cover (YouTube thumbnail) in the channel's own look.

Same palette, fonts, honesty chip and footnote as every card in the episode, but
composed for 168x94 in a feed: two readable lines, the product named small, the
product shot big, no bullets. See compose_cover in tools/textcard.py.

--vertical composes the same cover for a 9:16 frame (a Short's cover, and its
opening card): the bands are stacked, and the bottom 15% stays clear for the
Shorts controls.

Every number on the cover has to be one the episode says.

Usage: python3 tools/make_cover.py --episode ep11
       python3 tools/make_cover.py --episode ep11_short --vertical
"""
import argparse
import json
import re
import shutil
from pathlib import Path

from textcard import compose_cover, compose_cover_vertical, edge_violation, rtl_order_ok

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--vertical", action="store_true",
                    help="9:16 cover for a Short, also written as the opening card")
    args = ap.parse_args()
    pkg = ROOT / "episodes" / args.episode

    spec = json.loads((pkg / "cover.json").read_text(encoding="utf-8"))

    # Marawan 2026-12-23, the cover rules: a real image on every cover, no price,
    # no sources line, and the cover filled. A cover with no image is a blank
    # screen with words on it, and it does not get a click.
    img = str(spec.get("image") or "").strip()
    if not img:
        raise SystemExit("cover.json has no image: every cover carries a real picture "
                         "(the product shot, or a Wikimedia Commons photo for a fact episode)")
    if not (pkg / img).exists():
        raise SystemExit("cover image %s is not in the package" % img)
    for field in ("product", "line1", "line2"):
        v = str(spec.get(field) or "")
        if re.search(r"[0-9\u0660-\u0669]", v):
            raise SystemExit("cover %s carries a number (%s): no price and no number on a cover"
                             % (field, v))
    kw = dict(
        product=spec.get("product", ""),
        line1=spec["line1"],
        line2=spec["line2"],
        badge=spec.get("badge", "إزاي تختار"),
        label=spec.get("label", "مراجعة مواصفات - مش تجربة عملية"),
        footnote=spec.get("footnote", ""),
        fill=bool(spec.get("fill", False)),
    )
    if args.vertical or spec.get("shape") == "9x16":
        out = pkg / "cover_9x16.png"
        compose_cover_vertical(pkg / spec.get("image", ""), out, size=(1080, 1920), **kw)
        # the cover is also the Short's first frame, so the two never drift apart
        hook = pkg / "cards" / "hook_9x16.png"
        hook.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(out, hook)
        print("wrote", out, out.stat().st_size, "bytes")
        print("wrote", hook, hook.stat().st_size, "bytes")
        return
    out = pkg / "cover_16x9.png"
    compose_cover(pkg / spec.get("image", ""), out, size=(1280, 720), **kw)
    ok, why = rtl_order_ok()
    if not ok:
        raise SystemExit("cover refuses: the Arabic line does not read right to left (%s)" % why)
    bad = edge_violation(out, margin=60)
    if bad:
        raise SystemExit("cover %s: ink inside the 60 px %s margin - shrink the type or "
                         "split the line before this cover ships" % (out.name, bad))
    print("wrote", out, out.stat().st_size, "bytes")


if __name__ == "__main__":
    main()
