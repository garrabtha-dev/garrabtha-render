#!/usr/bin/env python3
"""Draw the finished cards for a card_hold (fact) episode.

card_hold has no card_text slot: the renderer holds a PNG per line, so the
cards are drawn once, committed, and never drawn at compile time. The words
come from lines_cards.json, which is the same file the spoken lines are
checked against by tools/check_cards.py.

  python3 tools/fact_cards.py --episode aw-045
"""
import argparse, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import textcard  # noqa: E402

SHAPES = {"16x9": (1920, 1080), "9x16": (1080, 1920)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()
    ep = ROOT / "episodes" / a.episode
    lc = json.loads((ep / "lines_cards.json").read_text(encoding="utf-8"))
    cards = lc["cards"]
    made = 0
    for key, spec in sorted(cards.items()):
        for shape, size in SHAPES.items():
            out = ep / "cards" / ("%s_%s.png" % (key, shape))
            out.parent.mkdir(exist_ok=True)
            textcard.compose_spec(
                (ep / spec["image"]) if spec.get("image") else None,
                out, size=size, font_path=textcard.FONT_DEFAULT,
                headline=spec.get("headline", ""),
                bullets=spec.get("bullets") or [],
                badge=lc.get("badge") or "أول مرة أعرف",
                # an explicit "" means no chip (the one-question Short); a missing
                # key keeps the usual label
                label=lc.get("label", "حقائق — مش رأي"),
                footnote=lc.get("footnote") or "")
            made += 1
    print("drew %d cards for %s" % (made, a.episode))


if __name__ == "__main__":
    main()
