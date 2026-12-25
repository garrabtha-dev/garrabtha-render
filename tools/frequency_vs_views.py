#!/usr/bin/env python3
"""Numbers only: does posting fewer Shorts a day raise the views each one gets?

Main, 2026-12-25: sakina's 7 Shorts average 658 views and all passed 100, while
ezaytekhtar posted 93 Shorts in the same 30 days at an average of 76. Two readings
disagree - the format/topic is better, or the volume is what sets the ceiling - and
if it is the volume, raising sakina to a daily pace would hurt it.

So this prints, with no interpretation:

  1. ezaytekhtar and ganyahziyada: Shorts grouped by how many the channel published
     the same day (1 / 2 / 3+), with the same age band, and again inside a narrower
     band so age cannot be the explanation;
  2. sakina's 7 next to the first 7 Shorts of each other channel - the same low
     count, so the volume effect is held as constant as it can be;
  3. the first 7 publishing days of every channel, to take the new-channel effect
     out of the first two.

  python3 tools/frequency_vs_views.py
"""
import datetime as dt
import json
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PERF = ROOT / "state" / "video_perf.json"
CHANNELS = ["ezaytekhtar", "awelmarra-eg", "ganyahziyada", "sakina-egypt"]


def load():
    d = json.loads(PERF.read_text(encoding="utf-8"))
    rows = list(d["videos"]) + list(d.get("too_new") or [])
    seen, out = set(), []
    for r in rows:
        if r["id"] in seen:
            continue
        seen.add(r["id"])
        if "#shorts" in r["title"].lower() or r["seconds"] <= 60:
            r["kind"] = "short"
        else:
            r["kind"] = "long"
        r["at"] = dt.datetime.fromisoformat(r["published"].replace("Z", "+00:00"))
        out.append(r)
    return d, out


def age_h(r, now):
    return (now - r["at"]).total_seconds() / 3600


def band(rows, lo, hi, now):
    return [r for r in rows if lo <= age_h(r, now) <= hi]


def stat(rows):
    if not rows:
        return "n=0"
    v = [r["views"] for r in rows]
    over = sum(1 for x in v if x > 100)
    return "n=%d متوسط=%.0f وسيط=%.0f عدّى100=%d%%" % (
        len(v), statistics.mean(v), statistics.median(v), round(100 * over / len(v)))


def main():
    d, rows = load()
    now = dt.datetime.now(dt.timezone.utc)
    shorts = [r for r in rows if r["kind"] == "short"]
    print("قراءة %s — شورتس في النافذة: %d" % (d.get("read_at", "?")[:16], len(shorts)))
    print()

    # how many shorts each channel published per day
    per_day = defaultdict(int)
    for r in shorts:
        per_day[(r["channel"], r["at"].date())] += 1
    for r in shorts:
        n = per_day[(r["channel"], r["at"].date())]
        r["same_day"] = "1" if n == 1 else "2" if n == 2 else "3+"

    print("== 1) حسب عدد الشورتس في نفس اليوم — الفيديو الناضج (عمر 120 ساعة أو أكتر)")
    for ch in ["ezaytekhtar", "ganyahziyada", "awelmarra-eg"]:
        for g in ["1", "2", "3+"]:
            grp = [r for r in shorts if age_h(r, now) >= 120 and r["channel"] == ch and r["same_day"] == g]
            print("   %-14s %-3s %s" % (ch, g, stat(grp)))
        print()

    print("== 1a) نفس التقسيم على الشريط الشاب (48–120 ساعة)")
    for ch in ["ezaytekhtar", "ganyahziyada", "awelmarra-eg"]:
        for g in ["1", "2", "3+"]:
            grp = [r for r in band(shorts, 48, 120, now) if r["channel"] == ch and r["same_day"] == g]
            print("   %-14s %-3s %s" % (ch, g, stat(grp)))
        print()

    print("== 1b) نفس التقسيم في شريط أضيق (48–72 ساعة) — عيّنة صغيرة")
    for ch in ["ezaytekhtar", "ganyahziyada", "awelmarra-eg"]:
        for g in ["1", "2", "3+"]:
            grp = [r for r in band(shorts, 48, 72, now) if r["channel"] == ch and r["same_day"] == g]
            print("   %-14s %-3s %s" % (ch, g, stat(grp)))
        print()

    print("== 2) سكينة (7) مقابل أول 7 شورتس على كل قناة")
    sk = sorted([r for r in shorts if r["channel"] == "sakina-egypt"], key=lambda r: r["at"])
    print("   %-14s %s" % ("sakina-egypt", stat(sk)))
    for r in sk:
        print("      %s %s %3d مشاهدة عمر %.0f ساعة" % (r["id"], r["at"].date(), r["views"], age_h(r, now)))
    for ch in ["ezaytekhtar", "awelmarra-eg", "ganyahziyada"]:
        first7 = sorted([r for r in shorts if r["channel"] == ch], key=lambda r: r["at"])[:7]
        print("   %-14s %s" % (ch + " (أول 7)", stat(first7)))
        for r in first7:
            print("      %s %s %3d مشاهدة عمر %.0f ساعة" % (r["id"], r["at"].date(), r["views"], age_h(r, now)))
    print()

    print("== 2b) نفس المقارنة على الشريط 48–120 ساعة فقط")
    print("   %-14s %s" % ("sakina-egypt", stat(band(sk, 48, 120, now))))
    for ch in ["ezaytekhtar", "awelmarra-eg", "ganyahziyada"]:
        first7 = sorted([r for r in shorts if r["channel"] == ch], key=lambda r: r["at"])[:7]
        print("   %-14s %s" % (ch + " (أول 7)", stat(band(first7, 48, 120, now))))
    print()

    print("== 3) أول 7 أيام نشر لكل قناة (شورتس فقط)")
    for ch in CHANNELS:
        chs = sorted([r for r in shorts if r["channel"] == ch], key=lambda r: r["at"])
        if not chs:
            continue
        start = chs[0]["at"].date()
        wk = [r for r in chs if (r["at"].date() - start).days < 7]
        days = sorted({r["at"].date() for r in wk})
        print("   %-14s من %s: %d شورت في %d يوم نشر — %s"
              % (ch, start, len(wk), len(days), stat(wk)))


if __name__ == "__main__":
    main()
