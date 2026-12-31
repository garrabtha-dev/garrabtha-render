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
# The measured Piper rate spreads from 1.21 to 1.51 words a second (gz-181 and sk7),
# so a word count alone cannot settle a floor and a ceiling (owner correction
# 2026-12-22: the estimate is guidance, the audio is the gate).
FAST_WPS = 1.51
SLOW_WPS = 1.21
# The rate depends on the engine that will read the Short (main, 2026-12-31: piper
# is about 60% slower than edge, and ez-156 lost two renders to that). Measured:
# piper 29.36s at 25 words and 21.55s at 14 words, three clips each - a slope of
# 0.71 s a word over a 11.6s fixed cost. Edge measured 21.22s at 26 words over
# three clips. A word count with one flat rate cannot carry that difference.
# (seconds a clip, words a second). The piper pair was fitted on ez-156 (long
# lines, 0.71 s a word) and then gz-197 measured 11.75s for 10 short words over
# three clips, which the same pair put at 18.8s - short lines carry less pause
# than long ones, so no single line fits both. These are the middle: the estimate
# is an early warning, the audio is the gate (main, 2026-12-31).
ENGINE_COST = {"edge": (2.0, 2.0), "piper": (1.6, 1.25)}


def channel_engine(ep):
    """The engine that will read this package, from the channel's own file."""
    try:
        content = json.loads((ep / "content.json").read_text(encoding="utf-8"))
    except Exception:
        return "edge"
    ch = content.get("channel") or ""
    f = ROOT / "channels" / ("%s.json" % ch)
    if ch and f.exists():
        voice = ((json.loads(f.read_text(encoding="utf-8")).get("upload") or {}).get("voice") or {})
        if str(voice.get("engine") or "").strip().lower() == "piper":
            return "piper"
    # A channel that is not pinned can still fall back to piper for one episode
    # (ez-156 did on 2026-12-31). state/voice_log.json records what actually
    # shipped, so the estimate uses the engine that will read this package.
    log = ROOT / "state" / "voice_log.json"
    if log.exists():
        try:
            rows = json.loads(log.read_text(encoding="utf-8")).get("episodes") or []
        except Exception:
            rows = []
        for row in reversed(rows):
            if row.get("episode") == ep.name:
                return "piper" if str(row.get("engine") or "").lower() == "piper" else "edge"
    return "edge"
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
        total_words = 0
        for c in (short.get("clips") or []):
            key = "%02d" % int(c) if str(c).isdigit() else str(c)
            text = lines.get(key) or lines.get(c) or ""
            total_words += len([w for w in re.split(r"\s+", text.strip()) if w])
        engine = channel_engine(ep)
        per_clip, wps = ENGINE_COST[engine]
        n_clips = len(short.get("clips") or []) or 1
        estimate = per_clip * n_clips + total_words / wps
        # The estimate is guidance and the audio is the gate, but a package that
        # is clearly over should not spend an audio run to find out (main,
        # 2026-12-31). Clearly over means two seconds past the ceiling.
        if estimate > CEILING + 6.0:
            print("FAIL %s: on %s the Short's %d words over %d clip(s) estimate %.1fs, over "
                  "the %.0fs ceiling - cut about %d words before spending an audio run"
                  % (a.episode, engine, total_words, n_clips, estimate, CEILING,
                     max(1, int((estimate - CEILING) * wps) + 1)))
            return 1
        if estimate > CEILING:
            print("WARN %s: on %s the Short estimates %.1fs (ceiling %.0f) - the audio "
                  "measurement decides, and cutting a few words is cheaper than a re-run"
                  % (a.episode, engine, estimate, CEILING))
            return 0
        if estimate < FLOOR:
            print("WARN %s: on %s the Short estimates %.1fs, under the %.0fs floor - the "
                  "audio measurement decides" % (a.episode, engine, estimate, FLOOR))
            return 0
        print("%s: declares %ss and on %s its %d words over %d clip(s) estimate %.1fs"
              % (a.episode, declared, engine, total_words, n_clips, estimate))
    return 0


if __name__ == "__main__":
    sys.exit(main())
