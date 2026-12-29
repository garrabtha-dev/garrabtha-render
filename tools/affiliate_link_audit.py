#!/usr/bin/env python3
"""Count, per day, how many episodes went out with a product affiliate link and
how many with the amazon.eg home page.

Main, 2026-12-29: «ضيف في التقرير الليلي سطر واحد: كام حلقة نزلت برابط منتج وكام
برئيسية.» The rule that came with it: an episode carries a product link only when
the exact model was found on amazon.eg; otherwise it carries the tagged home page
and a line saying the model was not verified there.

The link lives on the first line of every description (affiliate_link.py
--first-line), so this reads the packages, not the videos: it says what the
episode was built with.

  python3 tools/affiliate_link_audit.py                 # today, Cairo
  python3 tools/affiliate_link_audit.py --date 2026-12-29
  python3 tools/affiliate_link_audit.py --all           # every episode with a package
"""
import argparse
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TAG = "tag=1234560c6b-21"
HOME = "https://www.amazon.eg/?tag=1234560c6b-21"
CAIRO = dt.timezone(dt.timedelta(hours=2))


def first_line(desc):
    return (desc or "").strip().split("\n")[0]


def classify(pkg, strict=True):
    """product | home | none.

    strict=True (the daily line) reads the FIRST line only, because that is the
    rule from 2026-12-29. strict=False reads the whole description, which is how
    the episodes built before the rule carried the link.
    """
    p = pkg / "youtube.json"
    if not p.exists():
        return "none"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except Exception:
        return "none"
    seen = set()
    for meta in data.values():
        if isinstance(meta, dict) and "description" in meta:
            line = first_line(meta["description"]) if strict else (meta["description"] or "")
            if TAG not in line:
                seen.add("none")
                continue
            urls = re.findall(r"https?://[^\s]+", line)
            for u in urls:
                if u.rstrip("/").rstrip() == HOME.rstrip("/"):
                    seen.add("home")
                elif TAG in u:
                    seen.add("product")
    if not seen:
        return "none"
    # a package that mixes the two is reported as a product package only when
    # every description that carries a link carries a product link
    return "product" if seen == {"product"} else ("home" if "home" in seen else "none")


def when(pkg):
    """The day the package belongs to, from state/<ep>.json slot or the dir mtime."""
    st = ROOT / "state" / (pkg.name + ".json")
    if st.exists():
        try:
            slot = json.loads(st.read_text(encoding="utf-8")).get("slot") or ""
            if slot:
                return slot[:10]
        except Exception:
            pass
    return dt.datetime.fromtimestamp(pkg.stat().st_mtime, CAIRO).strftime("%Y-%m-%d")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD in Cairo; default today")
    ap.add_argument("--all", action="store_true", help="every episode package, no date filter")
    a = ap.parse_args()
    day = a.date or dt.datetime.now(CAIRO).strftime("%Y-%m-%d")
    rows = []
    for pkg in sorted((ROOT / "episodes").iterdir()):
        if not pkg.is_dir() or not (pkg / "youtube.json").exists():
            continue
        d = when(pkg)
        if not a.all and d != day:
            continue
        rows.append((pkg.name, d, classify(pkg, strict=not a.all)))
    if not rows:
        print("%s: مفيش حلقات في اليوم ده" % day)
        return 0
    counts = {"product": 0, "home": 0, "none": 0}
    for _, _, kind in rows:
        counts[kind] += 1
    label = "كل الحلقات" if a.all else day
    print("%s: %d حلقة — %d برابط منتج، %d برئيسية أمازون، %d من غير رابط"
          % (label, len(rows), counts["product"], counts["home"], counts["none"]))
    for name, d, kind in rows:
        print("   %-10s %s %s" % (name, d, {"product": "منتج", "home": "رئيسية", "none": "مفيش"}[kind]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
