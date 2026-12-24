#!/usr/bin/env python3
"""The file that goes up must have the shape the slot needs, measured on the file.

Main, 2026-12-24: 90 of the 257 public videos in the last 30 days are not treated
as Shorts by YouTube at all - /shorts/<id> redirects to /watch - and every one
looked at is 854x480, horizontal. Videos YouTube does serve as Shorts average 154
views; the rest average 6 and none passed 100. A vertical Short that goes up
horizontal earns nothing and looks like a content problem when it is a file problem.

So this reads the rendered file itself with ffprobe, before anything is uploaded:

  * <slug>_short.mp4 and <slug>_9x16.mp4 must be vertical 1080x1920 (9:16);
  * <slug>_16x9.mp4 must be 1920x1080 (16:9) - 854x480 for a six-minute video is
    the same defect on the long side.

Anything else is refused with the measured size printed, and the run stops.

  python3 tools/check_dimensions.py --dir out
  python3 tools/check_dimensions.py --file out/ez-094_short.mp4
"""
import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path

VERTICAL = (1080, 1920)
HORIZONTAL = (1920, 1080)
TOLERANCE = 0.02  # ratio drift allowed; a 1080x1921 file is still 9:16


def probe(path):
    if not shutil.which("ffprobe"):
        raise SystemExit("ffprobe is not installed")
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height", "-of", "json", str(path)],
        capture_output=True, text=True)
    if out.returncode != 0:
        raise SystemExit("ffprobe failed on %s: %s" % (path, out.stderr.strip()[:300]))
    try:
        st = (json.loads(out.stdout).get("streams") or [])[0]
    except (ValueError, IndexError):
        raise SystemExit("no video stream in %s" % path)
    return int(st.get("width") or 0), int(st.get("height") or 0)


def wanted_for(name):
    n = name.lower()
    if "short" in n or "9x16" in n:
        return "vertical", VERTICAL
    if "16x9" in n:
        return "horizontal", HORIZONTAL
    return None, None


def check(path):
    kind, want = wanted_for(Path(path).name)
    w, h = probe(path)
    if not want:
        print("skip %s (%dx%d): no shape in the name" % (path, w, h))
        return True
    ww, wh = want
    ratio_ok = abs((w / h if h else 0) - (ww / wh)) <= TOLERANCE
    if kind == "vertical":
        ok = h > w and w >= 1080 and ratio_ok
    else:
        ok = w > h and h >= 1080 and ratio_ok
    print("%s %s: %dx%d (want %dx%d %s)" % ("ok  " if ok else "REFUSED", path, w, h,
                                            ww, wh, kind))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="")
    ap.add_argument("--file", action="append", default=[])
    a = ap.parse_args()
    files = list(a.file)
    if a.dir:
        files += sorted(str(p) for p in Path(a.dir).glob("*.mp4"))
    if not files:
        print("nothing to check")
        return 1
    bad = [f for f in files if not check(f)]
    if bad:
        print("REFUSED %d of %d file(s): the shape is wrong for the slot" % (len(bad), len(files)))
        return 1
    print("shape ok: %d file(s)" % len(files))
    return 0


if __name__ == "__main__":
    sys.exit(main())
