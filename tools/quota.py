#!/usr/bin/env python3
"""How much of today's YouTube Data API quota is left, from the local snapshot.

Owner ruling 2026-12-22: the general bucket is 10,000 units a day for the whole
project, and six inserts came close enough to it that the bucket answered
`quotaExceeded` at 06:00 Cairo. So the machine counts before it uploads instead of
finding out at the insert.

The count is free: state/public_videos.json already holds every channel's videos
with their published date, so no API call is needed to see how many went out today.

  python3 tools/quota.py             # what is used and what is left
  python3 tools/quota.py --check     # exit 1 when there is no room for one more insert

Cost per insert is 1,600 units (measured 2026-12-22, docs/upload-limits.md). The
figure is a constant here so one number changes in one place if the console says
something else.
"""
import argparse
import datetime as dt
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "state" / "public_videos.json"
DAILY_UNITS = 10000
COST_PER_INSERT = 1600
RESERVE = 300          # listing, snapshot and read-back calls in a normal day


def quota_day_start(now=None):
    """The current quota day starts at 00:00 Pacific, which is 08:00 UTC."""
    now = now or dt.datetime.now(dt.timezone.utc)
    start = now.replace(hour=8, minute=0, second=0, microsecond=0)
    if now < start:
        start -= dt.timedelta(days=1)
    return start


def counts(now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    start = quota_day_start(now)
    if not SNAPSHOT.exists():
        return None, start, now
    try:
        d = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    except Exception:
        return None, start, now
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
    return per, start, now


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    per, start, now = counts()
    if per is None:
        print("quota: no snapshot to count from (state/public_videos.json)")
        if a.check:
            return 1
        return 0
    inserts = sum(per.values())
    used = inserts * COST_PER_INSERT + RESERVE
    left = DAILY_UNITS - used
    room = left // COST_PER_INSERT
    out = {"quota_day_start_utc": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
           "inserts": inserts, "per_channel": per, "units_used": used,
           "units_left": left, "inserts_left": int(room),
           "cost_per_insert": COST_PER_INSERT, "daily_units": DAILY_UNITS}
    if a.json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print("يوم الكوتا بدأ %s UTC" % out["quota_day_start_utc"])
        for ch, n in sorted(per.items()):
            print("  %-14s %d رفعة" % (ch, n))
        print("المستخدم %d وحدة، الفاضي %d، يعني %d رفعة كمان" % (used, left, room))
    if a.check and room < 1:
        print("quota: مفيش مكان لرفعة كمان النهاردة (سقف %d وحدة)" % DAILY_UNITS)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
