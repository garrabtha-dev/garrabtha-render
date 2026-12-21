#!/usr/bin/env python3
"""Read what each channel actually published, from the channel itself.

The queue is a cache, and it drifts: on 2026-12-21 every episode published in
the previous two days was missing from queue/<channel>.json while the videos
were live on the channels. A machine that trusts the file sees an empty channel
and ships a duplicate, which is exactly what happened to gz-184.

This reads each channel's own public feed (no credentials, no token) and the
per-episode state files, then reports the ids the queue does not know about. With
--write it adds them to the matching topic's published_ids.

  python3 tools/channel_state.py            # report only
  python3 tools/channel_state.py --write    # backfill queue/<channel>.json
"""
import argparse
import json
import sys
import urllib.request
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
NS = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
CHANNELS = {
    "ezaytekhtar": "UCdu9fVNfhWCRkqsBrBGvefg",
    "awelmarra-eg": "UCXm8vdv9eljhySa9HjHPaOQ",
    "ganyahziyada": "UCUyFKrHzfTXHlo7dj-HFqjw",
    "sakina-egypt": "UCxC-3g835bzMyIvTZ5Ba-Ag",
}


def feed(channel_id):
    url = "https://www.youtube.com/feeds/videos.xml?channel_id=" + channel_id
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=30).read())
    out = []
    for e in root.findall("a:entry", NS):
        out.append({
            "id": e.find("yt:videoId", NS).text,
            "title": (e.find("a:title", NS).text or "").strip(),
            "published": e.find("a:published", NS).text,
        })
    return out


def owner_map():
    """video id -> episode slug, from every place the repo records one.

    state/visibility.json is the file the upload step declares into, so it knows
    ids that never got a state/<slug>.json of their own; state/<slug>.json
    read_back.videos is what a read-back wrote. Neither alone is complete: on
    2026-12-21 the feed showed 18 videos the queue could not name, and most of
    them were in visibility.json all along.
    """
    out = {}
    vis = ROOT / "state" / "visibility.json"
    if vis.exists():
        try:
            for vid, rec in (json.loads(vis.read_text(encoding="utf-8")).get("videos") or {}).items():
                ep = (rec or {}).get("episode")
                if ep:
                    out[vid] = ep
        except Exception as e:
            print("could not read state/visibility.json: %s" % e)
    for p in sorted((ROOT / "state").glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            continue
        for v in ((d.get("read_back") or {}).get("videos") or []):
            out[v] = d.get("episode") or p.stem
    return out


def topic_for(queue, episode):
    """The queue topic an episode slug belongs to."""
    for t in queue["topics"]:
        if t.get("id") == episode:
            return t
        pkg = (t.get("package") or "").rstrip("/").split("/")[-1]
        if pkg and pkg == episode:
            return t
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true", help="add the missing ids to the queue")
    a = ap.parse_args()
    owners = owner_map()
    unknown_total = 0
    for ch, cid in CHANNELS.items():
        qp = ROOT / "queue" / ("%s.json" % ch)
        queue = json.loads(qp.read_text(encoding="utf-8"))
        known = set()
        for t in queue["topics"]:
            for k in ("published_id", "video_id"):
                if t.get(k):
                    known.add(t[k])
            for k in ("published_ids", "video_ids"):
                for v in (t.get(k) or []):
                    known.add(v)
        # episodes the queue has no topic row for still get their ids recorded
        for ids in (queue.get("published") or {}).values():
            for v in (ids or []):
                known.add(v)
        for u in (queue.get("unmatched") or []):
            if u.get("id"):
                known.add(u["id"])
        vids = feed(cid)
        missing = [v for v in vids if v["id"] not in known]
        print("== %s: %d in the feed, %d the queue does not know" % (ch, len(vids), len(missing)))
        for v in missing:
            ep = owners.get(v["id"])
            if ep is None:
                # Nothing in the repo says which episode this is. Leave it written
                # down as unmatched: a wrong guess would bury a real video under
                # another episode's queue row, which is how gz-184 got cut twice.
                unknown_total += 1
                un = queue.setdefault("unmatched", [])
                if not any(u.get("id") == v["id"] for u in un):
                    un.append({"id": v["id"], "title": v["title"],
                               "published": v["published"][:10],
                               "note": "غير مطابق: the feed has it, nothing in the repo names its episode"})
                    if a.write:
                        pass
                print("   %s %s  غير مطابق: nothing in the repo names it | %s"
                      % (v["published"][:10], v["id"], v["title"][:44]))
                continue
            topic = topic_for(queue, ep)
            if topic is None:
                # The episode is real and the video is on the channel, but the
                # queue never got a row for it. Record it under "published" so the
                # id is not lost, rather than inventing a topic row.
                unknown_total += 1
                pub = queue.setdefault("published", {})
                ids = list(pub.get(ep) or [])
                if v["id"] not in ids:
                    ids.append(v["id"])
                    if a.write:
                        pub[ep] = ids
                print("   %s %s  %s owns it, no queue topic: recorded under published[%s]%s"
                      % (v["published"][:10], v["id"], ep, ep, "" if a.write else " (report only)"))
                continue
            ids = list(topic.get("published_ids") or [])
            if v["id"] not in ids:
                ids.append(v["id"])
                if a.write:
                    topic["published_ids"] = ids
                    if not topic.get("published"):
                        topic["published"] = v["published"][:10]
            print("   %s %s  %s -> %s%s" % (v["published"][:10], v["id"], ep, topic["id"],
                                            "" if a.write else " (report only)"))
        if a.write and missing:
            qp.write_text(json.dumps(queue, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if unknown_total:
        print("\n%d video(s) no episode owns: give them a state file before the queue can record them"
              % unknown_total)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
