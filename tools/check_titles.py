#!/usr/bin/env python3
"""No numbers in a title, on any channel.

Main, 2026-12-30: «أرقام في العناوين ممنوعة على كل القنوات — والبوابة ترفض أي رقم
في العنوان قبل الرفع.» The reason is the one Marwan gave when he asked for a title
change: a price in a title is stale the moment the price moves, and the title is the
one line everybody reads.

What counts as a number: any ASCII digit or Arabic-Indic digit (٠-٩ and ۰-۹) in the
16x9 title, the 9x16 title, the Short title in youtube.json, or short.json's own
title. Prices, model codes and counts are all refused: a model code in a title is
still a digit, and the fix is to name the product instead of the code.

  python3 tools/check_titles.py --episode ez-155
  python3 tools/check_titles.py --all          # every package, report only
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIGITS = re.compile(r"[0-9\u0660-\u0669\u06F0-\u06F9]")


def titles(pkg):
    out = {}
    yp = pkg / "youtube.json"
    if yp.exists():
        data = json.loads(yp.read_text(encoding="utf-8"))
        for key in ("16x9", "9x16", "short"):
            meta = data.get(key)
            if isinstance(meta, dict) and meta.get("title"):
                out[key] = meta["title"]
    sp = pkg / "short.json"
    if sp.exists():
        short = json.loads(sp.read_text(encoding="utf-8"))
        if short.get("title"):
            out["short.json"] = short["title"]
    return out


def check(pkg):
    bad = []
    for key, title in titles(pkg).items():
        found = DIGITS.findall(title)
        if found:
            bad.append((key, title, "".join(found)))
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", default="")
    ap.add_argument("--all", action="store_true", help="report every package, exit 0")
    a = ap.parse_args()
    if a.all:
        total = bad_pkgs = 0
        for pkg in sorted((ROOT / "episodes").iterdir()):
            if not pkg.is_dir():
                continue
            bad = check(pkg)
            total += 1
            if bad:
                bad_pkgs += 1
                for key, title, digits in bad:
                    print("%-10s %-11s %s  [%s]" % (pkg.name, key, title[:60], digits))
        print("\n%d من %d باكدج فيها أرقام في العنوان" % (bad_pkgs, total))
        return 0
    if not a.episode:
        print("--episode or --all")
        return 2
    pkg = ROOT / "episodes" / a.episode
    bad = check(pkg)
    if bad:
        for key, title, digits in bad:
            print("FAIL %s: the %s title carries a number (%s): %r" % (a.episode, key, digits, title))
        print("titles carry no numbers: name the product, put the numbers in the cards and the description")
        return 1
    print("ok %s: no number in any title (%d checked)" % (a.episode, len(titles(pkg))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
