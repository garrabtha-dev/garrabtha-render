#!/usr/bin/env python3
"""Find the range, not the pair: one model on many listings, and the spread.

Owner's rule (2026-12-17): the strongest price episode is not "two ads" but "the same
thing is on N listings and the spread is X". A pair is the floor. So the harvest filter
is the spread, not the existence of a duplicate.

This takes the rows a search page yields (title, price text, href - dumped by the browser
step, see docs/price-reading-rules.md) and groups them by model code:

  python3 tools/spread_harvest.py --rows /tmp/rows.json [--min-listings 3] [--min-spread 300]

A model code is the token that names the machine (MC-YL635, SAF80W-B5, AR-1000W). The key
is exact on purpose: MC-YL635T747 is a different model until someone proves otherwise.

Every price in the output still has to be re-read from its own listing page before it goes
into a video (docs/price-reading-rules.md): a search card reads a few pounds off.
"""
import argparse
import json
import re
import sys
from pathlib import Path

CODE = re.compile(r"\b([A-Za-z]{2,5}[\-\. ]?\d{2,5}[A-Za-z0-9\-]*)\b")


def model_key(title):
    codes = [re.sub(r"[\s\.]", "", c).upper() for c in CODE.findall(str(title or ""))]
    codes = [c for c in codes if any(ch.isdigit() for ch in c) and len(c) >= 4]
    if not codes:
        return ""
    # the longest code is the model; a short one is usually a size or a wattage
    return sorted(codes, key=len)[-1]


def price_of(text):
    m = re.search(r"([\d][\d,\.]*)", str(text or ""))
    if not m:
        return None
    try:
        return float(m.group(1).replace(",", ""))
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True, help="JSON list of {t, p, h} rows from a search page")
    ap.add_argument("--min-listings", type=int, default=3)
    ap.add_argument("--min-spread", type=float, default=300)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()
    rows = json.loads(Path(args.rows).read_text(encoding="utf-8"))
    groups = {}
    for r in rows:
        key = model_key(r.get("t"))
        price = price_of(r.get("p"))
        if not key or price is None:
            continue
        groups.setdefault(key, []).append({"price": price, "title": r.get("t", ""), "url": r.get("h", "")})
    out = []
    for key, items in groups.items():
        prices = sorted(i["price"] for i in items)
        spread = prices[-1] - prices[0]
        if len(items) < args.min_listings or spread < args.min_spread:
            continue
        out.append({"model": key, "listings": len(items), "min": prices[0], "max": prices[-1],
                    "spread": spread, "items": sorted(items, key=lambda i: i["price"])})
    out.sort(key=lambda g: -g["spread"])
    if args.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    if not out:
        print("no model with %d+ listings and a %d spread" % (args.min_listings, args.min_spread))
        return 0
    for g in out:
        print("%-14s %d listings  %8.0f -> %8.0f  spread %6.0f" % (g["model"], g["listings"], g["min"], g["max"], g["spread"]))
        for i in g["items"]:
            print("      %8.0f  %s" % (i["price"], i["title"][:70]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
