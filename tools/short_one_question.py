#!/usr/bin/env python3
"""One question, one visual, as little text as possible - the sakina shape, applied
to an awelmarra-eg Short for the one-week test main asked for on 2026-12-25.

Why this exists: sakina's 9 Shorts average 614 views with every one past 100, while
the first 7 Shorts on the other three channels average 165-186 with 29-71% past 100,
and sakina's are younger. The reading main chose is that the content shape is what
differs, not the posting pace, so the shape is what gets tested on one channel.

What it changes, on the package only:
  * the opening card becomes the question, with no bullets under it;
  * short.json keeps the opening clip and drops the rest, so the Short is one card
    and one visual rather than a cut of several;
  * nothing else in the package moves - the long keeps its own cards.

  python3 tools/short_one_question.py --episode aw-093 --question "تحت شوارع حلوان إيه؟"
  python3 tools/short_one_question.py --episode aw-093 --check
"""
import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--question", default="")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    ep = ROOT / "episodes" / a.episode
    short = json.loads((ep / "short.json").read_text(encoding="utf-8"))
    # A fact episode draws its cards from lines_cards.json (fact_cards.py); a listing
    # episode carries card_text in content.json. Whichever this package uses is the
    # file that holds the opening card.
    lines_path = ep / "lines_cards.json"
    content_path = ep / "content.json"
    lines = json.loads(lines_path.read_text(encoding="utf-8")) if lines_path.exists() else None
    content = json.loads(content_path.read_text(encoding="utf-8")) if content_path.exists() else None
    if lines is not None and (lines.get("cards") or {}):
        holder = lines["cards"]
        first_key = sorted(holder, key=lambda k: int("".join(c for c in k if c.isdigit()) or 0))[0]
    elif content is not None and (content.get("slots") or {}).get("card_text"):
        holder = content["slots"]["card_text"]
        first_key = 0
    else:
        raise SystemExit("%s has no cards to reshape" % a.episode)
    first = holder[first_key] or {}
    clips = short.get("clips") or []
    already = (len(clips) == 1 and not (first.get("bullets") or []))

    if a.check:
        print("%s: clips=%s headline=%r bullets=%r -> %s"
              % (a.episode, clips, first.get("headline"), first.get("bullets"),
                 "already the one-question shape" if already else "needs reshaping"))
        return 0 if already else 1

    q = (a.question or "").strip()
    if not q:
        raise SystemExit("--question is required: the hook is authored, not generated")
    if not q.endswith(("؟", "?")):
        raise SystemExit("the hook must be a question, and it is not: %r" % q)

    first["headline"] = q
    first["bullets"] = []
    first["one_question"] = True
    holder[first_key] = first
    if lines is not None and (lines.get("cards") or {}):
        lines["cards"] = holder
        # no chip: main's shape for the test is one question, one visual, no list,
        # no chip. The channel name stays, it is the brand, not a label.
        lines["label"] = ""
        lines_path.write_text(json.dumps(lines, ensure_ascii=False, indent=1) + "\n",
                              encoding="utf-8")
    else:
        content["slots"]["card_text"] = holder
        content_path.write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n",
                                encoding="utf-8")

    short["clips"] = [clips[0]] if clips else ["00"]
    short["max_seconds"] = 20
    short["title"] = q
    (ep / "short.json").write_text(
        json.dumps(short, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("%s: opening card is now %r with no bullets; the Short is clip %s only"
          % (a.episode, q, short["clips"][0]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
