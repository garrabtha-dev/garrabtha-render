#!/usr/bin/env python3
"""The first card has to open the video: a number, or a question.

Main, 2026-12-20: «حاجتين / السحب / الشريحة» opened a card in ez-149 - a topic
title, not a hook. A viewer decides in the first two seconds, so the first card
must carry a number or ask a question; a bare topic title is refused.

Reads the first card of the episode in line order (content.json slots, falling
back to narration key order) and fails when its headline and bullets hold
neither a digit nor a question mark.

  python3 tools/check_opening_card.py --episode ez-149
"""
import argparse, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()
    ep = ROOT / "episodes" / a.episode
    nar = json.loads((ep / "narration.json").read_text(encoding="utf-8"))
    keys = sorted(nar.get("lines") or {}, key=lambda k: int(re.sub(r"\D", "", k) or 0))
    if not keys:
        print("ok %s: no lines, nothing to open" % a.episode)
        return 0
    first = keys[0]
    lc = json.loads((ep / "lines_cards.json").read_text(encoding="utf-8")) if (ep / "lines_cards.json").exists() else {"cards": {}}
    spec = (lc.get("cards") or {}).get(first) or {}
    spec = spec.get("cmp") or spec
    text = " ".join([spec.get("headline") or ""] + [b for b in (spec.get("bullets") or []) if isinstance(b, str)])
    if not text.strip():
        print("FAIL %s: clip %s has no card text; the opening card is empty" % (a.episode, first))
        return 1
    if re.search(r"\d", text) or "؟" in text or "?" in text:
        print("ok %s: the opening card carries a number or a question: %s" % (a.episode, text.strip()[:60]))
        return 0
    print("FAIL %s: the opening card is a topic title, not a hook: %r" % (a.episode, text.strip()[:80]))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
