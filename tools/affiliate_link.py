#!/usr/bin/env python3
"""Put the affiliate product link in an episode's descriptions, and check it.

Marwan's rule from 2026-12-13: the amazon.eg product link (tag 1234560c6b-21)
goes in the description AND in the first comment, not the comment alone.

The link comes from listings.json "amazon_links" when the episode has them, else
from an Amazon card, else the tagged amazon.eg home page for a product with no
listing (the "معرفناش نتحقق" case) and for a fact episode with no product.

  python3 tools/affiliate_link.py --episode gz-014 --check    # exit 1 if missing
  python3 tools/affiliate_link.py --episode gz-014 --write    # add where missing
"""
import argparse
import json
import re
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
TAG = "tag=1234560c6b-21"


def block(episode):
    """The affiliate block, built by first_comment.py so there is one source."""
    out = subprocess.run([sys.executable, str(ROOT / "tools" / "first_comment.py"),
                          "--episode", episode], capture_output=True, text=True)
    if out.returncode != 0:
        sys.stderr.write(out.stderr)
        raise SystemExit(1)
    return out.stdout.strip()


DISCLOSURE = ("اللينكات دي تسويق بالعمولة: لو اشتريت منها، القناة بتاخد عمولة، "
              "والسعر اللي بتدفعه مش بيتغير بسببها.")


def _prose_without_block(desc):
    """The description with every line of the affiliate block taken out."""
    keep = []
    for ln in str(desc).split("\n"):
        s = ln.strip()
        if "tag=1234560c6b-21" in s:
            continue
        if s in ("لينك أمازون:", "لينكات أمازون:"):
            continue
        if s.startswith("اللينكات دي تسويق بالعمولة"):
            continue
        keep.append(ln)
    prose = re.sub(r"\n{3,}", "\n\n", "\n".join(keep)).strip()
    return prose


def _first_line(desc, url):
    """The description with the link on line one, the disclosure at the end."""
    prose = _prose_without_block(desc)
    parts = ["لينك أمازون: " + url]
    if prose:
        parts.append(prose)
    parts.append(DISCLOSURE)
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--first-line", action="store_true",
                    help="put the affiliate link on the FIRST line of every description "
                         "(main, 2026-12-29: while the first comment is broken, the link has to be "
                         "the first thing a viewer sees, before «عرض المزيد»)")
    ap.add_argument("--rewrite", action="store_true",
                    help="replace an existing affiliate block with the current one (for a product link)")
    a = ap.parse_args()
    yp = ROOT / "episodes" / a.episode / "youtube.json"
    if not yp.exists():
        print("%s: no youtube.json" % a.episode)
        raise SystemExit(1)
    data = json.loads(yp.read_text(encoding="utf-8"))
    blk = block(a.episode)
    missing, present = [], []
    for key, meta in data.items():
        if not isinstance(meta, dict) or "description" not in meta:
            continue
        desc = meta["description"] or ""
        if TAG in desc:
            present.append(key)
        else:
            missing.append(key)
    print("%s: description link present in %s, missing in %s"
          % (a.episode, present or "none", missing or "none"))
    if a.check:
        not_first = [k for k, m in data.items()
                     if isinstance(m, dict) and "description" in m
                     and TAG not in ((m["description"] or "").strip().split("\n")[0])]
        if not_first:
            print("%s: the affiliate link is not the FIRST line in %s (main, 2026-12-29) "
                  "- run: python3 tools/affiliate_link.py --episode %s --first-line"
                  % (a.episode, not_first, a.episode))
        raise SystemExit(1 if (missing or not_first) else 0)
    if a.first_line:
        m = re.search(r"https://\S*tag=1234560c6b-21\S*", blk)
        url = m.group(0) if m else "https://www.amazon.eg/?tag=1234560c6b-21"
        changed = []
        for key, meta in data.items():
            if not isinstance(meta, dict) or "description" not in meta:
                continue
            new = _first_line(meta["description"] or "", url)
            if new != (meta["description"] or ""):
                meta["description"] = new
                changed.append(key)
        if changed:
            yp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            print("first line %s: %s" % (a.episode, changed))
        return
    if a.rewrite:
        import re as _re
        changed = []
        for key, meta in data.items():
            if not isinstance(meta, dict) or "description" not in meta:
                continue
            desc = meta["description"] or ""
            head = _re.split(r"\n\s*\n\s*(?:لينك أمازون:|لينكات أمازون:)", desc)[0].rstrip()
            new = head + "\n\n" + blk
            if new != desc:
                meta["description"] = new
                changed.append(key)
        if changed:
            yp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            print("rewrote %s: %s" % (a.episode, changed))
        return
    if a.write and missing:
        for key in missing:
            desc = data[key]["description"] or ""
            data[key]["description"] = desc.rstrip() + "\n\n" + blk
        yp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
        print("wrote %s: link added to %s" % (a.episode, missing))


if __name__ == "__main__":
    main()
