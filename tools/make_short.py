#!/usr/bin/env python3
"""Derive a vertical Short package from a long episode package.

Picks the lines that carry a Short by structure, not by hand:
the hook (first line), the line with the most concrete numbers (the money line),
the closing line (CTA), and the line before it when there is room. Each picked
line keeps its own voice clip, so the Short is the long episode's own audio.

  python3 tools/make_short.py --episode proof_real --cards episodes/ep2/images/cards_short
"""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def numbers(text):
    return len(re.findall(r"\d", text or ""))


def pick(lines, want=4):
    n = len(lines)
    if n <= want:
        return list(range(n))
    idx = [0]                                    # hook
    body = [i for i in range(1, n - 2)]
    if body:
        idx.append(max(body, key=lambda i: numbers(lines[i])))   # money line
    idx.append(n - 2)                            # closing argument
    idx.append(n - 1)                            # call to action
    out = []
    for i in idx:
        if i not in out:
            out.append(i)
    return sorted(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--episode", required=True, help="long package under episodes/")
    ap.add_argument("--out", default="", help="short package name (default: <episode>_short)")
    ap.add_argument("--cards", default="episodes/ep2/images/cards_short")
    ap.add_argument("--lines", type=int, default=4)
    ap.add_argument("--compile", action="store_true")
    args = ap.parse_args()

    src = ROOT / "episodes" / args.episode
    content = json.loads((src / "content.json").read_text(encoding="utf-8"))
    slots = content.get("slots", {})
    lines = slots.get("lines") or slots.get("caption") or []
    voices = slots.get("voice") or []
    if not lines or not voices:
        raise SystemExit("%s has no lines/voice to derive a Short from" % args.episode)
    if len(lines) != len(voices):
        raise SystemExit("lines and voice clips do not match (%d vs %d)" % (len(lines), len(voices)))

    idx = pick([str(x) for x in lines], args.lines)
    cards = sorted(Path(args.cards).glob("*.png"))
    if not cards:
        raise SystemExit("no vertical cards in %s" % args.cards)

    def rel(p):
        return os.path.normpath(str(Path("../" + args.episode) / p))

    name = args.out or (args.episode + "_short")
    out = ROOT / "episodes" / name
    out.mkdir(parents=True, exist_ok=True)

    # card paths are written relative to the new package folder
    picked_cards = []
    for k, _ in enumerate(idx):
        abs_card = cards[k % len(cards)].resolve()
        picked_cards.append(os.path.relpath(str(abs_card), str(out)))

    short = {
        "template": "phones_vertical",
        "channel": content.get("channel", "ezaytekhtar"),
        "shape": "9x16",
        "derived_from": args.episode,
        "slots": {
            "card": picked_cards,
            "voice": [rel(voices[i]) for i in idx],
        },
    }
    (out / "content.json").write_text(json.dumps(short, ensure_ascii=False, indent=1), encoding="utf-8")
    print("derived %s from %s: lines %s of %d" % (name, args.episode, idx, len(lines)))
    for i in idx:
        print("  [%02d] %s" % (i, str(lines[i])[:80]))
    if args.compile:
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "compile.py"),
                            "--episode", name, "--shape", "9x16"], cwd=str(ROOT))
        sys.exit(r.returncode)


if __name__ == "__main__":
    main()
