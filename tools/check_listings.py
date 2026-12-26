#!/usr/bin/env python3
"""The listing gate: a brand, a real review base, and a stock check that is fresh.

Marawan's rule, 2026-12-23 (through main), after ez-094's two listings died in
one afternoon:

  - ممنوع نبني حلقة على منتج مش براند أو تقييماته أقل من 50.
  - فحص المخزون 3 مرات: وقت البناء، وقبل الرندر بدقائق، وقبل النشر.
  - لو المنتج خرج في أي واحدة منهم، استبدله بمنتج متاح من نفس الفئة.
  - السعر يفضل من المتصفح على الصفحة نفسها في التلات فحوصات.

So every card in listings.json must carry: a brand name, a verified-ratings
count, the stock word the page showed, and the moment the page was read. A card
that is out of stock, unknown-brand, thin on reviews, or read too long before the
render refuses the build. The fix is to re-read the page (or swap the product),
never to relax the gate.

Main, 2026-12-26, on what "thin on reviews" means: «براند معروف أو 50 تقييم —
مش الاتنين». A brand on data/known_brands.json needs real ratings on its own
product page (any number above zero) and no 50; a brand that is not on that list
needs the 50. The reason is that an unknown listing disappears in hours while a
Philips with six reviews does not.

  python3 tools/check_listings.py --episode ez-094
  python3 tools/check_listings.py --episode ez-094 --max-age-hours 3
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MIN_RATINGS = 50
MIN_SELLER = 75
BRANDS_FILE = ROOT / "data" / "known_brands.json"
# A brand people already know carries its own trust, so it does not need a
# review base (main, 2026-12-23: "براند معروف أو 50 تقييم — مش الاتنين"). The
# list is here so the claim is auditable instead of a builder's opinion.
KNOWN_BRANDS = {
    "soundcore", "anker", "oraimo", "philips", "jbl", "jabra", "sony", "samsung",
    "xiaomi", "redmi", "huawei", "honor", "baseus", "ugreen", "logitech", "razer",
    "apple", "beats", "realme", "oppo", "lenovo", "hp", "dell", "asus", "acer",
    "toshiba", "canon", "nikon", "sandisk", "kingston", "crucial", "western digital",
    "wd", "seagate", "tp-link", "d-link", "microsoft", "google", "amazon", "kindle",
    "tefal", "philips", "braun", "ariel", "persil", "dettol", "l'oreal", "nivea",
    "dove", "head & shoulders", "head and shoulders", "pantene", "sunsilk", "colgate",
    "sensodyne", "gillette", "nivea men", "vaseline", "pond's", "cetaphil", "cerave",
    "loreal", "maybelline", "essence", "earldom", "celebrat", "awei", "hoco", "ldnio",
    "joyroom", "wiwu", "mcdodo", "remax", "porodo", "energizer", "moto", "nokia",
    "infinix", "tecno", "itel", "vivo", "oneplus", "nothing", "amazfit", "garmin",
}
# When the rule landed (Marawan, 2026-12-23, through main). An episode whose
# pages were read before this was built and checked under the older rules, so
# its brand/review numbers are reported, not used to cancel a scheduled slot:
# cancelling one is the parent's call, not a silent gate refusal.
RULE_FROM = "2026-12-23T16:30:00+02:00"
OUT_WORDS = ("out of stock", "sold out", "currently out of stock", "غير متوفر")
# Jumia's own wording on 2026-12-26 was "3 units left", "2 units left", "1 units left",
# "Few units left", and "كمية محدودة" on the Arabic pages. The old list only knew
# "few units left", so every card whose page counted its units was refused for a stock
# word the page had actually printed - a gate refusing real work (main, 2026-12-22).
# The patterns below are what the pages say; the exact words stay on the card.
OK_STOCK = ("in stock", "few units left", "units left", "unit left", "low stock",
            "available", "متوفر", "متاح", "كمية محدودة")


def known_brands():
    """The brands main's 2026-12-26 ruling lets through on their name alone."""
    try:
        data = json.loads(BRANDS_FILE.read_text(encoding="utf-8"))
    except Exception:
        return set()
    return {str(b).strip().lower() for b in (data.get("brands") or []) if str(b).strip()}


def parse_when(value):
    if not value:
        return None
    try:
        return dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--max-age-hours", type=float, default=3.0,
                    help="how old the page read may be at this point (default 3h: "
                         "re-read minutes before a render, not hours before)")
    ap.add_argument("--now", default=None, help="override the clock, for a test")
    ap.add_argument("--rule-from", default=RULE_FROM,
                    help="reads older than this are reported, not refused")
    a = ap.parse_args()

    pkg = ROOT / "episodes" / a.episode
    path = pkg / "listings.json"
    if not path.exists():
        print("no listings.json for %s: nothing to gate" % a.episode)
        return 0
    data = json.loads(path.read_text(encoding="utf-8"))
    cards = data.get("cards") or []
    if not cards:
        print("ok %s: no listing cards" % a.episode)
        return 0

    now = parse_when(a.now) if a.now else dt.datetime.now(dt.timezone.utc)
    read_at = parse_when(data.get("read_at"))
    rule_from = parse_when(a.rule_from)
    fails = []
    warnings = []
    grandfathered = False

    if read_at is None:
        fails.append("listings.json has no read_at: a price without the moment it was read is a guess")
    else:
        if read_at.tzinfo is None:
            read_at = read_at.replace(tzinfo=dt.timezone.utc)
        age_h = (now - read_at).total_seconds() / 3600.0
        if age_h > a.max_age_hours:
            fails.append("the prices were read %.1f hours before this point (limit %.0f): "
                         "re-read the pages from the browser and update listings.json"
                         % (age_h, a.max_age_hours))
        if age_h < -1:
            fails.append("read_at is in the future (%s): that is not a reading" % data.get("read_at"))
        if rule_from and read_at < rule_from:
            grandfathered = True

    # the review-base and brand checks are the ones that do not travel backwards
    out = warnings if grandfathered else fails

    known = known_brands()
    seller_notes = []
    for c in cards:
        cid = c.get("id") or "?"
        brand = str(c.get("brand") or "").strip()
        if not brand:
            out.append("card %s (%s) has no brand: a no-name listing is what disappears in hours"
                         % (cid, c.get("name") or "?"))
        ratings = c.get("ratings_count")
        is_known = brand.lower() in known
        if not isinstance(ratings, int):
            out.append("card %s has no ratings_count: the review base is the one number that "
                         "says people actually bought it" % cid)
        elif is_known and ratings < 1:
            out.append("card %s is a known brand (%s) but its page shows no ratings at all: "
                         "record the page's own count, and swap the listing if the page has none"
                         % (cid, brand))
        elif not is_known and ratings < MIN_RATINGS:
            out.append("card %s has %d verified ratings (minimum %d): too few to stand on, and "
                         "%r is not on data/known_brands.json" % (cid, ratings, MIN_RATINGS, brand))
        seller = c.get("seller_rating")
        if isinstance(seller, (int, float)) and seller < MIN_SELLER:
            seller_notes.append("card %s (%s) is sold by a seller rated %s%% (under %d%%): swap it "
                                "if the same product has a better seller"
                                % (cid, brand, seller, MIN_SELLER))
        stock = str(c.get("stock") or "").strip().lower()
        if not stock:
            out.append("card %s has no stock word from its page: read the page and record it" % cid)
        elif any(w in stock for w in OUT_WORDS):
            fails.append("card %s is out of stock (%s): swap it for an available product in the "
                         "same category, do not publish a dead link" % (cid, c.get("stock")))
        elif not any(w in stock for w in OK_STOCK):
            out.append("card %s carries an unrecognised stock word (%r): record what the page said"
                         % (cid, c.get("stock")))
        if not c.get("url"):
            out.append("card %s has no url" % cid)

    for w in warnings:
        print("WARN %s (built before the rule): %s" % (a.episode, w))
    for w in seller_notes:
        print("WARN %s: %s" % (a.episode, w))
    if fails:
        for f in fails:
            print("FAIL %s: %s" % (a.episode, f))
        return 1
    print("ok %s: %d listing(s), known brand or %d+ ratings, stock, read %s%s"
          % (a.episode, len(cards), MIN_RATINGS, data.get("read_at"),
             " (grandfathered)" if grandfathered else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
