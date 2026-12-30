#!/usr/bin/env python3
"""One voice per channel, decided by how often edge-tts has let us down.

The problem this solves: edge-tts refuses a clip, the episode falls back to
piper, and the channel ends up with a different voice every couple of days.
A viewer hears that. Marawan's rule (2026-12-30):

    every channel counts its piper episodes over the last 7 days; a channel
    that reaches two is pinned to piper in channels/<id>.json and stays there.
    The only way back to edge is a technical cause that got fixed, and he hears
    about it before the switch.

So the count has to be a record, not a memory: state/voice_log.json keeps one
row per episode that went through audio, and this tool reads it.

  python3 tools/voice_stability.py --record --episode gz-008 \
      --channel ganyahziyada --engine piper --date 2026-12-29 --run 52519525229
  python3 tools/voice_stability.py --check          # pins what has reached two
  python3 tools/voice_stability.py --self-test
"""
import argparse
import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOG = ROOT / "state" / "voice_log.json"
CHANNELS = ROOT / "channels"
WINDOW_DAYS = 7
THRESHOLD = 2


def load_log():
    if not LOG.exists():
        return {"_note": "one row per episode that went through audio.yml: which voice it "
                         "actually shipped with. Read by tools/voice_stability.py, which "
                         "pins a channel to piper after two piper episodes in seven days "
                         "(main, 2026-12-30).", "episodes": []}
    return json.loads(LOG.read_text(encoding="utf-8"))


def save_log(d):
    LOG.parent.mkdir(parents=True, exist_ok=True)
    LOG.write_text(json.dumps(d, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def record(episode, channel, engine, date, run=None, note=None):
    d = load_log()
    rows = [r for r in d["episodes"] if r.get("episode") != episode]
    row = {"episode": episode, "channel": channel, "engine": engine, "date": date}
    if run:
        row["run"] = str(run)
    if note:
        row["note"] = note
    rows.append(row)
    rows.sort(key=lambda r: (r.get("date") or "", r.get("episode") or ""))
    d["episodes"] = rows
    save_log(d)
    return row


def piper_counts(today, window_days=WINDOW_DAYS, log=None):
    d = log or load_log()
    start = today - dt.timedelta(days=window_days)
    counts, hits = {}, {}
    for r in d["episodes"]:
        try:
            day = dt.date.fromisoformat(str(r.get("date")))
        except ValueError:
            continue
        if day < start or day > today:
            continue
        if (r.get("engine") or "") != "piper":
            continue
        ch = r.get("channel")
        counts[ch] = counts.get(ch, 0) + 1
        hits.setdefault(ch, []).append(r.get("episode"))
    return counts, hits


def check(today, window_days=WINDOW_DAYS, threshold=THRESHOLD, dry_run=False):
    counts, hits = piper_counts(today, window_days)
    pinned, lines = [], []
    for ch, n in sorted(counts.items()):
        if n < threshold:
            continue
        path = CHANNELS / ("%s.json" % ch)
        if not path.exists():
            lines.append("skip %s: no channels/%s.json" % (ch, ch))
            continue
        spec = json.loads(path.read_text(encoding="utf-8"))
        voice = spec.setdefault("upload", {}).setdefault("voice", {})
        if voice.get("engine") == "piper":
            lines.append("ok %s: already pinned to piper (%d piper episode(s) in %d days)"
                         % (ch, n, window_days))
            continue
        voice.update({
            "engine": "piper",
            "locked_at": today.isoformat(),
            "reason": "%d piper episode(s) in the last %d days (%s) - pinned to one voice "
                      "for the viewer (main, 2026-12-30)" % (n, window_days, ", ".join(sorted(hits[ch]))),
        })
        if not dry_run:
            path.write_text(json.dumps(spec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        pinned.append(ch)
        lines.append("PINNED %s to piper: %d piper episode(s) in %d days (%s)"
                     % (ch, n, window_days, ", ".join(sorted(hits[ch]))))
    for ch, n in sorted(counts.items()):
        if n < threshold:
            lines.append("ok %s: %d piper episode(s) in %d days, under the threshold of %d"
                         % (ch, n, window_days, threshold))
    return pinned, lines


def self_test():
    log = {"episodes": [
        {"episode": "a1", "channel": "c1", "engine": "piper", "date": "2026-12-29"},
        {"episode": "a2", "channel": "c1", "engine": "edge-tts", "date": "2026-12-30"},
        {"episode": "a3", "channel": "c1", "engine": "piper", "date": "2026-12-20"},
        {"episode": "b1", "channel": "c2", "engine": "piper", "date": "2026-12-29"},
        {"episode": "b2", "channel": "c2", "engine": "piper", "date": "2026-12-30"},
        {"episode": "b3", "channel": "c3", "engine": "piper", "date": "2026-12-29"},
        {"episode": "b4", "channel": "c3", "engine": "piper", "date": "2026-12-22"},
    ]}
    counts, hits = piper_counts(dt.date(2026, 12, 30), log=log)
    assert counts.get("c1") == 1, counts            # a3 is outside the window
    assert counts.get("c2") == 2, counts
    assert counts.get("c3") == 1, counts            # b4 is eight days back
    assert hits["c2"] == ["b1", "b2"], hits
    print("self-test ok: window counts only the last %d days, per channel" % WINDOW_DAYS)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--record", action="store_true")
    ap.add_argument("--episode")
    ap.add_argument("--channel")
    ap.add_argument("--engine")
    ap.add_argument("--date")
    ap.add_argument("--run")
    ap.add_argument("--note")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--today", default=None, help="YYYY-MM-DD, for a backfill or a test")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    if a.self_test:
        return self_test()

    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()

    if a.record:
        for f in ("episode", "channel", "engine", "date"):
            if not getattr(a, f):
                ap.error("--record needs --%s" % f)
        row = record(a.episode, a.channel, a.engine, a.date, a.run, a.note)
        print("recorded", json.dumps(row, ensure_ascii=False))
        return 0

    if a.check:
        pinned, lines = check(today, dry_run=a.dry_run)
        for line in lines:
            print(line)
        if a.dry_run and pinned:
            print("dry run: would pin", ", ".join(pinned))
        return 0

    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
