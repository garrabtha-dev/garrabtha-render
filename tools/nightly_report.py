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
    """Which shape each video id is.

    Two sources, because one of them lags: state/visibility.json is written when a
    video flips public, and state/<ep>.json is written when it is uploaded. On
    2026-12-28 the report read aw-009's two ids as "unknown shape" and printed
    «مفيش لونج النهاردة» for a channel that had just published one, because the
    visibility file had not caught up yet. The upload record is the older, safer
    one, so it is read first and the visibility file fills in what it does not know.
    """
    m = {}
    for f in sorted((ROOT / "state").glob("*.json")):
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d, dict) and isinstance(d.get("ids"), dict):
            for shape, vid in d["ids"].items():
                if vid:
                    m[str(vid)] = str(shape)
    vis = ROOT / "state" / "visibility.json"
    if vis.exists():
        for vid, rec in (json.loads(vis.read_text(encoding="utf-8")).get("videos") or {}).items():
            m.setdefault(vid, (rec or {}).get("shape") or "")
    return m


def _video_count(channel):
    """statistics.videoCount for a channel, or None when it cannot be read."""
    try:
        nums = json.loads((ROOT / "state" / "numbers.json").read_text(encoding="utf-8"))
        ch = (nums.get("channels") or {}).get(channel) or {}
        v = ch.get("videos_total")
        return int(v) if v is not None else None
    except Exception:
        return None


GUARD_PATH = ROOT / "state" / "video_count_guard.json"


def count_guard(shown, playlist, recorded=None):
    """Which number, if any, a report may call «عدد الفيديوهات».

    Returns (number_or_None, why). The rule (main, 2026-12-28, third time this went
    wrong): the count comes from channels.list statistics.videoCount - public videos
    only. The uploads playlist also holds private and unlisted videos, and counting
    it put 147/83/81/21 in front of Marawan on 2026-12-27 when the public counts were
    132/78/70/19. A number bigger than the last recorded one refuses to print: a
    count that jumped is a read of the wrong list, not growth.
    """
    if isinstance(shown, int):
        # The allowance grows with the channel: max(10, 5% of the last accepted
        # count). A channel adds one or two a day, so +3 passes and +30 in one
        # night is a read of the wrong list, not growth (main, 2026-12-28).
        if isinstance(recorded, int) and recorded > 0:
            allowance = max(10, int(recorded * 0.05))
            if shown > recorded + allowance:
                return None, ("اتمنع: %d أكبر من %d المسجّل بفارق %d (المسموح %d) — "
                              "الرقم ده عدد البلاي ليست مش عدد الفيديو العام"
                              % (shown, recorded, shown - recorded, allowance))
        return shown, None
    if isinstance(playlist, int):
        return None, ("اتمنع: مفيش videoCount من channels.list، والبلاي ليست فيه %d "
                      "فيديو (بينهم private وunlisted)" % playlist)
    return None, "مفيش قراءة"


def _playlist_count(channel):
    """The uploads-playlist count, when numbers.json carries it.

    Only ever used as the second number count_guard compares against - never
    printed as the channel's video count. A bare None here would let a later edit
    believe the playlist is being checked when it is not (main, 2026-12-28).
    """
    try:
        nums = json.loads((ROOT / "state" / "numbers.json").read_text(encoding="utf-8"))
        v = ((nums.get("channels") or {}).get(channel) or {}).get("videos_all")
        return int(v) if isinstance(v, int) else None
    except Exception:
        return None


def _write_guard(counts):
    """Record what was accepted tonight, so tomorrow's allowance starts from it."""
    if not counts:
        return
    try:
        old = _recorded_counts()
        old.update(counts)
        GUARD_PATH.write_text(json.dumps({
            "note": ("آخر أعداد مقبولة للفيديوهات العامة (channels.list videoCount). "
                     "بتتكتب تلقائيًا بعد كل تقرير ناجح، وأي رقم أعلى منها بفارق أكبر "
                     "من max(10, 5%) بيترفض قبل ما يطبع."),
            "written_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
            "counts": old}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    except Exception as e:
        print("   (تعذّر تحديث state/video_count_guard.json: %s)" % e)


def _recorded_counts():
    try:
        return json.loads(GUARD_PATH.read_text(encoding="utf-8")).get("counts") or {}
    except Exception:
        return {}


def self_test():
    """The guard has to stop the number that already reached Marawan twice."""
    cases = [
        ("public 132 with a 147 playlist", (132, 147, None), 132),
        ("no videoCount, only the playlist", (None, 147, None), None),
        ("jumped above the recorded count", (147, 147, 132), None),
        ("normal growth since the record", (134, 149, 132), 134),
        ("plus 3 in a day", (135, 149, 132), 135),
        ("plus 30 in a day", (162, 175, 132), None),
        ("same as recorded", (132, 147, 132), 132),
        ("nothing read", (None, None, None), None),
    ]
    bad = 0
    for name, args, want in cases:
        got, why = count_guard(*args)
        ok = got == want
        print("%s %s -> %s%s" % ("ok  " if ok else "FAIL", name, got,
                                 "" if ok else " (wanted %s) %s" % (want, why)))
        bad += 0 if ok else 1
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default=None, help="YYYY-MM-DD in Cairo, default today")
    ap.add_argument("--self-test", action="store_true",
                    help="check the video-count guard and exit")
    a = ap.parse_args()
    if a.self_test:
        return self_test()
    day = a.date or dt.datetime.now(CAIRO).strftime("%Y-%m-%d")
    shape = shapes()
    recorded = _recorded_counts()
    accepted = {}

    print("تقرير %s (كل رقم من القناة أو من الـAPI)" % day)
    print("كل رقم هنا مقروء من القناة نفسها أو من الـAPI، مش من الكيو.")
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
        # The number this line used to print was the size of the feed page it had
        # just read, and main read it as the channel total on 2026-12-23 ("15 في
        # القناة" for a channel with 123 public videos). The total comes from
        # channels.list; the feed page is only the recent list.
        total, why = count_guard(_video_count(ch), _playlist_count(ch), recorded.get(ch))
        if total is not None:
            accepted[ch] = total
        print("%s: %s في القناة (videoCount من الـAPI)، %d النهاردة"
              % (ch, total if total is not None else "؟ (%s)" % why, len(today)))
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
                wm_s = "ساعات مشاهدة (%s) %.0f دقيقة" % (rec.get("watch_date", "؟"), wm)
            elif isinstance(wl, (int, float)):
                wm_s = ("ساعات مشاهدة Analytics (آخر يوم متاح %s) %.0f دقيقة"
                        % (rec.get("watch_date_latest", "؟"), wl))
            else:
                wm_s = "ساعات المشاهدة مش مقروءة: %s" % rec.get("watch_minutes_error", "؟")
            if isinstance(w7, (int, float)):
                wm_s += " / %s %.0f دقيقة" % (rec.get("watch_window_7d_label") or "7 أيام", w7)
            # main, 2026-12-29: subscribers per 1000 views sits next to the views,
            # because it is the number that accumulates. It is the channel's own
            # seven-day figure from numbers.json (subs gained / views in the same
            # window), printed as it was read - no ratio recomputed here.
            s1k = rec.get("subs_per_1000_views_7d")
            s1k_s = (" / %.2f مشترك لكل 1000 مشاهدة (%s)" % (s1k, rec.get("watch_window_7d_label") or "7 أيام")
                     if isinstance(s1k, (int, float)) else " / مشتركين لكل 1000 مشاهدة: مش مقروء")
            print("   %-14s مشتركين=%s  مشاهدات=%s  النهاردة=%d  %s%s" % (
                ch, rec.get("subscribers", "؟"), rec.get("views_sum", "؟"),
                len(rec.get("today") or []), wm_s, s1k_s))
            for v in rec.get("today") or []:
                print("      %s https://youtu.be/%s %d مشاهدة من ساعة النشر"
                      % (v["id"], v["id"], v["views"]))
        # Raw numbers side by side, each on its own, and nothing about why they
        # differ: no attribution, no shared window. main, 2026-12-21: a ratio of
        # totals is not a conversion rate, and the "88x" was rounding, not division.
        print("الأرقام الخام لكل قناة:")
        for ch, rec in (nums.get("channels") or {}).items():
            bits = []
            # public videoCount from the API, not the uploads playlist: the playlist
            # also holds private and unlisted videos (main, 2026-12-21: 121 public on
            # ezaytekhtar against 132 in the playlist).
            shown, why = count_guard(rec.get("videos_total"), rec.get("videos_all"),
                                     recorded.get(ch))
            if shown is not None:
                bits.append("%d فيديو عام" % shown)
            else:
                bits.append("عدد الفيديوهات مش مطبوع (%s)" % why)
            if isinstance(rec.get("views_sum"), int):
                bits.append("%d مشاهدة" % rec["views_sum"])
            if isinstance(rec.get("subscribers"), int):
                bits.append("%d مشترك" % rec["subscribers"])
            if isinstance(rec.get("subs_gained_7d"), int) and isinstance(rec.get("views_7d"), int):
                bits.append("%d مشترك جديد و%d مشاهدة في %s (إشارة، مش دليل)"
                            % (rec["subs_gained_7d"], rec["views_7d"],
                               rec.get("watch_window_7d_label") or "7 أيام"))
            print("   %-14s %s" % (ch, "، ".join(bits) if bits else "مش مقروء"))
        print()
    else:
        print("مفيش state/numbers.json لسه: المشاهدات والمشتركين ما اتقروش. شغّل workflow channel-numbers.")
        print()

    # The quota is a ceiling the owner has to plan around (2026-12-22: 10,000 units a
    # day for the whole project, 1,600 an insert, so about six uploads across every
    # channel). The report states it in numbers every night instead of leaving it to
    # be discovered at 06:00 by a failed upload.
    # The budget in the correct shape (2026-12-22): uploads have their own bucket of
    # 100 a day, so what the report has to watch is the general bucket, spent by reads.
    try:
        import quota as _q
        r = _q.report()
        print("كوتا اليوم (بدأت %s UTC): قراءات %d وحدة من 10000 (فاضل %d)، ورفعات %s من 100"
              % (r["quota_day_start_utc"], r["reads"]["general_units"], r["general_left"],
                 sum((r["uploads"] or {}).values()) if r["uploads"] is not None else "؟"))
        for k, v in sorted(r["reads"]["by_endpoint"].items(), key=lambda kv: -kv[1])[:4]:
            print("   %s %d" % (k, v))
        print()
    except Exception:
        pass

    # One line when an episode went out in the local voice instead of edge-tts:
    # main asked to be told, not to have to hear it.
    # Only the episodes published today: an older Piper episode still sitting in
    # state/ is history, not tonight's news (gz-193 went out 2026-12-21 and kept
    # Every public video carries the affiliate comment, or this says which one does
    # not and why (main, 2026-12-24: the comment was an optional step and it failed
    # silently, which loses the commission without anybody noticing).
    audit_path = ROOT / "state" / "comment_audit.json"
    if audit_path.exists():
        try:
            audit = json.loads(audit_path.read_text(encoding="utf-8"))
        except Exception:
            audit = {}
        if audit:
            print("\nكومنت الأفلييت (فحص %s):" % (audit.get(next(iter(audit)), {}).get("read_at", "?")[:16]))
            # One line, until 2026-12-28, saying what the 403s really were: the
            # comment tool posted with ezaytekhtar's token on every channel, so the
            # other three refused it. Fixed 2026-12-27 (commit 2ee1709); the first
            # sakina comment went up and was read back from the API (main, 22:08).
            note_path = ROOT / "state" / "comment_fix_note.json"
            if note_path.exists():
                try:
                    note = json.loads(note_path.read_text(encoding="utf-8"))
                except Exception:
                    note = {}
                if note and dt.date.today().isoformat() <= str(note.get("show_until", "")):
                    print("   " + str(note.get("line", "")).strip())
            for ch, a in audit.items():
                miss = a.get("missing") or []
                unread = a.get("unreadable") or []
                line = "   %-14s متأكد %d من %d، من غير كومنت %d" % (
                    ch, a.get("with_own_comment", 0), a.get("checked", 0), len(miss))
                if unread:
                    line += "، مش مقروء %d (صلاحية ناقصة)" % len(unread)
                print(line)
                for m in miss:
                    print("      بدون كومنت: %s https://youtu.be/%s %s" % (m["id"], m["id"], m["title"][:40]))

            # The backfill of the videos published before the comment became a gate
            # (main, 2026-12-24: at most 15 a day, oldest first, stop the day on the
            # first comment that does not show up). Report posted, visible, left.
            bf_path = ROOT / "state" / "comment_backfill.json"
            if bf_path.exists():
                try:
                    bf = json.loads(bf_path.read_text(encoding="utf-8"))
                except Exception:
                    bf = {}
                today = dt.datetime.now(dt.timezone.utc).date().isoformat()
                posted = bf.get("posted") or {}
                today_rows = [r for r in posted.values() if r.get("day") == today]
                stuck = bf.get("stuck") or []
                left = 0
                for ch, a in audit.items():
                    for m in a.get("missing") or []:
                        if m["id"] not in posted and m["id"] not in stuck:
                            left += 1
                print("\nكومنت الفيديوهات القديمة (بعد البوابة): النهاردة %d، ظاهر %d، فاضل %d"
                      % (len(today_rows),
                         sum(1 for r in today_rows if r.get("visible")), left))
                if stuck:
                    print("   وقفنا على: %s (ما ظهرش، اليوم اتوقف)" % ", ".join(stuck))
                for vid, r in posted.items():
                    if r.get("day") == today:
                        print("      %s https://youtu.be/%s" % (r.get("channel"), vid))

            # The description is the commission path that works on every channel.
            desc_path = ROOT / "state" / "description_audit.json"
            if desc_path.exists():
                try:
                    desc = json.loads(desc_path.read_text(encoding="utf-8"))
                except Exception:
                    desc = {}
                if desc:
                    checked = sum(a.get("checked", 0) for a in desc.values())
                    with_tag = sum(a.get("with_tag", 0) for a in desc.values())
                    missing = sum(len(a.get("missing") or []) for a in desc.values())
                    print("\nالوصف (30 يوم): %d فيديو public، شايل التاج %d، ناقص %d"
                          % (checked, with_tag, missing))
                    print("   ملاحظة: رقم 136 اللي قلناه قبل كده كان غلط (الأداة كانت بتقرأ "
                          "أول 50 رفع بس). التغطية الحقيقية 269 فيديو، و36 كانوا ناقصين "
                          "واتصلحوا من الـAPI.")

    # showing up in this line). The match is on today's video ids from numbers.json.
    today_ids = set()
    try:
        _nums = json.loads((ROOT / "state" / "numbers.json").read_text(encoding="utf-8"))
        for _rec in (_nums.get("channels") or {}).values():
            for _v in _rec.get("today") or []:
                today_ids.add(_v["id"])
    except Exception:
        pass
    piper = []
    for f in (ROOT / "state").glob("*.json"):
        try:
            st = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        rb = st.get("read_back") or {}
        if rb.get("voice_engine") == "piper" and today_ids & set(rb.get("videos") or []):
            piper.append(st.get("episode") or f.stem)
    if piper:
        print("صوت محلي (Piper) بدل edge-tts، وده صوت مختلف عن المعتاد: %s" % "، ".join(sorted(piper)))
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
    _write_guard(accepted)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
