#!/usr/bin/env python3
"""Build the first comment from listings.json, so the affiliate tag cannot be
forgotten by whoever types the workflow input.

The comment is where the affiliate links belong (Marwan's rule: the link goes in
the first comment, never inside the caption text). The tagged url is the one in
listings.json, which check_facts.py already refuses to pass untagged.

Usage:
  python3 tools/first_comment.py --episode ep14
"""
import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAG = "tag=1234560c6b-21"
STORE = "https://www.amazon.eg/?" + TAG
DISCLOSURE = "اللينكات دي تسويق بالعمولة: لو اشتريت منها، القناة بتاخد عمولة، والسعر اللي بتدفعه مش بيتغير بسببها."


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()
    pkg = ROOT / "episodes" / args.episode
    lp = pkg / "listings.json"
    if not lp.exists():
        # A fact episode has no product to point at, and the parent's rule for
        # 2026-12-07 is explicit: keep the tagged store link, do not bolt a product
        # onto a video that has none. The home page with the tag answers HTTP 200.
        print("لينك أمازون:\n%s\n\n%s" % (STORE, DISCLOSURE))
        return
    data = json.loads(lp.read_text(encoding="utf-8"))
    amazon = [c for c in (data.get("cards") or []) if "amazon.eg" in (c.get("host") or "")]
    if not amazon:
        # listings.json with no Amazon card: still give the tagged store link
        print("لينك أمازون:\n%s\n\n%s" % (STORE, DISCLOSURE))
        return
    lines = ["لينكات أمازون:"]
    for c in amazon:
        url = c["url"]
        if TAG not in url:
            sys.stderr.write("FIRST COMMENT: %s has no %s\n" % (c.get("id"), TAG))
            raise SystemExit(1)
        label = c.get("label") or c.get("store") or "Amazon.eg"
        lines.append("%s: %s" % (label, url))
    lines.append("")
    lines.append(DISCLOSURE)
    print("\n".join(lines))


if __name__ == "__main__":
    main()
