#!/usr/bin/env python3
"""Evidence that the subject half of check_distinct still catches real repeats.

The subject window is TIME, not a count (owner ruling 2026-12-18): the same subject is
refused for seven days. "The newest 30 videos" was a three-day window on a channel that
uploads ten a day, and it locked a category for three days every time it was used.

Before that the check was widened (2026-12-17): shape vocabulary and description boilerplate
were stoplisted and the description is no longer compared verbatim, because the channel's
own winning format - one item on two listings - refused itself the second time it was used.

A gate that is widened, then given a different window, is only safe if it still refuses what
it exists for. This runs the check against cases whose verdict is known:

  must PASS  gz-173 (a garment steamer), aw-093 (Helwan springs) - subjects not done recently
  must FAIL  ez-069 (monitors, published 4 days before)
  must FAIL  ez-144 (air fryers, published 4 days before)
  must FAIL  ez-137 (microwave), ez-141 (kettle) - both inside the seven-day window

Usage:  python3 tools/test_distinct_subject.py      (needs YT_/GZ_/AW_ credentials)
Exit code 0 when every case matches its expectation, 1 otherwise.
"""
import contextlib
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_distinct as cd  # noqa: E402

CASES = [
    ("ganyahziyada", "gz-173", "PASS"),
    ("awelmarra-eg", "aw-093", "PASS"),
    ("ezaytekhtar", "ez-069", "FAIL"),
    ("ezaytekhtar", "ez-144", "FAIL"),
    ("ezaytekhtar", "ez-137", "FAIL"),
    ("ezaytekhtar", "ez-141", "FAIL"),
]


def main():
    bad = 0
    for channel, episode, expect in CASES:
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                cd.check_subject(channel, episode)
            got = "PASS"
        except SystemExit:
            got = "FAIL"
        ok = got == expect
        bad += 0 if ok else 1
        print("%s %-12s %-8s got %-5s expected %s"
              % ("ok  " if ok else "BAD ", channel, episode, got, expect))
        if not ok:
            for line in buf.getvalue().strip().splitlines()[:4]:
                print("      " + line[:160])
    print("distinct subject self-test: %d case(s) wrong" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
