#!/usr/bin/env python3
"""The nightly report, built from the channels and the API, never from the queue.

The queue drifted: on 2026-12-21 it could not name 18 of the 52 videos the four
channels were carrying, so every count built from it was short. This reads what
each channel actually published (its own public feed), what shape each video is
(the state files), and what the workflow runs did (the GitHub API), and prints one
report. If a number cannot be read, it says so instead of guessing.

  python3 tools/nightly_report.py
  python3 tools/nightly_report.py --date 2026-12-21
"""
import argparse, datetime as dt, json, re, sys, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import channel_state as cs  # noqa: E402

CAIRO = ZoneInfo("Africa/Cairo")
REPO = "garrabtha-dev/garrabtha-render"


def token():
    for p in (Path("/workspace/.git-credentials"), Path.home() / ".git-credentials"):
        if p.exists():
            m = re.search(r"https://[^:]+:([^@]+)@github\.com", p.read_text(encoding="utf-8"))
            if m:
                return m.group(1)
    return None


def api(path):
    t = token()
    if not t:
        return None, "no token"
    req = urllib.request.Request("https://api.github.com" + path,
                                 headers={"Authorization": "Bearer " + t,
                                          "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode()), None
    except Exception as e:
        return None, str(e)


def shapes():
    m = {}
    vis = ROOT / "state" / "visibility.json"
    if vis.exists():
        for vid, rec in (json.loads(vis.read_text(encoding="utf-8")).get("videos") or {}).items():
            m[vid] = (rec or {}).get("shape") or ""
    return m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD in Cairo, default today")
    a = ap.parse_args()
    day = a.date or dt.datetime.now(CAIRO).strftime("%Y-%m-%d")
    shape = shapes()

    print("تقرير %s (كل رقم من القناة أو من الـAPI)" % day)
    print("ملاحظة: الأرقام اللي قبل 21 ديسمبر كانت من ملف الكيو، وكان ناقصه 18 فيديو من 52. "
          "الأرقام هنا من القناة نفسها.")
    print()
    for ch, cid in cs.CHANNELS.items():
        try:
            vids = cs.feed(cid)
        except Exception as e:
            print("%s: تعذّرت قراءة القناة (%s)" % (ch, e))
            continue
        today = [v for v in vids if v["published"][:10] == day]
        longs = [v for v in today if shape.get(v["id"]) == "16x9"]
        unknown = [v for v in today if shape.get(v["id"]) not in ("16x9", "short")]
        print("%s: %d في القناة، %d النهاردة" % (ch, len(vids), len(today)))
        for v in today:
            print("   %s %s  %s  %s" % (v["published"][11:16], v["id"],
                                        shape.get(v["id"]) or "؟", v["title"][:52]))
        if today and not longs:
            print("   ! مفيش لونج النهاردة على %s" % ch)
        if unknown:
            print("   (شكل %d فيديو مش معروف)" % len(unknown))
        print()

    nums_path = ROOT / "state" / "numbers.json"
    if nums_path.exists():
        nums = json.loads(nums_path.read_text(encoding="utf-8"))
        print("الأرقام (قراءة %s UTC، من Data API وAnalytics API):" % nums.get("read_at", "؟"))
        for ch, rec in (nums.get("channels") or {}).items():
            wm = rec.get("watch_minutes_yesterday")
            w7 = rec.get("watch_minutes_7d")
            wl = rec.get("watch_minutes_latest")
            if isinstance(wm, (int, float)):
                wm_s = "مشاهدة امبارح %.0f دقيقة" % wm
            elif isinstance(wl, (int, float)):
                wm_s = "أحدث يوم متاح (%s) %.0f دقيقة" % (rec.get("watch_date_latest", "؟"), wl)
            else:
                wm_s = "ساعات المشاهدة مش مقروءة: %s" % rec.get("watch_minutes_error", "؟")
            if isinstance(w7, (int, float)):
                wm_s += " / آخر 7 أيام %.0f دقيقة" % w7
            print("   %-14s مشتركين=%s  مشاهدات=%s  النهاردة=%d  %s" % (
                ch, rec.get("subscribers", "؟"), rec.get("views_sum", "؟"),
                len(rec.get("today") or []), wm_s))
            for v in rec.get("today") or []:
                print("      %s https://youtu.be/%s مشاهدات=%d" % (v["id"], v["id"], v["views"]))
        # The number that matters more than any total: how many videos each
        # subscriber cost. On 2026-12-21 sakina read one subscriber per two videos
        # and ezaytekhtar one per forty-four, and that gap says more about what to
        # make next than the view counts do.
        print("الكفاءة (فيديو لكل مشترك):")
        eff = []
        for ch, rec in (nums.get("channels") or {}).items():
            subs, vids = rec.get("subscribers"), rec.get("videos")
            if isinstance(subs, int) and isinstance(vids, int) and subs > 0 and vids > 0:
                eff.append((vids / float(subs), ch, vids, subs))
        for ratio, ch, vids, subs in sorted(eff):
            print("   %-14s فيديو لكل مشترك %.1f  (%d فيديو / %d مشترك)" % (ch, ratio, vids, subs))
        if len(eff) >= 2:
            lo, hi = eff[0], eff[-1]
            print("   الفرق: %s بتجيب مشترك كل %.1f فيديو، و%s كل %.1f - يعني %.0f ضعف"
                  % (hi[1], hi[0], lo[1], lo[0], hi[0] / lo[0]))
        print()
    else:
        print("مفيش state/numbers.json لسه: المشاهدات والمشتركين ما اتقروش. شغّل workflow channel-numbers.")
        print()

    runs, err = api("/repos/%s/actions/runs?per_page=100" % REPO)
    if runs is None:
        print("الرنات: تعذّرت القراءة (%s)" % err)
    else:
        rows = [r for r in runs.get("workflow_runs", [])
                if dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00")).astimezone(CAIRO).strftime("%Y-%m-%d") == day]
        failed = [r for r in rows if r.get("conclusion") in ("failure", "cancelled", "timed_out")]
        print("الرنات النهاردة: %d، منهم %d فشل/اتلغى" % (len(rows), len(failed)))
        by = {}
        for r in rows:
            by.setdefault(r["name"], [0, 0])
            by[r["name"]][0] += 1
            if r in failed:
                by[r["name"]][1] += 1
        for name, (n, f) in sorted(by.items()):
            print("   %-28s %d%s" % (name, n, ("  (%d فشل)" % f) if f else ""))
        for r in failed[:6]:
            print("   x %s #%d %s" % (r["name"], r["run_number"], r["html_url"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
