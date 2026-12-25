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
    # the first image anywhere in the package, used as the scene behind a question
    # card when the opening line has no image of its own
    fallback_img = None
    for k in sorted(cards, key=lambda x: int("".join(c for c in x if c.isdigit()) or 0)):
        img = cards[k].get("image")
        if img and (ep / img).exists():
            fallback_img = img
            break
    # a fact episode keeps no picture inside its cards: the one real photo it has is
    # the cover's (a Wikimedia shot, credited in the description). That is the scene
    # the question sits on.
    if not fallback_img and (ep / "cover.json").exists():
        try:
            cov = json.loads((ep / "cover.json").read_text(encoding="utf-8"))
        except Exception:
            cov = {}
        img = cov.get("image") or ""
        if img and (ep / img).exists():
            fallback_img = img

    for key, spec in sorted(cards.items()):
        for shape, size in SHAPES.items():
            out = ep / "cards" / ("%s_%s.png" % (key, shape))
            out.parent.mkdir(exist_ok=True)
            if spec.get("one_question"):
                if not (spec.get("image") or fallback_img):
                    print("WARN %s: a one-question card with no picture behind it - the "
                          "Short opens on a flat card, which is the frame main rejected" % key)
                textcard.compose_question(
                    (ep / (spec.get("image") or fallback_img)) if (spec.get("image") or fallback_img) else None,
                    out, size=size, font_path=textcard.FONT_DEFAULT,
                    question=spec.get("headline", ""),
                    badge=lc.get("badge") or "أول مرة أعرف",
                    footnote=lc.get("footnote") or "")
                made += 1
                continue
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
