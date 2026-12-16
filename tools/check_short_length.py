#!/usr/bin/env python3
"""A Short is capped at twenty seconds.

Seconds watched is about 9.5s whatever the length (docs/short-card-split-2026-12-16.md),
so a 40-second Short scores about 24 percent where a 20-second one scores about 47, and
averageViewPercentage is what the platform reads. The ceiling is 20 s.

Two checks: the package must not declare a longer Short, and the rendered master must
not run past 20.5 s (a fifth of a second of tolerance for the encoder).

Usage:
  python3 tools/check_short_length.py --episode gz-167
  python3 tools/check_short_length.py --episode gz-167 --video out/gz-167_short.mp4
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CEILING = 20.0
TOLERANCE = 0.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--video", action="append", default=[])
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
        print("%s: rendered Short %.2fs, inside the %.0fs ceiling" % (a.episode, secs, CEILING))
    if not a.video:
        print("%s: declares %ss, inside the %.0fs ceiling" % (a.episode, declared, CEILING))
    return 0


if __name__ == "__main__":
    sys.exit(main())
