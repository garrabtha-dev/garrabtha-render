#!/usr/bin/env python3
"""Two pages, one product: say which one is the product and which is a seller.

On 2026-12-30 gz-196 nearly shipped on the wrong page. Jumia had two listings
for the same Papia pack: the official store at 130.50 with 317 verified ratings,
and a third-party page at 169 with "4 units left" and no ratings at all. Read
cold, either one is "the price" - and the episode's whole arithmetic changes
with which page you opened.

Marawan's rule (2026-12-30): when more than one page carries the same product,
take the one with real ratings and an available price, and record the other as
«سعر بديل من بائع تالت», not as the product's price.

So a package can carry alternates, and this gate holds them to that shape:

  * every card in listings.json is one product the episode prices;
  * two cards that look like the same product are refused unless one of them is
    marked role "alt_seller" - a package may not price one product twice;
  * an "alternates" entry needs a url, a price and a reason that says whose
    price it is, and it may never be attached to a clip: the voice must not read
    a third-party price as the product's price.

  python3 tools/check_listing_pages.py --episode gz-196
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

STORE_WORDS = re.compile(r"\b(jumia|amazon|noon|carrefour|official|store|eg|com)\b", re.I)


def norm(name):
    """A product name with the noise taken out, for 'same product?' only."""
    s = str(name or "").lower()
    s = re.sub(r"\([^)]*\)", " ", s)          # a parenthetical is a seller, not a product
    s = re.sub(r"[^\w\u0600-\u06FF]+", " ", s)
    s = STORE_WORDS.sub(" ", s)
    return {w for w in s.split() if len(w) > 1}


def same_product(a, b):
    """Two cards name the same product when their key or most of their words agree.

    Two different models are two different products, even when the brand, the
    capacity and the wattage are identical: ez-156 compares Sharp R-75MT(S) with
    Sharp R-250MGR-BK2, and the word overlap of those two names is almost total
    (2026-12-31). An explicit `model` on both cards settles it, and a card that
    does not state a model still falls back to the words.
    """
    ma, mb = str(a.get("model") or "").strip(), str(b.get("model") or "").strip()
    if ma and mb and ma != mb:
        return False
    ka, kb = a.get("product"), b.get("product")
    if ka and kb:
        return str(ka) == str(kb)
    wa, wb = norm(a.get("name") or a.get("title") or a.get("id")), \
             norm(b.get("name") or b.get("title") or b.get("id"))
    if not wa or not wb:
        return False
    overlap = len(wa & wb) / float(min(len(wa), len(wb)))
    return overlap >= 0.6


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()
    pkg = ROOT / "episodes" / a.episode
    p = pkg / "listings.json"
    if not p.exists():
        print("no listings.json for %s: nothing to check" % a.episode)
        return 0
    li = json.loads(p.read_text(encoding="utf-8"))
    cards = li.get("cards") or []
    problems = []

    # 1. the same product must not be priced twice
    for i, c in enumerate(cards):
        for other in cards[i + 1:]:
            if not same_product(c, other):
                continue
            if str(c.get("role") or "").lower() == "alt_seller" or \
               str(other.get("role") or "").lower() == "alt_seller":
                continue
            problems.append(
                "%s and %s look like the same product and neither is marked "
                "role=alt_seller: keep one as the product and record the other as a "
                "seller price" % (other.get("id"), c.get("id")))

    # 2. an alternate is a price, not the product
    for alt in li.get("alternates") or []:
        name = alt.get("id") or alt.get("name") or "?"
        if not alt.get("url"):
            problems.append("alternate %s has no url" % name)
        if alt.get("price") in (None, ""):
            problems.append("alternate %s has no price" % name)
        reason = str(alt.get("reason") or "")
        if "بائع" not in reason:
            problems.append("alternate %s does not say whose price it is: the reason has to "
                            "name the seller, like «سعر بديل من بائع تالت»" % name)
        if alt.get("clip") or alt.get("card"):
            problems.append("alternate %s is attached to a clip: the voice must never read a "
                            "third-party price as the product's price" % name)

    # 3. an alt_seller card must not be spoken
    spoken = set()
    for key in ("clip_cards", "line_cards"):
        spoken.update(str(v) for v in (li.get(key) or {}).values())
    for c in cards:
        if str(c.get("role") or "").lower() == "alt_seller" and str(c.get("id")) in spoken:
            problems.append("card %s is role=alt_seller but a clip speaks it" % c.get("id"))

    if problems:
        for line in problems:
            print("FAIL %s: %s" % (a.episode, line))
        return 1
    n_alt = len(li.get("alternates") or [])
    print("ok %s: %d priced product(s), %d recorded seller price(s), none spoken as the product"
          % (a.episode, len(cards), n_alt))
    return 0


if __name__ == "__main__":
    sys.exit(main())
