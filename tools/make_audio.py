#!/usr/bin/env python3
"""Synthesize an episode's voice clips from narration.json.

The narration file is the source: each line is a template that expands to the
words the voice says (tools/expand_lines.py owns that), and this turns each
expanded line into audio/<clip>.m4a. Nothing is hand-recorded, so a corrected
price is a corrected file and a re-run.

The engine is edge-tts: free, no account, no key, installable in the workflow.
narration.json names it:

  "tts": {"engine": "edge-tts", "voice": "ar-EG-ShakirNeural", "rate": "+0%"}

  python3 tools/make_audio.py --episode ep13
  python3 tools/make_audio.py --episode ep13 --only 00 01
"""
import argparse
import json
import shutil
import subprocess
import time
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from expand_lines import expand, load  # noqa: E402

DEFAULT = {"engine": "edge-tts", "voice": "ar-EG-ShakirNeural", "rate": "+0%"}


def clip_keys(content):
    """The clip keys in scene order, off the voice list, like compile.py does."""
    keys = []
    for v in (content.get("slots") or {}).get("voice") or []:
        keys.append(Path(str(v)).stem.split("_")[0])
    return keys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--only", nargs="*", default=None, help="clip keys to redo")
    args = ap.parse_args()

    pkg = ROOT / "episodes" / args.episode
    narration, listings = load(pkg)
    tts = {**DEFAULT, **(narration.get("tts") or {})}
    if tts["engine"] != "edge-tts":
        raise SystemExit("unknown tts engine %r" % tts["engine"])
    if not shutil.which("edge-tts"):
        raise SystemExit("edge-tts is not installed: python3 -m pip install edge-tts")

    content = json.loads((pkg / "content.json").read_text(encoding="utf-8"))
    keys = clip_keys(content)
    lines = narration["lines"]
    missing = [k for k in keys if k not in lines]
    if missing:
        raise SystemExit("content.json speaks clips with no line in narration.json: %s"
                         % ", ".join(missing))
    outdir = pkg / "audio"
    outdir.mkdir(exist_ok=True)

    todo = keys if not args.only else [k for k in keys if k in set(args.only)]
    if not args.only:
        # Resume, don't restart. A burst of 1006 refusals costs up to seven minutes
        # per clip at twelve tries with a doubling pause, and until now a second
        # attempt began again at clip 00 and threw away every clip the first one
        # made: on 2026-12-21 gz-193 spent thirty minutes on the voice step, was
        # cancelled, and the retry had nothing to start from. A clip that is already
        # there is not made again, so a re-dispatch continues from the first gap.
        have = outdir
        todo = [k for k in todo
                if not ((have / ("%s.m4a" % k)).exists() and (have / ("%s.m4a" % k)).stat().st_size > 0)]
        if not todo:
            print("all %d clips already present for %s" % (len(keys), args.episode))
            return 0
    for k in todo:
        text = expand(lines[k], narration, listings)
        with tempfile.TemporaryDirectory() as td:
            mp3 = Path(td) / "clip.mp3"
            # a clip may override the rate: the second-beat test (docs/retention-
            # baseline-2026-12-16.md) needs the opening number to land inside two
            # seconds, and at the normal rate a two-word Arabic line measured 2.42s.
            rate = (narration.get("tts_rate_by_clip") or {}).get(k) or tts["rate"]
            cmd = ["edge-tts", "--voice", tts["voice"], "--rate", rate,
                   "--text", text, "--write-media", str(mp3)]
            # the free endpoint drops bursts of connections (close code 1006) for
            # a few seconds at a time, measured 2026-12-07: one batch gave 1 of 3
            # and the next gave 4 of 4 within a minute. Six tries with a doubling
            # pause rides a burst out; a five-minute render should not die on it.
            # measured again 2026-12-07 19:32: six tries with a doubling pause all
            # hit 1006 on clip 00 and cost 2m20s, so a burst can outlast six. Twelve
            # tries capped at 45s rides out roughly seven minutes of refusal.
            for attempt in range(12):
                r = subprocess.run(cmd, capture_output=True, text=True)
                if r.returncode == 0 and mp3.exists() and mp3.stat().st_size > 0:
                    break
                if attempt == 11:
                    raise SystemExit("edge-tts failed on clip %s: %s" % (k, (r.stderr or r.stdout)[-400:]))
                print("  clip %s: retry %d (%s)" % (k, attempt + 1, (r.stderr or r.stdout).strip().splitlines()[-1][:90]))
                time.sleep(min(45, 3 * (2 ** attempt)))
            m4a = outdir / ("%s.m4a" % k)
            r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3),
                                "-ac", "1", "-ar", "48000", "-c:a", "aac", "-b:a", "192k", str(m4a)],
                               capture_output=True, text=True)
            if r.returncode != 0:
                raise SystemExit("ffmpeg failed on clip %s: %s" % (k, r.stderr[-400:]))
        dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                              "-of", "default=nw=1:nk=1", str(outdir / ("%s.m4a" % k))],
                             capture_output=True, text=True).stdout.strip()
        print("%s %.2fs %s" % (k, float(dur or 0), text[:70]))
        time.sleep(1.5)
    print("wrote %d clip%s to %s" % (len(todo), "" if len(todo) == 1 else "s", outdir))


if __name__ == "__main__":
    main()
