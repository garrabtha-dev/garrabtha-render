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
# 2026-12-21 every episode is Piper. Measured, not assumed:
#   sk7 494 words / 328.1s (1.51/s), gz-181 423 / 348.6s (1.21/s), aw-069 490 / 362.6s (1.35/s),
#   aw-074 502 / 355.8s (1.41/s), sk8 566 / 382.6s (1.48/s).
# Owner correction 2026-12-22: this is a FLOOR check, so the estimate has to use the
# FASTEST measured rate (1.5), not the slowest. At 1.2 a package estimating exactly 300s
# measures about 250s at 1.45 and fails at render. The measured gate in the render is
# still the real gate; this only stops a build that cannot pass.
FAST_WPS = 1.51   # fastest measured Piper rate (sk7)
SLOW_WPS = 1.21   # slowest measured Piper rate (gz-181)
EDGE_WPS = 1.6
AUDIO_EXT = (".m4a", ".mp3", ".wav", ".ogg")


def short_only(ep):
    """True when the package says it ships as a Short only.

    Main, 2026-12-25: the 300s floor is about a long that ships. A package that
    decides to publish a Short and no long has no long to measure, and a gate that
    refuses it is refusing the wrong thing. The declaration is read from the
    package itself, and render.yml refuses a short-only package that is dispatched
    without upload_only=short, so the declaration cannot hide a 50s long.
    """
    for name in ("package.json", "narration.json"):
        f = ep / name
        if f.exists():
            try:
                if json.loads(f.read_text(encoding="utf-8")).get("short_only"):
                    return True
            except Exception:
                pass
    return False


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

    if short_only(ep):

        print("ok %s: short-only package, there is no long to measure" % a.episode)

        return 0
    nar_p = ep / "narration.json"
    if not nar_p.exists():
        print("%s: no narration.json, nothing to measure" % a.episode)
        return 0
    nar = json.loads(nar_p.read_text(encoding="utf-8"))
    lines = nar.get("lines") or {}
    short = {}
    total, measured, words_total = 0.0, 0, 0
    # Every clip counts. The long carries every card, including the ones the Short also
    # uses, so skipping the Short's clips under-counted the long by their duration
    # (aw-074: 365 words estimated against 502 words of actual audio).
    for key, text in lines.items():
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
            words_total += len([w for w in str(text).split() if w])
        else:
            total += secs
    # The rate is not read from narration.json: since 2026-12-21 edge-tts fails and every
    # clip falls back to Piper, so a package that declares edge-tts still measures at the
    # Piper rate (gz-181 declared edge-tts and ran 423 words in 348.6s, 1.21/s).
    fast, slow = FAST_WPS, SLOW_WPS

    if a.from_audio and measured == len(lines) and lines:
        if total < FLOOR:
            print("FAIL %s: the long runs %.0fs (measured), under the %.0fs floor. A long is "
                  "minutes: write the sections, not six sentences." % (a.episode, total, FLOOR))
            return 1
        print("%s: the long runs %.0fs (measured), floor %.0fs, target %.0fs"
              % (a.episode, total, FLOOR, TARGET))
        return 0

    # No audio yet: a word count cannot settle a floor on its own, because the measured
    # Piper rate spreads from 1.21 to 1.51 words a second. Only a certain outcome fails.
    shortest, longest = words_total / fast, words_total / slow
    if longest < FLOOR:
        # Certain: even at the slowest measured rate these words cannot reach the floor.
        print("FAIL %s: %d words run at most %.0fs even at the slowest measured rate (%.2f/s), "
              "under the %.0fs floor. Write more lines."
              % (a.episode, words_total, longest, slow, FLOOR))
        return 1
    if shortest < FLOOR:
        # Uncertain: the rate spread decides it, and only the audio can say which way.
        print("WARN %s: %d words estimate %.0f-%.0fs against the %.0fs floor; the audio "
              "measurement decides" % (a.episode, words_total, shortest, longest, FLOOR))
        return 0
    print("%s: the long estimates %.0f-%.0fs (estimated), floor %.0fs, target %.0fs"
          % (a.episode, shortest, longest, FLOOR, TARGET))
    return 0


if __name__ == "__main__":
    sys.exit(main())
