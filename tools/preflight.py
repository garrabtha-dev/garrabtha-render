#!/usr/bin/env python3
"""Every local gate, one pass, before anything is dispatched.

render.yml stops at the first gate that fails, so an episode with five problems
took five dispatches to find them: gz-192 took eleven. On 2026-12-21 the same
opening-card gate failed six runs in a row because each run only ever reported
that one line. This runs the whole set locally, prints every failure at once, and
exits non-zero if any of them failed.

It runs the gates that read the package. The ones that need rendered media or the
audio job are named at the end, not guessed at.

  python3 tools/preflight.py --episode gz-192
  python3 tools/preflight.py --episode ez-150 --quiet
"""
import argparse, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY_ = sys.executable

GATES = [
    # First, before anything else reads the package: the number has to be a new
    # one. aw-011 was built on 2026-12-30 under a number published on 10 Dec and
    # wrote over that episode's package; this gate would have stopped it before
    # the first file (main, 2026-12-30).
    ("episode number is new", ["tools/next_episode.py", "--check-number", "{ep}"]),
    ("repo data",           ["tools/validate_repo.py"]),
    ("opening card",        ["tools/check_opening_card.py", "--episode", "{ep}"]),
    # The wattage reader has its own cases (main, 2026-12-31): a count before a
    # wattage is not part of it. A broken reader here refuses sound episodes.
    ("wattage reader cases", ["tools/check_cards.py", "--self-test"]),
    ("cards vs narration",  ["tools/check_cards.py", "--episode", "{ep}"]),
    ("sources",             ["tools/check_sources.py", "--episode", "{ep}"]),
    # A literal number typed into a line fails the build: prices must come from a
    # field reference. This gate lives in expand_lines and the render runs it, so a
    # preflight that skips it is a preflight that lets a dispatch fail.
    ("no typed numbers",    ["tools/expand_lines.py", "--episode", "{ep}", "--check"]),
    ("spoken prices",       ["tools/check_prices.py", "--episode", "{ep}"]),
    ("facts",               ["tools/check_facts.py", "--episode", "{ep}"]),
    ("derived numbers",     ["tools/check_derived.py", "--episode", "{ep}"]),
    # religious.json is not a gate for every channel: render.yml runs it when the
    # package carries one, and refuses a sakina package that does not. Same rule here.
    # A Quran line's card must carry the verse itself, in the font that keeps the
    # Uthmani marks (main, 2026-12-31). sk-015 shipped «الآية كاملة» where the
    # verse should be; this gate refuses that, and refuses the verse in `bullets`.
    ("verse on the card",   ["tools/check_verse_card.py", "--episode", "{ep}"]),
    ("affiliate link",      ["tools/affiliate_link.py", "--episode", "{ep}", "--check"]),
    ("distinct",            ["tools/check_distinct.py", "--episode", "{ep}", "--hours", "24"]),
    ("second beat",         ["tools/check_second_beat.py", "--episode", "{ep}"]),
    ("short cards",         ["tools/check_short_cards.py", "--episode", "{ep}"]),
    ("payoff",              ["tools/check_payoff.py", "--episode", "{ep}"]),
    ("short title",         ["tools/check_short_title.py", "--episode", "{ep}"]),
    # no numbers in any title, on any channel (main, 2026-12-30)
    ("titles carry no numbers", ["tools/check_titles.py", "--episode", "{ep}"]),
    ("card basis",          ["tools/check_card_basis.py", "--episode", "{ep}"]),
    ("cover claim",         ["tools/check_cover_claim.py", "--episode", "{ep}"]),
    ("already released",    ["tools/check_released.py", "--episode", "{ep}"]),
    # One voice per channel: a channel that reaches two piper episodes in seven
    # days is pinned to piper here, so the pin lands in the same commit as the
    # episode instead of drifting with whoever remembers (main, 2026-12-30).
    ("one voice per channel", ["tools/voice_stability.py", "--check"]),
    # Two pages for one product is how gz-196 nearly shipped on a third-party price
    # with no ratings (main, 2026-12-30): one product is priced once, and any other
    # page is recorded as a seller price that no clip speaks.
    ("one product, one price", ["tools/check_listing_pages.py", "--episode", "{ep}"]),
    # The listing gate (brand, review base, stock word, fresh read) lived only in
    # render.yml, so a package missing those fields passed all 21 local gates and
    # died in the render (gz-196, 2026-12-30).
    ("listing gate", ["tools/check_listings.py", "--episode", "{ep}"]),
    # script_draft.md is generated from narration.json, and render.yml refuses a
    # package where the two disagree. gz-196 died in the render twice on this
    # (2026-12-30) because the script was regenerated before a later listings edit.
    ("script matches narration", ["tools/gen_script.py", "--episode", "{ep}", "--check"]),
]
ADVISORY = [("card words", ["tools/check_card_words.py", "--episode", "{ep}"])]
NEEDS_AUDIO = ["short length (--from-audio)", "long length (--from-audio)",
               "transcribe", "verify audio", "sample frames"]


def run(argv):
    p = subprocess.run([PY_] + argv, cwd=str(ROOT), capture_output=True, text=True)
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def first_lines(text, n=4):
    return [l.rstrip() for l in text.splitlines() if l.strip()][:n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True)
    ap.add_argument("--quiet", action="store_true", help="only the failures")
    a = ap.parse_args()
    ep = a.episode
    failures, unverified = [], []
    print("preflight: %s" % ep)
    channel = None
    try:
        sys.path.insert(0, str(ROOT / "tools"))
        import go_live
        channel = (go_live.channel_of(ep) or (None, None))[0]
    except Exception:
        channel = None
    rel = ROOT / "episodes" / ep / "religious.json"
    if rel.exists():
        code, out = run(["tools/check_religious.py", "--episode", ep])
        if code:
            failures.append(("religious", first_lines(out)))
            print("  FAIL  religious")
            for l in first_lines(out):
                print("        %s" % l)
        elif not a.quiet:
            print("  PASS  religious")
    elif channel == "sakina-egypt":
        failures.append(("religious", ["episodes/%s is a سكينة episode with no religious.json" % ep]))
        print("  FAIL  religious")
        print("        episodes/%s is a سكينة episode with no religious.json" % ep)
    for label, argv in GATES:
        code, out = run([x.format(ep=ep) for x in argv])
        lines = first_lines(out)
        # A gate that could not check is not a gate that passed: without the
        # channel credential check_distinct says "checked against 0 public
        # episode(s)" and exits 0, which would green-light a duplicate locally.
        if label == "distinct" and ("SKIPPED" in out or "against 0 public episode" in out):
            unverified.append((label, lines))
            print("  WARN  %s (could not verify here)" % label)
            for l in lines:
                print("        %s" % l)
            continue
        # check_cards reads the card text that build_cards writes into content.json,
        # and render.yml runs build_cards before it checks. A package whose
        # content.json still has null card_text passes here having examined nothing:
        # gz-199's two rounded numbers (4 for 4.2, 0 for 0.787) reached the render
        # that way on 2026-01-02. Zero cards checked is a failure, not a pass.
        if label == "cards vs narration" and "across 0 cards" in out:
            failures.append((label, ["checked 0 cards: content.json has no card_text yet",
                                     "run: python3 tools/build_cards.py --episode %s" % ep]))
            print("  FAIL  %s (checked 0 cards, so nothing was verified)" % label)
            for l in failures[-1][1]:
                print("        %s" % l)
            continue
        if code == 0:
            if not a.quiet:
                print("  PASS  %s" % label)
            continue
        failures.append((label, lines))
        print("  FAIL  %s" % label)
        for l in lines:
            print("        %s" % l)
    for label, argv in ADVISORY:
        code, out = run([x.format(ep=ep) for x in argv])
        extra = "" if code == 0 else "  " + (first_lines(out, 1) or [""])[0]
        print("  %s  %s%s" % ("WARN" if code else "ok  ", label, extra))
    print()
    if unverified:
        print("unverified here (needs the channel credential, render.yml still checks it): %s"
              % ", ".join(label for label, _ in unverified))
    if failures:
        print("%d of %d gates failed. Nothing to dispatch: fix these, then run preflight again."
              % (len(failures), len(GATES)))
        print("failed: " + ", ".join(label for label, _ in failures))
    else:
        print("all %d package gates passed. Still needs the audio job for: %s"
              % (len(GATES), ", ".join(NEEDS_AUDIO)))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
