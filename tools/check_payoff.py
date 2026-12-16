#!/usr/bin/env python3
"""The payoff has to land before ten seconds.

Measured 2026-12-16 (docs/short-card-split-2026-12-16.md): seconds watched is
about 9.5s in every group whatever the video's length, so most of the audience
is gone by ten seconds. Whatever the video is for - the number, the answer, the
payoff - has to be on screen and in the audio before then.

Every package with a Short names its payoff, in narration.json:

  * "payoff_fact": "gap"  - the fact the video is built around; the clip whose line
    says {fact.gap} is the payoff, whether or not it carries a digit. A fact
    channel's payoff is the answer sentence ("ليه خماسين"), not a figure.
  * "payoff_clip": "05"   - for a payoff that is prose and references no fact.

The gate measures how far into the Short that clip starts:

  * audio/<clip>.<ext> is the evidence when the render has produced it;
  * otherwise the line's own word count at 1.2 words per second is used, scaled
    by narration.json "tts_rate_by_clip", and the check says it estimated.

A package that names neither fails: thirty-three packages on 2026-12-16 said no
number at all in their Short and would have sailed through a check that only
looked for the first number. check_second_beat.py still measures the tighter
2.0 s opener budget for the test batch.

Usage:
  python3 tools/check_payoff.py --episode gz-167
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAYOFF_BUDGET = 10.0     # seconds from the start of the Short to the first number
WORDS_PER_SECOND = 1.2   # measured on the ez-138 render
REF = re.compile(r"\{[a-z]+\.[^}]+\}")
AUDIO_EXT = (".mp3", ".wav", ".m4a", ".ogg")


def clip_seconds(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "default=nw=1:nk=1", str(path)],
                         capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return None


def rate_multiplier(rate):
    # "+25%" means 25% faster, so the clip runs 1/1.25 of the plain reading.
    try:
        pct = int(str(rate).strip().replace("%", "").replace("+", ""))
    except (TypeError, ValueError):
        return 1.0
    return 1.0 / (1.0 + pct / 100.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    a = ap.parse_args()

    ep = ROOT / "episodes" / a.episode
    nar_p, short_p = ep / "narration.json", ep / "short.json"
    if not nar_p.exists() or not short_p.exists():
        print("%s: no narration or no Short, nothing to check" % a.episode)
        return 0
    nar = json.loads(nar_p.read_text(encoding="utf-8"))
    short = json.loads(short_p.read_text(encoding="utf-8"))
    lines = nar.get("lines") or {}
    rates = nar.get("tts_rate_by_clip") or {}
    clips = [str(c) for c in (short.get("clips") or [])]
    if not clips:
        print("%s: the Short has no clips" % a.episode)
        return 1

    # The payoff is the answer, not just any number: a package can name the fact it
    # is built around ("payoff_fact": "gap"), and then the clip that says that fact
    # is the one measured. Without it the first field reference stands in.
    payoff_fact = (nar.get("payoff_fact") or "").strip()
    payoff_clip = str(nar.get("payoff_clip") or "").strip()
    if payoff_clip:
        payoff_clip = "%02d" % int(payoff_clip) if payoff_clip.isdigit() else payoff_clip
    if not payoff_fact and not payoff_clip:
        print("FAIL %s: the package does not name its payoff. Put \"payoff_fact\": \"<fact key>\" "
              "or \"payoff_clip\": \"<clip>\" in narration.json, so the payoff rule can be judged"
              % a.episode)
        return 1
    payoff_ref = re.compile(r"\{fact\." + re.escape(payoff_fact) + r"\}") if payoff_fact else None
    found_any = False
    measured = 0
    elapsed = 0.0
    for cid in clips:
        key = "%02d" % int(cid) if cid.isdigit() else cid
        text = lines.get(key) or lines.get(cid) or ""
        secs = None
        for ext in AUDIO_EXT:
            p = ep / "audio" / (key + ext)
            if p.exists():
                secs = clip_seconds(p)
                if secs is not None:
                    measured += 1
                break
        if secs is None:
            words = len([w for w in re.split(r"\s+", text.strip()) if w])
            secs = (words / WORDS_PER_SECOND) * rate_multiplier(rates.get(key, "+0%"))
        if payoff_clip:
            hit = key == payoff_clip
        else:
            hit = bool(payoff_ref.search(text))
        if REF.search(text):
            found_any = True
        if hit:
            how = "measured" if measured else "estimated"
            if elapsed > PAYOFF_BUDGET:
                print("FAIL %s: the first number lands at %.2fs of the Short, over the %.0fs budget "
                      "(clip %s, %s)" % (a.episode, elapsed, PAYOFF_BUDGET, key, how))
                return 1
            label = ("the payoff ({fact.%s})" % payoff_fact) if payoff_fact else ("the payoff (clip %s)" % payoff_clip)
            print("%s: %s lands at %.2fs (budget %.0fs, %s)"
                  % (a.episode, label, elapsed, PAYOFF_BUDGET, how))
            return 0
        elapsed += secs

    # A fact Short can be all prose; the payoff is then the answer itself and there
    # is no number to place. Warn, do not fail: aw-059 (2026-12-16) says no number
    # at all in its Short.
    if payoff_ref:
        print("FAIL %s: the Short never says {fact.%s}, the payoff the package is built "
              "around" % (a.episode, payoff_fact))
        return 1
    if payoff_clip:
        print("FAIL %s: the Short skips clip %s, which the package names as its payoff"
              % (a.episode, payoff_clip))
        return 1
    print("WARN %s: no clip in the Short carries a field reference, so the Short says no "
          "number from the package" % a.episode)
    return 0


if __name__ == "__main__":
    sys.exit(main())
