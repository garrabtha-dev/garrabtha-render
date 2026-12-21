#!/usr/bin/env python3
"""Synthesize an episode's voice clips from narration.json.

The narration file is the source: each line is a template that expands to the
words the voice says (tools/expand_lines.py owns that), and this turns each
expanded line into audio/<clip>.m4a. Nothing is hand-recorded, so a corrected
price is a corrected file and a re-run.

The engine is edge-tts: free, no account, no key, installable in the workflow.
When edge-tts refuses a clip - the free endpoint closes the connection before
sending any audio (close code 1000) and can stay down for hours - this falls back
to Piper, a local engine that needs no network at all, and records which engine
made which clip in audio/voice.json. edge-tts is always tried first (main,
2026-12-21). narration.json names it:

  "tts": {"engine": "edge-tts", "voice": "ar-EG-ShakirNeural", "rate": "+0%"}

  python3 tools/make_audio.py --episode ep13
  python3 tools/make_audio.py --episode ep13 --only 00 01
"""
import argparse
import json
import os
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


PIPER_MODEL = os.environ.get("PIPER_MODEL") or str(
    Path.home() / ".cache" / "piper" / "ar_JO-kareem-medium.onnx")


def piper_say(text, out_wav, rate="+0%"):
    """Local synthesis, no network. Returns (ok, reason)."""
    model = Path(PIPER_MODEL)
    if not model.exists():
        return False, "no piper model at %s" % model
    exe = shutil.which("piper") or shutil.which("piper-tts")
    if not exe:
        return False, "piper is not installed"
    cmd = [exe, "-m", str(model), "-f", str(out_wav)]
    try:
        r = subprocess.run(cmd, input=text.encode("utf-8"), capture_output=True, timeout=180)
    except subprocess.TimeoutExpired:
        return False, "piper timed out"
    if r.returncode != 0 or not Path(out_wav).exists() or Path(out_wav).stat().st_size == 0:
        return False, "piper failed: %s" % (r.stderr or r.stdout)[-300:]
    return True, None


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

    engine_by_clip = {}
    # Once edge-tts has refused a clip outright, the rest of the episode goes to the
    # local voice: waiting twelve attempts (about seven minutes) per clip on a service
    # that is already refusing is how a thirty-minute stall happened on 2026-12-21.
    sticky_piper = os.environ.get("TTS_ENGINE", "").strip().lower() == "piper"
    edge_attempts = int(os.environ.get("EDGE_ATTEMPTS", "4"))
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
            if sticky_piper:
                ok, why = piper_say(text, mp3, rate)
                if not ok:
                    raise SystemExit("piper failed on clip %s: %s" % (k, why))
                engine_by_clip[k] = "piper"
            else:
                for attempt in range(edge_attempts):
                    r = subprocess.run(cmd, capture_output=True, text=True)
                    if r.returncode == 0 and mp3.exists() and mp3.stat().st_size > 0:
                        break
                    if attempt == edge_attempts - 1:
                        # edge-tts is down for this clip. Piper is local: no network,
                        # no burst to ride out. main, 2026-12-21: a channel with a
                        # Piper voice beats a channel with no episode, and the report
                        # says so in one line.
                        ok, why = piper_say(text, mp3, rate)
                        if ok:
                            print("  clip %s: edge-tts refused, made with piper; "
                                  "the rest of this episode stays on piper" % k)
                            engine_by_clip[k] = "piper"
                            sticky_piper = True
                            break
                        raise SystemExit("edge-tts failed on clip %s: %s (and %s)"
                                         % (k, (r.stderr or r.stdout)[-400:], why))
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

    # Which engine made which clip, so a report can say "this episode is in the
    # local voice" instead of leaving it to be noticed by ear.
    vj = outdir / "voice.json"
    prev = {}
    if vj.exists():
        try:
            prev = json.loads(vj.read_text(encoding="utf-8")).get("engine_by_clip") or {}
        except Exception:
            prev = {}
    prev.update(engine_by_clip)
    vj.write_text(json.dumps({
        "engine": "piper" if any(v == "piper" for v in prev.values()) else tts["engine"],
        "primary": tts["engine"],
        "fallback": "piper",
        "engine_by_clip": prev,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    if any(v == "piper" for v in prev.values()):
        print("voice.json: %d clip(s) in piper" % sum(1 for v in prev.values() if v == "piper"))
        time.sleep(1.5)
    print("wrote %d clip%s to %s" % (len(todo), "" if len(todo) == 1 else "s", outdir))


if __name__ == "__main__":
    main()
