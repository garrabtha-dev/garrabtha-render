#!/usr/bin/env python3
"""Flag a card word that came from nowhere.

Not a spell checker. Every content word on a card should already exist in the
narration line that card belongs to, or in the source text the episode quotes. A
word that appears in neither is a signal: a generator re-conjugated something, a
template swapped a field into the wrong slot, or someone typed past the source.

The trigger was aw-094, where a card was read as «الأرض بتبريد» (2026-12-17). The
card actually renders «الأرض بتبرد» and the repo has no «بتبريد» anywhere - but a
check that says "this word came from nowhere" is cheap and would have answered
the question in one line instead of a frame inspection.

Default is a warning: it prints and exits 0, because a card may legitimately use
a short label the narration does not say. --strict makes it fail.
"""
import argparse
import json
import os
import re
import sys

STOP = {"من", "في", "على", "عن", "مع", "اللي", "هو", "هي", "ده", "دي", "مش", "ولا",
        "واحد", "بس", "كل", "بين", "لحد", "أقل", "أكتر", "قبل", "بعد", "ال"}


def norm(t):
    t = re.sub(r"[\u064B-\u0652\u0640]", "", str(t))
    return (t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
             .replace("ة", "ه").replace("ى", "ي"))


PREFIXES = ("وال", "بال", "كال", "فال", "لل", "ال", "و", "ب", "ي", "ت", "ن", "ف")


def stem(w):
    """Strip the prefixes Arabic glues on, so يقرب / بيقرب / وبيقرب compare equal."""
    changed = True
    while changed:
        changed = False
        for p in PREFIXES:
            if w.startswith(p) and len(w) - len(p) >= 3:
                w = w[len(p):]
                changed = True
                break
    return w


def words(text):
    out = set()
    for w in re.split(r"[^\w\u0600-\u06FF]+", norm(text)):
        w = w.strip()
        if len(w) >= 3 and w not in STOP and not w.isdigit():
            out.add(stem(w))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args()
    ep = os.path.join("episodes", a.episode)
    narr = json.load(open(os.path.join(ep, "narration.json"), encoding="utf-8"))
    cards = json.load(open(os.path.join(ep, "lines_cards.json"), encoding="utf-8")).get("cards", {})
    spoken = words(" ".join(narr.get("lines", {}).values()))
    src = narr.get("source") or {}
    quoted = words(src.get("quote", "") if isinstance(src, dict) else "")
    for rec in (narr.get("fact_sources") or {}).values():
        if isinstance(rec, dict):
            quoted |= words(rec.get("quote", ""))
    # the quotes live in sources.json for every episode built through a package
    src_path = os.path.join(ep, "sources.json")
    if os.path.exists(src_path):
        for rec in json.load(open(src_path, encoding="utf-8")).values():
            if isinstance(rec, dict):
                quoted |= words(rec.get("quote", ""))
    known = spoken | quoted
    stray = []
    for cid, spec in cards.items():
        text = " ".join([spec.get("headline") or ""] + [b for b in (spec.get("bullets") or []) if isinstance(b, str)])
        for w in words(text):
            if w not in known:
                stray.append((cid, w))
    if stray:
        for cid, w in stray:
            print("warn %s: card %s uses %r, which is in neither the narration nor the source quotes"
                  % (a.episode, cid, w))
        print("%d card word(s) came from nowhere" % len(stray))
        return 1 if a.strict else 0
    print("ok %s: every card word is in the narration or the source quotes" % a.episode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
