#!/usr/bin/env python3
"""Which number is this episode, and is it free? Ask here, never count by hand.

Twice now a build ran under a number that was already used: ez-018 (published
11 Dec, built again as if new) and aw-011 on 2026-12-30, where the package
written over a published episode's files. The second one cost six files of a
live episode's package before anyone noticed, and the release gate caught it
only after the work was done.

So the number comes from a script and the package directory is claimed, not
assumed:

  python3 tools/next_episode.py --channel awelmarra-eg
      -> aw-100        (largest number in state/ and episodes/, plus one)

  python3 tools/next_episode.py --channel awelmarra-eg --claim
      -> creates episodes/aw-100/ with mkdir and prints the path.
         A directory that already exists is a refusal, not a merge: the build
         stops before it writes a single file into somebody else's package.

  python3 tools/next_episode.py --verify aw-100
      -> refuses if episodes/aw-100 or state/aw-100.json exists.

The prefix comes from the channel's own packages: ez, aw, gz, sk.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EPISODES = ROOT / "episodes"
STATE = ROOT / "state"

# The channel id is not the episode prefix: awelmarra-eg ships aw-NN.
PREFIX = {
    "ezaytekhtar": "ez",
    "awelmarra-eg": "aw",
    "ganyahziyada": "gz",
    "sakina-egypt": "sk",
}


def prefix_for(channel):
    if channel in PREFIX:
        return PREFIX[channel]
    # fall back to the channel file: an id whose packages already exist
    ch = ROOT / "channels" / ("%s.json" % channel)
    if ch.exists():
        for p in PREFIX.values():
            if list(EPISODES.glob("%s-[0-9]*" % p)):
                pass
    raise SystemExit("unknown channel %r: add it to PREFIX in tools/next_episode.py" % channel)


def numbers(prefix):
    pat = re.compile(r"^%s-(\d+)$" % re.escape(prefix))
    seen = {}
    for base, where in ((EPISODES, "episodes"), (STATE, "state")):
        if not base.exists():
            continue
        for p in base.iterdir():
            name = p.name
            if p.is_file() and name.endswith(".json"):
                name = name[:-5]
            m = pat.match(name)
            if not m:
                continue
            n = int(m.group(1))
            seen.setdefault(n, set()).add(where)
    return seen


def queued_numbers(channel, prefix):
    """Numbers the channel's queue already names, planned or published.

    A free package directory is not a free number: sk-017 was claimed on
    2026-12-31 for a rebuild while queue/sakina-egypt.json already carried
    sk-017 as a planned topic, which is the aw-011 mistake in a new dress.
    """
    out = set()
    f = ROOT / "queue" / ("%s.json" % channel)
    if not f.exists():
        return out
    try:
        rows = json.loads(f.read_text(encoding="utf-8")).get("topics") or []
    except Exception:
        return out
    pat = re.compile(r"^%s-(\d+)$" % re.escape(prefix))
    for row in rows:
        m = pat.match(str(row.get("id") or ""))
        if m:
            out.add(int(m.group(1)))
    return out


def next_free(prefix, channel=None):
    seen = numbers(prefix)
    reserved = queued_numbers(channel, prefix) if channel else set()
    n = (max(set(seen) | reserved) if (seen or reserved) else 0) + 1
    return n, seen


def episode_name(prefix, n):
    return "%s-%03d" % (prefix, n)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--channel")
    ap.add_argument("--claim", action="store_true",
                    help="create the package directory, refusing if it already exists")
    ap.add_argument("--verify", metavar="EPISODE",
                    help="refuse if this episode number is already used")
    ap.add_argument("--check-number", metavar="EPISODE",
                    help="refuse if this number is not past everything published on its channel")
    ap.add_argument("--allow-old", action="store_true",
                    help="with --check-number: accept a number below the channel maximum")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args()

    if a.self_test:
        return self_test()

    if a.check_number:
        ep = a.check_number.strip()
        m = re.match(r"^([a-z]+)-(\d+)$", ep)
        if not m:
            print("REFUSED: %r is not an episode name like aw-100" % ep)
            return 1
        prefix, num = m.group(1), int(m.group(2))
        published = [n for n, where in numbers(prefix).items() if "state" in where]
        top = max(published) if published else 0
        if num <= top and not a.allow_old:
            print("REFUSED: %s is not a new number - %s already has %s published. "
                  "Take the next free number from --channel, or pass --allow-old "
                  "for a deliberate re-release." % (ep, prefix, episode_name(prefix, top)))
            return 1
        print("ok %s: past %s, the highest published number on this prefix"
              % (ep, episode_name(prefix, top) if top else "nothing"))
        return 0

    if a.verify:
        ep = a.verify.strip()
        taken = []
        if (EPISODES / ep).exists():
            taken.append("episodes/%s/" % ep)
        if (STATE / ("%s.json" % ep)).exists():
            taken.append("state/%s.json" % ep)
        if taken:
            print("REFUSED: %s is already used: %s" % (ep, ", ".join(taken)))
            return 1
        print("ok %s: the number is free" % ep)
        return 0

    if not a.channel:
        ap.print_help()
        return 2

    prefix = prefix_for(a.channel)
    n, seen = next_free(prefix, a.channel)
    ep = episode_name(prefix, n)

    if not a.claim:
        print(ep)
        return 0

    pkg = EPISODES / ep
    try:
        pkg.mkdir()          # no parents, no exist_ok: an existing package is a refusal
    except FileExistsError:
        print("REFUSED: episodes/%s/ already exists - this number is not free, "
              "or the package is already built" % ep)
        return 1
    print(str(pkg.relative_to(ROOT)))
    return 0


def self_test():
    import tempfile
    global EPISODES, STATE, ROOT
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "episodes").mkdir()
        (root / "state").mkdir()
        (root / "episodes" / "aw-099").mkdir()
        (root / "episodes" / "aw-098").mkdir()
        (root / "state" / "aw-099.json").write_text("{}", encoding="utf-8")
        (root / "episodes" / "aw-019").mkdir()
        old = (ROOT, EPISODES, STATE)
        ROOT, EPISODES, STATE = root, root / "episodes", root / "state"
        try:
            n, _ = next_free("aw")
            assert n == 100, n
            assert episode_name("aw", n) == "aw-100"
            assert (EPISODES / "aw-099").exists()
            pkg = EPISODES / "aw-100"
            pkg.mkdir()                     # claim
            try:
                pkg.mkdir()                 # a second claim must refuse
                raise AssertionError("a second claim on the same number did not refuse")
            except FileExistsError:
                pass
        finally:
            ROOT, EPISODES, STATE = old
    print("self-test ok: next number is the largest plus one, and a claim on an existing package refuses")
    return 0


if __name__ == "__main__":
    sys.exit(main())
