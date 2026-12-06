#!/usr/bin/env python3
"""Record the ids an upload just created, so the slot can flip them later.

The upload step writes one "shape id" line per file it uploaded. This turns that
into state/<episode>.json, which tools/go_live.py reads at the slot:

  {"episode": "ep13", "slot": "2026-12-07T14:00:00Z",
   "ids": {"16x9": "abc", "9x16": "def", "short": "ghi"}, "published_at": null}

It only ever writes when the run was told to stage (a slot given): a plain
private upload must not leave a file that would put a duplicate on the channel
at 16:00.

Usage:
  python3 tools/stage_state.py --episode ep13 --ids-file /tmp/staged_ids.txt --slot 2026-12-07T14:00:00Z
"""
import argparse
import json
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--ids-file", required=True)
    ap.add_argument("--slot", default="")
    ap.add_argument("--state-dir", default=str(ROOT / "state"))
    args = ap.parse_args()

    ids = {}
    path = pathlib.Path(args.ids_file)
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            shape, _, vid = line.partition(" ")
            shape, vid = shape.strip(), vid.strip()
            if shape and vid:
                ids[shape] = vid
    if not ids:
        print("no ids staged: nothing written")
        return

    slot = args.slot.strip()
    if not slot:
        print("no slot given: this upload stays private and nothing is written")
        return

    d = pathlib.Path(args.state_dir)
    d.mkdir(parents=True, exist_ok=True)
    out = d / (args.episode + ".json")
    out.write_text(json.dumps({
        "episode": args.episode,
        "slot": slot,
        "ids": ids,
        "published_at": None,
    }, indent=2) + "\n", encoding="utf-8")
    print("wrote %s: %s slot %s" % (out, json.dumps(ids), slot))


if __name__ == "__main__":
    main()
