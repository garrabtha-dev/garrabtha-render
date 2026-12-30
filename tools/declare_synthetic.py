#!/usr/bin/env python3
"""Make sure every published video carries containsSyntheticMedia=true.

Marwan's rule, 2026-12-18: the videos carry the synthetic-media disclosure, and
YouTube asks for it. The upload asks for it, but a video that went live through
publishAt has answered with the field null, so the disclosure is set again here
on the video itself and read back.

  python3 tools/declare_synthetic.py                 # every state file, all channels
  python3 tools/declare_synthetic.py --episode gz-166
  python3 tools/declare_synthetic.py --dry-run

Standard library only, same OAuth env vars as the rest of the tools.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import go_live  # noqa: E402  (the token, read and update live in one place)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", action="append", default=[])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--days", type=int, default=3,
                    help="only episodes whose slot is within this many days (0 = every "
                         "state file). The default keeps the scheduled repair inside a "
                         "few videos: on 2026-12-30 a full sweep of 258 videos spent the "
                         "channel's whole daily quota and every update came back 403.")
    a = ap.parse_args()

    import glob
    import datetime as dt
    cutoff = None
    if a.days:
        cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(days=a.days)
    files = sorted(glob.glob(os.path.join(ROOT, "state", "*.json")))
    tokens, fixed, already, failed, skipped, streak = {}, 0, 0, 0, 0, 0
    for path in files:
        try:
            entry = json.load(open(path, encoding="utf-8"))
        except (ValueError, OSError):
            continue
        ep = entry.get("episode")
        ids = entry.get("ids") or {}
        if not isinstance(ids, dict):
            ids = {}
        # state files written by the upload step record read_back.videos, not ids.
        # Reading only "ids" meant this tool skipped every episode uploaded that
        # way, which is how aw-082 and ez-149 went public with the disclosure unset.
        rb = entry.get("read_back") or {}
        shapes = rb.get("shapes") or {}
        for vid in (rb.get("videos") or []):
            if isinstance(vid, str):
                ids.setdefault(shapes.get(vid) or "unknown", vid)
        if not ep or not ids:
            continue
        if cutoff is not None:
            stamp = entry.get("slot") or entry.get("published_at") or ""
            try:
                when = dt.datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
            except ValueError:
                when = None
            if when is not None and when < cutoff:
                continue
        if a.episode and ep not in a.episode:
            continue
        ch, prefix = go_live.channel_of(ep)
        if not ch:
            skipped += 1
            print("%s: no channel on the episode, skipped" % ep)
            continue
        if prefix not in tokens:
            try:
                tokens[prefix] = go_live.access_token(prefix)
            except Exception as e:  # noqa: BLE001 - a channel we cannot read is reported
                print("%s: no token (%s)" % (prefix, type(e).__name__))
                tokens[prefix] = None
        tok = tokens[prefix]
        if not tok:
            failed += 1
            continue
        for shape, vid in ids.items():
            before = go_live.read_video(tok, vid)
            if not before:
                print("%s %s %s: not on this channel" % (ep, shape, vid))
                failed += 1
                continue
            if before.get("containsSyntheticMedia") is True:
                already += 1
                continue
            if before.get("privacy") != "public":
                skipped += 1
                print("%s %s %s: %s, left alone" % (ep, shape, vid, before.get("privacy")))
                continue
            if a.dry_run:
                print("%s %s %s: WOULD set containsSyntheticMedia (reads %r)"
                      % (ep, shape, vid, before.get("containsSyntheticMedia")))
                continue
            val = go_live.declare_synthetic(tok, vid, before)
            print("%s %s %s: set -> %r" % (ep, shape, vid, val))
            if val is True:
                fixed += 1
                streak = 0
            else:
                failed += 1
                streak += 1
                if streak >= 3:
                    print("three updates in a row did not read back true: stopping here "
                          "instead of spending the rest of the quota")
                    print("done: %d set, %d already true, %d failed, %d skipped"
                          % (fixed, already, failed, skipped))
                    return 1
    print("done: %d set, %d already true, %d failed, %d skipped" % (fixed, already, failed, skipped))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
