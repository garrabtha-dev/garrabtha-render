#!/usr/bin/env python3
"""Refuse an episode that is already out.

A package folder existing proves nothing: an episode can be public while its
queue row still says "approved" and state/ has no row for it (published before
the state rows existed, or under a generic channel label). This reads what the
repo knows offline - state/<episode>.json, the queue rows and
state/public_titles.json, the ledger tools/sync_public.py writes from each
channel's own uploads playlist - and exits 1 when the episode is already live.

  python3 tools/check_released.py --episode aw-020
  python3 tools/check_released.py --episode gz-002 --channel ganyahziyada

Refuses when any of these is true:
  * state/<episode>.json carries published_at;
  * a queue row for the episode has status "published";
  * a title in episodes/<episode>/youtube.json matches a public title in the
    ledger (the case that bit us: aw-020 was public as A-zQO3l7MnQ while its
    queue row said ready_to_upload).

Run it before a build and again before an upload. It never touches the network.
"""
import argparse, glob, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def norm(s):
    s = re.sub(r"[^\w\s\u0600-\u06FF]", "", s or "")
    return re.sub(r"\s+", " ", s).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--channel", help="limit the ledger check to one channel")
    ap.add_argument("--allow-rebuild", action="store_true",
                    help="report a refusal but exit 0 (for a deliberate re-render)")
    a = ap.parse_args()
    ep = a.episode
    why = []

    st = ROOT / "state" / ("%s.json" % ep)
    if st.exists():
        d = json.loads(st.read_text(encoding="utf-8"))
        if d.get("published_at"):
            why.append("state/%s.json says published_at %s with ids %s"
                       % (ep, d["published_at"], json.dumps(d.get("ids") or {}, ensure_ascii=False)))

    for f in sorted(glob.glob(str(ROOT / "queue" / "*.json"))):
        q = json.loads(Path(f).read_text(encoding="utf-8"))
        for t in q.get("topics", []):
            if t.get("id") == ep and t.get("status") == "published":
                why.append("queue/%s marks %s published (ids %s)"
                           % (Path(f).name, ep, json.dumps(t.get("published_ids") or {}, ensure_ascii=False)))

    led_p = ROOT / "state" / "public_titles.json"
    yt_p = ROOT / "episodes" / ep / "youtube.json"
    if led_p.exists() and yt_p.exists():
        led = json.loads(led_p.read_text(encoding="utf-8")).get("channels", {})
        y = json.loads(yt_p.read_text(encoding="utf-8"))
        mine = {norm(v.get("title")) for v in y.values() if isinstance(v, dict) and v.get("title")}
        for ch, entries in led.items():
            if a.channel and ch != a.channel:
                continue
            for e in entries:
                if e.get("privacy") == "public" and norm(e.get("title")) in mine:
                    why.append("a public video on %s already carries this title: %s (%s, %s)"
                               % (ch, e["id"], e.get("published_at"), e.get("title")))

    if not why:
        print("check_released: %s is not released anywhere the repo knows about" % ep)
        return 0
    print("REFUSED: %s is already out." % ep)
    for w in why:
        print("  - " + w)
    print("Pick an episode that has never been published, or state the re-release explicitly.")
    return 0 if a.allow_rebuild else 1


if __name__ == "__main__":
    sys.exit(main())
