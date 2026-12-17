#!/usr/bin/env python3
"""A percentage on a card has to say what it is a percentage of.

aw-091's cards said «الثوريوم من 6 لـ10 في المية» and «اليورانيوم من 0.2 لـ0.4 في
المية» (2026-12-17). The paper says those are shares OF THE MONAZITE, and the
second is uranium oxide, not the element. The narration was right because «فيه»
tied the number back to the monazite; the cards dropped the two words that made
the claim true, and a card is what most viewers read.

The rule this enforces: every "في المية" on a card must be followed by "من" and
its base, in the same card. A card that cannot say what its share is of does not
ship. The compound rule (oxide vs element) is written in
docs/card-writing-rules.md, because it needs the source to judge.
"""
import argparse
import json
import os
import re
import sys


def card_strings(spec):
    out = [spec.get("headline") or ""]
    out += [b for b in (spec.get("bullets") or []) if isinstance(b, str)]
    out += [i.get("label") or "" for i in (spec.get("items") or []) if isinstance(i, dict)]
    return " ".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()
    ep = os.path.join("episodes", a.episode)
    cards = json.load(open(os.path.join(ep, "lines_cards.json"), encoding="utf-8")).get("cards", {})
    listings_path = os.path.join(ep, "listings.json")
    if os.path.exists(listings_path):
        for c in json.load(open(listings_path, encoding="utf-8")).get("cards", []):
            cards.setdefault(c.get("id"), {"headline": c.get("name", ""), "bullets": []})
    bad = []
    checked = 0
    for cid, spec in cards.items():
        text = card_strings(spec)
        for m in re.finditer(r"(في\s+المية|%)", text):
            checked += 1
            tail = text[m.end():].lstrip()
            if not tail.startswith("من"):
                bad.append((cid, text.strip()))
                break
    if bad:
        for cid, text in bad:
            print("FAIL card %s: a percentage with no base - %r" % (cid, text[:110]))
        print("%d card(s) carry a share without saying what it is a share of" % len(bad))
        return 1
    print("ok %s: %d percentage(s) on cards, each names its base" % (a.episode, checked))
    return 0


if __name__ == "__main__":
    sys.exit(main())
