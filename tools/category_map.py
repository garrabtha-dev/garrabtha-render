#!/usr/bin/env python3
"""The category map: which Jumia categories can carry a price episode, and when each was used.

Owner's rule (2026-12-18): one price channel cannot publish ten a day out of distinct
categories - there are not seventy comparable categories a week. So the harvest reads a map
instead of searching from scratch, and the channel publishes what the map can support.

A category is USABLE when a search page shows one model on three or more listings with a
spread worth a video (tools/spread_harvest.py). A category is USED when the channel published
something in it inside the subject window (7 days) - the same word that names it.

  python3 tools/category_map.py --probe-dir /tmp --used-json used.json [--write state/category_map.json]

--probe-dir holds rows_<category>.json files (title, price, href) dumped from a search page.
--used-json is {category: "YYYY-MM-DD or null"} of last use, read from the channel's history.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import spread_harvest as sh  # noqa: E402

WINDOW_DAYS = 7
MIN_LISTINGS = 3
MIN_SPREAD = 300


SPEC = re.compile(r"^\d+(MAH|W|KW|L|LT|KG|ML|CM|MM|INCH)$")


def content_words(title):
    words = re.findall(r"[\w\u0600-\u06FF]+", str(title or "").lower())
    return set(w for w in words if len(w) > 3 and not w.isdigit())


def probe(path):
    """The best real model group in one search page.

    A group only counts when the listings are actually the same thing: same model code AND
    the titles share at least two content words besides the code. Without that, a spec token
    ("BANK10000MAH", "POTS18") groups ten different products and reports a spread that is not
    a spread (measured 2026-12-18).
    """
    rows = json.loads(Path(path).read_text(encoding="utf-8"))
    groups = {}
    for r in rows:
        key = sh.model_key(r.get("t"))
        price = sh.price_of(r.get("p"))
        if not key or price is None or SPEC.match(key):
            continue
        groups.setdefault(key, []).append((price, content_words(r.get("t")) - {key.lower()}))
    best = None
    for key, items in groups.items():
        prices = [p for p, _ in items]
        if len(prices) < MIN_LISTINGS:
            continue
        # every listing must look like the same product: two shared content words
        words = [w for _, w in items]
        # three shared content words, not two: a router group built on "AC1200" shares
        # "router/wireless" and nothing else, and a laptop group built on a chassis code
        # shares everything except the CPU that makes it a different machine.
        same = [w for w in words if sum(1 for o in words if len(w & o) >= 3) >= len(words) - 1]
        if len(same) < MIN_LISTINGS:
            continue
        spread = max(prices) - min(prices)
        if spread < MIN_SPREAD:
            continue
        if best is None or spread > best["spread"]:
            best = {"model": key, "listings": len(prices), "min": min(prices), "max": max(prices), "spread": spread}
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe-dir", default="/tmp")
    ap.add_argument("--used-json", required=True)
    ap.add_argument("--write", default="")
    args = ap.parse_args()
    used = json.loads(Path(args.used_json).read_text(encoding="utf-8"))
    today = datetime.date.today()
    out = {"_note": "خريطة أقسام ez: قسم قابل للبناء = نفس الموديل على 3+ إعلانات بفرق 300+ جنيه. "
                    "قسم مستخدم = نزل فيه فيديو خلال آخر 7 أيام.",
           "generated": today.isoformat(), "window_days": WINDOW_DAYS, "categories": []}
    for p in sorted(Path(args.probe_dir).glob("rows_*.json")):
        cat = p.stem.replace("rows_", "")
        if cat.isdigit():
            continue
        best = probe(p)
        last = used.get(cat)
        days = None
        if last:
            try:
                days = (today - datetime.date.fromisoformat(last)).days
            except ValueError:
                days = None
        status = "empty"
        if best:
            status = "available" if (days is None or days >= WINDOW_DAYS) else "used"
        out["categories"].append({"category": cat, "status": status, "last_used": last,
                                  "days_since": days, "best": best})
    avail = [c for c in out["categories"] if c["status"] == "available"]
    out["available_now"] = len(avail)
    for c in out["categories"]:
        b = c["best"]
        print("%-12s %-10s last=%-10s %s" % (c["category"], c["status"], c["last_used"] or "-",
              ("%s: %d listings %.0f->%.0f spread %.0f" % (b["model"], b["listings"], b["min"], b["max"], b["spread"])) if b else "no spread"))
    print("available now: %d" % len(avail))
    if args.write:
        Path(args.write).write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("written to %s" % args.write)
    return 0


if __name__ == "__main__":
    sys.exit(main())
