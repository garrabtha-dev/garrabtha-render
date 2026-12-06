"""Fail the build on audio that cannot be published.

Two checks, both cheap:

1. In every rendered mp4, the audio stream's own duration must be within
   --tolerance seconds of the picture's. A container can report the picture
   length while the sound stops early; that is a silent video that uploads
   cleanly and looks fine in a thumbnail.
2. Every voice clip the timeline uses must contain sound. A clip trimmed past
   the end of its file is caught by (1); a clip that is present and silent is
   not, so each source file is measured too.

Usage: python3 tools/check_audio.py --package episodes/<slug> --out out [--tolerance 1.0]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SILENT_DB = -60.0  # mean volume at or below this is silence, not quiet speech


def probe_streams(path):
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_entries",
         "stream=codec_type,duration", "-of", "json", str(path)],
        check=True, capture_output=True, text=True).stdout
    return json.loads(out).get("streams", [])


def mean_volume(path):
    out = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path),
         "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True, text=True).stderr
    for line in out.splitlines():
        if "mean_volume:" in line:
            return float(line.split("mean_volume:")[1].split("dB")[0].strip())
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--tolerance", type=float, default=1.0)
    args = ap.parse_args()

    pkg = ROOT / args.package
    failures = []

    # 1) sound must run as long as the picture, in every deliverable
    for mp4 in sorted(Path(args.out).glob("*.mp4")):
        streams = probe_streams(mp4)
        v = next((s for s in streams if s.get("codec_type") == "video"), None)
        a = next((s for s in streams if s.get("codec_type") == "audio"), None)
        if not v or not a:
            failures.append("%s: missing video or audio stream" % mp4.name)
            continue
        vd, ad = float(v.get("duration") or 0), float(a.get("duration") or 0)
        print("%s: video %.2fs audio %.2fs" % (mp4.name, vd, ad))
        if vd - ad > args.tolerance:
            failures.append("%s: audio stops %.1fs before the picture" % (mp4.name, vd - ad))

    # 2) every clip in the timeline must actually contain sound
    ep = json.loads((pkg / "episode.json").read_text(encoding="utf-8"))
    seen = set()
    for shape, variant in ep.get("variants", {}).items():
        for clip in variant.get("audio", {}).get("clips", []):
            rel = clip["file"]
            if rel in seen:
                continue
            seen.add(rel)
            path = (pkg / rel).resolve()
            if not path.exists():
                failures.append("%s: clip file missing (%s)" % (shape, rel))
                continue
            mv = mean_volume(path)
            if mv is None:
                failures.append("%s: could not measure mean volume" % rel)
            elif mv <= SILENT_DB:
                failures.append("%s: clip is silent (mean %.1f dB)" % (rel, mv))
    print("checked %d clips" % len(seen))

    if failures:
        print("\nAUDIO CHECK FAILED")
        for f in failures:
            print(" -", f)
        sys.exit(1)
    print("audio check passed")


if __name__ == "__main__":
    main()
