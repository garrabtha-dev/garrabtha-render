#!/usr/bin/env python3
"""Which minute an episode publishes at, and who already holds it.

A channel publishes at one fixed time on fixed weekdays (channels/<id>.json:
upload.publish_slot_utc and upload.publish_days, ISO weekdays). More than one
agent can put an episode on the same channel, so a slot is booked in
calendar.json before an episode aims at it: a minute another episode already
holds is taken, and the next free one is the answer.

  python3 tools/slot.py --channel ezaytekhtar --episode ep14
  python3 tools/slot.py --channel ezaytekhtar --episode ep14 --book
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAL = ROOT / "calendar.json"
DEFAULT_DAYS = [1, 3, 5]


def load(path, default):
    p = Path(path)
    if not p.exists():
        return default
    return json.loads(p.read_text(encoding="utf-8"))


def prune(cal, now):
    """Drop reservations that can never be taken again.

    A past minute is dead, and so is any row whose episode already has a
    published_at in state/. Left in place they do nothing but push the next
    free slot further out: on 2026-12-16 a calendar full of dead rows put a
    fresh episode on 2026-12-19 while it was ready to publish that night.
    """
    keep, dropped = [], []
    for s in cal.get("slots") or []:
        ep = s.get("episode") or ""
        try:
            when = dt.datetime.strptime(s.get("slot", ""), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=dt.timezone.utc)
        except ValueError:
            dropped.append(s)
            continue
        st = ROOT / "state" / ("%s.json" % ep)
        published = False
        if st.exists():
            try:
                published = bool(json.loads(st.read_text(encoding="utf-8")).get("published_at"))
            except ValueError:
                published = False
        if when <= now or published:
            dropped.append(s)
        else:
            keep.append(s)
    if dropped:
        cal["slots"] = keep
        CAL.write_text(json.dumps(cal, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        for s in dropped:
            print("pruned %s %s %s" % (s.get("slot"), s.get("channel"), s.get("episode")), file=sys.stderr)
    return cal


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel", required=True)
    ap.add_argument("--episode", required=True)
    ap.add_argument("--book", action="store_true")
    ap.add_argument("--now", help="for tests: ISO UTC instant")
    args = ap.parse_args()

    cfg = load(ROOT / "channels" / ("%s.json" % args.channel), {})
    upload = cfg.get("upload", {})
    hhmm = upload.get("publish_slot_utc", "14:00")
    days = upload.get("publish_days") or DEFAULT_DAYS
    cal = load(CAL, {"slots": []})

    now = dt.datetime.fromisoformat(args.now) if args.now else dt.datetime.now(dt.timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt.timezone.utc)
    cal = prune(cal, now)
    slots = cal.setdefault("slots", [])
    hour, minute = [int(x) for x in hhmm.split(":")]

    taken = {}
    for s in slots:
        taken.setdefault(s["slot"], s)

    day = now.date()
    for _ in range(30):
        cand = dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=dt.timezone.utc)
        iso = cand.strftime("%Y-%m-%dT%H:%M:%SZ")
        if cand > now and cand.isoweekday() in days:
            held = taken.get(iso)
            if not held or held.get("episode") == args.episode:
                if args.book and not held:
                    slots.append({"channel": args.channel, "episode": args.episode, "slot": iso})
                    slots.sort(key=lambda s: s["slot"])
                    CAL.write_text(json.dumps(cal, ensure_ascii=False, indent=1) + "\n",
                                   encoding="utf-8")
                    print("%s booked for %s at %s" % (args.episode, args.channel, iso))
                else:
                    print(iso)
                return
            print("%s is taken by %s - next free one" % (iso, held.get("episode")), file=sys.stderr)
        day += dt.timedelta(days=1)
    raise SystemExit("no free slot in the next 30 days for %s" % args.channel)


if __name__ == "__main__":
    main()
