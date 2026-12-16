#!/usr/bin/env python3
"""The second-beat test: the first number has to land early.

Measured 2026-12-16 (docs/retention-baseline-2026-12-16.md): the opening of a
Short holds its audience and the collapse happens between 10% and 30% of the
video. The fix under test is that the first concrete number arrives at about
1.5 to 2 seconds instead of 3 to 4, so nothing sits between the opening claim
and the number.

A package opts in by carrying "second_beat": "number_first" in narration.json.
Then:

  * the opening line (clip 00) must carry a field reference, so the number it
    says is a number from the package and not a typed one, and
  * the opening clip must be short enough that the next line's number lands by
    about two seconds. The audio is only present after the render, so when
    audio/00.<ext> exists its measured duration is the evidence; when it does
    not, the line's own word count is used as an estimate and the check says so.

A package that does not opt in is not judged: the test batch is only honest if
the episodes around it are left alone.

Usage:
  python3 tools/check_second_beat.py --episode ez-138
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OPENER_BUDGET = 2.0   # seconds from the start of the video to the first number
WORDS_PER_SECOND = 1.2  # measured: a 5-word opener came out at 4.32s in the ez-138 render
REF = re.compile(r"\{[a-z]+\.[^}]+\}")


def clip_seconds(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    args = ap.parse_args()

    ep = ROOT / "episodes" / args.episode
    nar_path = ep / "narration.json"
    if not nar_path.exists():
        print("%s has no narration.json: nothing to judge" % args.episode)
        return 0
    nar = json.loads(nar_path.read_text(encoding="utf-8"))
    if (nar.get("second_beat") or "") != "number_first":
        print("%s is not in the second-beat test: left as it is" % args.episode)
        return 0

    lines = nar.get("lines") or {}
    opener = str(lines.get("00") or "")
    if not REF.search(opener):
        print("FAIL %s: the opening line carries no number from the package: %r" % (args.episode, opener))
        print("")
        print("an opted-in episode must say its number in the first line")
        return 1

    audio = None
    for ext in ("m4a", "mp3", "wav", "aac"):
        p = ep / "audio" / ("00.%s" % ext)
        if p.exists():
            audio = p
            break
    if audio is not None:
        dur = clip_seconds(audio)
        if dur is None:
            print("%s: could not read %s; falling back to the word count" % (args.episode, audio.name))
        else:
            rate = (nar.get("tts_rate_by_clip") or {}).get("00") or (nar.get("tts") or {}).get("rate") or "+0%"
            log = ROOT / "state" / "second_beat_log.json"
            entries = []
            if log.exists():
                try:
                    entries = json.loads(log.read_text(encoding="utf-8")).get("videos") or []
                except ValueError:
                    entries = []
            entries = [e for e in entries if e.get("episode") != args.episode]
            entries.append({"episode": args.episode, "opener_seconds": round(dur, 2),
                            "rate": rate, "budget_seconds": OPENER_BUDGET,
                            "at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")})
            log.write_text(json.dumps({"note": "every second-beat measurement, so the twenty-video comparison can tell timing from speed",
                                       "videos": entries}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print("%s: opening clip %.2fs (budget %.1fs)" % (args.episode, dur, OPENER_BUDGET))
            if dur > OPENER_BUDGET:
                print("FAIL the opening clip runs %.2fs, so the first number lands after %.1fs" % (dur, OPENER_BUDGET))
                return 1
            print("the first number lands inside the budget")
            return 0

    words = len([w for w in opener.split() if w.strip()])
    est = words / WORDS_PER_SECOND
    print("%s: no audio yet; opening line is %d words, about %.2fs (budget %.1fs)"
          % (args.episode, words, est, OPENER_BUDGET))
    if est > OPENER_BUDGET:
        print("FAIL the opening line is too long to get the number in on time")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
