#!/usr/bin/env python3
"""Turn harvested store listings into candidate topics, in the queue file.

A harvest is the JSON that the browser extraction writes for one category page:
a list of {url, name, prices, stock}. This pairs products inside a category into
one idea each, which is what both price channels do: two products, one question.

The pairing rules exist so two ideas cannot become the same video:
  * both products come from the same category and different urls;
  * neither url is already in the channel's queue;
  * the price gap is at least MIN_GAP of the cheaper price, so the idea has a
    number worth a video;
  * one idea per product pair, and one idea per product - a product cannot
    appear in two ideas of the same batch.

Status is "candidate": a candidate is not buildable until it passes the vote.

  python3 tools/ideas_from_harvest.py --channel ganyahziyada \
      --harvest /tmp/h_blenders.json --harvest /tmp/h_kettles.json --limit 30
"""
import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
MIN_GAP = 0.12
MAX_GAP = 1.6          # a gap bigger than the cheaper price is not a comparison
MIN_PRICE = 200.0      # below this the numbers are noise
BAD_WORDS = ("new arrivals", "extra ", "%off", "off -", "promo", "bundle", "generic")


def junk(name):
    n = (name or "").lower()
    if len(n) < 12:
        return True
    return any(b in n for b in BAD_WORDS)


TYPE_WORDS = ("blender", "kettle", "iron", "fan", "microwave", "headphone", "earbud",
              "earphone", "headset", "speaker", "tablet", "printer", "keyboard", "monitor",
              "watch", "vacuum", "cleaner", "juicer", "toaster", "coffee", "dispenser",
              "heater", "processor", "mixer", "fryer", "sandwich", "shaver", "straightener")


def types(name):
    n = (name or "").lower()
    return {w for w in TYPE_WORDS if w in n}


def clean(name):
    n = re.split(r"\s*EGP|\s*\|", name or "")[0]
    return " ".join(n.split())[:80]


def tokens(name):
    return {w for w in re.split(r"[^a-z0-9]+", (name or "").lower()) if len(w) >= 3}


def money(s):
    m = re.search(r"([\d,]+(?:\.\d+)?)", s or "")
    return float(m.group(1).replace(",", "")) if m else None


def family(name):
    """A rough product family: the first two meaningful words of the name."""
    words = [w for w in re.split(r"[\s\-–,]+", (name or "").lower()) if w and not w.isdigit()]
    return " ".join(words[:2])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--harvest", action="append", required=True)
    ap.add_argument("--limit", type=int, default=30)
    ap.add_argument("--prefix", default=None, help="topic id prefix, e.g. gz")
    a = ap.parse_args()

    qp = ROOT / "queue" / ("%s.json" % a.channel)
    q = json.loads(qp.read_text(encoding="utf-8"))
    topics = q["topics"]
    used_urls = set()
    for t in topics:
        for u in (t.get("check_urls") or "").split("|"):
            if u:
                used_urls.add(u)
    nums = [int(re.sub(r"\D", "", t["id"])) for t in topics if re.search(r"\d+$", t["id"])]
    nxt = (max(nums) + 1) if nums else 1
    prefix = a.prefix or re.sub(r"[^a-z].*$", "", a.channel)[:2] or "t"

    added = []
    for path in a.harvest:
        cat = pathlib.Path(path).stem.replace("h_", "").replace("-", " ")
        try:
            items = json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
            if not isinstance(items, list):
                items = items.get("structured") or json.loads(items["content"])
        except Exception as e:  # noqa: BLE001
            sys.stderr.write("skip %s: %s\n" % (path, e))
            continue
        pool = []
        for it in items:
            if it.get("stock") == "out" or not it.get("url"):
                continue
            p = money((it.get("prices") or [""])[0])
            if not p or it["url"] in used_urls:
                continue
            pool.append({"url": it["url"], "name": (it.get("name") or "").strip(), "price": p,
                         "was": money((it.get("prices") or ["", ""])[1]) if len(it.get("prices") or []) > 1 else None,
                         "stock": it.get("stock")})
        pool.sort(key=lambda x: x["price"])
        taken = set()
        for i in range(len(pool)):
            if len(added) >= a.limit:
                break
            for j in range(i + 1, len(pool)):
                if len(added) >= a.limit:
                    break
                x, y = pool[i], pool[j]
                if x["url"] in taken or y["url"] in taken:
                    continue
                if family(x["name"]) == family(y["name"]):
                    continue
                if junk(x["name"]) or junk(y["name"]):
                    continue
                if x["price"] < MIN_PRICE:
                    continue
                tx, ty = types(x["name"]), types(y["name"])
                if not tx or not (tx & ty):
                    continue
                gap = y["price"] - x["price"]
                if gap <= 0 or gap / max(x["price"], 1) < MIN_GAP:
                    continue
                if gap / max(x["price"], 1) > MAX_GAP:
                    continue
                tid = "%s-%03d" % (prefix, nxt)
                nxt += 1
                topic = {
                    "id": tid, "day": None, "channel": a.channel,
                    "title": "%s ولا %s: فرق %s جنيه" % (clean(x["name"])[:38], clean(y["name"])[:38], int(gap)),
                    "hook": "%s بـ%s و%s بـ%s، والفرق %s جنيه." % (
                        clean(x["name"])[:30], int(x["price"]), clean(y["name"])[:30], int(y["price"]), int(gap)),
                    "script": None, "cards": None, "package": None, "status": "candidate",
                    "check_urls": x["url"] + "|" + y["url"],
                    "note": "harvested %s 2026-12-13 from a live category page: %s %s EGP, %s %s EGP. "
                            "Stock and price must be re-read at build." % (
                                cat, x["name"][:40], int(x["price"]), y["name"][:40], int(y["price"])),
                    "vote": {"chatgpt": None, "gemini": None, "meta": None, "grok": "missing"},
                }
                topics.append(topic)
                added.append(tid)
                taken.add(x["url"]); taken.add(y["url"])
                used_urls.add(x["url"]); used_urls.add(y["url"])
                break
    qp.write_text(json.dumps(q, ensure_ascii=False, indent=1), encoding="utf-8")
    print("%s: %d candidates added (%s)" % (a.channel, len(added), ", ".join(added[:12])))


if __name__ == "__main__":
    main()
