#!/usr/bin/env python3
"""Print the next free episode slug for a channel.

On 2026-12-19 gz-170 was picked for a new package while episodes/gz-170 already
held the water-cooler episode that was published earlier the same day. The
folder was deleted to make room and restored from git a minute later. Nothing
was lost, but a published package was one command away from being gone.

This prints a slug that is free in BOTH places that name an episode: no folder
under episodes/, and no row in the channel's queue.

  python3 tools/episode_slug.py --channel gz
"""
import argparse, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QUEUE = {"ez": "ezaytekhtar.json", "aw": "awelmarra-eg.json",
         "gz": "ganyahziyada.json", "sk": "sakina-egypt.json"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True, choices=sorted(QUEUE))
    a = ap.parse_args()
    used = set()
    for p in (ROOT / "episodes").iterdir():
        if p.is_dir():
            used.add(p.name)
    qp = ROOT / "queue" / QUEUE[a.channel]
    if qp.exists():
        for t in json.loads(qp.read_text(encoding="utf-8")).get("topics") or []:
            used.add(str(t.get("id")))
    nums = [int(m.group(1)) for n in used for m in [re.fullmatch(re.escape(a.channel) + r"-(\d+)", n)] if m]
    nxt = (max(nums) + 1) if nums else 1
    while ("%s-%03d" % (a.channel, nxt)) in used or ("%s-%d" % (a.channel, nxt)) in used:
        nxt += 1
    print("%s-%03d" % (a.channel, nxt))


if __name__ == "__main__":
    main()
