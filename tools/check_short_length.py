#!/usr/bin/env python3
"""A Short is capped at twenty seconds and must clear twelve.

Seconds watched is about 9.5s whatever the length (docs/short-card-split-2026-12-16.md),
so a 40-second Short scores about 24 percent where a 20-second one scores about 47, and
averageViewPercentage is what the platform reads. The ceiling is 20 s.

The floor is 12 s (owner ruling 2026-12-22, after sk7 shipped at 6.2 s): a six-second
Short does not get watched or distributed, so it is not a Short either.

Three checks, cheapest first:

  * --from-audio sums the Short's own clip audio (episodes/<ep>/audio/<clip>.*), which
    exists in CI after the narration is synthesized and before anything is rendered, so
    an over-long Short fails in a minute instead of after a render;
  * --video measures the rendered master (20.5 s, a fifth of a second of tolerance);
  * with no audio and no video, the spoken words of each Short clip are counted against
    a per-clip cap, which is the build-time signal that the lines are too long.

Usage:
  python3 tools/check_short_length.py --episode gz-167 --from-audio
  python3 tools/check_short_length.py --episode gz-167 --video out/gz-167_short.mp4
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CEILING = 20.0
FLOOR = 12.0          # owner ruling 2026-12-22: sk7 shipped a 6.2s Short
TOLERANCE = 0.5
WORDS_PER_CLIP = 14   # spoken words; a price card needs its number and the product name
MIN_WORDS = 14        # 12 s at 1.2 words a second, the Piper rate
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".ogg")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--video", action="append", default=[])
    ap.add_argument("--from-audio", action="store_true",
                    help="sum the Short's clip audio, the exact pre-render measurement")
    a = ap.parse_args()

    ep = ROOT / "episodes" / a.episode
    short_p = ep / "short.json"
    if not short_p.exists():
        print("%s: no Short, nothing to check" % a.episode)
        return 0
    short = json.loads(short_p.read_text(encoding="utf-8"))
    declared = short.get("max_seconds")
    if declared is not None and float(declared) > CEILING:
        # Packages built before 2026-12-16 all declare 55; the rendered master is
        # what a viewer gets, so that is the hard check. Say it, do not stop.
        print("WARN %s: short.json declares max_seconds %s, over the %.0fs ceiling"
              % (a.episode, declared, CEILING))

    if a.from_audio:
        total, missing = 0.0, []
        for c in (short.get("clips") or []):
            key = "%02d" % int(c) if str(c).isdigit() else str(c)
            found = None
            for ext in AUDIO_EXT:
                f = ep / "audio" / (key + ext)
                if f.exists():
                    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                                          "format=duration", "-of", "default=nw=1:nk=1", str(f)],
                                         capture_output=True, text=True)
                    try:
                        found = float(out.stdout.strip())
                    except ValueError:
                        found = None
                    break
            if found is None:
                missing.append(key)
            else:
                total += found
        if missing:
            print("FAIL %s: no audio for Short clip(s) %s, so the length cannot be measured"
                  % (a.episode, ", ".join(missing)))
            return 1
        if total > CEILING + TOLERANCE:
            print("FAIL %s: the Short's clips run %.2fs, over the %.0fs ceiling"
                  % (a.episode, total, CEILING))
            return 1
        if total < FLOOR:
            print("FAIL %s: the Short's clips run %.2fs, under the %.0fs floor: a Short "
                  "that short is not watched or distributed" % (a.episode, total, FLOOR))
            return 1
        print("%s: the Short's clips run %.2fs, inside %.0f-%.0fs"
              % (a.episode, total, FLOOR, CEILING))
        return 0

    for v in a.video:
        p = Path(v)
        if not p.is_absolute():
            p = Path.cwd() / v
        if not p.exists():
            print("FAIL %s: the rendered Short %s is not there to measure" % (a.episode, v))
            return 1
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "default=nw=1:nk=1", str(p)],
                             capture_output=True, text=True)
        try:
            secs = float(out.stdout.strip())
        except ValueError:
            print("FAIL %s: could not read a duration from %s" % (a.episode, v))
            return 1
        if secs > CEILING + TOLERANCE:
            print("FAIL %s: the rendered Short runs %.2fs, over the %.0fs ceiling"
                  % (a.episode, secs, CEILING))
            return 1
        if secs < FLOOR:
            print("FAIL %s: the rendered Short runs %.2fs, under the %.0fs floor"
                  % (a.episode, secs, FLOOR))
            return 1
        print("%s: rendered Short %.2fs, inside the %.0fs ceiling" % (a.episode, secs, CEILING))
    if not a.video:
        # No audio, no master: count the words each Short clip would say.
        nar_p = ep / "narration.json"
        lines = {}
        if nar_p.exists():
            lines = json.loads(nar_p.read_text(encoding="utf-8")).get("lines") or {}
        over = []
        for c in (short.get("clips") or []):
            key = "%02d" % int(c) if str(c).isdigit() else str(c)
            text = lines.get(key) or lines.get(c) or ""
            words = len([w for w in re.split(r"\s+", text.strip()) if w])
            if words > WORDS_PER_CLIP:
                over.append((key, words))
        if over:
            print("FAIL %s: a Short clip is over the %d-word cap: %s. A price card needs its "
                  "number and the product name, not a sentence."
                  % (a.episode, WORDS_PER_CLIP, ", ".join("clip %s (%d words)" % o for o in over)))
            return 1
        total_words = 0
        for c in (short.get("clips") or []):
            key = "%02d" % int(c) if str(c).isdigit() else str(c)
            text = lines.get(key) or lines.get(c) or ""
            total_words += len([w for w in re.split(r"\s+", text.strip()) if w])
        if total_words < MIN_WORDS:
            print("FAIL %s: the Short's clips say %d words, about %.0fs at the Piper rate, "
                  "under the %.0fs floor" % (a.episode, total_words,
                                             total_words / 1.2, FLOOR))
            return 1
        print("%s: declares %ss and every Short clip is inside the %d-word cap"
              % (a.episode, declared, WORDS_PER_CLIP))
    return 0


if __name__ == "__main__":
    sys.exit(main())
