#!/usr/bin/env python3
"""Count what the YouTube Data API actually costs us, call by call.

Owner correction 2026-12-22: `videos.insert` has its own bucket (100 a day, 1 unit
each), so the six-a-day ceiling the machine had assumed was wrong - what ran out at
06:00 was the 10,000-unit general bucket, and that bucket is spent by READS. The
repo could not say which read spent it, because nothing counted. This does.

Every call site records what it called and what the endpoint costs, from the table
on https://developers.google.com/youtube/v3/determine_quota_cost (read 2026-12-22):

  playlistItems.list 1   videos.list 1   channels.list 1   playlists.list 1
  videos.update 50       thumbnails.set 50
  captions.list 50       captions.insert 400   captions.update 450
  search.list         - own bucket, 100 calls a day
  videos.insert       - own bucket, 100 calls a day

  python3 tools/api_meter.py                 # today's total, by endpoint
  python3 tools/api_meter.py --since 2026-12-22T08:00:00Z
"""
import argparse
import datetime as dt
import json
import os
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
LOG = ROOT / "state" / "api_calls.jsonl"

UNITS = {
    ("playlistItems", "list"): 1,
    ("videos", "list"): 1,
    ("channels", "list"): 1,
    ("playlists", "list"): 1,
    ("videos", "update"): 50,
    ("thumbnails", "set"): 50,
    ("captions", "list"): 50,
    ("captions", "insert"): 400,
    ("captions", "update"): 450,
}
OWN_BUCKET = {("search", "list"), ("videos", "insert")}
GENERAL_UNITS = 10000
OWN_BUCKET_CALLS = 100


def cost(endpoint, method="list"):
    """(units charged to the general bucket, charged to its own bucket)."""
    key = (endpoint, method)
    if key in OWN_BUCKET:
        return 0, 1
    return UNITS.get(key, 1), 0


def record(endpoint, method="list", source="", note=""):
    """Append one call. Never raises: metering must not break a pipeline."""
    try:
        units, own = cost(endpoint, method)
        row = {"ts": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "endpoint": endpoint, "method": method, "units": units,
               "own_bucket": own, "source": source or "", "note": note}
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def quota_day_start(now=None):
    """Midnight Pacific is 08:00 UTC in December."""
    now = now or dt.datetime.now(dt.timezone.utc)
    start = now.replace(hour=8, minute=0, second=0, microsecond=0)
    if now < start:
        start -= dt.timedelta(days=1)
    return start


def summary(since=None):
    since = since or quota_day_start().strftime("%Y-%m-%dT%H:%M:%SZ")
    per, own = {}, {}
    n = 0
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("ts", "") < since:
                continue
            n += 1
            key = "%s.%s" % (r.get("endpoint"), r.get("method"))
            per[key] = per.get(key, 0) + int(r.get("units") or 0)
            if r.get("own_bucket"):
                own[key] = own.get(key, 0) + 1
    return {"since": since, "calls": n,
            "general_units": sum(per.values()), "by_endpoint": per,
            "own_bucket_calls": own,
            "general_left": GENERAL_UNITS - sum(per.values())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--since", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    s = summary(a.since)
    if a.json:
        print(json.dumps(s, ensure_ascii=False, indent=1))
        return 0
    print("من %s: %d نداء، %d وحدة من الـ10,000، فاضل %d"
          % (s["since"], s["calls"], s["general_units"], s["general_left"]))
    for k, v in sorted(s["by_endpoint"].items(), key=lambda kv: -kv[1]):
        print("   %-24s %d وحدة" % (k, v))
    if s["own_bucket_calls"]:
        print("بَكِت منفصل: %s" % ", ".join("%s %d" % (k, v) for k, v in s["own_bucket_calls"].items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
