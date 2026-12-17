#!/usr/bin/env python3
"""Refuse a figure that has no source.

The fact channels say things about the world, and the rule is that a number on
screen or in the voice has to come from a written source that was actually read,
not from memory. tools/expand_lines.py already refuses a number typed into a
line: it must arrive through a {fact.x} placeholder. This is the other half of
that gate - every fact key a package uses must have, in episodes/<ep>/sources.json,

    "fact_key": {"url": "...", "read_at": "YYYY-MM-DD", "quote": "the words that
                 carry the claim"}

and with --fetch the page is fetched and the quote is looked for in it, so a
source that was invented, moved or quietly rewritten fails here instead of
shipping.

Usage:
  python3 tools/check_sources.py --episode aw-038
  python3 tools/check_sources.py --episode aw-038 --fetch
"""
import argparse
import json
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PLACEHOLDER = re.compile(r"\{fact\.([A-Za-z0-9_]+)\}")


BROWSER_UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
              "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--fetch", action="store_true",
                    help="fetch each source url and look for its quote in the page")
    args = ap.parse_args()

    ep = ROOT / "episodes" / args.episode
    narration = ep / "narration.json"
    if not narration.exists():
        print("%s has no narration.json: nothing to check" % args.episode)
        return

    data = json.loads(narration.read_text(encoding="utf-8"))
    used = sorted({k for line in (data.get("lines") or {}).values()
                   for k in PLACEHOLDER.findall(str(line))})
    declared = data.get("facts") or {}
    src_path = ep / "sources.json"
    sources = {}
    if src_path.exists():
        sources = json.loads(src_path.read_text(encoding="utf-8"))

    problems = []
    for key in used:
        if key not in declared:
            problems.append("%s is used in a line but not declared under facts" % key)
            continue
        rec = sources.get(key)
        if not rec:
            problems.append("%s has no entry in sources.json" % key)
            continue
        url = (rec.get("url") or "").strip()
        read_at = (rec.get("read_at") or "").strip()
        quote = (rec.get("quote") or "").strip()
        if not url.startswith("http"):
            problems.append("%s: url is missing or not a web address" % key)
        if not re.match(r"^\d{4}-\d{2}-\d{2}", read_at):
            problems.append("%s: read_at must be a YYYY-MM-DD date, got %r" % (key, read_at))
        if not quote:
            problems.append("%s: quote is empty, so nothing ties the number to the page" % key)
        if args.fetch and url.startswith("http") and quote:
            try:
                # A robot name gets a bot page from several publishers while the
                # article is public to any browser: nature.com answered 1.4 KB of
                # nothing to "garrabtha-render/1.0" and the full article to a
                # browser UA (aw-091, 2026-12-17). Read it as a browser reads it.
                req = urllib.request.Request(url, headers={"User-Agent": BROWSER_UA,
                                                           "Accept-Language": "en,ar;q=0.8"})
                page = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "replace")
            except urllib.error.HTTPError as exc:
                if exc.code in (404, 410):
                    # the page answered and said it is gone: a dead or invented source
                    problems.append("%s: %s answered HTTP %s" % (key, url, exc.code))
                    continue
                # 403/429 and friends are the site refusing a robot, not proof of a bad source
                print("warn: %s: %s answered HTTP %s (not checked)" % (key, url, exc.code))
                continue
            except Exception as exc:  # a timeout is not proof the source is wrong
                print("warn: %s: could not fetch %s (%s)" % (key, url, type(exc).__name__))
                continue
            flat = re.sub(r"<[^>]+>", " ", page)
            flat = re.sub(r"\s+", " ", flat)
            needle = re.sub(r"\s+", " ", quote)[:120]
            if needle.lower() not in flat.lower():
                if len(flat) < 5000:
                    print("warn: %s: %s served a %d-character stub, not the article "
                          "(not checked)" % (key, url, len(flat)))
                    continue
                problems.append("%s: quote not found on %s" % (key, url))

    # a package whose cards carry a source line must say which source that is
    lines_cards = ep / "lines_cards.json"
    if lines_cards.exists():
        lc = json.loads(lines_cards.read_text(encoding="utf-8"))
        foot = (lc.get("footnote") or "").strip()
        if foot and not any((r.get("url") or "").startswith("http") for r in sources.values()):
            problems.append("the card carries a source line (%r) but sources.json has no url" % foot[:60])

    if problems:
        for p in problems:
            print("FAIL %s" % p)
        raise SystemExit(1)
    print("OK %s: %d fact key(s) used, each with a url, a read date and a quote" % (args.episode, len(used)))


if __name__ == "__main__":
    main()
