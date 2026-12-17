#!/usr/bin/env python3
"""Evidence that the subject half of check_distinct still catches real repeats.

The subject check was widened on 2026-12-17 (owner ruling): shape vocabulary and
description boilerplate were stoplisted and the description is no longer compared
verbatim, because the channel's own winning format - one item on two listings -
refused itself the second time it was used (ez-143 against ez-142: the products
shared nothing, the boilerplate shared ten words).

Widening a gate is only safe if it still refuses what it exists for. This runs the
check against cases whose verdict is known:

  must PASS  ez-143 (a vacuum pair) - a different product in the same format
  must FAIL  ez-069 - a 27-inch monitor comparison, monitors published 3 days before
  must FAIL  ez-137 - a microwave comparison, the channel has published microwaves
  must FAIL  ez-141, ez-132 - kettle comparisons, the channel has published kettles

ez-137/141/132 are queue topics whose repeat scrolled out of the 30-video window, so
they run with --subject-count 200; that is what proves the rule still fires.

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
    ("ezaytekhtar", "ez-143", 30, "PASS"),
    ("ezaytekhtar", "ez-069", 30, "FAIL"),
    ("ezaytekhtar", "ez-137", 200, "FAIL"),
    ("ezaytekhtar", "ez-141", 200, "FAIL"),
    ("ezaytekhtar", "ez-132", 200, "FAIL"),
]


def main():
    bad = 0
    for channel, episode, count, expect in CASES:
        buf = io.StringIO()
        try:
            with contextlib.redirect_stdout(buf):
                cd.check_subject(channel, episode, count=count)
            got = "PASS"
        except SystemExit:
            got = "FAIL"
        ok = got == expect
        bad += 0 if ok else 1
        print("%s %-12s %-8s count=%-4d got %-5s expected %s"
              % ("ok  " if ok else "BAD ", channel, episode, count, got, expect))
        if not ok:
            for line in buf.getvalue().strip().splitlines()[:4]:
                print("      " + line[:160])
    print("distinct subject self-test: %d case(s) wrong" % bad)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
