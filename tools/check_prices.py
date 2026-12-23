#!/usr/bin/env python3
"""Read every spoken price back and compare it to the price it came from.

The card check asks "is this number said?"; this asks the other way round: "does
the line say the number it is standing in front of?" A price line was recorded
for a listing card, so the number in the line has to be that card's price. The
line is written in Arabic words, so it is parsed back into numbers first, with
the same parser the card check uses.

What it reads: narration.json (the words each clip was generated from) and
listings.json (which clip belongs to which listing card, and that card's price).
A clip with no listing card is skipped: not every line is a price.

It cannot hear the audio. A synthesiser that mispronounces a number it was given
correctly would pass here, because the words were right; everything upstream of
the synthesiser is checked.

Usage: python3 tools/check_prices.py --episode ep11
"""
import argparse, re
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_cards import parse_numbers  # noqa: E402
from arabic_numbers import to_words  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


# a model code like FV2831E2 is not a price: the number has to stand alone
NUM = __import__("re").compile(r"(?<![A-Za-z0-9])\d[\d,]{2,}(?![A-Za-z0-9])")


def price_like_numbers(text):
    """Every number in a title that reads like a price: 1,699, 1699, 60."""
    out = set()
    for m in NUM.finditer(text or ""):
        digits = m.group(0).replace(",", "")
        if digits.isdigit():
            out.add(int(digits))
    return out


def check_titles(pkg, listings):
    """The title is published too. A price in a title has to be a price on a page.

    This is the check that a stale number in youtube.json cannot survive: the
    titles are written once and the pages are re-read later, so a title can keep
    a number the pages no longer say (gz-020 shipped a Short titled 1,779 while
    every card, the voice and the description said 1,759).
    """
    cards = [c for c in listings.get("cards", []) if c.get("price") is not None]
    allowed = set()
    for c in cards:
        allowed.add(int(float(c["price"])))
        if c.get("was") is not None:
            allowed.add(int(float(c["was"])))
    prices = sorted(int(float(c["price"])) for c in cards)
    if len(prices) == 2:
        allowed.add(abs(prices[1] - prices[0]))
    # a title also carries specs (900 واط) and was-prices quoted in a note, so a
    # number counts as grounded when it is written anywhere in the episode's own
    # page data; a number that is in no file came from memory, not from a page
    for name in ("listings.json", "sources.json"):
        f = pkg / name
        if f.exists():
            allowed |= price_like_numbers(f.read_text(encoding="utf-8"))
    titles = []
    yt = pkg / "youtube.json"
    if yt.exists():
        for variant, meta in json.loads(yt.read_text(encoding="utf-8")).items():
            if isinstance(meta, dict) and meta.get("title"):
                titles.append(("%s (youtube.json)" % variant, meta["title"]))
    sh = pkg / "short.json"
    if sh.exists():
        t = json.loads(sh.read_text(encoding="utf-8")).get("title")
        if t:
            titles.append(("short (short.json)", t))
    # Owner rule (2026-12-22, restated 2026-12-23 after gz-187 shipped a Short
    # titled with a price): no price in any title, at all. A price in a title goes
    # stale the moment the page changes, and it is the first thing a viewer reads.
    # This is a refusal, not a consistency check: a title that names an amount in
    # pounds is wrong even when the amount is the price on the card.
    CURRENCY = re.compile(r"\d[\d,\.]*\s*(جنيه|جنيهًا|ج\.م|EGP|LE|ريال|درهم|دولار)", re.IGNORECASE)
    priced = [(where, title) for where, title in titles if CURRENCY.search(title or "")]
    if priced:
        for where, title in priced:
            print("FAIL %s: the title carries a price: %r" % (where, title))
        print("")
        print("a price belongs on the card and in the description, never in the title")
        return 1
    bad = []
    for where, title in titles:
        for n in sorted(price_like_numbers(title)):
            if n not in allowed:
                bad.append("%s: the title says %s, which is no price on any card (%s)"
                           % (where, "{:,}".format(n),
                              ", ".join("{:,}".format(a) for a in sorted(allowed)) or "none"))
    if bad:
        for b in bad:
            print("FAIL %s" % b)
        print("")
        print("%d number%s in a title came from nowhere" % (len(bad), "" if len(bad) == 1 else "s"))
        return 1
    print("checked %d title%s: every price in a title is a price on a card"
          % (len(titles), "" if len(titles) == 1 else "s"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()

    pkg = ROOT / "episodes" / args.episode
    listings_path = pkg / "listings.json"
    if not listings_path.exists():
        print("%s has no listings.json: no spoken price to read back" % args.episode)
        return 0
    listings = json.loads(listings_path.read_text(encoding="utf-8"))
    from expand_lines import expand, load as load_lines
    _nar, _listings = load_lines(pkg)
    raw_lines = {k: expand(v, _nar, _listings)
                 for k, v in json.loads((pkg / "narration.json").read_text(encoding="utf-8"))["lines"].items()}
    # clip 5 in the card map and clip 05 in the narration are the same clip
    lines = {}
    for k, v in raw_lines.items():
        key = str(int(k)) if str(k).isdigit() else str(k)
        lines[key] = v
    cards = {c["id"]: c for c in listings.get("cards", [])}

    failures, checked, skipped = [], 0, []
    for clip, card_id in sorted(listings.get("clip_cards", {}).items(),
                                key=lambda kv: int(kv[0]) if kv[0].isdigit() else 0):
        card = cards.get(card_id)
        line = lines.get(str(int(clip)) if str(clip).isdigit() else clip)
        if not card or card.get("price") is None:
            skipped.append("clip %s: %s has no price" % (clip, card_id))
            continue
        if line is None:
            failures.append("clip %s: the listing %s is spoken by no line" % (clip, card_id))
            continue
        said = parse_numbers(line)
        checked += 1
        price = float(card["price"])
        # parse_numbers is lossy on compounds like "ألف ومية وحداشر" (1111); the
        # words the price itself generates are the exact form the line must carry
        if price not in said and to_words(price) not in line:
            failures.append(
                "clip %s (%s): the line says %s, the page price is %s - %s"
                % (clip, card_id, ", ".join("%g" % n for n in sorted(said)) or "no number",
                   "%g" % price, line))
            continue
        was = card.get("was")
        if was is not None and float(was) in said and float(was) == price:
            failures.append("clip %s (%s): the was-price and the price are the same number"
                            % (clip, card_id))

    print("read back %d spoken price%s" % (checked, "" if checked == 1 else "s"))
    for s in skipped:
        print("  skipped: %s" % s)
    if failures:
        print("")
        for f in failures:
            print("FAIL %s" % f)
        print("")
        print("%d spoken price%s does not match the price it came from"
              % (len(failures), "" if len(failures) == 1 else "s"))
        return 1
    print("every spoken price matches the price it came from")
    return check_titles(pkg, listings)


if __name__ == "__main__":
    sys.exit(main())
