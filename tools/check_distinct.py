#!/usr/bin/env python3
"""Distinctness gate: two Shorts on one channel in one day must not be the same idea.

Marwan's rule, twice restated on 2026-12-07: ten Shorts a day is ordered, and
"متعملش ال٤٠ متشابهين" - do not make the forty alike. Volume is not a licence to
cut one script ten ways, so the pipeline refuses it rather than promising it.

A Short draws a topic from the channel's queue (queue/<channel>.json). Two
Shorts queued for the same channel on the same day fail this gate when they
share a topic id, when one's script overlaps the other's by more than the
threshold, or when they use the same card set.

Usage:
  python3 tools/check_distinct.py --channel awelmarra-eg --date 2026-12-09
"""
import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OVERLAP = 0.55


def norm(text):
    # a queue topic's script is a block, not a string: flatten it instead of
    # calling .lower() on a dict (the crash that took this gate down on 2026-12-10)
    if isinstance(text, (dict, list)):
        text = json.dumps(text, ensure_ascii=False)
    text = re.sub(r"[^\w\s]", " ", (text or "").lower())
    return [w for w in text.split() if w]


def shingles(words, n=4):
    return {" ".join(words[i:i + n]) for i in range(max(0, len(words) - n + 1))}


def overlap(a, b):
    sa, sb = shingles(norm(a)), shingles(norm(b))
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / min(len(sa), len(sb))


def fail(msg):
    sys.stderr.write("DISTINCT: " + msg + "\n")
    raise SystemExit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--date", required=True)
    ap.add_argument("--queue", default=None)
    args = ap.parse_args()

    qp = pathlib.Path(args.queue) if args.queue else ROOT / "queue" / ("%s.json" % args.channel)
    if not qp.exists():
        print("no queue for %s: nothing to check" % args.channel)
        return
    q = json.loads(qp.read_text(encoding="utf-8"))
    items = [t for t in (q.get("topics") or []) if t.get("day") == args.date]
    if len(items) < 2:
        print("distinct ok: %d topic(s) on %s" % (len(items), args.date))
        return

    for i in range(len(items)):
        for j in range(i + 1, len(items)):
            a, b = items[i], items[j]
            if a.get("id") == b.get("id"):
                fail("%s and %s are the same topic id" % (a.get("id"), b.get("id")))
            if a.get("cards") and a.get("cards") == b.get("cards"):
                fail("%s and %s use the same card set %r" % (a.get("id"), b.get("id"), a.get("cards")))
            ov = overlap(a.get("script") or a.get("hook") or "", b.get("script") or b.get("hook") or "")
            if ov > OVERLAP:
                fail("%s and %s overlap %.0f%%: that is one Short cut twice"
                     % (a.get("id"), b.get("id"), ov * 100))
    print("distinct ok: %d topics on %s" % (len(items), args.date))


if __name__ == "__main__":
    main()
