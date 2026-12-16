#!/usr/bin/env python3
"""Every listing in the package must have its card in the Short.

gz-167 went public on 2026-12-16 claiming a 1,200 gap while showing only the
first price: its short.json was cut from clips 00, 01 and 03, and the second
listing's card lives on clip 02. The template was right, the package was right,
and no gate looked at the relationship between the two.

The rule: if the package has a Short and two or more listings, every clip that
carries a listing card (listings.json "clip_cards") must be in the Short's clip
list. One listing is a warning (no comparison, nothing false). A fact episode
with no listings is untouched.

Usage:
  python3 tools/check_short_cards.py --episode gz-167
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()

    ep = ROOT / "episodes" / args.episode
    listings_path = ep / "listings.json"
    short_path = ep / "short.json"
    if not listings_path.exists() or not short_path.exists():
        print("%s: no listings or no Short, nothing to check" % args.episode)
        return 0

    listings = json.loads(listings_path.read_text(encoding="utf-8"))
    short = json.loads(short_path.read_text(encoding="utf-8"))
    clip_cards = listings.get("clip_cards") or {}
    if not clip_cards:
        print("%s: no listing cards, nothing to check" % args.episode)
        return 0

    clips = [str(c) for c in (short.get("clips") or [])]
    norm = set()
    for c in clips:
        try:
            norm.add("%02d" % int(c))
        except ValueError:
            norm.add(c)

    missing = []
    for clip, card_id in sorted(clip_cards.items()):
        try:
            key = "%02d" % int(clip)
        except ValueError:
            key = clip
        if key not in norm:
            missing.append((key, card_id))

    # One listing means no comparison, so a Short that skips its card is weak,
    # not false. Two or more listings is the "two prices side by side" premise,
    # and there a missing card is the gz-167 defect.
    if missing and len(clip_cards) < 2:
        for clip, card_id in missing:
            print("WARN %s: the Short skips clip %s (the %s card); single listing, not a false claim"
                  % (args.episode, clip, card_id))
        return 0

    if missing:
        for clip, card_id in missing:
            print("FAIL %s: the Short skips clip %s, which is the only place the %s card appears"
                  % (args.episode, clip, card_id))
        print("")
        print("%d listing card%s in the package never reaches the Short"
              % (len(missing), "" if len(missing) == 1 else "s"))
        return 1

    print("%s: every listing card is in the Short (%d clip%s, %d card%s)"
          % (args.episode, len(norm), "" if len(norm) == 1 else "s",
             len(clip_cards), "" if len(clip_cards) == 1 else "s"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
