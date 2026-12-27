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


# The marks that are for the reader, not for the engine. edge-tts closed the
# connection on the fully vocalised Uthmani verse in sk-013 twice, on two
# different clips, so the diacritics come off the text handed to TTS and stay
# everywhere a person reads it - the card, the description, religious.json
# (main, 2026-12-27: "أي نص فيه تشكيل بيتشال قبل TTS بس").
_TASHKEEL = (
    (0x0610, 0x061A), (0x064B, 0x065F), (0x0670, 0x0670),
    (0x06D6, 0x06ED), (0x08D3, 0x08E1), (0x0640, 0x0640),
)


def bare(text):
    """The same words with the harakat taken off, for the voice only."""
    out = []
    for ch in str(text):
        o = ord(ch)
        if any(lo <= o <= hi for lo, hi in _TASHKEEL):
            continue
        out.append(ch)
    return "".join(out)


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
    forced = os.environ.get("TTS_ENGINE", "").strip().lower()
    edge_attempts = int(os.environ.get("EDGE_ATTEMPTS", "4"))
    todo = keys if not args.only else [k for k in keys if k in set(args.only)]
    if not args.only:
        # Resume, don't restart. A second attempt used to begin again at clip 00 and
        # throw away every clip the first one made: on 2026-12-21 gz-193 spent thirty
        # minutes on the voice step, was cancelled, and the retry had nothing.
        todo = [k for k in todo
                if not ((outdir / ("%s.m4a" % k)).exists()
                        and (outdir / ("%s.m4a" % k)).stat().st_size > 0)]
        if not todo:
            print("all %d clips already present for %s" % (len(keys), args.episode))
            return 0

    def edge_clip(text, rate, mp3):
        cmd = ["edge-tts", "--voice", tts["voice"], "--rate", rate,
               "--text", text, "--write-media", str(mp3)]
        for attempt in range(edge_attempts):
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode == 0 and mp3.exists() and mp3.stat().st_size > 0:
                return True
            print("  edge retry %d (%s)"
                  % (attempt + 1, (r.stderr or r.stdout).strip().splitlines()[-1][:90]))
            time.sleep(min(45, 3 * (2 ** attempt)))
        return False

    def probe_edge():
        """One short line decides the voice for the whole episode.

        A switch mid-episode would put two different voices in one video, which is
        worse than not shipping it (main, 2026-12-21). So the engine is chosen once,
        before the first clip, and never changes inside an episode.
        """
        with tempfile.TemporaryDirectory() as td:
            return edge_clip("اختبار الصوت", tts["rate"], Path(td) / "probe.mp3")

    if forced == "piper":
        engine = "piper"
    elif forced in ("edge-tts", "edge"):
        engine = "edge-tts"
    else:
        engine = "edge-tts" if probe_edge() else "piper"
    print("voice: %s for the whole episode (%s)" % (engine, "forced" if forced else "probe"))

    def synth(k, engine):
        """Returns (ok, text). Writes audio/<k>.m4a."""
        text = expand(lines[k], narration, listings)
        spoken = bare(text)
        with tempfile.TemporaryDirectory() as td:
            mp3 = Path(td) / "clip.mp3"
            rate = (narration.get("tts_rate_by_clip") or {}).get(k) or tts["rate"]
            if engine == "piper":
                ok, why = piper_say(spoken, mp3, rate)
                if not ok:
                    raise SystemExit("piper failed on clip %s: %s" % (k, why))
            elif not edge_clip(spoken, rate, mp3):
                return False, text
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
        return True, text

    for k in todo:
        ok, _text = synth(k, engine)
        if ok:
            engine_by_clip[k] = engine
            continue
        if engine == "edge-tts" and not args.only:
            # edge-tts died after the probe passed. One voice per episode matters more
            # than the clips already made, so the episode starts again on piper.
            print("edge-tts refused clip %s: redoing the whole episode on piper" % k)
            for f in outdir.glob("*.m4a"):
                f.unlink()
            engine = "piper"
            engine_by_clip.clear()
            for kk in keys:
                ok2, _ = synth(kk, "piper")
                if not ok2:
                    raise SystemExit("piper failed on clip %s" % kk)
                engine_by_clip[kk] = "piper"
            break
        raise SystemExit("edge-tts failed on clip %s" % k)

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
