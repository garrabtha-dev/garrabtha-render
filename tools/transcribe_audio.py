#!/usr/bin/env python3
"""Print the words that are actually in the finished audio, with timecodes.

Main, 2026-12-21: the wrong number got through because nobody heard the file,
only the text it was generated from. This reads the rendered master's own audio
track and prints a transcript into the run log, so a person can read what the
video really says before it is called good.

It is a signal, not a pass: whisper small on CPU makes ordinary word errors, so
the transcript is read and the numbers are checked by eye. The step fails only
when there is no audio to read at all.

  python3 tools/transcribe_audio.py --package episodes/ez-149 --out out
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def pick_video(pkg, out):
    """The long master first, then any rendered file."""
    pats = ["*16x9*.mp4", "*.mp4"]
    for pat in pats:
        files = sorted(glob.glob(os.path.join(out, pat)))
        if files:
            return files[0]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--package", required=True)
    ap.add_argument("--out", default="out")
    ap.add_argument("--model", default="small")
    ap.add_argument("--max-seconds", type=float, default=0.0,
                    help="transcribe only the first N seconds (0 = all)")
    a = ap.parse_args()

    video = pick_video(a.package, a.out)
    if not video:
        sys.stderr.write("TRANSCRIBE: no rendered video in %s, nothing to read\n" % a.out)
        return 1
    print("transcribing %s" % video)

    wav = Path(tempfile.mkdtemp()) / "audio.wav"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", video, "-vn", "-ac", "1", "-ar", "16000"]
    if a.max_seconds:
        cmd += ["-t", str(a.max_seconds)]
    cmd += [str(wav)]
    subprocess.run(cmd, check=True)

    # Decoded here, not by faster-whisper: its decode_audio calls PyAV with a
    # metadata_errors keyword the runner's av does not have, and pinning av in
    # the workflow did not move the version the runner actually loaded. ffmpeg
    # already wrote a 16 kHz mono wav, so it is read straight into float32.
    import wave
    import numpy as np
    with wave.open(str(wav), "rb") as w:
        frames = w.readframes(w.getnframes())
    audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0

    from faster_whisper import WhisperModel
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    segments, info = model.transcribe(audio, language="ar", vad_filter=True)

    def stamp(s):
        return "%d:%02d" % (int(s) // 60, int(s) % 60)

    n = 0
    for seg in segments:
        n += 1
        print("[%s-%s] %s" % (stamp(seg.start), stamp(seg.end), seg.text.strip()))
    if not n:
        sys.stderr.write("TRANSCRIBE: the audio produced no words at all\n")
        return 1
    print("transcript: %d segment(s), model %s, language %s" % (n, a.model, info.language))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
