#!/usr/bin/env python3
"""The Short's title has to name what the Short actually opens on.

The title is the only part of a Short most viewers ever read, so a title that
names the smallest thing in the video costs the view before it starts: aw-084
published as «زلزال دهشور» while the opening card and the payoff were both about
365 and Alexandria (2026-12-17). The build had silently fallen back to the last
clip's headline.

The rule: the title must share a content word with the opening card (the first
clip the Short keeps, as the card writes it) or with the card of the payoff clip.
If it shares neither, the title is wrong, not the card.
"""
import argparse
import json
import os
import re
import sys

STOP = set("""في من على عن مع الي إلى اللي هو هي اللي ده دي اللي مش ولا ولا
على اللي اللي اللي اللي اللي""".split())


def norm(t):
    t = re.sub(r"[\u064B-\u0652]", "", str(t))
    t = t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه")
    return t


def content_words(text):
    out = set()
    for w in re.split(r"[^\w\u0600-\u06FF]+", norm(text)):
        w = w.strip()
        if len(w) >= 3 and w not in STOP and not w.isdigit():
            out.add(w)
    return out


def card_text(spec):
    if not spec:
        return ""
    parts = [spec.get("headline") or ""]
    parts += [b for b in (spec.get("bullets") or []) if isinstance(b, str)]
    parts += [i.get("label") or "" for i in (spec.get("items") or []) if isinstance(i, dict)]
    return " ".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()
    ep = os.path.join("episodes", a.episode)
    short_path = os.path.join(ep, "short.json")
    if not os.path.exists(short_path):
        # A 9x16-only episode (سكينة) is one vertical video: there is no separate
        # Short cut, so there is no Short title to check. 2026-12-19.
        print("ok %s: no short.json (a 9x16-only episode), nothing to check" % a.episode)
        return 0
    short = json.load(open(short_path, encoding="utf-8"))
    yt = json.load(open(os.path.join(ep, "youtube.json"), encoding="utf-8"))
    cards = json.load(open(os.path.join(ep, "lines_cards.json"), encoding="utf-8")).get("cards", {})
    narr = json.load(open(os.path.join(ep, "narration.json"), encoding="utf-8"))
    # The title that publishes is the one in youtube.json. short.json carries the
    # episode's own name for the cut, and on aw-084 the two disagreed: the Short
    # went out as «زلزال دهشور» while short.json still said «فيه زلازل في مصر؟».
    title = (yt.get("short", {}).get("title") or "").strip()
    local = (short.get("title") or "").strip()
    if local and title and local != title:
        print("note %s: short.json says %r, youtube.json publishes %r - checking the one that publishes"
              % (a.episode, local, title))
    clips = [str(c) for c in (short.get("clips") or [])]
    if not title:
        print("FAIL %s: the Short has no title" % a.episode)
        return 1
    if not clips:
        print("FAIL %s: the Short keeps no clips" % a.episode)
        return 1
    opening = clips[0]
    payoff_clip = str(narr.get("payoff_clip") or "")
    named = {}
    for label, cid in (("opening", opening), ("payoff", payoff_clip)):
        if cid:
            named[label] = content_words(card_text(cards.get(cid)))
    tw = content_words(title)
    hits = {k: sorted(tw & v) for k, v in named.items()}
    if any(hits.values()):
        print("ok %s: the title %r names %s" % (
            a.episode, title, ", ".join("%s card %s" % (k, "/".join(v)) for k, v in hits.items() if v)))
        return 0
    print("FAIL %s: the title %r names neither the opening card (clip %s) nor the payoff card (clip %s)"
          % (a.episode, title, opening, payoff_clip or "-"))
    for k, v in named.items():
        print("  %s card words: %s" % (k, " ".join(sorted(v))[:160]))
    return 1


if __name__ == "__main__":
    sys.exit(main())
