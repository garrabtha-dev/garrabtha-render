#!/usr/bin/env python3
"""Today's YouTube Data API budget: the general bucket and the upload bucket.

Corrected 2026-12-22 against the official table
(https://developers.google.com/youtube/v3/determine_quota_cost, read 2026-12-22):

  * `videos.insert` has its OWN bucket: 100 calls a day, 1 unit each. It does not
    touch the 10,000. The 1,600-units-per-insert figure this repo used to carry was
    wrong, and the six-uploads-a-day ceiling built on it was wrong with it.
  * `search.list` also has its own bucket: 100 calls a day.
  * Everything else shares 10,000 units a day: playlistItems.list 1, videos.list 1,
    channels.list 1, videos.update 50, thumbnails.set 50, captions.list 50.

What ran out at 06:00 on 2026-12-22 was the general bucket, and it is spent by
READS. `tools/api_meter.py` records every call so the next report can name the
consumer instead of guessing.

  python3 tools/quota.py             # reads used, uploads used, what is left
  python3 tools/quota.py --check     # exit 1 when a run cannot afford its reads
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import api_meter  # noqa: E402

SNAPSHOT = ROOT / "state" / "public_videos.json"
GENERAL_UNITS = 10000
UPLOAD_CALLS = 100
READ_RESERVE = 500      # a render's gates and read-backs


def uploads_today(now=None):
    """Inserts today, from the snapshot's publish dates (free: no API call)."""
    now = now or dt.datetime.now(dt.timezone.utc)
    start = api_meter.quota_day_start(now)
    if not SNAPSHOT.exists():
        return None
    try:
        d = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except Exception:
        return None
    per = {}
    for ch, rows in (d.get("channels") or {}).items():
        n = 0
        for r in rows:
            try:
                ts = dt.datetime.fromisoformat(str(r.get("published") or "").replace("Z", "+00:00"))
            except Exception:
                continue
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=dt.timezone.utc)
            if start <= ts <= now:
                n += 1
        per[ch] = n
    return per


def report(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    start = api_meter.quota_day_start(now)
    reads = api_meter.summary(start.strftime("%Y-%m-%dT%H:%M:%SZ"))
    ups = uploads_today(now)
    return {"quota_day_start_utc": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "reads": reads, "uploads": ups,
            "general_left": GENERAL_UNITS - reads["general_units"],
            "upload_calls_left": UPLOAD_CALLS - (sum((ups or {}).values()))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    r = report()
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
    else:
        print("يوم الكوتا بدأ %s UTC" % r["quota_day_start_utc"])
        print("القراءات: %d نداء، %d وحدة من %d، فاضل %d"
              % (r["reads"]["calls"], r["reads"]["general_units"], GENERAL_UNITS, r["general_left"]))
        for k, v in sorted(r["reads"]["by_endpoint"].items(), key=lambda kv: -kv[1])[:6]:
            print("   %-24s %d" % (k, v))
        if r["uploads"] is None:
            print("الرفعات: مفيش لقطة نقرا منها")
        else:
            print("الرفعات النهاردة: %d (%s) من بَكِت الـ%d"
                  % (sum(r["uploads"].values()),
                     " / ".join("%s %d" % (c, n) for c, n in sorted(r["uploads"].items())),
                     UPLOAD_CALLS))
        print("ملاحظة: videos.insert له بَكِت لوحده، مش من الـ10,000.")
    if a.check and r["general_left"] < READ_RESERVE:
        print("quota: الفاضي من الـ10,000 أقل من %d وحدة، والقراءات هي اللي هتقع" % READ_RESERVE)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
