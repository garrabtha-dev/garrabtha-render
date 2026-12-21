#!/usr/bin/env python3
"""Print the words that are actually in the finished audio, with timecodes.

Main, 2026-12-21: the wrong number got through because nobody heard the file,
only the text it was generated from. This reads the rendered master's own audio
track and prints a transcript into the run log, so a person can read what the
video really says before it is called good.

It is a signal, not a pass: whisper small on CPU makes ordinary word errors, so
the transcript is read and the numbers are checked by eye. The step fails only
when there is no audio to read at all.

Main, 2026-12-21: the first pass ran with whisper's voice-activity filter, and
that filter threw away whole stretches of number-dense speech (the tariff table
and the rate arithmetic) without saying so. A dropped number reads exactly like
a number that was never spoken, so the transcript has to cover the audio. Every
second the filtered pass did not cover is transcribed a second time with the
filter off and printed under "not covered by the vad pass".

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
    heard = list(segments)

    def stamp(s):
        return "%d:%02d" % (int(s) // 60, int(s) % 60)

    n = 0
    for seg in heard:
        n += 1
        print("[%s-%s] %s" % (stamp(seg.start), stamp(seg.end), seg.text.strip()))
    if not n:
        sys.stderr.write("TRANSCRIBE: the audio produced no words at all\n")
        return 1

    # Second pass, filter off, over what the first pass never covered. The vad
    # filter drops number-dense speech silently, and a number that was dropped
    # cannot be told apart from a number that was never said.
    rate = 16000
    duration = len(audio) / float(rate)
    if a.max_seconds:
        duration = min(duration, float(a.max_seconds))
    gaps = []
    cursor = 0.0
    for seg in sorted(heard, key=lambda s: s.start):
        if seg.start - cursor > 1.0:
            gaps.append((cursor, seg.start))
        cursor = max(cursor, seg.end)
    if duration - cursor > 1.0:
        gaps.append((cursor, duration))

    print("vad pass: %d segment(s), model %s, language %s" % (n, a.model, info.language))
    print("not covered by the vad pass: %d gap(s), %.1f s" % (
        len(gaps), sum(en - st for st, en in gaps)))
    m = 0
    for st, en in gaps:
        print("-- gap %s-%s (%.1f s), filter off" % (stamp(st), stamp(en), en - st))
        chunk = audio[int(st * rate):int(en * rate)]
        sub, _ = model.transcribe(chunk, language="ar", vad_filter=False)
        for seg in sub:
            text = seg.text.strip()
            if not text:
                continue
            m += 1
            print("[%s-%s] (no-vad) %s" % (stamp(st + seg.start), stamp(st + seg.end), text))
    print("gap pass: %d segment(s) recovered" % m)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
