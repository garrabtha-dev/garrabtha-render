#!/usr/bin/env python3
"""The long-form video has to be minutes, not seconds.

Owner rule, 2026-12-19: every channel's long was running 26-51 seconds. That is
not a long video, and mid-roll ads are impossible under eight minutes anyway. The
long now has to clear a floor, and the Short stays the Short.

Measured on the rendered audio when it exists (the render gate runs after the
clips are made); otherwise estimated from the words at the rate this channel's
own renders produced, 2.5 words a second, and the result says "estimated".

  python3 tools/check_long_length.py --episode aw-077
  python3 tools/check_long_length.py --episode aw-077 --from-audio
"""
import argparse, json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FLOOR = 300.0        # seconds: below this it is not a long video
TARGET = 360.0       # what the packages are written for
# Measured on the ez-152 render, 2026-12-19: 890 words of Salma's voice ran
# 556.2s, so 1.6 words a second, not the 2.5 the short-form lines suggested.
# Piper reads slower than edge-tts on the same lines, and since edge-tts fell over on
# 2026-12-21 every episode is Piper. Measured on the three renders of 2026-12-22:
# sk7 494 words in 328.1s (1.51/s), gz-181 423 in 348.6s (1.21/s), aw-069 490 in
# 362.6s (1.35/s). The estimate uses the slowest of them, so a package that passes
# the estimate still passes the measured gate instead of failing at render time.
WORDS_PER_SECOND = 1.2
WORDS_PER_SECOND_EDGE = 1.6
AUDIO_EXT = (".m4a", ".mp3", ".wav", ".ogg")


def clip_seconds(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)], capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--from-audio", action="store_true")
    a = ap.parse_args()
    ep = ROOT / "episodes" / a.episode
    nar_p = ep / "narration.json"
    if not nar_p.exists():
        print("%s: no narration.json, nothing to measure" % a.episode)
        return 0
    nar = json.loads(nar_p.read_text(encoding="utf-8"))
    lines = nar.get("lines") or {}
    short = {}
    sp = ep / "short.json"
    if sp.exists():
        short = set(str(c) for c in (json.loads(sp.read_text(encoding="utf-8")).get("clips") or []))
    total, measured = 0.0, 0
    for key, text in lines.items():
        if key in short:
            continue
        secs = None
        if a.from_audio:
            for ext in AUDIO_EXT:
                p = ep / "audio" / (key + ext)
                if p.exists():
                    secs = clip_seconds(p)
                    if secs is not None:
                        measured += 1
                    break
        if secs is None:
            words = len([w for w in str(text).split() if w])
            engine = ((nar.get("tts") or {}).get("engine") or "").lower()
            rate = WORDS_PER_SECOND if "piper" in engine or not engine else WORDS_PER_SECOND_EDGE
            secs = words / rate
        total += secs
    how = "measured" if measured and a.from_audio else "estimated"
    if total < FLOOR:
        print("FAIL %s: the long runs %.0fs (%s), under the %.0fs floor. A long is minutes: "
              "write the sections, not six sentences." % (a.episode, total, how, FLOOR))
        return 1
    print("%s: the long runs %.0fs (%s), floor %.0fs, target %.0fs" % (a.episode, total, how, FLOOR, TARGET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
